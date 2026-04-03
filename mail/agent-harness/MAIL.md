# Apple Mail CLI — Software Analysis & SOP

## Application Overview

- **Name:** Apple Mail (Mail.app)
- **Path:** `/System/Applications/Mail.app`
- **Type:** Native macOS email client (bundled with macOS)
- **Backend interface:** AppleScript via `osascript`
- **Formats:** `.emlx` (per-message), `.mbox` (mailbox export)
- **Protocol support:** IMAP, POP3, Exchange, iCloud

## Architecture

Apple Mail exposes a rich AppleScript dictionary (`Mail Suite`) that maps 1:1 to GUI actions:

| GUI Action | AppleScript |
|-----------|-------------|
| List accounts | `every account` |
| List mailboxes | `every mailbox of account X` |
| Read messages | `every message of mailbox X` |
| Get message body | `content of message X` |
| Compose message | `make new outgoing message` |
| Send message | `send outgoing_msg` |
| Move message | `move msg to mailbox Y` |
| Delete message | `delete msg` |
| Mark as read | `set read status of msg to true` |
| Search | `(every message whose subject contains "X")` |

## Data Model

```
Mail.app
├── Account (imap/pop/exchange/icloud)
│   ├── name: String
│   ├── email addresses: List[String]
│   ├── server name: String
│   └── Mailbox[]
│       ├── name: String
│       ├── unread count: Integer
│       └── Message[]
│           ├── id: String
│           ├── subject: String
│           ├── sender: String
│           ├── date received: Date
│           ├── read status: Boolean
│           ├── flagged status: Boolean
│           ├── content: String (body)
│           └── Attachment[]
└── OutgoingMessage (transient)
    ├── subject, content, visible
    └── ToRecipient[], CcRecipient[], BccRecipient[]
```

## CLI Command Groups

### `account` — Account management
- `list` — List all configured accounts
- `info` — Show details for an account

### `mailbox` — Mailbox operations
- `list` — List mailboxes for an account
- `info` — Show mailbox details (message count, unread)
- `create` — Create a new mailbox
- `delete` — Delete a mailbox

### `message` — Message operations
- `list` — List messages in a mailbox (with filtering)
- `read` — Show full message content
- `search` — Search messages by subject/sender/body
- `flag` — Flag/unflag a message
- `mark-read` — Mark as read/unread
- `move` — Move to another mailbox
- `delete` — Trash a message
- `export` — Export message to .eml file

### `compose` — Compose and send
- `new` — Create a new draft
- `send` — Send a pre-composed message
- `reply` — Reply to a message

### `session` — Session management
- `status` — Show current session state
- `set-account` — Set active account for session
- `set-mailbox` — Set active mailbox for session

## Backend Integration

All operations use `osascript` subprocess:
```python
subprocess.run(["osascript", "-e", applescript_code], capture_output=True, text=True)
```

Mail.app must be running (or be launched) for AppleScript to work.

## Limitations

- Apple Mail does not have a headless mode — it must be running
- Attachment manipulation is limited in AppleScript
- Sending requires Mail.app to be open and authenticated
- Rate limiting applies for bulk operations
