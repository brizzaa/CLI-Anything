"""
mail_cli.py — CLI entry point for Apple Mail via cli-anything.

Usage:
    cli-anything-mail                    # Enter REPL
    cli-anything-mail account list       # One-shot command
    cli-anything-mail --json message list --account brizzantelucax --mailbox INBOX
"""

import json
import sys
import click

from cli_anything.mail.utils.mail_backend import (
    ensure_mail_running,
    list_accounts, get_account_info,
    list_mailboxes, create_mailbox, delete_mailbox,
    list_messages, read_message, search_messages,
    flag_message, mark_read, move_message, delete_message, export_message,
    send_message, create_draft,
)
from cli_anything.mail.core.session import (
    get_session, set_account, set_mailbox, clear_session,
    get_active_account, get_active_mailbox,
)
from cli_anything.mail.utils.repl_skin import ReplSkin

skin = ReplSkin("mail", version="1.0.0")

CONTEXT_SETTINGS = {"help_option_names": ["-h", "--help"]}


def output(data, as_json: bool) -> None:
    if as_json:
        click.echo(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        _pretty(data)


def _pretty(data) -> None:
    if isinstance(data, list):
        for item in data:
            _pretty(item)
    elif isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, (dict, list)):
                click.echo(f"  {k}:")
                _pretty(v)
            else:
                click.echo(f"  {k}: {v}")
        click.echo("")
    else:
        click.echo(str(data))


# ── Root group ────────────────────────────────────────────────────────────────

@click.group(invoke_without_command=True, context_settings=CONTEXT_SETTINGS)
@click.option("--json", "as_json", is_flag=True, help="Output in JSON format")
@click.pass_context
def main(ctx, as_json):
    """cli-anything-mail — Control Apple Mail from the command line."""
    ctx.ensure_object(dict)
    ctx.obj["json"] = as_json
    if ctx.invoked_subcommand is None:
        ctx.invoke(repl)


# ── REPL ──────────────────────────────────────────────────────────────────────

@main.command()
def repl():
    """Enter interactive REPL mode."""
    skin.print_banner()
    sess = get_session()
    if sess.get("account"):
        skin.info(f"Active account: {sess['account']}")
    if sess.get("mailbox"):
        skin.info(f"Active mailbox: {sess['mailbox']}")

    pt_session = skin.create_prompt_session()

    commands = {
        "account list": "List all accounts",
        "account info <name>": "Show account details",
        "mailbox list [--account <name>]": "List mailboxes",
        "mailbox create <name> --account <acct>": "Create a mailbox",
        "mailbox delete <name> --account <acct>": "Delete a mailbox",
        "message list --account <a> --mailbox <m>": "List messages",
        "message read --account <a> --mailbox <m> --id <id>": "Read a message",
        "message search --query <q>": "Search messages",
        "message flag --account <a> --mailbox <m> --id <id>": "Flag a message",
        "message delete --account <a> --mailbox <m> --id <id>": "Delete a message",
        "message export --account <a> --mailbox <m> --id <id> -o <path>": "Export to .eml",
        "compose send --to <addr> --subject <s> --body <b>": "Send an email",
        "compose draft --to <addr> --subject <s> --body <b>": "Create a draft",
        "session status": "Show session state",
        "session set-account <name>": "Set active account",
        "session set-mailbox <name>": "Set active mailbox",
        "session clear": "Clear session",
        "help": "Show this help",
        "exit / quit": "Exit REPL",
    }

    while True:
        sess = get_session()
        project_name = f"{sess.get('account', '?')}/{sess.get('mailbox', '?')}"
        try:
            line = skin.get_input(pt_session, project_name=project_name, modified=False)
        except (EOFError, KeyboardInterrupt):
            skin.print_goodbye()
            break

        line = line.strip()
        if not line:
            continue
        if line in ("exit", "quit", "q"):
            skin.print_goodbye()
            break
        if line == "help":
            skin.help(commands)
            continue

        args = line.split()
        try:
            result = main.main(args, standalone_mode=False, obj={"json": False})
        except SystemExit:
            pass
        except Exception as e:
            skin.error(str(e))


