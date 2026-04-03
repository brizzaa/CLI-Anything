# cli-anything-spotify — Test Plan

## Test Inventory Plan

| File | Tests pianificati |
|------|------------------|
| `test_core.py` | 24 unit tests |
| `test_full_e2e.py` | 14 E2E + subprocess tests |

---

## Unit Test Plan (`test_core.py`)

### Module: `core/session.py`
| Test | Descrizione |
|------|-------------|
| `test_session_initially_empty` | Sessione vuota al primo avvio |
| `test_set_logged_in` | Salva user_id e display_name |
| `test_clear_session` | Clear rimuove tutto lo stato |
| `test_session_persists` | I dati persistono tra chiamate |

### Module: `core/day_playlist.py` — helpers
| Test | Descrizione |
|------|-------------|
| `test_morning/afternoon/evening/night` | _get_time_period() per ogni fascia |
| `test_spring/summer/autumn/winter` | _get_season() per ogni stagione |
| `test_clamp_*` | _clamp() dentro/fuori range |

### Module: `core/day_playlist.py` — build_day_profile()
| Test | Descrizione |
|------|-------------|
| `test_profile_has_required_fields` | Tutti i campi presenti |
| `test_monday_morning_energy_high` | Lunedì mattina = alta energia |
| `test_sunday_low_energy` | Domenica = bassa energia |
| `test_friday_high_energy` | Venerdì = energia massima |
| `test_audio_features_in_range` | Tutti i valori in [0.0, 1.0] |
| `test_genres_max_five` | Massimo 5 generi seed |
| `test_uses_current_time_by_default` | Senza dt usa datetime.now() |
| `test_winter_increases_acousticness` | Inverno > estate per acousticness |
| `test_night_lower_energy_than_morning` | Notte < mattina per energy |
| `test_all_seven_days_have_profiles` | Tutti i 7 giorni hanno un profilo |
| `test_weekday_name_italian` | Nomi italiani corretti |

---

## E2E Test Plan (`test_full_e2e.py`)

### Backend AppleScript
- Verifica `osascript` disponibile
- Spotify in esecuzione, player state valido
- Traccia corrente con tutti i campi
- Volume in range 0-100
- URI nel formato spotify:track:xxx
- Durata positiva

### CLI Subprocess
- `--help` exitcode 0
- `playback current --json` ritorna JSON con track info
- `session status --json` ritorna dict
- `playlist generate-daily --dry-run --json` ritorna profilo valido
- Search senza token fallisce con codice errore (non eccezione)

### Con Web API (skip se no token)
- `search track` ritorna lista con name/artist
- `playlist list` ritorna lista playlist
- `playlist generate-daily --count 10` crea playlist reale

---

## Test Results

*(Aggiornare dopo: `python3 -m pytest cli_anything/spotify/tests/ -v --tb=no`)*
