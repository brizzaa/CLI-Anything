"""
session.py — Spotify session state (active device, preferences).
"""

import json
from pathlib import Path
from typing import Optional

SESSION_FILE = Path.home() / ".cli_anything_spotify_session.json"


def get_session() -> dict:
    if SESSION_FILE.exists():
        try:
            return json.loads(SESSION_FILE.read_text())
        except Exception:
            pass
    return {}


def _save_session(data: dict) -> None:
    SESSION_FILE.write_text(json.dumps(data, indent=2))


def clear_session() -> None:
    data = get_session()
    data.clear()
    _save_session(data)


def get_active_account() -> Optional[str]:
    return get_session().get("user_id")


def set_logged_in(user_id: str, display_name: str) -> dict:
    data = get_session()
    data["user_id"] = user_id
    data["display_name"] = display_name
    _save_session(data)
    return data
