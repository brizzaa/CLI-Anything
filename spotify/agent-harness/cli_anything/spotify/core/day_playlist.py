"""
day_playlist.py — Algoritmo di generazione playlist basato sul giorno.

Genera ~300 canzoni in base a:
  - Giorno della settimana (lunedì → domenica)
  - Fascia oraria (mattina / pomeriggio / sera / notte)
  - Stagione (primavera / estate / autunno / inverno)

Usa l'endpoint /recommendations di Spotify Web API per ottenere
tracce personalizzate che corrispondono al profilo del momento.
"""

import datetime
from typing import Optional


# ── Profili audio ─────────────────────────────────────────────────────────────

# Ogni profilo definisce:
#   genres        - seed genres (max 5)
#   energy        - 0.0-1.0 (bassa=rilassato, alta=carico)
#   valence       - 0.0-1.0 (basso=malinconico, alto=felice)
#   danceability  - 0.0-1.0
#   acousticness  - 0.0-1.0
#   min_popularity - popolarità minima (0-100)

DAY_PROFILES = {
    0: {  # Lunedì — Focus e motivazione
        "name": "Monday Grind",
        "emoji": "💪",
        "description": "Focus, energia, motivazione per iniziare la settimana",
        "genres": ["hip-hop", "electronic", "pop", "work-out", "power-pop"],
        "energy": 0.75,
        "valence": 0.65,
        "danceability": 0.65,
        "acousticness": 0.15,
        "min_popularity": 50,
    },
    1: {  # Martedì — Produttività
        "name": "Tuesday Flow",
        "emoji": "🎯",
        "description": "Ritmo costante per la produttività",
        "genres": ["indie", "alternative", "electronic", "pop", "indie-pop"],
        "energy": 0.65,
        "valence": 0.60,
        "danceability": 0.60,
        "acousticness": 0.25,
        "min_popularity": 45,
    },
    2: {  # Mercoledì — Equilibrio (metà settimana)
        "name": "Wednesday Vibe",
        "emoji": "⚖️",
        "description": "Equilibrio tra energia e relax — metà settimana",
        "genres": ["pop", "r-n-b", "soul", "funk", "disco"],
        "energy": 0.65,
        "valence": 0.70,
        "danceability": 0.70,
        "acousticness": 0.20,
        "min_popularity": 55,
    },
    3: {  # Giovedì — Crescita (il weekend si avvicina)
        "name": "Thursday Rising",
        "emoji": "📈",
        "description": "L'energia sale — il weekend è vicino",
        "genres": ["dance", "pop", "electro", "house", "funk"],
        "energy": 0.75,
        "valence": 0.75,
        "danceability": 0.75,
        "acousticness": 0.10,
        "min_popularity": 55,
    },
    4: {  # Venerdì — Party (TGIF)
        "name": "Friday Night",
        "emoji": "🎉",
        "description": "È venerdì! Energia al massimo",
        "genres": ["party", "dance", "pop", "edm", "hip-hop"],
        "energy": 0.85,
        "valence": 0.80,
        "danceability": 0.85,
        "acousticness": 0.05,
        "min_popularity": 60,
    },
    5: {  # Sabato — Mix party/chill
        "name": "Saturday Mix",
        "emoji": "🌟",
        "description": "Mix esplosivo: dal party al chill serale",
        "genres": ["pop", "dance", "indie", "r-n-b", "hip-hop"],
        "energy": 0.80,
        "valence": 0.80,
        "danceability": 0.80,
        "acousticness": 0.15,
        "min_popularity": 60,
    },
    6: {  # Domenica — Relax e riflessione
        "name": "Sunday Soul",
        "emoji": "☀️",
        "description": "Domenica rilassante — acoustic, soul e riflessione",
        "genres": ["acoustic", "folk", "soul", "singer-songwriter", "chill"],
        "energy": 0.40,
        "valence": 0.55,
        "danceability": 0.45,
        "acousticness": 0.65,
        "min_popularity": 40,
    },
}

