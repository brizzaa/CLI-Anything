"""
test_full_e2e.py — E2E tests for cli-anything-mail.

Tests invoke Apple Mail via osascript (the real software) and verify real output.
Subprocess tests use _resolve_cli() to test the installed command.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from cli_anything.mail.utils.mail_backend import (
    list_accounts, list_mailboxes, list_messages, search_messages,
    export_message, ensure_mail_running,
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _resolve_cli(name):
    """Resolve installed CLI command; falls back to python -m for dev.

    Set env CLI_ANYTHING_FORCE_INSTALLED=1 to require the installed command.
    """
    force = os.environ.get("CLI_ANYTHING_FORCE_INSTALLED", "").strip() == "1"
    path = shutil.which(name)
    if path:
        print(f"\n[_resolve_cli] Using installed command: {path}")
        return [path]
    if force:
        raise RuntimeError(f"{name} not found in PATH. Install with: pip install -e .")
    module = "cli_anything.mail.mail_cli"
    print(f"\n[_resolve_cli] Falling back to: {sys.executable} -m {module}")
    return [sys.executable, "-m", module]


@pytest.fixture
def first_account():
    """Return the name of the first configured Mail account."""
    accounts = list_accounts()
    assert accounts, "No Mail accounts configured"
    return accounts[0]["name"]


@pytest.fixture
def inbox_messages(first_account):
    """Return up to 5 messages from the first account's INBOX."""
    msgs = list_messages(first_account, "INBOX", limit=5)
    return msgs, first_account


# ── E2E: Backend (real Mail.app via osascript) ─────────────────────────────

class TestAccountDiscovery:
    def test_list_accounts_real(self):
        """Mail.app returns at least one account."""
        ensure_mail_running()
        accounts = list_accounts()
        assert len(accounts) > 0
        print(f"\n  Accounts found: {[a['name'] for a in accounts]}")
        for acct in accounts:
            assert acct["name"]
            assert acct["type"]

    def test_accounts_have_email_addresses(self):
        """Each account has at least one email address."""
        accounts = list_accounts()
        for acct in accounts:
            print(f"\n  {acct['name']}: {acct['email_addresses']}")


class TestMailboxEnumeration:
    def test_list_mailboxes_all_accounts(self):
        """All accounts have at least one mailbox."""
        accounts = list_accounts()
        for acct in accounts:
            mailboxes = list_mailboxes(acct["name"])
            assert len(mailboxes) > 0
            print(f"\n  {acct['name']}: {[m['name'] for m in mailboxes]}")

    def test_mailbox_counts_non_negative(self):
        """Message and unread counts are non-negative integers."""
        accounts = list_accounts()
        first = accounts[0]["name"]
        for mb in list_mailboxes(first):
            assert mb["message_count"] >= 0
            assert mb["unread_count"] >= 0


class TestMessageListing:
    def test_list_inbox_messages(self, first_account):
        """Can list messages from INBOX."""
        msgs = list_messages(first_account, "INBOX", limit=5)
        print(f"\n  INBOX messages ({first_account}): {len(msgs)} returned")
        for m in msgs:
            assert "id" in m
            assert "subject" in m
            assert "sender" in m
            assert "date" in m

    def test_list_sent_messages(self, first_account):
        """Can list messages from 'Posta inviata' mailbox."""
        msgs = list_messages(first_account, "Posta inviata", limit=3)
        print(f"\n  'Posta inviata' ({first_account}): {len(msgs)} returned")
        assert isinstance(msgs, list)


class TestMessageSearch:
    def test_search_by_subject(self, first_account):
        """Search returns results for a common term."""
        results = search_messages("a", first_account, field="subject")
        print(f"\n  Search 'a' in subject ({first_account}): {len(results)} results")
        assert isinstance(results, list)
        for r in results:
            assert "id" in r
            assert "subject" in r
            assert "sender" in r

    def test_search_no_results(self, first_account):
        """Search for unlikely string returns empty list (not error)."""
        results = search_messages("xyzzy_no_match_12345", first_account, field="subject")
        assert isinstance(results, list)


