"""
spotify_cli.py — cli-anything-spotify: CLI per Spotify su macOS.

Controllo playback via AppleScript + gestione playlist/ricerca via Web API.
"""

import json
import sys
import click

from cli_anything.spotify.utils.spotify_backend import (
    get_current_track, get_player_state,
    play, pause, playpause, next_track, previous_track,
    set_volume, set_shuffle, set_repeat, seek, play_track, play_context,
    ensure_spotify_running,
)


def _out(data, as_json: bool) -> None:
    if as_json:
        click.echo(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        if isinstance(data, list):
            for item in data:
                click.echo(str(item))
        elif isinstance(data, dict):
            for k, v in data.items():
                click.echo(f"  {k}: {v}")
        else:
            click.echo(str(data))


# ── Root ───────────────────────────────────────────────────────────────────────

@click.group(invoke_without_command=True)
@click.option("--json", "as_json", is_flag=True, help="Output JSON")
@click.pass_context
def main(ctx, as_json):
    """cli-anything-spotify — Controlla Spotify da terminale."""
    ctx.ensure_object(dict)
    ctx.obj["json"] = as_json
    if ctx.invoked_subcommand is None:
        _run_repl()


# ── Playback ──────────────────────────────────────────────────────────────────

@main.group()
def playback():
    """Controllo riproduzione (play, pause, skip, volume...)."""


@playback.command("current")
@click.pass_context
def playback_current(ctx):
    """Mostra la traccia corrente."""
    track = get_current_track()
    if ctx.obj["json"]:
        click.echo(json.dumps(track, ensure_ascii=False, indent=2))
    else:
        if not track:
            click.echo("Nessuna traccia in riproduzione.")
            return
        dur_min = track["duration_ms"] // 60000
        dur_sec = (track["duration_ms"] % 60000) // 1000
        pos_min = int(track["position_sec"]) // 60
        pos_sec = int(track["position_sec"]) % 60
        state_icon = {"playing": "▶", "paused": "⏸", "stopped": "⏹"}.get(
            track.get("player_state", ""), "?"
        )
        click.echo(f"\n  {state_icon}  {track['name']}")
        click.echo(f"     Artista:  {track['artist']}")
        click.echo(f"     Album:    {track['album']}")
        click.echo(f"     Durata:   {pos_min}:{pos_sec:02d} / {dur_min}:{dur_sec:02d}")
        click.echo(f"     Volume:   {track['volume']}%  "
                   f"Shuffle: {'✓' if track['shuffling'] else '✗'}  "
                   f"Repeat: {'✓' if track['repeating'] else '✗'}")
        click.echo(f"     URI:      {track['id']}\n")


@playback.command("play")
def playback_play():
    """Riprendi la riproduzione."""
    play()
    click.echo("▶ Play")


@playback.command("pause")
def playback_pause():
    """Metti in pausa."""
    pause()
    click.echo("⏸ Pausa")


@playback.command("toggle")
def playback_toggle():
    """Play/Pausa."""
    playpause()
    state = get_player_state()
    icon = "▶" if state == "playing" else "⏸"
    click.echo(f"{icon} {state}")


@playback.command("next")
def playback_next():
    """Traccia successiva."""
    next_track()
    click.echo("⏭ Traccia successiva")


@playback.command("prev")
def playback_prev():
    """Traccia precedente."""
    previous_track()
    click.echo("⏮ Traccia precedente")


@playback.command("volume")
@click.argument("level", type=click.IntRange(0, 100))
def playback_volume(level):
    """Imposta volume (0-100)."""
    set_volume(level)
    click.echo(f"🔊 Volume: {level}%")


@playback.command("seek")
@click.argument("seconds", type=float)
def playback_seek(seconds):
    """Vai a una posizione in secondi."""
    seek(seconds)
    click.echo(f"⏩ Posizione: {seconds}s")


@playback.command("shuffle")
@click.argument("state", type=click.Choice(["on", "off"]))
def playback_shuffle(state):
    """Abilita/disabilita shuffle."""
    enabled = state == "on"
    set_shuffle(enabled)
    click.echo(f"🔀 Shuffle: {'✓' if enabled else '✗'}")


@playback.command("repeat")
@click.argument("state", type=click.Choice(["on", "off"]))
def playback_repeat(state):
    """Abilita/disabilita repeat."""
    enabled = state == "on"
    set_repeat(enabled)
    click.echo(f"🔁 Repeat: {'✓' if enabled else '✗'}")


@playback.command("play-uri")
@click.argument("uri")
def playback_play_uri(uri):
    """Riproduci una traccia o contesto per URI Spotify."""
    if "playlist" in uri or "album" in uri:
        play_context(uri)
        click.echo(f"▶ Riproduzione contesto: {uri}")
    else:
        play_track(uri)
        click.echo(f"▶ Riproduzione traccia: {uri}")


# ── Search ────────────────────────────────────────────────────────────────────

@main.group()
def search():
    """Cerca tracce, artisti, album."""


@search.command("track")
@click.argument("query")
@click.option("--limit", default=10, show_default=True)
@click.pass_context
def search_track(ctx, query, limit):
    """Cerca tracce per nome."""
    from cli_anything.spotify.utils.spotify_api import search_tracks
    results = search_tracks(query, limit=limit)
    if ctx.obj["json"]:
        click.echo(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        click.echo(f"\n  Risultati per '{query}':\n")
        for i, t in enumerate(results, 1):
            dur = f"{t['duration_ms']//60000}:{(t['duration_ms']%60000)//1000:02d}"
            click.echo(f"  {i:2}. {t['name']} — {t['artist']} ({t['album']}) [{dur}]")
            click.echo(f"      URI: {t['uri']}")
        click.echo()


@search.command("artist")
@click.argument("query")
@click.option("--limit", default=10, show_default=True)
@click.pass_context
def search_artist(ctx, query, limit):
    """Cerca artisti."""
    from cli_anything.spotify.utils.spotify_api import search_artists
    results = search_artists(query, limit=limit)
    if ctx.obj["json"]:
        click.echo(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        click.echo(f"\n  Artisti per '{query}':\n")
        for i, a in enumerate(results, 1):
            genres = ", ".join(a.get("genres", [])[:3]) or "—"
            click.echo(f"  {i:2}. {a['name']} — Popolarità: {a.get('popularity',0)} | Generi: {genres}")
        click.echo()


@search.command("album")
@click.argument("query")
@click.option("--limit", default=10, show_default=True)
@click.pass_context
def search_album(ctx, query, limit):
    """Cerca album."""
    from cli_anything.spotify.utils.spotify_api import search_albums
    results = search_albums(query, limit=limit)
    if ctx.obj["json"]:
        click.echo(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        click.echo(f"\n  Album per '{query}':\n")
        for i, a in enumerate(results, 1):
            artists = ", ".join(x["name"] for x in a.get("artists", []))
            click.echo(f"  {i:2}. {a['name']} — {artists} ({a.get('release_date','?')[:4]})")
        click.echo()


# ── Playlists ─────────────────────────────────────────────────────────────────

@main.group()
def playlist():
    """Gestione playlist."""


@playlist.command("list")
@click.option("--limit", default=50, show_default=True)
@click.pass_context
def playlist_list(ctx, limit):
    """Elenca le tue playlist."""
    from cli_anything.spotify.utils.spotify_api import get_user_playlists
    playlists = get_user_playlists(limit=limit)
    if ctx.obj["json"]:
        click.echo(json.dumps(playlists, ensure_ascii=False, indent=2))
    else:
        click.echo(f"\n  Le tue playlist ({len(playlists)}):\n")
        for p in playlists:
            pub = "🌐" if p["public"] else "🔒"
            click.echo(f"  {pub} {p['name']}  ({p['tracks']} tracce)")
            click.echo(f"     URI: spotify:playlist:{p['id']}")
        click.echo()


@playlist.command("show")
@click.argument("playlist_id")
@click.option("--limit", default=100, show_default=True)
@click.pass_context
def playlist_show(ctx, playlist_id, limit):
    """Mostra le tracce di una playlist."""
    from cli_anything.spotify.utils.spotify_api import get_playlist_tracks
    tracks = get_playlist_tracks(playlist_id, limit=limit)
    if ctx.obj["json"]:
        click.echo(json.dumps(tracks, ensure_ascii=False, indent=2))
    else:
        click.echo(f"\n  Playlist: {len(tracks)} tracce\n")
        for i, t in enumerate(tracks, 1):
            click.echo(f"  {i:3}. {t['name']} — {t['artist']}")
        click.echo()


@playlist.command("create")
@click.argument("name")
@click.option("--description", default="", help="Descrizione playlist")
@click.option("--private", is_flag=True, help="Playlist privata")
@click.pass_context
def playlist_create(ctx, name, description, private):
    """Crea una nuova playlist."""
    from cli_anything.spotify.utils.spotify_api import create_playlist
    result = create_playlist(name=name, description=description, public=not private)
    if ctx.obj["json"]:
        click.echo(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        click.echo(f"\n  ✓ Playlist creata: {result['name']}")
        click.echo(f"  URL: {result['url']}")
        click.echo(f"  URI: {result['uri']}\n")


@playlist.command("add")
@click.argument("playlist_id")
@click.argument("uris", nargs=-1, required=True)
@click.pass_context
def playlist_add(ctx, playlist_id, uris):
    """Aggiungi tracce a una playlist per URI."""
    from cli_anything.spotify.utils.spotify_api import add_tracks_to_playlist
    result = add_tracks_to_playlist(playlist_id, list(uris))
    if ctx.obj["json"]:
        click.echo(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        click.echo(f"  ✓ Aggiunte {result['added']} tracce alla playlist.")



# ── Session / Auth ────────────────────────────────────────────────────────────

@main.group()
def session():
    """Autenticazione e stato sessione."""


@session.command("login")
@click.option("--client-id", default=None, help="Spotify app Client ID (opzionale se già salvato)")
@click.option("--port", default=8888, show_default=True)
@click.pass_context
def session_login(ctx, client_id, port):
    """Effettua login con OAuth PKCE (apre il browser)."""
    from cli_anything.spotify.utils.spotify_api import login, _load_tokens
    if not client_id:
        client_id = _load_tokens().get("client_id")
    if not client_id:
        raise click.UsageError("Client ID non trovato. Usa --client-id TUO_CLIENT_ID")
    from cli_anything.spotify.core.session import set_logged_in
    from cli_anything.spotify.utils.spotify_api import get_current_user

    click.echo("\n  Avvio autenticazione Spotify...")
    login(client_id=client_id, redirect_port=port)

    user = get_current_user()
    set_logged_in(user["id"], user.get("display_name", user["id"]))

    if ctx.obj["json"]:
        click.echo(json.dumps({"user_id": user["id"], "name": user.get("display_name")}, indent=2))
    else:
        click.echo(f"\n  ✓ Autenticato come: {user.get('display_name', user['id'])}")
        click.echo(f"  ID: {user['id']}\n")


@session.command("status")
@click.pass_context
def session_status(ctx):
    """Mostra stato sessione e traccia corrente."""
    from cli_anything.spotify.core.session import get_session
    sess = get_session()
    track = get_current_track()
    data = {**sess, "current_track": track}
    if ctx.obj["json"]:
        click.echo(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        click.echo(f"\n  Utente:  {sess.get('display_name', 'non autenticato')}")
        if track:
            state_icon = {"playing": "▶", "paused": "⏸", "stopped": "⏹"}.get(
                track.get("player_state", ""), "?"
            )
            click.echo(f"  {state_icon} {track.get('name','—')} — {track.get('artist','—')}")
        click.echo()


@session.command("logout")
def session_logout():
    """Rimuovi le credenziali salvate."""
    from cli_anything.spotify.utils.spotify_api import TOKEN_FILE
    from cli_anything.spotify.core.session import clear_session
    if TOKEN_FILE.exists():
        TOKEN_FILE.unlink()
    clear_session()
    click.echo("  ✓ Logout effettuato.")


# ── REPL ──────────────────────────────────────────────────────────────────────


def _run_repl():
    try:
        from cli_anything.spotify.utils.repl_skin import ReplSkin
    except ImportError:
        click.echo("REPL non disponibile. Usa i sottocomandi direttamente.")
        click.echo("  cli-anything-spotify --help")
        return

    skin = ReplSkin("spotify", version="1.0.0")
    skin.print_banner()
    pt_session = skin.create_prompt_session()

    commands = {
        "playback current": "Mostra traccia corrente",
        "playback play": "Riprendi",
        "playback pause": "Pausa",
        "playback toggle": "Play/Pausa",
        "playback next": "Traccia successiva",
        "playback prev": "Traccia precedente",
        "playback volume <0-100>": "Imposta volume",
        "playback shuffle on|off": "Shuffle",
        "playback repeat on|off": "Repeat",
        "search track <query>": "Cerca tracce",
        "search artist <query>": "Cerca artisti",
        "playlist list": "Elenca playlist",
        "playlist generate-daily": "Genera playlist del giorno",
        "session login --client-id <id>": "Autenticazione",
        "session status": "Stato sessione",
    }

    while True:
        try:
            # Show current track in prompt
            try:
                track = get_current_track()
                track_info = f"{track['name'][:20]}" if track and track.get("name") else "—"
            except Exception:
                track_info = "—"

            line = skin.get_input(pt_session, project_name=track_info)
            if line is None or line.strip().lower() in ("exit", "quit", "q"):
                break
            if not line.strip():
                continue
            if line.strip() in ("help", "?"):
                skin.help(commands)
                continue

            # Route to Click CLI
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


@playlist.command("generate-daily")
@click.option("--count", default=300, show_default=True, help="Numero di tracce target")
@click.option("--private", is_flag=True, help="Crea playlist privata")
@click.option("--verbose", is_flag=True, help="Output dettagliato")
@click.pass_context
def playlist_generate_daily(ctx, count, private, verbose):
    """Genera e crea su Spotify una playlist basata sul giorno e sull'ora."""
    from cli_anything.spotify.core.day_playlist import create_day_playlist_on_spotify, build_day_profile
    profile = build_day_profile()
    click.echo(f"\n  {profile['profile_emoji']} {profile['profile_name']} — "
               f"{profile['weekday_name']} {profile['time_name']}, {profile['season']}")
    click.echo(f"  {profile['profile_description']}")
    click.echo(f"  Generi: {', '.join(profile['genres'])}")
    click.echo(f"  Generazione {count} tracce...\n")
    result = create_day_playlist_on_spotify(
        target_count=count, public=not private, verbose=verbose
    )
    pl = result["playlist"]
    if ctx.obj["json"]:
        click.echo(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    else:
        click.echo(f"  ✓ Playlist creata: {pl['name']}")
        click.echo(f"  Tracce: {result['count']}")
        click.echo(f"  URL: {pl['url']}")
        click.echo(f"  URI: {pl['uri']}\n")