TIME_MODIFIERS = {
    "morning": {   # 06:00-11:59 — Energica e positiva
        "name": "Morning",
        "emoji": "🌅",
        "energy_delta": +0.10,
        "valence_delta": +0.10,
        "danceability_delta": +0.05,
        "acousticness_delta": +0.05,
    },
    "afternoon": {  # 12:00-16:59 — Stabile, focus
        "name": "Afternoon",
        "emoji": "☀️",
        "energy_delta": 0.0,
        "valence_delta": 0.0,
        "danceability_delta": 0.0,
        "acousticness_delta": 0.0,
    },
    "evening": {   # 17:00-21:59 — Rilassante ma ancora vivace
        "name": "Evening",
        "emoji": "🌆",
        "energy_delta": -0.05,
        "valence_delta": +0.05,
        "danceability_delta": +0.05,
        "acousticness_delta": +0.10,
    },
    "night": {     # 22:00-05:59 — Ambient/chill o late night party
        "name": "Night",
        "emoji": "🌙",
        "energy_delta": -0.15,
        "valence_delta": -0.05,
        "danceability_delta": -0.10,
        "acousticness_delta": +0.15,
    },
}

SEASON_MODIFIERS = {
    "spring": {   # Marzo-Maggio
        "energy_delta": +0.05,
        "valence_delta": +0.10,
        "acousticness_delta": +0.05,
        "extra_genres": ["indie-pop", "folk"],
    },
    "summer": {   # Giugno-Agosto
        "energy_delta": +0.10,
        "valence_delta": +0.10,
        "acousticness_delta": -0.05,
        "extra_genres": ["tropical", "reggaeton"],
    },
    "autumn": {   # Settembre-Novembre
        "energy_delta": -0.05,
        "valence_delta": -0.05,
        "acousticness_delta": +0.10,
        "extra_genres": ["indie", "folk"],
    },
    "winter": {   # Dicembre-Febbraio
        "energy_delta": -0.10,
        "valence_delta": -0.10,
        "acousticness_delta": +0.15,
        "extra_genres": ["acoustic", "classical"],
    },
}


def _get_time_period(hour: int) -> str:
    if 6 <= hour < 12:
        return "morning"
    elif 12 <= hour < 17:
        return "afternoon"
    elif 17 <= hour < 22:
        return "evening"
    else:
        return "night"


def _get_season(month: int) -> str:
    if month in (3, 4, 5):
        return "spring"
    elif month in (6, 7, 8):
        return "summer"
    elif month in (9, 10, 11):
        return "autumn"
    else:
        return "winter"


def _clamp(val: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, val))


def build_day_profile(dt: Optional[datetime.datetime] = None) -> dict:
    """Build the complete audio profile for a given datetime (default: now)."""
    if dt is None:
        dt = datetime.datetime.now()

    weekday = dt.weekday()       # 0=Mon, 6=Sun
    hour = dt.hour
    month = dt.month

    time_period = _get_time_period(hour)
    season = _get_season(month)

    base = DAY_PROFILES[weekday]
    time_mod = TIME_MODIFIERS[time_period]
    season_mod = SEASON_MODIFIERS[season]

    # Merge genres (max 5 unique)
    genres = list(base["genres"])
    for g in season_mod["extra_genres"]:
        if g not in genres:
            genres.append(g)
    genres = genres[:5]

    # Compute final audio features
    energy = _clamp(
        base["energy"] + time_mod["energy_delta"] + season_mod["energy_delta"]
    )
    valence = _clamp(
        base["valence"] + time_mod["valence_delta"] + season_mod["valence_delta"]
    )
    danceability = _clamp(
        base["danceability"] + time_mod["danceability_delta"]
    )
    acousticness = _clamp(
        base["acousticness"] + time_mod["acousticness_delta"] + season_mod["acousticness_delta"]
    )

    return {
        "weekday": weekday,
        "weekday_name": ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"][weekday],
        "time_period": time_period,
        "time_name": time_mod["name"],
        "season": season,
        "profile_name": base["name"],
        "profile_emoji": base["emoji"],
        "profile_description": base["description"],
        "time_emoji": time_mod["emoji"],
        "genres": genres,
        "energy": round(energy, 3),
        "valence": round(valence, 3),
        "danceability": round(danceability, 3),
        "acousticness": round(acousticness, 3),
        "min_popularity": base["min_popularity"],
        "datetime": dt.isoformat(),
    }


