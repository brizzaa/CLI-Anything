"""obsidian_cli.py — cli-anything-obsidian: CLI per Obsidian vault."""

import json
import sys

import click

from cli_anything.obsidian.core.vault import (
    get_vault_path, set_vault_path, get_api_key, set_api_key,
    vault_status, vault_stats,
)
from cli_anything.obsidian.core.note import (
    create_note, open_note, show_note, move_note, delete_note,
    list_notes, resolve_note, resolve_folder, slug,
    rename_note_and_update_links,
)


def _err(msg: str) -> None:
    click.echo(f"  ✗ {msg}", err=True)
    sys.exit(1)


# ── Root ──────────────────────────────────────────────────────────────────────

@click.group(invoke_without_command=True)
@click.pass_context
def main(ctx):
    """cli-anything-obsidian — Controlla Obsidian da terminale."""
    ctx.ensure_object(dict)
    if ctx.invoked_subcommand is None:
        _run_repl()


# ── note ──────────────────────────────────────────────────────────────────────

@main.group()
def note():
    """Gestione note (crea, apri, mostra, sposta, elimina, elenca, indicizza)."""


@note.command("add")
@click.argument("title")
@click.option("--body", "-b", default=None, help="Contenuto nota (altrimenti apre $EDITOR)")
@click.option("--tags", "-t", default=None, help="Tag separati da virgola (es: #dev,#python)")
@click.option("--folder", "-f", default=None, help="Cartella target (es: 'Rough Notes')")
def note_add(title, body, tags, folder):
    """Crea una nuova nota nel vault."""
    tag_list = [t.strip() for t in tags.split(",")] if tags else []
    try:
        path = create_note(title, body=body, tags=tag_list, folder=folder)
        click.echo(f"  ✓ Nota creata: {path}")
    except RuntimeError as e:
        _err(str(e))


@note.command("open")
@click.argument("title")
def note_open(title):
    """Apre una nota in $EDITOR."""
    try:
        path = open_note(title)
        click.echo(f"  ✓ Aperta: {path}")
    except RuntimeError as e:
        _err(str(e))


@note.command("show")
@click.argument("title")
def note_show(title):
    """Stampa il contenuto di una nota nel terminale."""
    try:
        content = show_note(title)
        click.echo(content)
    except RuntimeError as e:
        _err(str(e))


@note.command("move")
@click.argument("title")
@click.option("--to", "to_folder", required=True, help="Cartella di destinazione")
def note_move(title, to_folder):
    """Sposta una nota in un'altra cartella."""
    try:
        new_path = move_note(title, to_folder)
        click.echo(f"  ✓ Spostata in: {new_path}")
    except RuntimeError as e:
        _err(str(e))


@note.command("delete")
@click.argument("title")
@click.option("--yes", "-y", is_flag=True, help="Salta conferma interattiva")
def note_delete(title, yes):
    """Elimina una nota (con conferma)."""
    try:
        path = delete_note(title, confirm=not yes)
        click.echo(f"  ✓ Eliminata: {path}")
    except RuntimeError as e:
        _err(str(e))


@note.command("list")
@click.option("--folder", "-f", default=None, help="Filtra per cartella")
@click.option("--tag", "-t", default=None, help="Filtra per tag")
def note_list(folder, tag):
    """Elenca le note del vault."""
    try:
        notes = list_notes(folder=folder, tag=tag)
    except RuntimeError as e:
        _err(str(e))

    if not notes:
        click.echo("  Nessuna nota trovata.")
        return

    for n in notes:
        title = n["title"][:30].ljust(30)
        folder_name = n["folder"][:20].ljust(20)
        tags_str = " ".join(n["tags"][:3])[:20].ljust(20)
        created = n["created"][:10] if n["created"] else "          "
        click.echo(f"  📄 {title}  {folder_name}  {tags_str}  {created}")


@note.command("index")
@click.argument("title")
def note_index(title):
    """Indicizzazione assistita da Gemini (tag, cartella, titolo)."""
    from cli_anything.obsidian.core.indexer import index_note

    try:
        note_path = resolve_note(title)
    except RuntimeError as e:
        _err(str(e))

    click.echo(f"  ● Analisi nota con Gemini...")
    try:
        suggestion = index_note(str(note_path))
    except RuntimeError as e:
        _err(str(e))

    click.echo(f"\n  Suggerimenti Gemini:")
    click.echo(f"    Titolo:   {suggestion['title']}")
    click.echo(f"    Cartella: {suggestion['folder']}")
    click.echo(f"    Tag:      {' '.join(suggestion['tags'])}")
    click.echo(f"    Motivo:   {suggestion['reason']}\n")

    click.echo("  Applicare questi suggerimenti? [y/N] ", nl=False)
    ans = input().strip().lower()
    if ans != "y":
        click.echo("  Annullato.")
        return

    # Applica: aggiorna frontmatter, rinomina, sposta
    import frontmatter as fm_lib
    vault = get_vault_path()
    new_folder_path = vault / suggestion["folder"]

    post = fm_lib.load(str(note_path))
    post["title"] = suggestion["title"]
    post["tags"] = suggestion["tags"]
    note_path.write_text(fm_lib.dumps(post), encoding="utf-8")

    new_path = rename_note_and_update_links(note_path, suggestion["title"], new_folder_path)
    click.echo(f"  ✓ Nota aggiornata e spostata in: {new_path}")