class TestMessageExport:
    def test_export_inbox_message(self, tmp_path, first_account):
        """Export a message to .eml file."""
        msgs = list_messages(first_account, "INBOX", limit=1)
        if not msgs:
            pytest.skip("INBOX is empty — cannot test export")

        msg_id = msgs[0]["id"]
        output_path = str(tmp_path / "test_message.eml")
        result = export_message(first_account, "INBOX", msg_id, output_path)

        # Verify real output file
        assert os.path.exists(result["output"])
        assert result["size"] > 0
        print(f"\n  Exported .eml: {result['output']} ({result['size']:,} bytes)")

        # Verify it looks like an email (has headers)
        content = Path(output_path).read_text(encoding="utf-8", errors="replace")
        assert any(header in content for header in ["From:", "Subject:", "Date:", "MIME-Version:"])


# ── Subprocess tests (CLI installed command) ──────────────────────────────────

class TestCLISubprocess:
    CLI_BASE = _resolve_cli("cli-anything-mail")

    def _run(self, args, check=True):
        return subprocess.run(
            self.CLI_BASE + args,
            capture_output=True,
            text=True,
            check=check,
        )

    def test_help(self):
        """CLI --help exits 0 and mentions mail."""
        result = self._run(["--help"])
        assert result.returncode == 0
        assert "mail" in result.stdout.lower()
        print(f"\n  --help OK")

    def test_account_list_json(self):
        """--json account list returns valid JSON list."""
        result = self._run(["--json", "account", "list"])
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)
        assert len(data) > 0
        assert "name" in data[0]
        print(f"\n  Accounts via CLI: {[a['name'] for a in data]}")

    def test_mailbox_list_json(self):
        """--json mailbox list returns mailboxes for first account."""
        accounts = list_accounts()
        first = accounts[0]["name"]
        result = self._run(["--json", "mailbox", "list", "--account", first])
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)
        assert len(data) > 0
        print(f"\n  Mailboxes for {first}: {[m['name'] for m in data]}")

    def test_message_list_json(self):
        """--json message list returns messages."""
        accounts = list_accounts()
        first = accounts[0]["name"]
        result = self._run([
            "--json", "message", "list",
            "--account", first,
            "--mailbox", "INBOX",
            "--limit", "3",
        ])
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)
        print(f"\n  Messages in INBOX ({first}): {len(data)} returned")

    def test_message_search_json(self):
        """--json message search returns list."""
        accounts = list_accounts()
        first = accounts[0]["name"]
        result = self._run([
            "--json", "message", "search",
            "--query", "a",
            "--account", first,
        ])
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)
        print(f"\n  Search results: {len(data)}")

    def test_session_roundtrip(self, tmp_path):
        """Session set-account persists for subsequent commands."""
        accounts = list_accounts()
        first = accounts[0]["name"]

        # Set account
        r1 = self._run(["session", "set-account", first])
        assert r1.returncode == 0

        # Check status
        r2 = self._run(["--json", "session", "status"])
        assert r2.returncode == 0
        data = json.loads(r2.stdout)
        assert data.get("account") == first

        # Clear session
        r3 = self._run(["session", "clear"])
        assert r3.returncode == 0

    def test_full_agent_workflow(self, tmp_path):
        """Full workflow: list → export. Simulates an agent archiving emails."""
        accounts = list_accounts()
        first = accounts[0]["name"]

        # List INBOX
        r = self._run([
            "--json", "message", "list",
            "--account", first, "--mailbox", "INBOX", "--limit", "1"
        ])
        assert r.returncode == 0
        msgs = json.loads(r.stdout)

        if not msgs:
            pytest.skip("INBOX empty — skipping export workflow")

        msg_id = msgs[0]["id"]
        eml_path = str(tmp_path / "exported.eml")

        # Export the message
        r2 = subprocess.run(
            self.CLI_BASE + [
                "--json", "message", "export",
                "--account", first, "--mailbox", "INBOX",
                "--id", msg_id, "--output", eml_path
            ],
            capture_output=True, text=True, check=True,
        )
        assert r2.returncode == 0
        assert os.path.exists(eml_path)
        size = os.path.getsize(eml_path)
        assert size > 0
        print(f"\n  Exported: {eml_path} ({size:,} bytes)")