def generate_day_playlist(
    target_count: int = 300,
    dt: Optional[datetime.datetime] = None,
    use_top_seeds: bool = True,
    verbose: bool = False,
) -> dict:
    """
    Genera una playlist di ~target_count tracce basata sul giorno corrente.

    Strategia (senza /recommendations, deprecato nel 2024):
      1. Top tracks dell'utente (short/medium/long_term) — ascoltato di recente
      2. Top artists → le loro top tracks
      3. Related artists dei top artist → più varietà
      4. Ricerca playlist Spotify per keyword di genere/mood
      5. Filtra per popolarità e mescola in base al profilo del giorno

    Returns dict con: profile, tracks, count
    """
    import random
    from cli_anything.spotify.utils.spotify_api import (
        get_top_tracks, get_top_artists,
        get_artist_top_tracks, get_related_artists,
        search_playlists, get_playlist_tracks_sample,
    )

    profile = build_day_profile(dt)
    if verbose:
        print(f"\n  Profilo: {profile['profile_emoji']} {profile['profile_name']} "
              f"({profile['weekday_name']} {profile['time_name']}, {profile['season']})")
        print(f"  Energy={profile['energy']:.2f} Valence={profile['valence']:.2f} "
              f"Dance={profile['danceability']:.2f} Acoustic={profile['acousticness']:.2f}")
        print(f"  Generi/mood: {', '.join(profile['genres'])}")

    all_tracks: list[dict] = []
    seen_ids: set[str] = set()

    def _add(tracks: list[dict], min_pop: int = 0) -> int:
        added = 0
        for t in tracks:
            if t.get("id") and t["id"] not in seen_ids:
                if t.get("popularity", 100) >= min_pop:
                    seen_ids.add(t["id"])
                    all_tracks.append(t)
                    added += 1
        return added

    # ── Step 1: Top tracks dell'utente ────────────────────────────────────────
    # Il time_range varia in base al giorno/ora — domenica/notte usa long_term (nostalgia)
    # venerdì/sera usa short_term (ultime novità)
    energy = profile["energy"]
    if energy >= 0.75:
        time_ranges = ["short_term", "medium_term", "long_term"]
    elif energy <= 0.45:
        time_ranges = ["long_term", "medium_term", "short_term"]
    else:
        time_ranges = ["medium_term", "short_term", "long_term"]

    for tr in time_ranges:
        if len(all_tracks) >= target_count:
            break
        try:
            batch = get_top_tracks(limit=50, time_range=tr)
            n = _add(batch, min_pop=0)  # top personali: nessun filtro popolarità
            if verbose:
                print(f"  Top tracks ({tr}): +{n} tracce")
        except Exception as e:
            if verbose:
                print(f"  Top tracks ({tr}) fallito: {e}")

    # ── Step 2: Top artists → loro top tracks ─────────────────────────────────
    if use_top_seeds and len(all_tracks) < target_count:
        try:
            top_artists = get_top_artists(limit=20, time_range="medium_term")
            if verbose:
                print(f"  Top artists: {len(top_artists)} trovati")
            for artist in top_artists:
                if len(all_tracks) >= target_count:
                    break
                try:
                    tracks = get_artist_top_tracks(artist["id"])
                    n = _add(tracks, min_pop=0)
                    if verbose and n:
                        print(f"    {artist['name']}: +{n}")
                except Exception:
                    pass
        except Exception as e:
            if verbose:
                print(f"  Top artists fallito: {e}")

    # ── Step 3: Related artists → più varietà ─────────────────────────────────
    if use_top_seeds and len(all_tracks) < target_count:
        try:
            top_artists = get_top_artists(limit=5, time_range="medium_term")
            for artist in top_artists[:3]:
                if len(all_tracks) >= target_count:
                    break
                related = get_related_artists(artist["id"])
                for rel in related[:5]:
                    if len(all_tracks) >= target_count:
                        break
                    try:
                        tracks = get_artist_top_tracks(rel["id"])
                        n = _add(tracks, min_pop=0)
                        if verbose and n:
                            print(f"    Related {rel['name']}: +{n}")
                    except Exception:
                        pass
        except Exception as e:
            if verbose:
                print(f"  Related artists fallito: {e}")

    # ── Step 4: Search playlist per genere/mood ────────────────────────────────
    # Costruisce query basate sul profilo del giorno
    mood_queries = _build_mood_queries(profile)
    if verbose:
        print(f"  Query mood: {mood_queries[:3]}")

    for query in mood_queries:
        if len(all_tracks) >= target_count:
            break
        try:
            playlists = search_playlists(query, limit=5)
            for pl in playlists[:3]:
                if len(all_tracks) >= target_count:
                    break
                if not pl or not pl.get("id"):
                    continue
                try:
                    # Sample a diverse portion of the playlist
                    total = pl.get("tracks", {}).get("total", 0) if isinstance(pl.get("tracks"), dict) else 0
                    offset = random.randint(0, max(0, min(total - 50, 200))) if total > 50 else 0
                    tracks = get_playlist_tracks_sample(pl["id"], limit=50, offset=offset)
                    n = _add(tracks, min_pop=profile["min_popularity"] - 15)
                    if verbose and n:
                        print(f"    Playlist '{pl.get('name','?')[:30]}': +{n}")
                except Exception:
                    pass
        except Exception as e:
            if verbose:
                print(f"  Playlist search '{query}' fallita: {e}")

    # ── Shuffle intelligente basato sul profilo ────────────────────────────────
    # Mescola ma mette le tracce più popolari nelle prime posizioni
    min_pop = profile["min_popularity"]
    popular = [t for t in all_tracks if t.get("popularity", 0) >= min_pop + 10]
    rest = [t for t in all_tracks if t.get("popularity", 0) < min_pop + 10]
    random.shuffle(popular)
    random.shuffle(rest)

    # Alterna: 2 popolari, 1 meno conosciuta per varietà
    final: list[dict] = []
    pi, ri = 0, 0
    while len(final) < target_count and (pi < len(popular) or ri < len(rest)):
        for _ in range(2):
            if pi < len(popular) and len(final) < target_count:
                final.append(popular[pi]); pi += 1
        if ri < len(rest) and len(final) < target_count:
            final.append(rest[ri]); ri += 1

    if verbose:
        print(f"\n  Totale tracce uniche: {len(final)} "
              f"(popolari: {len(popular)}, resto: {len(rest)})")

    return {
        "profile": profile,
        "tracks": final,
        "count": len(final),
    }


