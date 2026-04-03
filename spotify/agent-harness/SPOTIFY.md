# SPOTIFY.md — cli-anything-spotify SOP

## Analisi Applicazione

Spotify è un client musicale con due layer di automazione disponibili su macOS:

### Layer 1: AppleScript (playback locale)
- Controllo completo: play, pause, next, prev, volume, shuffle, repeat, seek
- Lettura traccia corrente: nome, artista, album, URI, durata, popolarità, posizione
- Nessuna autenticazione richiesta — controlla il client Spotify installato

### Layer 2: Spotify Web API (catalogo + playlist)
- Autenticazione OAuth 2.0 PKCE
- Search: tracce, artisti, album
- Playlist: lista, crea, aggiungi tracce, sostituisci tracce
- Recommendations: seed genres/tracks/artists + audio features
- User top items: top tracks, top artists (per personalizzare i seed)

## Architettura CLI

```
cli-anything-spotify
├── playback          # AppleScript backend
│   ├── current       # Traccia in riproduzione
│   ├── play/pause/toggle
│   ├── next/prev
│   ├── volume <0-100>
│   ├── seek <sec>
│   ├── shuffle on|off
│   ├── repeat on|off
│   └── play-uri <uri>
├── search            # Web API
│   ├── track <query>
│   ├── artist <query>
│   └── album <query>
├── playlist          # Web API
│   ├── list
│   ├── show <id>
│   ├── create <name>
│   ├── add <playlist_id> <uri...>
│   └── generate-daily  ← ALGORITMO PRINCIPALE
└── session           # Auth
    ├── login --client-id <id>
    ├── status
    └── logout
```

## Algoritmo Daily Playlist

Il comando `playlist generate-daily` crea una playlist di ~300 tracce basata su:

### Parametri contestuali
1. **Giorno della settimana** → profilo base (mood, energia, generi)
2. **Fascia oraria** → modificatore (mattina/pomeriggio/sera/notte)
3. **Stagione** → modificatore aggiuntivo

### Profili per giorno
| Giorno | Nome | Caratteristiche |
|--------|------|----------------|
| Lunedì | Monday Grind | Hip-hop, electronic — energia alta, focus |
| Martedì | Tuesday Flow | Indie, alternative — ritmo costante |
| Mercoledì | Wednesday Vibe | R&B, soul, funk — equilibrio |
| Giovedì | Thursday Rising | Dance, house — energia crescente |
| Venerdì | Friday Night | Party, EDM — massima energia |
| Sabato | Saturday Mix | Pop, dance, R&B — mix esplosivo |
| Domenica | Sunday Soul | Acoustic, folk, soul — rilassante |

### Parametri audio usati
- `target_energy` (0.0-1.0)
- `target_valence` (positività)
- `target_danceability`
- `target_acousticness`
- `min_popularity`

### Strategia batching (300 tracce)
- Batch 1-3: genre seeds con variazioni di energia (±0.08)
- Batch 4-5: top tracks dell'utente come seed
- Batch 6: top artists come seed
- Batch 7+: variazioni valence per più varietà
- Deduplicazione per ID univoca

## Setup OAuth

1. Vai su https://developer.spotify.com/dashboard
2. Crea una nuova app
3. Aggiungi `http://localhost:8888/callback` nei Redirect URIs
4. Copia il Client ID
5. Esegui: `cli-anything-spotify session login --client-id TUO_CLIENT_ID`

## Limitazioni AppleScript

- Non può creare/modificare playlist
- Non può accedere alla coda
- Non può leggere la libreria completa
- `starred` property non accessibile nelle versioni recenti