# ── account ───────────────────────────────────────────────────────────────────

@main.group()
def account():
    """Manage email accounts."""


@account.command("list")
@click.pass_context
def account_list(ctx):
    """List all configured accounts."""
    ensure_mail_running()
    accounts = list_accounts()
    if ctx.obj.get("json"):
        output(accounts, True)
    else:
        skin.table(
            ["Name", "Type", "Email Addresses"],
            [[a["name"], a["type"], ", ".join(a["email_addresses"])] for a in accounts]
        )


@account.command("info")
@click.argument("name")
@click.pass_context
def account_info(ctx, name):
    """Show details for an account."""
    ensure_mail_running()
    info = get_account_info(name)
    output(info, ctx.obj.get("json", False))


# ── mailbox ───────────────────────────────────────────────────────────────────

@main.group()
def mailbox():
    """Manage mailboxes."""


@mailbox.command("list")
@click.option("--account", "-a", default=None, help="Account name")
@click.pass_context
def mailbox_list(ctx, account):
    """List mailboxes for an account."""
    ensure_mail_running()
    acct = get_active_account(account)
    boxes = list_mailboxes(acct)
    if ctx.obj.get("json"):
        output(boxes, True)
    else:
        if acct:
            skin.info(f"Mailboxes for {acct}:")
        skin.table(
            ["Name", "Messages", "Unread"],
            [[b["name"], b["message_count"], b["unread_count"]] for b in boxes]
        )


@mailbox.command("create")
@click.argument("name")
@click.option("--account", "-a", required=True, help="Account name")
@click.pass_context
def mailbox_create(ctx, name, account):
    """Create a new mailbox."""
    ensure_mail_running()
    result = create_mailbox(name, account)
    skin.success(f"Created mailbox '{name}' in {account}")
    if ctx.obj.get("json"):
        output(result, True)


@mailbox.command("delete")
@click.argument("name")
@click.option("--account", "-a", required=True, help="Account name")
@click.pass_context
def mailbox_delete(ctx, name, account):
    """Delete a mailbox."""
    ensure_mail_running()
    result = delete_mailbox(name, account)
    skin.success(f"Deleted mailbox '{name}' from {account}")
    if ctx.obj.get("json"):
        output(result, True)


# ── message ───────────────────────────────────────────────────────────────────

@main.group()
def message():
    """Read and manage messages."""


@message.command("list")
@click.option("--account", "-a", default=None, help="Account name")
@click.option("--mailbox", "-m", "mailbox_name", default=None, help="Mailbox name")
@click.option("--limit", "-n", default=20, help="Max messages to show (default: 20)")
@click.option("--unread", is_flag=True, help="Show only unread messages")
@click.pass_context
def message_list(ctx, account, mailbox_name, limit, unread):
    """List messages in a mailbox."""
    ensure_mail_running()
    acct = get_active_account(account)
    mbox = get_active_mailbox(mailbox_name)
    if not acct or not mbox:
        skin.error("Specify --account and --mailbox, or set them with: session set-account / session set-mailbox")
        return
    msgs = list_messages(acct, mbox, limit=limit, unread_only=unread)
    if ctx.obj.get("json"):
        output(msgs, True)
    else:
        skin.table(
            ["ID (short)", "Subject", "Sender", "Date", "Read", "Flagged"],
            [[m["id"][:20], m["subject"][:50], m["sender"][:30], m["date"][:20],
              "✓" if m["read"] else "✗", "⚑" if m["flagged"] else ""] for m in msgs]
        )


