"""
mail_backend.py — Backend integration for Apple Mail via osascript.
"""

import subprocess
import shutil
import os
from typing import Optional


def find_osascript() -> str:
    path = shutil.which("osascript")
    if path:
        return path
    raise RuntimeError("osascript not found. This CLI requires macOS.")


def run_applescript(script: str) -> str:
    osa = find_osascript()
    result = subprocess.run([osa, "-e", script], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"AppleScript error: {result.stderr.strip()}")
    return result.stdout.strip()


def run_applescript_file(script: str) -> str:
    """Run multi-line AppleScript via a temp file (avoids shell quoting issues)."""
    import tempfile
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


def ensure_mail_running() -> None:
    run_applescript('tell application "Mail" to activate')


def _parse_records(raw: str, sep: str = "§§§") -> list[str]:
    """Split raw output into records, filtering empty."""
    return [r.strip() for r in raw.split(sep) if r.strip()]


# ── Accounts ──────────────────────────────────────────────────────────────────

def list_accounts() -> list[dict]:
    script = """
tell application "Mail"
    set out to ""
    repeat with acct in every account
        set aName to name of acct
        set aClass to class of acct as string
        set emails to email addresses of acct
        set eStr to ""
        repeat with e in emails
            set eStr to eStr & e & ";"
        end repeat
        set out to out & aName & "|||" & aClass & "|||" & eStr & "§§§"
    end repeat
    return out
end tell
"""
    raw = run_applescript_file(script)
    accounts = []
    for rec in _parse_records(raw):
        parts = rec.split("|||")
        if len(parts) >= 2:
            emails = [e for e in parts[2].split(";") if e] if len(parts) > 2 else []
            accounts.append({
                "name": parts[0],
                "type": parts[1].strip(),
                "email_addresses": emails,
            })
    return accounts


def get_account_info(account_name: str) -> dict:
    script = f"""
tell application "Mail"
    set acct to account "{account_name}"
    set mbCount to count of mailboxes of acct
    set unread to 0
    repeat with mb in mailboxes of acct
        set unread to unread + (unread count of mb)
    end repeat
    return name of acct & "|||" & mbCount & "|||" & unread
end tell
"""
    raw = run_applescript_file(script)
    parts = raw.split("|||")
    return {
        "name": parts[0] if parts else account_name,
        "mailbox_count": int(parts[1]) if len(parts) > 1 else 0,
        "total_unread": int(parts[2]) if len(parts) > 2 else 0,
    }


# ── Mailboxes ─────────────────────────────────────────────────────────────────

def list_mailboxes(account_name: Optional[str] = None) -> list[dict]:
    if account_name:
        scope = f'mailboxes of account "{account_name}"'
    else:
        scope = "mailboxes"
    script = f"""
tell application "Mail"
    set out to ""
    repeat with mb in {scope}
        set msgCount to count of messages of mb
        set unread to unread count of mb
        set out to out & (name of mb) & "|||" & msgCount & "|||" & unread & "§§§"
    end repeat
    return out
end tell
"""
    raw = run_applescript_file(script)
    mailboxes = []
    for rec in _parse_records(raw):
        parts = rec.split("|||")
        if parts[0]:
            mailboxes.append({
                "name": parts[0],
                "message_count": int(parts[1]) if len(parts) > 1 else 0,
                "unread_count": int(parts[2]) if len(parts) > 2 else 0,
            })
    return mailboxes


def create_mailbox(name: str, account_name: str) -> dict:
    script = f"""
tell application "Mail"
    make new mailbox with properties {{name:"{name}"}} at account "{account_name}"
    return "created"
end tell
"""
    run_applescript_file(script)
    return {"created": name, "account": account_name}


def delete_mailbox(name: str, account_name: str) -> dict:
    script = f"""
tell application "Mail"
    delete mailbox "{name}" of account "{account_name}"
    return "deleted"
end tell
"""
    run_applescript_file(script)
    return {"deleted": name, "account": account_name}


