"""
spotify_backend.py — AppleScript backend for Spotify playback control.

Controls the Spotify desktop app on macOS via osascript.
"""

import subprocess
import shutil
import os
import tempfile
from typing import Optional


def find_osascript() -> str:
    path = shutil.which("osascript")
    if path:
        return path
    raise RuntimeError("osascript not found. This CLI requires macOS.")


def _run_script(script: str) -> str:
    """Run AppleScript via temp file (avoids shell quoting issues)."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".scpt", delete=False) as f:
        f.write(script)
        tmp = f.name
    try:
        osa = find_osascript()
        result = subprocess.run([osa, tmp], capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"AppleScript error: {result.stderr.strip()}")
        return result.stdout.strip()
    finally:
        os.unlink(tmp)


def ensure_spotify_running() -> None:
    _run_script('tell application "Spotify" to activate')


def get_current_track() -> dict:
    script = """
tell application "Spotify"
    if player state is stopped then
        return "STOPPED|||||||||||"
    end if
    set t to current track
    set trackName to name of t
    set artistName to artist of t
    set albumName to album of t
    set trackId to id of t
    set dur to duration of t
    set popul to popularity of t
    set ps to player state as string
    set pp to player position
    set vol to sound volume
    set shuf to shuffling as string
    set rep to repeating as string
    return trackName & "|||" & artistName & "|||" & albumName & "|||" & trackId & "|||" & dur & "|||" & ps & "|||" & pp & "|||" & vol & "|||" & shuf & "|||" & rep
end tell
"""
    raw = _run_script(script)
    parts = raw.split("|||")
    if len(parts) < 6:
        return {}
    return {
        "name": parts[0],
        "artist": parts[1],
        "album": parts[2],
        "id": parts[3],
        "duration_ms": int(parts[4]) if parts[4].strip().lstrip("-").isdigit() else 0,
        "player_state": parts[5],
        "position_sec": float(parts[6].replace(",", ".")) if len(parts) > 6 else 0.0,
        "volume": int(parts[7]) if len(parts) > 7 and parts[7].strip().isdigit() else 50,
        "shuffling": parts[8].lower() == "true" if len(parts) > 8 else False,
        "repeating": parts[9].lower() == "true" if len(parts) > 9 else False,
    }


def get_player_state() -> str:
    return _run_script('tell application "Spotify" to return player state as string')


def play() -> None:
    _run_script('tell application "Spotify" to play')


def pause() -> None:
    _run_script('tell application "Spotify" to pause')


def playpause() -> None:
    _run_script('tell application "Spotify" to playpause')


def next_track() -> None:
    _run_script('tell application "Spotify" to next track')


def previous_track() -> None:
    _run_script('tell application "Spotify" to previous track')


def set_volume(volume: int) -> None:
    volume = max(0, min(100, volume))
    _run_script(f'tell application "Spotify" to set sound volume to {volume}')


def set_shuffle(enabled: bool) -> None:
    val = "true" if enabled else "false"
    _run_script(f'tell application "Spotify" to set shuffling to {val}')


def set_repeat(enabled: bool) -> None:
    val = "true" if enabled else "false"
    _run_script(f'tell application "Spotify" to set repeating to {val}')


def seek(position_sec: float) -> None:
    _run_script(f'tell application "Spotify" to set player position to {position_sec}')


def play_track(uri: str) -> None:
    """Play a track by Spotify URI (e.g. spotify:track:xxx)."""
    _run_script(f'tell application "Spotify" to play track "{uri}"')


def play_context(context_uri: str, track_uri: Optional[str] = None) -> None:
    """Play a playlist/album context URI, optionally starting at a specific track."""
    if track_uri:
        script = f'tell application "Spotify" to play track "{track_uri}" in context "{context_uri}"'
    else:
        script = f'tell application "Spotify" to play track "{context_uri}"'
    _run_script(script)
