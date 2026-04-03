# cli-anything-spotify

CLI per Spotify su macOS — controllo playback + generazione playlist AI.

## Requisiti

- macOS con Spotify installato
- Python 3.10+
- Account Spotify (free o premium)
- App Spotify su https://developer.spotify.com/dashboard (per Web API)

## Installazione

```bash
cd ~/CLI-Anything/spotify/agent-harness
pip install -e .
```

## Autenticazione Web API

1. Crea un'app su https://developer.spotify.com/dashboard
2. Aggiungi `http://127.0.0.1:8888/callback` nei Redirect URIs
3. Copia il Client ID

```bash
cli-anything-spotify session login --client-id TUO_CLIENT_ID
```

## Utilizzo rapido

```bash
# Traccia corrente
cli-anything-spotify playback current

# Play/Pausa/Next
cli-anything-spotify playback toggle
cli-anything-spotify playback next
cli-anything-spotify playback volume 70

# Ricerca
cli-anything-spotify search track "bohemian rhapsody"
cli-anything-spotify search artist "queen"

# Playlist
cli-anything-spotify playlist list
cli-anything-spotify playlist generate-daily          # 300 tracce per oggi
cli-anything-spotify playlist generate-daily --count 100 --play  # 100 tracce + autoplay

# Profilo del giorno (senza creare playlist)
cli-anything-spotify playlist generate-daily --dry-run

# Output JSON per agenti
cli-anything-spotify --json playback current
cli-anything-spotify --json playlist generate-daily --dry-run
```

## REPL interattivo

```bash
cli-anything-spotify
```

Entra nel REPL con history e prompt intelligente.
