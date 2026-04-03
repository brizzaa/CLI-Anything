"""indexer.py — Indicizzazione note via Gemini API."""

import json
import re

import frontmatter

from cli_anything.obsidian.core.vault import get_api_key, get_top_tags, get_vault_path, VAULT_FOLDERS


_MODEL = "gemini-3-pro-preview"


def _gemini_generate(prompt: str) -> str:
    from google import genai
    client = genai.Client(api_key=get_api_key())
    response = client.models.generate_content(
        model=_MODEL,
        contents=prompt,
    )
    return response.text.strip()


def index_note(note_path_str: str) -> dict:
    """Chiama Gemini per suggerire tag, cartella e titolo per una nota.

    Returns dict con: tags, folder, title, reason
    Raises RuntimeError se la risposta è malformata.
    """
    from pathlib import Path
    note_path = Path(note_path_str)
    post = frontmatter.load(str(note_path))
    content = post.content
    fm_title = post.get("title", note_path.stem)

    top_tags = get_top_tags(50)
    vault = get_vault_path()
    existing_folders = [
        f.name for f in vault.iterdir() if f.is_dir() and not f.name.startswith(".")
    ] or VAULT_FOLDERS

    prompt = f"""Sei un assistente per organizzare note in Obsidian.
Analizza questa nota e suggerisci come categorizzarla.

Titolo attuale: {fm_title}

Contenuto:
---
{content[:3000]}
---

Cartelle disponibili nel vault:
{json.dumps(existing_folders, ensure_ascii=False)}

Tag già usati nel vault (top 50 per frequenza):
{json.dumps(top_tags, ensure_ascii=False)}

Rispondi SOLO con un blocco JSON con questa struttura esatta:
{{
  "tags": ["#tag1", "#tag2"],
  "folder": "6 - Main Notes",
  "title": "Titolo Pulito",
  "reason": "breve spiegazione"
}}

Regole:
- tags: lista di stringhe con prefisso # (preferisci tag già esistenti se appropriati)
- folder: deve essere ESATTAMENTE una delle cartelle elencate sopra
- title: titolo pulito e descrittivo in italiano
- reason: 1-2 frasi che spiegano la scelta
"""

    raw = _gemini_generate(prompt)

    # Estrai il JSON dalla risposta (potrebbe essere wrappato in markdown code block)
    json_match = re.search(r"\{[\s\S]*\}", raw)
    if not json_match:
        raise RuntimeError(f"Risposta Gemini non contiene JSON valido:\n{raw}")

    try:
        result = json.loads(json_match.group())
    except json.JSONDecodeError as e:
        raise RuntimeError(f"JSON malformato nella risposta Gemini:\n{raw}\n\nErrore: {e}")

    # Validazione campi
    required = {"tags": list, "folder": str, "title": str, "reason": str}
    for field, expected_type in required.items():
        if field not in result:
            raise RuntimeError(
                f"Campo '{field}' mancante nella risposta Gemini:\n{raw}"
            )
        if not isinstance(result[field], expected_type):
            raise RuntimeError(
                f"Campo '{field}' deve essere {expected_type.__name__}, "
                f"trovato {type(result[field]).__name__}:\n{raw}"
            )

    # Valida che folder sia nel vault
    vault_folder_names = [
        f.name for f in vault.iterdir() if f.is_dir() and not f.name.startswith(".")
    ] or VAULT_FOLDERS
    if result["folder"] not in vault_folder_names:
        raise RuntimeError(
            f"Cartella suggerita '{result['folder']}' non esiste nel vault.\n"
            f"Cartelle disponibili: {vault_folder_names}\nRisposta grezza:\n{raw}"
        )

    return result


