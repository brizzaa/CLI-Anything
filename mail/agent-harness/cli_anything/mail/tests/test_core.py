"""
test_core.py — Unit tests for cli-anything-mail core modules.

All tests use synthetic data or lightweight real calls (no message mutation).
"""

import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

# Ensure the package root is on sys.path for dev installs
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from cli_anything.mail.core.session import (
    get_session, set_account, set_mailbox, clear_session,
    get_active_account, get_active_mailbox, SESSION_FILE,
)
from cli_anything.mail.utils.mail_backend import (
    find_osascript, run_applescript, list_accounts, list_mailboxes,
)


# ── Session tests ─────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def clean_session(tmp_path, monkeypatch):
    """Use a temp session file for every test."""
    import cli_anything.mail.core.session as sess_mod
    tmp_file = tmp_path / "test_session.json"
    monkeypatch.setattr(sess_mod, "SESSION_FILE", tmp_file)
    yield
    if tmp_file.exists():
        tmp_file.unlink()


class TestSession:
    def test_session_initially_empty(self):
        assert get_session() == {}

    def test_set_account(self):
        data = set_account("brizzantelucax")
        assert data["account"] == "brizzantelucax"

    def test_set_mailbox(self):
        set_account("brizzantelucax")
        data = set_mailbox("INBOX")
        assert data["mailbox"] == "INBOX"

    def test_set_account_clears_mailbox(self):
        set_account("acct1")
        set_mailbox("INBOX")
        data = set_account("acct2")
        assert "mailbox" not in data

    def test_clear_session(self):
        set_account("test")
        set_mailbox("INBOX")
        clear_session()
        assert get_session() == {}

    def test_get_active_account_explicit(self):
        set_account("session_acct")
        assert get_active_account("explicit_acct") == "explicit_acct"

    def test_get_active_account_fallback(self):
        set_account("session_acct")
        assert get_active_account(None) == "session_acct"

    def test_get_active_account_none(self):
        assert get_active_account(None) is None

    def test_get_active_mailbox_explicit(self):
        set_mailbox("Sent")
        assert get_active_mailbox("INBOX") == "INBOX"

    def test_get_active_mailbox_fallback(self):
        set_account("acct")
        set_mailbox("Drafts")
        assert get_active_mailbox(None) == "Drafts"


# ── Backend unit tests ────────────────────────────────────────────────────────

class TestMailBackend:
    def test_find_osascript_present(self):
        """osascript must be available on macOS."""
        path = find_osascript()
        assert path is not None
        assert "osascript" in path

    def test_run_applescript_simple(self):
        """Basic AppleScript returns expected output."""
        result = run_applescript('return "hello"')
        assert result == "hello"

    def test_run_applescript_arithmetic(self):
        """AppleScript can compute and return values."""
        result = run_applescript('return 2 + 2')
        assert result == "4"

    def test_run_applescript_error(self):
        """Bad AppleScript raises RuntimeError."""
        with pytest.raises(RuntimeError, match="AppleScript error"):
            run_applescript('this is not valid applescript !!!@#$')

    def test_list_accounts_returns_list(self):
        """list_accounts() returns a non-empty list."""
        accounts = list_accounts()
        assert isinstance(accounts, list)
        assert len(accounts) > 0
        for acct in accounts:
            assert "name" in acct
            assert "type" in acct

    def test_list_accounts_has_email(self):
        """Each account has an email_addresses field."""
        accounts = list_accounts()
        for acct in accounts:
            assert "email_addresses" in acct
            assert isinstance(acct["email_addresses"], list)

    def test_list_mailboxes_returns_list(self):
        """list_mailboxes() for a known account returns mailboxes."""
        accounts = list_accounts()
        first_acct = accounts[0]["name"]
        mailboxes = list_mailboxes(first_acct)
        assert isinstance(mailboxes, list)
        assert len(mailboxes) > 0

    def test_list_mailboxes_has_required_fields(self):
        """Each mailbox has name, message_count, unread_count."""
        accounts = list_accounts()
        first_acct = accounts[0]["name"]
        mailboxes = list_mailboxes(first_acct)
        for mb in mailboxes:
            assert "name" in mb
            assert "message_count" in mb
            assert "unread_count" in mb
            assert isinstance(mb["message_count"], int)
            assert isinstance(mb["unread_count"], int)