# ── search ────────────────────────────────────────────────────────────────────

@main.group()
def search():
    """Ricerca nel vault (testo, tag, backlink)."""


@search.command("text")
@click.argument("query")
def search_text_cmd(query):
    """Full-text search (case-insensitive) su tutti i .md."""
    from cli_anything.obsidian.utils.search import search_text
    try:
        results = search_text(query)
    except RuntimeError as e:
        _err(str(e))

    if not results:
        click.echo(f"  Nessun risultato per '{query}'.")
        return

    click.echo(f"\n  {len(results)} risultati per '{query}':\n")
    for r in results:
        click.echo(f"  {r['path']}:{r['line_number']}")
        click.echo(f"    {r['line'][:100]}")
    click.echo()


@search.command("tag")
@click.argument("tag")
def search_tag_cmd(tag):
    """Cerca note che contengono il tag."""
    from cli_anything.obsidian.utils.search import search_tag
    try:
        results = search_tag(tag)
    except RuntimeError as e:
        _err(str(e))

    if not results:
        click.echo(f"  Nessuna nota con tag '{tag}'.")
        return

    click.echo(f"\n  Note con tag '{tag}':\n")
    for r in results:
        click.echo(f"  📄 {r['title']}")
        click.echo(f"     {r['path']}")
    click.echo()


@search.command("links")
@click.argument("title")
def search_links_cmd(title):
    """Trova note che hanno un wikilink a questa nota."""
    from cli_anything.obsidian.utils.search import search_links
    try:
        results = search_links(title)
    except RuntimeError as e:
        _err(str(e))

    if not results:
        click.echo(f"  Nessun backlink a '{title}'.")
        return

    click.echo(f"\n  Backlink a '{title}':\n")
    for r in results:
        click.echo(f"  {r['path']}:{r['line_number']}")
        click.echo(f"    {r['line'][:100]}")
    click.echo()


# ── vault ─────────────────────────────────────────────────────────────────────

@main.group()
def vault():
    """Configurazione vault (path, API key, status, statistiche)."""


@vault.command("set")
@click.argument("path")
def vault_set(path):
    """Configura il path del vault attivo."""
    set_vault_path(path)
    click.echo(f"  ✓ Vault impostato: {path}")


@vault.command("set-key")
@click.argument("api_key")
def vault_set_key(api_key):
    """Salva la Google API key in config."""
    set_api_key(api_key)
    click.echo("  ✓ API key salvata.")


@vault.command("status")
def vault_status_cmd():
    """Mostra vault attivo, totale note, API key configurata."""
    status = vault_status()
    click.echo(f"\n  Vault:      {status['vault_path']}")
    click.echo(f"  Note:       {status['total_notes']}")
    click.echo(f"  API key:    {'✓ configurata' if status['api_key_configured'] else '✗ non configurata'}\n")


@vault.command("stats")
def vault_stats_cmd():
    """Note per cartella + top 10 tag per frequenza."""
    try:
        stats = vault_stats()
    except RuntimeError as e:
        _err(str(e))

    click.echo("\n  Note per cartella:")
    for folder, count in sorted(stats["notes_per_folder"].items()):
        click.echo(f"    {folder:<30} {count}")

    click.echo("\n  Top 10 tag:")
    for tag, count in stats["top_tags"]:
        click.echo(f"    {tag:<30} {count}")
    click.echo()


# ── import ────────────────────────────────────────────────────────────────────

@main.group("import")
def import_group():
    """Importa contenuto da PDF o URL come nota in Source Material."""


