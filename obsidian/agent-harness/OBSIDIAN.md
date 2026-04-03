# OBSIDIAN.md — cli-anything-obsidian SOP

## Analisi Applicazione

Obsidian è un editor di note markdown locale basato su vault (cartelle di file `.md`).
L'integrazione avviene tramite lettura/scrittura diretta dei file e frontmatter YAML,
più Gemini API per le funzionalità AI.

### Accesso al vault
- Lettura/scrittura diretta su file `.md` — nessuna API Obsidian richiesta
- Frontmatter YAML per metadati: `title`, `tags`, `created`, `source`
- Wikilink `[[Titolo]]` gestiti per backlink e rename con aggiornamento automatico

### Layer AI (Gemini)
- `note index` — analizza una nota e suggerisce tag, cartella, titolo ottimizzato
- `import pdf` — estrae testo da PDF a chunk e genera appunti strutturati
- `import url` — fetcha una pagina web, estrae e riassume il contenuto

## Architettura CLI

```
cli-anything-obsidian
├── note                  # Gestione note
│   ├── add <title>       # Crea nota (--body, --tags, --folder)
│   ├── open <title>      # Apri in $EDITOR
│   ├── show <title>      # Stampa contenuto
│   ├── move <title>      # Sposta cartella (--to)
│   ├── delete <title>    # Elimina (--yes per skip conferma)
│   ├── list              # Elenca note (--folder, --tag)
│   └── index <title>     # Indicizzazione AI con Gemini
├── search                # Ricerca nel vault
│   ├── text <query>      # Full-text search
│   ├── tag <tag>         # Cerca per tag
│   └── links <title>     # Backlink a una nota
├── vault                 # Configurazione
│   ├── set <path>        # Imposta vault attivo
│   ├── set-key <key>     # Salva Google API key
│   ├── status            # Stato vault
│   └── stats             # Note per cartella + top tag
└── import                # Import da fonti esterne
    ├── pdf <file>        # Da PDF (chunked, --chunk-size)
    └── url <url>         # Da pagina web
```

## Struttura vault attesa

Il plugin è ottimizzato per vault con struttura Zettelkasten/PARA:

```
Obsidian Vault/
├── Rough Notes/          # Cattura rapida
├── 2 - Source Material/  # Target per import pdf/url
├── ...
```

I comandi `import` salvano sempre in `2 - Source Material/`.
Il comando `note index` suggerisce la cartella ottimale tra quelle esistenti.

## Flusso principale: Cattura → Indicizzazione

1. Cattura rapida:
   ```bash
   cli-anything-obsidian note add "Idea grezza" --folder "Rough Notes" --body "..."
   ```

2. Indicizzazione assistita da Gemini:
   ```bash
   cli-anything-obsidian note index "Idea grezza"
   # Gemini suggerisce: titolo, cartella, tag
   # Conferma con "y" per applicare automaticamente
   ```

## Flusso import

```bash
# Da PDF (es. paper, libro)
cli-anything-obsidian import pdf paper.pdf --chunk-size 50

# Da URL (es. articolo, documentazione)
cli-anything-obsidian import url https://example.com/articolo
# → Salva in "2 - Source Material/" con frontmatter completo
```

## Dipendenze principali

| Pacchetto | Uso |
|-----------|-----|
| `click` | CLI framework |
| `python-frontmatter` | Lettura/scrittura frontmatter YAML |
| `google-genai` | Gemini API (NON `google.generativeai`) |
| `pypdf` | Estrazione testo da PDF |
| `trafilatura` | Estrazione testo da URL |

## Note implementative

- Il vault path e l'API key sono salvati in `~/.config/cli-anything-obsidian/config.json`
- `rename_note_and_update_links` aggiorna tutti i wikilink nel vault al rename
- Il REPL usa `repl_skin.py` (vendored da `~/.claude/plugins/cli-anything/`)
- Gemini model: `gemini-2.5-pro-preview` via `google.genai` SDK
