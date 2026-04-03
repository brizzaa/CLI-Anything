"""
session.py — Stateful session management for the mail CLI.

Persists the active account/mailbox selection across REPL commands.
"""

import json
import os
from pathlib import Path
from typing import Optional

SESSION_FILE = Path.home() / ".cli_anything_mail_session.json"


def _load() -> dict:
    if SESSION_FILE.exists():
        try:
            return json.loads(SESSION_FILE.read_text())
        except Exception:
            return {}
    return {}


def _save(data: dict) -> None:
    SESSION_FILE.write_text(json.dumps(data, indent=2))


def get_session() -> dict:
    return _load()


def set_account(account_name: str) -> dict:
    data = _load()
    data["account"] = account_name
    data.pop("mailbox", None)  # reset mailbox when account changes
    _save(data)
    return data


def set_mailbox(mailbox_name: str) -> dict:
    data = _load()
    data["mailbox"] = mailbox_name
    _save(data)
    return data


def clear_session() -> None:
    if SESSION_FILE.exists():
        SESSION_FILE.unlink()


def get_active_account(explicit: Optional[str] = None) -> Optional[str]:
    """Return explicit account or fall back to session default."""
    if explicit:
        return explicit
    return _load().get("account")


def get_active_mailbox(explicit: Optional[str] = None) -> Optional[str]:
    """Return explicit mailbox or fall back to session default."""
    if explicit:
        return explicit
    return _load().get("mailbox")
