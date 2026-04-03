"""
spotify_api.py — Spotify Web API client with OAuth 2.0 PKCE.

Handles authentication, token refresh, and all API calls for:
- Search (tracks, artists, albums)
- Playlist management (create, list, add tracks)
- Recommendations (used for day-based playlist generation)
- User profile
"""

import base64
import hashlib
import json
import os
import secrets
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Optional

TOKEN_FILE = Path.home() / ".cli_anything_spotify_tokens.json"
AUTH_BASE = "https://accounts.spotify.com"
API_BASE = "https://api.spotify.com/v1"

SCOPES = " ".join([
    "user-read-private",
    "user-read-email",
    "user-read-playback-state",
    "user-modify-playback-state",
    "playlist-read-private",
    "playlist-read-collaborative",
    "playlist-modify-public",
    "playlist-modify-private",
    "user-library-read",
    "user-top-read",
])


# ── Token storage ──────────────────────────────────────────────────────────────

def _load_tokens() -> dict:
    if TOKEN_FILE.exists():
        try:
            return json.loads(TOKEN_FILE.read_text())
        except Exception:
            pass
    return {}


def _save_tokens(tokens: dict) -> None:
    TOKEN_FILE.write_text(json.dumps(tokens, indent=2))
    TOKEN_FILE.chmod(0o600)


def _get_config() -> dict:
    tokens = _load_tokens()
    if not tokens.get("client_id"):
        raise RuntimeError(
            "Spotify credentials not configured. Run:\n"
            "  cli-anything-spotify session login --client-id YOUR_ID"
        )
    return tokens


# ── PKCE helpers ───────────────────────────────────────────────────────────────

def _generate_pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()
    ).decode().rstrip("=")
    return verifier, challenge


# ── OAuth flow ────────────────────────────────────────────────────────────────

_auth_code: Optional[str] = None
_auth_error: Optional[str] = None


class _CallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global _auth_code, _auth_error
        parsed = urllib.parse.urlparse(self.path)
        params = dict(urllib.parse.parse_qsl(parsed.query))
        if "code" in params:
            _auth_code = params["code"]
        elif "error" in params:
            _auth_error = params["error"]
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"<h2>Autenticazione completata! Puoi chiudere questa finestra.</h2>")

    def log_message(self, *args):
        pass


def login(client_id: str, redirect_port: int = 8888) -> dict:
    """Run PKCE OAuth flow. Opens browser, waits for callback."""
    global _auth_code, _auth_error
    _auth_code = None
    _auth_error = None

    redirect_uri = f"http://127.0.0.1:{redirect_port}/callback"
    verifier, challenge = _generate_pkce()
    state = secrets.token_urlsafe(16)

    params = {
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": redirect_uri,
        "code_challenge_method": "S256",
        "code_challenge": challenge,
        "state": state,
        "scope": SCOPES,
    }
    auth_url = f"{AUTH_BASE}/authorize?" + urllib.parse.urlencode(params)

    # Start local callback server
    server = HTTPServer(("127.0.0.1", redirect_port), _CallbackHandler)
    thread = threading.Thread(target=server.handle_request)
    thread.daemon = True
    thread.start()

    print(f"\nApertura browser per autenticazione Spotify...")
    print(f"Se il browser non si apre, visita:\n  {auth_url}\n")
    webbrowser.open(auth_url)

    thread.join(timeout=120)

    if _auth_error:
        raise RuntimeError(f"OAuth error: {_auth_error}")
    if not _auth_code:
        raise RuntimeError("Timeout durante autenticazione. Riprova.")

    # Exchange code for tokens
    token_data = _exchange_code(_auth_code, verifier, client_id, redirect_uri)
    token_data["client_id"] = client_id
    token_data["redirect_uri"] = redirect_uri
    token_data["expires_at"] = time.time() + token_data.get("expires_in", 3600)
    _save_tokens(token_data)
    return token_data