def _build_mood_queries(profile: dict) -> list[str]:
    """Costruisce query di ricerca playlist basate sul profilo del giorno."""
    # Query base per genere
    genre_queries = list(profile["genres"])

    # Query specifiche per profilo
    profile_queries = {
        "Monday Grind": ["monday motivation", "workout energy", "focus hustle", "power monday"],
        "Tuesday Flow": ["productivity focus", "indie tuesday", "work focus playlist"],
        "Wednesday Vibe": ["midweek vibes", "wednesday mix", "feel good r&b"],
        "Thursday Rising": ["throwback thursday", "thursday night", "pre-weekend"],
        "Friday Night": ["friday night party", "tgif playlist", "weekend starter", "party hits"],
        "Saturday Mix": ["saturday night", "saturday party", "weekend vibes", "chart hits"],
        "Sunday Soul": ["sunday morning", "sunday chill", "lazy sunday", "acoustic sunday"],
    }

    # Query per stagione
    season_queries = {
        "spring": ["spring vibes", "fresh spring"],
        "summer": ["summer hits", "summer party"],
        "autumn": ["autumn vibes", "fall mood"],
        "winter": ["winter cozy", "winter mood"],
    }

    # Query per fascia oraria
    time_queries = {
        "morning": ["morning energy", "wake up playlist"],
        "afternoon": ["afternoon chill", "midday focus"],
        "evening": ["evening unwind", "sunset chill"],
        "night": ["late night", "night drive"],
    }

    queries = (
        profile_queries.get(profile["profile_name"], []) +
        season_queries.get(profile["season"], []) +
        time_queries.get(profile["time_period"], []) +
        genre_queries
    )
    # Deduplica mantenendo ordine
    seen = set()
    result = []
    for q in queries:
        if q not in seen:
            seen.add(q)
            result.append(q)
    return result


def create_day_playlist_on_spotify(
    target_count: int = 300,
    dt: Optional[datetime.datetime] = None,
    public: bool = True,
    verbose: bool = False,
) -> dict:
    """Genera e crea una playlist giornaliera su Spotify. Ritorna info playlist."""
    from cli_anything.spotify.utils.spotify_api import create_playlist, add_tracks_to_playlist

    result = generate_day_playlist(target_count=target_count, dt=dt, verbose=verbose)
    profile = result["profile"]
    tracks = result["tracks"]

    # Nome playlist
    now = datetime.datetime.now()
    date_str = now.strftime("%d/%m/%Y")
    name = f"{profile['profile_emoji']} {profile['profile_name']} — {date_str}"
    description = (
        f"{profile['profile_description']} | "
        f"{profile['time_name']} · {profile['season'].capitalize()} | "
        f"{len(tracks)} tracce"
    )

    playlist = create_playlist(name=name, description=description, public=public)

    # Aggiungi tracce
    uris = [t["uri"] for t in tracks if t.get("uri")]
    add_tracks_to_playlist(playlist["id"], uris)

    if verbose:
        print(f"\n  ✓ Playlist creata: {name}")
        print(f"  URL: {playlist['url']}")

    return {
        "profile": profile,
        "tracks": tracks,
        "count": len(tracks),
        "playlist": playlist,
    }
