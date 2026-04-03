# cli-anything-obsidian

CLI per Obsidian vault su macOS — gestione note + indicizzazione AI con Gemini.

## Requisiti

- macOS con Obsidian installato
- Python 3.10+
- Google API key (per funzionalità AI: index, import pdf/url)

## Installazione

```bash
cd ~/CLI-Anything/obsidian/agent-harness
pip install -e .
```

## Configurazione

```bash
# Imposta il path del vault
cli-anything-obsidian vault set "/path/to/Obsidian Vault"

# Salva la Google API key
cli-anything-obsidian vault set-key TUA_GOOGLE_API_KEY
```

## Utilizzo rapido

```bash
# Crea una nota
cli-anything-obsidian note add "Titolo nota" --body "Contenuto" --folder "Rough Notes"

# Mostra contenuto di una nota
cli-anything-obsidian note show "Titolo nota"

# Elenca note (con filtri)
cli-anything-obsidian note list
cli-anything-obsidian note list --folder "Rough Notes"
cli-anything-obsidian note list --tag "#dev"

# Sposta una nota
cli-anything-obsidian note move "Titolo" --to "2 - Source Material"

# Elimina una nota
cli-anything-obsidian note delete "Titolo" --yes

# Indicizzazione AI con Gemini (suggerisce tag, cartella, titolo)
cli-anything-obsidian note index "Titolo nota"

# Ricerca
cli-anything-obsidian search text "parola chiave"
cli-anything-obsidian search tag "#python"
cli-anything-obsidian search links "Titolo nota"   # backlink

# Import da fonti esterne
cli-anything-obsidian import pdf documento.pdf
cli-anything-obsidian import url https://example.com/articolo

# Stato e statistiche vault
cli-anything-obsidian vault status
cli-anything-obsidian vault stats
```

## REPL interattivo

```bash
cli-anything-obsidian
```

Entra nel REPL con history e prompt intelligente.