def _exchange_code(code: str, verifier: str, client_id: str, redirect_uri: str) -> dict:
    data = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
        "client_id": client_id,
        "code_verifier": verifier,
    }).encode()
    req = urllib.request.Request(
        f"{AUTH_BASE}/api/token",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def _refresh_access_token(tokens: dict) -> dict:
    data = urllib.parse.urlencode({
        "grant_type": "refresh_token",
        "refresh_token": tokens["refresh_token"],
        "client_id": tokens["client_id"],
    }).encode()
    req = urllib.request.Request(
        f"{AUTH_BASE}/api/token",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req) as resp:
        new_tokens = json.loads(resp.read())
    tokens.update(new_tokens)
    tokens["expires_at"] = time.time() + new_tokens.get("expires_in", 3600)
    _save_tokens(tokens)
    return tokens


def _get_access_token() -> str:
    tokens = _get_config()
    if time.time() >= tokens.get("expires_at", 0) - 60:
        tokens = _refresh_access_token(tokens)
    return tokens["access_token"]


# ── API helpers ────────────────────────────────────────────────────────────────

def _api_get(path: str, params: Optional[dict] = None) -> dict:
    token = _get_access_token()
    url = f"{API_BASE}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        raise RuntimeError(f"API error {e.code}: {body}")


def _api_post(path: str, body: dict) -> dict:
    token = _get_access_token()
    data = json.dumps(body).encode()
    req = urllib.request.Request(
        f"{API_BASE}{path}",
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req) as resp:
            content = resp.read()
            return json.loads(content) if content else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        raise RuntimeError(f"API error {e.code}: {body}")


def _api_delete(path: str, body: Optional[dict] = None) -> dict:
    token = _get_access_token()
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(
        f"{API_BASE}{path}",
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="DELETE",
    )
    try:
        with urllib.request.urlopen(req) as resp:
            content = resp.read()
            return json.loads(content) if content else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        raise RuntimeError(f"API error {e.code}: {body}")


# ── User ──────────────────────────────────────────────────────────────────────

def get_current_user() -> dict:
    return _api_get("/me")


# ── Search ────────────────────────────────────────────────────────────────────

def search(query: str, types: list[str] = ["track"], limit: int = 20) -> dict:
    return _api_get("/search", {
        "q": query,
        "type": ",".join(types),
        "limit": min(limit, 50),
    })


def search_tracks(query: str, limit: int = 20) -> list[dict]:
    data = search(query, ["track"], limit)
    items = data.get("tracks", {}).get("items", [])
    return [_format_track(t) for t in items]


def search_artists(query: str, limit: int = 20) -> list[dict]:
    data = search(query, ["artist"], limit)
    return data.get("artists", {}).get("items", [])


def search_albums(query: str, limit: int = 20) -> list[dict]:
    data = search(query, ["album"], limit)
    return data.get("albums", {}).get("items", [])


def _format_track(t: dict) -> dict:
    return {
        "id": t.get("id", ""),
        "uri": t.get("uri", ""),
        "name": t.get("name", ""),
        "artist": ", ".join(a["name"] for a in t.get("artists", [])),
        "album": t.get("album", {}).get("name", ""),
        "duration_ms": t.get("duration_ms", 0),
        "popularity": t.get("popularity", 0),
    }


# ── Playlists ─────────────────────────────────────────────────────────────────

def get_user_playlists(limit: int = 50) -> list[dict]:
    data = _api_get("/me/playlists", {"limit": min(limit, 50)})
    return [
        {
            "id": p["id"],
            "uri": p["uri"],
            "name": p["name"],
            "tracks": (p.get("tracks") or {}).get("total", 0),
            "public": p.get("public", False),
            "description": p.get("description", ""),
        }
        for p in data.get("items", [])
    ]


def get_playlist_tracks(playlist_id: str, limit: int = 100) -> list[dict]:
    tracks = []
    offset = 0
    while True:
        data = _api_get(f"/playlists/{playlist_id}/items", {
            "limit": 100,
            "offset": offset,
        })
        items = data.get("items", [])
        for item in items:
            if item.get("track"):
                tracks.append(_format_track(item["track"]))
        if len(items) < 100 or len(tracks) >= limit:
            break
        offset += 100
    return tracks[:limit]


def create_playlist(name: str, description: str = "", public: bool = True) -> dict:
    data = _api_post("/me/playlists", {
        "name": name,
        "description": description,
        "public": public,
    })
    return {
        "id": data["id"],
        "uri": data["uri"],
        "name": data["name"],
        "url": data["external_urls"]["spotify"],
    }


def add_tracks_to_playlist(playlist_id: str, track_uris: list[str]) -> dict:
    """Add tracks in batches of 100 (API limit). Uses /items endpoint (current API)."""
    added = 0
    for i in range(0, len(track_uris), 100):
        batch = track_uris[i:i + 100]
        _api_post(f"/playlists/{playlist_id}/items", {"uris": batch})
        added += len(batch)
    return {"added": added, "playlist_id": playlist_id}


def replace_playlist_tracks(playlist_id: str, track_uris: list[str]) -> dict:
    """Replace all tracks in a playlist (max 100 via PUT, rest via POST)."""
    first_batch = track_uris[:100]
    token = _get_access_token()
    data = json.dumps({"uris": first_batch}).encode()
    req = urllib.request.Request(
        f"{API_BASE}/playlists/{playlist_id}/items",
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="PUT",
    )
    with urllib.request.urlopen(req):
        pass
    # Add remaining batches
    if len(track_uris) > 100:
        add_tracks_to_playlist(playlist_id, track_uris[100:])
    return {"replaced": len(track_uris), "playlist_id": playlist_id}


# ── Recommendations ────────────────────────────────────────────────────────────

def get_recommendations(
    seed_genres: list[str] = None,
    seed_tracks: list[str] = None,
    seed_artists: list[str] = None,
    limit: int = 100,
    **audio_features,
) -> list[dict]:
    """Get track recommendations from Spotify.

    audio_features: target_energy, target_valence, target_danceability,
                    target_tempo, target_acousticness, target_instrumentalness,
                    min_popularity, max_popularity, etc.
    """
    params: dict = {"limit": min(limit, 100)}
    if seed_genres:
        params["seed_genres"] = ",".join(seed_genres[:5])
    if seed_tracks:
        params["seed_tracks"] = ",".join(seed_tracks[:5])
    if seed_artists:
        params["seed_artists"] = ",".join(seed_artists[:5])
    params.update(audio_features)

    data = _api_get("/recommendations", params)
    return [_format_track(t) for t in data.get("tracks", [])]


def get_available_genre_seeds() -> list[str]:
    data = _api_get("/recommendations/available-genre-seeds")
    return data.get("genres", [])


# ── User top items ─────────────────────────────────────────────────────────────

def get_top_tracks(limit: int = 20, time_range: str = "medium_term") -> list[dict]:
    data = _api_get("/me/top/tracks", {"limit": min(limit, 50), "time_range": time_range})
    return [_format_track(t) for t in data.get("items", [])]


def get_top_artists(limit: int = 20, time_range: str = "medium_term") -> list[dict]:
    data = _api_get("/me/top/artists", {"limit": min(limit, 50), "time_range": time_range})
    return data.get("items", [])


def get_artist_top_tracks(artist_id: str, market: str = "IT") -> list[dict]:
    data = _api_get(f"/artists/{artist_id}/top-tracks", {"market": market})
    return [_format_track(t) for t in data.get("tracks", [])]


def get_related_artists(artist_id: str) -> list[dict]:
    try:
        data = _api_get(f"/artists/{artist_id}/related-artists")
        return data.get("artists", [])
    except Exception:
        return []


def search_playlists(query: str, limit: int = 10) -> list[dict]:
    data = _api_get("/search", {"q": query, "type": "playlist", "limit": min(limit, 50)})
    return data.get("playlists", {}).get("items", [])


def get_playlist_tracks_sample(playlist_id: str, limit: int = 50, offset: int = 0) -> list[dict]:
    """Get a sample of tracks from a playlist at a given offset."""
    data = _api_get(f"/playlists/{playlist_id}/items", {
        "limit": min(limit, 100),
        "offset": offset,
    })
    tracks = []
    for item in data.get("items", []):
        t = item.get("track")
        if t and t.get("id") and t.get("type") == "track":
            tracks.append(_format_track(t))
    return tracks