@message.command("read")
@click.option("--account", "-a", default=None)
@click.option("--mailbox", "-m", "mailbox_name", default=None)
@click.option("--id", "msg_id", required=True, help="Message ID")
@click.pass_context
def message_read(ctx, account, mailbox_name, msg_id):
    """Read the full content of a message."""
    ensure_mail_running()
    acct = get_active_account(account)
    mbox = get_active_mailbox(mailbox_name)
    if not acct or not mbox:
        skin.error("Specify --account and --mailbox")
        return
    msg = read_message(acct, mbox, msg_id)
    if ctx.obj.get("json"):
        output(msg, True)
    else:
        click.echo(f"\nFrom:    {msg['sender']}")
        click.echo(f"Subject: {msg['subject']}")
        click.echo(f"Date:    {msg['date']}")
        click.echo(f"Attachments: {msg['attachment_count']}")
        click.echo("─" * 60)
        click.echo(msg["body"])


@message.command("search")
@click.option("--query", "-q", required=True, help="Search query")
@click.option("--account", "-a", default=None)
@click.option("--field", default="subject", type=click.Choice(["subject", "sender", "body"]))
@click.pass_context
def message_search(ctx, query, account, field):
    """Search messages by subject, sender, or body."""
    ensure_mail_running()
    acct = get_active_account(account)
    results = search_messages(query, acct, field)
    if ctx.obj.get("json"):
        output(results, True)
    else:
        skin.info(f"Found {len(results)} messages matching '{query}'")
        skin.table(
            ["ID (short)", "Subject", "Sender", "Mailbox"],
            [[r["id"][:20], r["subject"][:50], r["sender"][:30], r["mailbox"]] for r in results]
        )


@message.command("flag")
@click.option("--account", "-a", default=None)
@click.option("--mailbox", "-m", "mailbox_name", default=None)
@click.option("--id", "msg_id", required=True)
@click.option("--unflag", is_flag=True, help="Remove flag instead of adding")
@click.pass_context
def message_flag(ctx, account, mailbox_name, msg_id, unflag):
    """Flag or unflag a message."""
    ensure_mail_running()
    acct = get_active_account(account)
    mbox = get_active_mailbox(mailbox_name)
    result = flag_message(acct, mbox, msg_id, flagged=not unflag)
    action = "Unflagged" if unflag else "Flagged"
    skin.success(f"{action} message {msg_id[:20]}")
    if ctx.obj.get("json"):
        output(result, True)


@message.command("mark-read")
@click.option("--account", "-a", default=None)
@click.option("--mailbox", "-m", "mailbox_name", default=None)
@click.option("--id", "msg_id", required=True)
@click.option("--unread", is_flag=True, help="Mark as unread instead")
@click.pass_context
def message_mark_read(ctx, account, mailbox_name, msg_id, unread):
    """Mark a message as read or unread."""
    ensure_mail_running()
    acct = get_active_account(account)
    mbox = get_active_mailbox(mailbox_name)
    result = mark_read(acct, mbox, msg_id, read=not unread)
    skin.success(f"Marked as {'unread' if unread else 'read'}: {msg_id[:20]}")
    if ctx.obj.get("json"):
        output(result, True)


@message.command("move")
@click.option("--account", "-a", default=None)
@click.option("--mailbox", "-m", "mailbox_name", default=None)
@click.option("--id", "msg_id", required=True)
@click.option("--dest", required=True, help="Destination mailbox name")
@click.option("--dest-account", default=None, help="Destination account (defaults to same)")
@click.pass_context
def message_move(ctx, account, mailbox_name, msg_id, dest, dest_account):
    """Move a message to another mailbox."""
    ensure_mail_running()
    acct = get_active_account(account)
    mbox = get_active_mailbox(mailbox_name)
    result = move_message(acct, mbox, msg_id, dest, dest_account)
    skin.success(f"Moved {msg_id[:20]} to {dest}")
    if ctx.obj.get("json"):
        output(result, True)