def summarize_content_chunked(pages: list[str], source: str, chunk_size: int = 50) -> dict:
    """Crea appunti dettagliati da un PDF processando chunk di pagine.

    1. Metadati (title + tags) dal primo chunk
    2. Una chiamata Gemini per chunk → appunti markdown per quelle pagine
    3. Tutto concatenato in un'unica nota
    """
    import click

    # Passo 1: metadati dal primo chunk
    first_chunk_text = "\n".join(pages[:min(10, len(pages))])
    meta_prompt = f"""Fonte: {source}

Testo (prime pagine):
---
{first_chunk_text[:4000]}
---

Rispondi SOLO con JSON:
{{"title": "titolo descrittivo in italiano", "tags": ["#tag1", "#tag2", "#tag3"]}}"""

    raw_meta = _gemini_generate(meta_prompt)
    json_match = re.search(r"\{[\s\S]*?\}", raw_meta)
    if not json_match:
        raise RuntimeError(f"Risposta metadati non contiene JSON:\n{raw_meta}")
    try:
        meta = json.loads(json_match.group())
    except json.JSONDecodeError as e:
        raise RuntimeError(f"JSON metadati malformato:\n{raw_meta}\n{e}")

    title = meta.get("title", "Appunti")
    tags = meta.get("tags", [])
    if not isinstance(tags, list):
        tags = []

    # Passo 2: appunti chunk per chunk
    chunks = [pages[i:i + chunk_size] for i in range(0, len(pages), chunk_size)]
    all_notes: list[str] = []

    for i, chunk in enumerate(chunks, 1):
        start_page = (i - 1) * chunk_size + 1
        end_page = min(i * chunk_size, len(pages))
        click.echo(f"  ● Chunk {i}/{len(chunks)} (pagine {start_page}-{end_page})...")

        chunk_text = "\n".join(chunk)
        notes_prompt = f"""Sei un assistente che crea appunti di studio universitari in italiano.

Fonte: {source} — Pagine {start_page}-{end_page}

Testo:
---
{chunk_text}
---

Crea appunti di studio DETTAGLIATI in markdown per questo blocco di pagine.

Struttura:
- H2 (##) per ogni capitolo o sezione presente in questo blocco
- H3 (###) per i sotto-argomenti importanti
- Bullet points per concetti, definizioni, elenchi
- Blocchi di codice Python (```python```) per tutti gli snippet presenti
- Spiega ogni tecnica, algoritmo o metodo in dettaglio
- Termini tecnici in inglese, spiegazioni in italiano
- Sii esaustivo: non saltare nulla di importante"""

        chunk_notes = _gemini_generate(notes_prompt)
        all_notes.append(f"<!-- Pagine {start_page}-{end_page} -->\n\n{chunk_notes}")

    full_notes = "\n\n---\n\n".join(all_notes)
    return {"title": title, "tags": tags, "summary": full_notes}


def summarize_content(content: str, source: str) -> dict:
    """Crea appunti dettagliati capitolo per capitolo con Gemini.

    Due passi:
    1. Metadati (title + tags) via JSON
    2. Appunti markdown completi senza vincoli di formato

    Returns dict con: title, tags, summary
    """
    # Passo 1: metadati
    meta_prompt = f"""Fonte: {source}

Testo (primi 3000 caratteri per il contesto):
---
{content[:3000]}
---

Rispondi SOLO con JSON:
{{"title": "titolo descrittivo in italiano", "tags": ["#tag1", "#tag2", "#tag3"]}}"""

    raw_meta = _gemini_generate(meta_prompt)
    json_match = re.search(r"\{[\s\S]*?\}", raw_meta)
    if not json_match:
        raise RuntimeError(f"Risposta metadati non contiene JSON valido:\n{raw_meta}")
    try:
        meta = json.loads(json_match.group())
    except json.JSONDecodeError as e:
        raise RuntimeError(f"JSON metadati malformato:\n{raw_meta}\n{e}")

    title = meta.get("title", "Appunti")
    tags = meta.get("tags", [])
    if not isinstance(tags, list):
        tags = []

    # Passo 2: appunti completi in markdown puro
    notes_prompt = f"""Sei un assistente che crea appunti di studio universitari in italiano.

Testo completo del libro/documento:
---
{content}
---

Crea appunti di studio COMPLETI E DETTAGLIATI in markdown. Non fare riassunti brevi.

Struttura richiesta:
- Un titolo H2 (##) per ogni capitolo o sezione del testo
- Sotto ogni capitolo: spiegazione approfondita dei concetti, definizioni chiave, esempi
- Usa H3 (###) per i sotto-argomenti importanti
- Usa bullet points per elenchi e concetti
- Includi tutti gli snippet di codice Python presenti (con ``` python ```)
- Spiega ogni algoritmo, tecnica o metodo come se dovessi studiarlo per un esame
- I termini tecnici restano in inglese, le spiegazioni in italiano
- Nessun limite di lunghezza: coprire TUTTO il libro capitolo per capitolo"""

    notes = _gemini_generate(notes_prompt)

    return {"title": title, "tags": tags, "summary": notes}