# ── Messages ──────────────────────────────────────────────────────────────────

def list_messages(account_name: str, mailbox_name: str, limit: int = 20, unread_only: bool = False) -> list[dict]:
    filter_clause = "whose read status is false" if unread_only else ""
    script = f"""
tell application "Mail"
    set mb to mailbox "{mailbox_name}" of account "{account_name}"
    set msgs to (every message {filter_clause} of mb)
    set out to ""
    set i to 0
    repeat with msg in msgs
        if i >= {limit} then exit repeat
        set msgId to message id of msg
        set subj to subject of msg
        set sndr to sender of msg
        set dt to date received of msg as string
        set isRead to read status of msg
        set isFlagged to flagged status of msg
        set out to out & msgId & "|||" & subj & "|||" & sndr & "|||" & dt & "|||" & isRead & "|||" & isFlagged & "§§§"
        set i to i + 1
    end repeat
    return out
end tell
"""
    raw = run_applescript_file(script)
    messages = []
    for rec in _parse_records(raw):
        parts = rec.split("|||")
        if len(parts) >= 4:
            messages.append({
                "id": parts[0],
                "subject": parts[1],
                "sender": parts[2],
                "date": parts[3],
                "read": parts[4].lower() == "true" if len(parts) > 4 else False,
                "flagged": parts[5].lower() == "true" if len(parts) > 5 else False,
            })
    return messages


def read_message(account_name: str, mailbox_name: str, message_id: str) -> dict:
    script = f"""
tell application "Mail"
    set mb to mailbox "{mailbox_name}" of account "{account_name}"
    set msg to first message of mb whose message id is "{message_id}"
    set subj to subject of msg
    set sndr to sender of msg
    set dt to date received of msg as string
    set body to content of msg
    set attCount to count of mail attachments of msg
    return subj & "|||" & sndr & "|||" & dt & "|||" & body & "|||" & attCount
end tell
"""
    raw = run_applescript_file(script)
    parts = raw.split("|||")
    return {
        "id": message_id,
        "subject": parts[0] if parts else "",
        "sender": parts[1] if len(parts) > 1 else "",
        "date": parts[2] if len(parts) > 2 else "",
        "body": parts[3] if len(parts) > 3 else "",
        "attachment_count": int(parts[4]) if len(parts) > 4 and parts[4].strip().isdigit() else 0,
    }


def search_messages(query: str, account_name: Optional[str] = None, field: str = "subject") -> list[dict]:
    if account_name:
        scope = f'mailboxes of account "{account_name}"'
    else:
        scope = "mailboxes"
    field_map = {"subject": "subject", "sender": "sender", "body": "content"}
    applescript_field = field_map.get(field, "subject")
    script = f"""
tell application "Mail"
    set out to ""
    repeat with mb in {scope}
        set msgs to (every message of mb whose {applescript_field} contains "{query}")
        repeat with msg in msgs
            set msgId to message id of msg
            set subj to subject of msg
            set sndr to sender of msg
            set mbName to name of mb
            set out to out & msgId & "|||" & subj & "|||" & sndr & "|||" & mbName & "§§§"
        end repeat
    end repeat
    return out
end tell
"""
    raw = run_applescript_file(script)
    results = []
    for rec in _parse_records(raw):
        parts = rec.split("|||")
        if len(parts) >= 3:
            results.append({
                "id": parts[0],
                "subject": parts[1],
                "sender": parts[2],
                "mailbox": parts[3] if len(parts) > 3 else "",
            })
    return results


def flag_message(account_name: str, mailbox_name: str, message_id: str, flagged: bool = True) -> dict:
    flag_val = "true" if flagged else "false"
    script = f"""
tell application "Mail"
    set mb to mailbox "{mailbox_name}" of account "{account_name}"
    set msg to first message of mb whose message id is "{message_id}"
    set flagged status of msg to {flag_val}
    return "ok"
end tell
"""
    run_applescript_file(script)
    return {"message_id": message_id, "flagged": flagged}


