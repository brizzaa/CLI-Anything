# cli-anything-mail

Command-line interface for **Apple Mail** — read, search, compose, and send emails via the terminal.

## Requirements

- macOS (Apple Mail is pre-installed)
- Python 3.10+
- Apple Mail must be running (or will be auto-launched)

## Installation

```bash
cd ~/CLI-Anything/mail/agent-harness
pip install -e .
```

## Usage

### Interactive REPL (default)
```bash
cli-anything-mail
```

### One-shot commands
```bash
# List accounts
cli-anything-mail account list

# List mailboxes for an account
cli-anything-mail mailbox list --account brizzantelucax

# Set session defaults (avoid typing --account every time)
cli-anything-mail session set-account brizzantelucax
cli-anything-mail session set-mailbox INBOX

# List messages (uses session defaults)
cli-anything-mail message list --limit 10

# List unread messages
cli-anything-mail message list --unread

# Read a message
cli-anything-mail message read --id <message-id>

# Search messages
cli-anything-mail message search --query "meeting" --field subject

# Send an email
cli-anything-mail compose send --to user@example.com --subject "Hello" --body "Hi there"

# Create a draft
cli-anything-mail compose draft --to user@example.com --subject "Draft" --body "..."

# Export a message to .eml
cli-anything-mail message export --id <message-id> -o ~/Desktop/message.eml
```

### JSON output (for agents)
```bash
cli-anything-mail --json account list
cli-anything-mail --json message list --account brizzantelucax --mailbox INBOX
cli-anything-mail --json message search --query "invoice"
```

## Command Reference

| Command | Description |
|---------|-------------|
| `account list` | List all configured accounts |
| `account info <name>` | Show account details |
| `mailbox list [--account]` | List mailboxes |
| `mailbox create <name> --account <a>` | Create a mailbox |
| `mailbox delete <name> --account <a>` | Delete a mailbox |
| `message list [--account] [--mailbox] [--limit] [--unread]` | List messages |
| `message read --id <id>` | Read full message |
| `message search --query <q> [--field subject\|sender\|body]` | Search |
| `message flag --id <id> [--unflag]` | Flag/unflag a message |
| `message mark-read --id <id> [--unread]` | Mark as read/unread |
| `message move --id <id> --dest <mailbox>` | Move to mailbox |
| `message delete --id <id>` | Trash a message |
| `message export --id <id> -o <path>` | Export to .eml file |
| `compose send --to <addr> --subject <s> --body <b>` | Send email |
| `compose draft --to <addr> --subject <s> --body <b>` | Create draft |
| `session status` | Show active account/mailbox |
| `session set-account <name>` | Set default account |
| `session set-mailbox <name>` | Set default mailbox |
| `session clear` | Clear session |

## Running Tests

```bash
cd ~/CLI-Anything/mail/agent-harness
python3 -m pytest cli_anything/mail/tests/ -v -s
```