@import_group.command("pdf")
@click.argument("file", type=click.Path(exists=True))
@click.option("--chunk-size", default=50, show_default=True, help="Pagine per chunk Gemini")
def import_pdf(file, chunk_size):
    """Estrae testo da PDF a chunk, crea appunti dettagliati con Gemini e salva."""
    from cli_anything.obsidian.core.indexer import summarize_content_chunked
    from pathlib import Path

    click.echo("  ● Estrazione testo dal PDF...")
    try:
        from pypdf import PdfReader
        reader = PdfReader(file)
        pages = [page.extract_text() or "" for page in reader.pages]
    except Exception as e:
        _err(f"Errore lettura PDF: {e}")

    total_text = "\n".join(pages).strip()
    if len(total_text) < 50:
        _err("PDF non estraibile o vuoto.")

    click.echo(f"  ● {len(pages)} pagine estratte, processo a chunk di {chunk_size}...")
    try:
        result = summarize_content_chunked(pages, source=Path(file).name, chunk_size=chunk_size)
    except RuntimeError as e:
        _err(str(e))

    _save_import(result, source=Path(file).name)


@import_group.command("url")
@click.argument("url")
def import_url(url):
    """Fetcha una pagina web, riassume con Gemini e salva in Source Material."""
    from cli_anything.obsidian.core.indexer import summarize_content

    click.echo("  ● Estrazione testo dalla pagina...")
    try:
        import trafilatura
        downloaded = trafilatura.fetch_url(url)
        text = trafilatura.extract(downloaded) if downloaded else None
    except Exception as e:
        _err(f"Errore fetch URL: {e}")

    if not text or len(text.strip()) < 50:
        _err("Impossibile estrarre testo dalla pagina.")

    click.echo("  ● Riassunto con Gemini...")
    try:
        result = summarize_content(text, source=url)
    except RuntimeError as e:
        _err(str(e))

    _save_import(result, source=url)


def _save_import(result: dict, source: str) -> None:
    """Salva il risultato di un import in 2 - Source Material."""
    import datetime
    import frontmatter as fm_lib
    from pathlib import Path

    vault = get_vault_path()
    target_dir = vault / "2 - Source Material"
    target_dir.mkdir(parents=True, exist_ok=True)

    base_stem = slug(result["title"])
    stem = base_stem
    counter = 2
    while (target_dir / f"{stem}.md").exists():
        stem = f"{base_stem}-{counter}"
        counter += 1

    note_path = target_dir / f"{stem}.md"
    today = datetime.date.today().isoformat()

    post = fm_lib.Post(
        result["summary"],
        title=result["title"],
        tags=result["tags"],
        created=today,
        source=source,
    )
    note_path.write_text(fm_lib.dumps(post), encoding="utf-8")
    click.echo(f"  ✓ Salvata: {note_path}")


# ── REPL ──────────────────────────────────────────────────────────────────────

def _run_repl():
    try:
        from cli_anything.obsidian.utils.repl_skin import ReplSkin
    except ImportError:
        click.echo("REPL non disponibile. Usa i sottocomandi direttamente.")
        return

    # Nome vault per la prompt
    try:
        vault_name = get_vault_path().name
    except RuntimeError:
        vault_name = "—"

    skin = ReplSkin("obsidian", version="1.0.0")
    skin.print_banner()
    pt_session = skin.create_prompt_session()

    commands = {
        "note add \"titolo\"": "Crea nuova nota",
        "note open \"titolo\"": "Apri nota in editor",
        "note show \"titolo\"": "Mostra contenuto nota",
        "note move \"titolo\" --to \"cartella\"": "Sposta nota",
        "note delete \"titolo\"": "Elimina nota",
        "note list [-f cartella] [-t tag]": "Elenca note",
        "note index \"titolo\"": "Indicizza nota con Gemini",
        "search text \"query\"": "Full-text search",
        "search tag \"#tag\"": "Cerca per tag",
        "search links \"titolo\"": "Backlink a una nota",
        "vault set <path>": "Configura vault",
        "vault set-key <key>": "Salva API key",
        "vault status": "Stato vault",
        "vault stats": "Statistiche vault",
        "import pdf <file>": "Importa PDF",
        "import url <url>": "Importa pagina web",
    }

    while True:
        try:
            line = skin.get_input(pt_session, project_name=vault_name)
            if line is None or line.strip().lower() in ("exit", "quit", "q"):
                break
            if not line.strip():
                continue
            if line.strip() in ("help", "?"):
                skin.help(commands)
                continue

            try:
                from click.testing import CliRunner
                args = line.strip().split()
                runner = CliRunner()
                result = runner.invoke(main, args, catch_exceptions=False)
                if result.output:
                    click.echo(result.output, nl=False)
                if result.exit_code != 0 and result.exception:
                    skin.error(str(result.exception))
            except SystemExit:
                pass
            except Exception as e:
                skin.error(str(e))

        except KeyboardInterrupt:
            click.echo()
            break
        except EOFError:
            break

    skin.print_goodbye()