@message.command("delete")
@click.option("--account", "-a", default=None)
@click.option("--mailbox", "-m", "mailbox_name", default=None)
@click.option("--id", "msg_id", required=True)
@click.pass_context
def message_delete(ctx, account, mailbox_name, msg_id):
    """Move a message to Trash."""
    ensure_mail_running()
    acct = get_active_account(account)
    mbox = get_active_mailbox(mailbox_name)
    result = delete_message(acct, mbox, msg_id)
    skin.success(f"Deleted message {msg_id[:20]}")
    if ctx.obj.get("json"):
        output(result, True)


@message.command("export")
@click.option("--account", "-a", default=None)
@click.option("--mailbox", "-m", "mailbox_name", default=None)
@click.option("--id", "msg_id", required=True)
@click.option("--output", "-o", required=True, help="Output .eml file path")
@click.pass_context
def message_export(ctx, account, mailbox_name, msg_id, output):
    """Export a message to an .eml file."""
    ensure_mail_running()
    acct = get_active_account(account)
    mbox = get_active_mailbox(mailbox_name)
    result = export_message(acct, mbox, msg_id, output)
    skin.success(f"Exported to {result['output']} ({result['size']:,} bytes)")
    if ctx.obj.get("json"):
        click.echo(json.dumps(result, indent=2))


# ── compose ───────────────────────────────────────────────────────────────────

@main.group()
def compose():
    """Compose and send emails."""


@compose.command("send")
@click.option("--to", "to_addrs", multiple=True, required=True, help="Recipient address(es)")
@click.option("--subject", "-s", required=True, help="Email subject")
@click.option("--body", "-b", required=True, help="Email body text")
@click.option("--cc", multiple=True, help="CC address(es)")
@click.option("--bcc", multiple=True, help="BCC address(es)")
@click.option("--from", "sender", default=None, help="Sender address")
@click.pass_context
def compose_send(ctx, to_addrs, subject, body, cc, bcc, sender):
    """Send an email immediately."""
    ensure_mail_running()
    result = send_message(list(to_addrs), subject, body, list(cc), list(bcc), sender)
    skin.success(f"Sent: '{subject}' to {', '.join(to_addrs)}")
    if ctx.obj.get("json"):
        output(result, True)


@compose.command("draft")
@click.option("--to", "to_addrs", multiple=True, required=True, help="Recipient address(es)")
@click.option("--subject", "-s", required=True, help="Email subject")
@click.option("--body", "-b", required=True, help="Email body text")
@click.option("--cc", multiple=True, help="CC address(es)")
@click.pass_context
def compose_draft(ctx, to_addrs, subject, body, cc):
    """Create a draft (opens in Mail.app compose window)."""
    ensure_mail_running()
    result = create_draft(list(to_addrs), subject, body, list(cc))
    skin.success(f"Draft created for '{subject}'")
    if ctx.obj.get("json"):
        output(result, True)


# ── session ───────────────────────────────────────────────────────────────────

@main.group()
def session():
    """Manage CLI session state."""


@session.command("status")
@click.pass_context
def session_status(ctx):
    """Show current session state."""
    sess = get_session()
    if ctx.obj.get("json"):
        output(sess, True)
    else:
        skin.status("Account", sess.get("account", "(none)"))
        skin.status("Mailbox", sess.get("mailbox", "(none)"))


@session.command("set-account")
@click.argument("name")
@click.pass_context
def session_set_account(ctx, name):
    """Set the active account for this session."""
    data = set_account(name)
    skin.success(f"Active account set to: {name}")
    if ctx.obj.get("json"):
        output(data, True)


@session.command("set-mailbox")
@click.argument("name")
@click.pass_context
def session_set_mailbox(ctx, name):
    """Set the active mailbox for this session."""
    data = set_mailbox(name)
    skin.success(f"Active mailbox set to: {name}")
    if ctx.obj.get("json"):
        output(data, True)


@session.command("clear")
@click.pass_context
def session_clear(ctx):
    """Clear session state."""
    clear_session()
    skin.success("Session cleared.")


if __name__ == "__main__":
    main()
