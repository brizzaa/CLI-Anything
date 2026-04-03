"""
test_full_e2e.py — E2E tests per cli-anything-spotify.

- Backend tests: verifica il client Spotify tramite AppleScript
- CLI subprocess tests: usa il comando installato
- Web API tests: richiede autenticazione (token in TOKEN_FILE)
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from cli_anything.spotify.utils.spotify_backend import (
    get_current_track, get_player_state, find_osascript, ensure_spotify_running,
)


def _resolve_cli(name):
    force = os.environ.get("CLI_ANYTHING_FORCE_INSTALLED", "").strip() == "1"
    path = shutil.which(name)
    if path:
        print(f"\n[_resolve_cli] Using installed command: {path}")
        return [path]
    if force:
        raise RuntimeError(f"{name} not found in PATH. Install with: pip install -e .")
    module = "cli_anything.spotify.spotify_cli"
    print(f"\n[_resolve_cli] Falling back to: {sys.executable} -m {module}")
    return [sys.executable, "-m", module]


def _has_api_token() -> bool:
    from cli_anything.spotify.utils.spotify_api import TOKEN_FILE
    if not TOKEN_FILE.exists():
        return False
    try:
        data = json.loads(TOKEN_FILE.read_text())
        return bool(data.get("access_token") and data.get("client_id"))
    except Exception:
        return False


# ── Backend (AppleScript) ──────────────────────────────────────────────────────

class TestSpotifyBackend:
    def test_osascript_available(self):
        path = find_osascript()
        assert "osascript" in path

    def test_spotify_running(self):
        ensure_spotify_running()
        state = get_player_state()
        assert state in ("playing", "paused", "stopped")
        print(f"\n  Player state: {state}")

    def test_get_current_track(self):
        track = get_current_track()
        assert isinstance(track, dict)
        print(f"\n  Current track: {track.get('name','—')} — {track.get('artist','—')}")

    def test_track_has_required_fields(self):
        track = get_current_track()
        for field in ["name", "artist", "album", "id", "duration_ms", "player_state", "volume"]:
            assert field in track, f"Missing field: {field}"

    def test_volume_in_range(self):
        track = get_current_track()
        assert 0 <= track["volume"] <= 100

    def test_track_id_is_spotify_uri(self):
        track = get_current_track()
        if track.get("id"):
            assert track["id"].startswith("spotify:track:")

    def test_duration_positive(self):
        track = get_current_track()
        if track.get("player_state") != "stopped":
            assert track["duration_ms"] > 0


# ── CLI Subprocess ─────────────────────────────────────────────────────────────

class TestCLISubprocess:
    CLI_BASE = _resolve_cli("cli-anything-spotify")

    def _run(self, args, check=True):
        return subprocess.run(
            self.CLI_BASE + args,
            capture_output=True,
            text=True,
            check=check,
        )

    def test_help(self):
        result = self._run(["--help"])
        assert result.returncode == 0
        assert "spotify" in result.stdout.lower()
        print(f"\n  --help OK")

    def test_playback_current(self):
        result = self._run(["--json", "playback", "current"])
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert "name" in data or "player_state" in data
        print(f"\n  Traccia via CLI: {data.get('name','—')}")

    def test_playback_current_human(self):
        result = self._run(["playback", "current"])
        assert result.returncode == 0

    def test_session_status_json(self):
        result = self._run(["--json", "session", "status"])
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert isinstance(data, dict)
        print(f"\n  Session status: {data}")

    def test_generate_daily_dry_run(self):
        result = self._run(["--json", "playlist", "generate-daily", "--dry-run"])
        assert result.returncode == 0
        profile = json.loads(result.stdout)
        assert "energy" in profile
        assert "valence" in profile
        assert "genres" in profile
        assert 0 <= profile["energy"] <= 1
        print(f"\n  Profilo: {profile.get('profile_name')} "
              f"(energy={profile['energy']:.2f}, valence={profile['valence']:.2f})")

    def test_search_track_requires_auth(self):
        """Search senza token deve fallire con errore chiaro, non eccezione Python."""
        if _has_api_token():
            pytest.skip("Token presente — test solo senza auth")
        result = self._run(["search", "track", "queen"], check=False)
        assert result.returncode != 0

    @pytest.mark.skipif(not _has_api_token(), reason="Spotify Web API token non configurato")
    def test_search_track_json(self):
        result = self._run(["--json", "search", "track", "bohemian rhapsody", "--limit", "5"])
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)
        assert len(data) > 0
        assert "name" in data[0]
        assert "artist" in data[0]
        print(f"\n  Ricerca: {[t['name'] for t in data[:3]]}")

    @pytest.mark.skipif(not _has_api_token(), reason="Spotify Web API token non configurato")
    def test_playlist_list_json(self):
        result = self._run(["--json", "playlist", "list"])
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)
        print(f"\n  Playlist count: {len(data)}")
        if data:
            print(f"  Prima playlist: {data[0]['name']}")

    @pytest.mark.skipif(not _has_api_token(), reason="Spotify Web API token non configurato")
    def test_generate_daily_full(self):
        """Genera playlist reale (richiede token Spotify)."""
        result = self._run([
            "--json", "playlist", "generate-daily",
            "--count", "10",  # piccolo per il test
            "--private",
        ])
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert "playlist" in data
        assert "tracks" in data
        assert data["count"] > 0
        assert "url" in data["playlist"]
        print(f"\n  Playlist: {data['playlist']['name']}")
        print(f"  Tracce: {data['count']}")
        print(f"  URL: {data['playlist']['url']}")