def mark_read(account_name: str, mailbox_name: str, message_id: str, read: bool = True) -> dict:
    read_val = "true" if read else "false"
    script = f"""
tell application "Mail"
    set mb to mailbox "{mailbox_name}" of account "{account_name}"
    set msg to first message of mb whose message id is "{message_id}"
    set read status of msg to {read_val}
    return "ok"
end tell
"""
    run_applescript_file(script)
    return {"message_id": message_id, "read": read}


def move_message(account_name: str, mailbox_name: str, message_id: str, dest_mailbox: str, dest_account: Optional[str] = None) -> dict:
    dest_acct = dest_account or account_name
    script = f"""
tell application "Mail"
    set mb to mailbox "{mailbox_name}" of account "{account_name}"
    set msg to first message of mb whose message id is "{message_id}"
    set destMb to mailbox "{dest_mailbox}" of account "{dest_acct}"
    move msg to destMb
    return "moved"
end tell
"""
    run_applescript_file(script)
    return {"message_id": message_id, "moved_to": dest_mailbox}


def delete_message(account_name: str, mailbox_name: str, message_id: str) -> dict:
    script = f"""
tell application "Mail"
    set mb to mailbox "{mailbox_name}" of account "{account_name}"
    set msg to first message of mb whose message id is "{message_id}"
    delete msg
    return "deleted"
end tell
"""
    run_applescript_file(script)
    return {"message_id": message_id, "deleted": True}


def export_message(account_name: str, mailbox_name: str, message_id: str, output_path: str) -> dict:
    script = f"""
tell application "Mail"
    set mb to mailbox "{mailbox_name}" of account "{account_name}"
    set msg to first message of mb whose message id is "{message_id}"
    return source of msg
end tell
"""
    raw = run_applescript_file(script)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(raw)
    import os as _os
    size = _os.path.getsize(output_path)
    return {"message_id": message_id, "output": output_path, "size": size}


# ── Compose ───────────────────────────────────────────────────────────────────

def send_message(to: list[str], subject: str, body: str, cc: Optional[list[str]] = None, bcc: Optional[list[str]] = None, sender: Optional[str] = None) -> dict:
    to_lines = "\n".join([f'make new to recipient at theMsg with properties {{address:"{a}"}}' for a in to])
    cc_lines = "\n".join([f'make new cc recipient at theMsg with properties {{address:"{a}"}}' for a in (cc or [])])
    bcc_lines = "\n".join([f'make new bcc recipient at theMsg with properties {{address:"{a}"}}' for a in (bcc or [])])
    sender_line = f'set sender of theMsg to "{sender}"' if sender else ""
    body_esc = body.replace('"', '\\"').replace("\n", "\\n")
    script = f"""
tell application "Mail"
    set theMsg to make new outgoing message with properties {{subject:"{subject}", content:"{body_esc}", visible:false}}
    tell theMsg
        {to_lines}
        {cc_lines}
        {bcc_lines}
        {sender_line}
    end tell
    send theMsg
    return "sent"
end tell
"""
    run_applescript_file(script)
    return {"sent": True, "to": to, "subject": subject}


def create_draft(to: list[str], subject: str, body: str, cc: Optional[list[str]] = None) -> dict:
    to_lines = "\n".join([f'make new to recipient at theMsg with properties {{address:"{a}"}}' for a in to])
    cc_lines = "\n".join([f'make new cc recipient at theMsg with properties {{address:"{a}"}}' for a in (cc or [])])
    body_esc = body.replace('"', '\\"').replace("\n", "\\n")
    script = f"""
tell application "Mail"
    set theMsg to make new outgoing message with properties {{subject:"{subject}", content:"{body_esc}", visible:true}}
    tell theMsg
        {to_lines}
        {cc_lines}
    end tell
    return "draft_created"
end tell
"""
    run_applescript_file(script)
    return {"draft_created": True, "to": to, "subject": subject}
