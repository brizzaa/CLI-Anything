# cli-anything-mail — Test Plan

## Test Inventory Plan

| File | Tests planned |
|------|--------------|
| `test_core.py` | 18 unit tests |
| `test_full_e2e.py` | 12 E2E + subprocess tests |

---

## Unit Test Plan (`test_core.py`)

### Module: `core/session.py`
Functions: `get_session`, `set_account`, `set_mailbox`, `clear_session`, `get_active_account`, `get_active_mailbox`

| Test | Description |
|------|-------------|
| `test_session_initially_empty` | Fresh session returns empty dict |
| `test_set_account` | Setting account persists correctly |
| `test_set_mailbox` | Setting mailbox persists correctly |
| `test_set_account_clears_mailbox` | Changing account resets mailbox |
| `test_clear_session` | Clear removes all state |
| `test_get_active_account_explicit` | Explicit arg overrides session |
| `test_get_active_account_fallback` | Falls back to session value |
| `test_get_active_mailbox_explicit` | Explicit arg overrides session |
| `test_get_active_mailbox_fallback` | Falls back to session value |

### Module: `utils/mail_backend.py` (AppleScript parsing helpers)
Testing parse logic with synthetic AppleScript output.

| Test | Description |
|------|-------------|
| `test_parse_accounts_output` | Correctly parses pipe-delimited account lines |
| `test_parse_mailboxes_output` | Correctly parses mailbox data |
| `test_parse_message_list_output` | Correctly parses message list |
| `test_find_osascript_present` | `find_osascript()` returns a path on macOS |
| `test_run_applescript_success` | Simple osascript returns output |
| `test_run_applescript_error` | Bad script raises RuntimeError |
| `test_ensure_mail_running` | Mail.app launches or activates |
| `test_list_accounts_returns_list` | Returns list with at least one account |
| `test_list_mailboxes_returns_list` | Returns mailboxes for known account |

---

## E2E Test Plan (`test_full_e2e.py`)

### Workflow 1: Account Discovery
- **Simulates:** Agent inventorying available email accounts
- **Operations:** `list_accounts()` → verify count > 0, check fields
- **Verified:** Each account has `name`, `type`, `email_addresses`

### Workflow 2: Mailbox Enumeration
- **Simulates:** Agent scanning available folders
- **Operations:** `list_mailboxes(account)` for each account
- **Verified:** INBOX present, message_count >= 0, unread_count >= 0

### Workflow 3: Message Listing
- **Simulates:** Agent checking inbox for new messages
- **Operations:** `list_messages(account, "INBOX", limit=5)`
- **Verified:** Returns list; each item has id, subject, sender, date

### Workflow 4: Message Search
- **Simulates:** Agent searching for specific emails
- **Operations:** `search_messages("a", account)` (broad query)
- **Verified:** Returns list of dicts with id, subject, sender, mailbox

### Workflow 5: Message Export
- **Simulates:** Agent archiving a message to disk
- **Operations:** Export first message from INBOX to temp .eml file
- **Verified:** File exists, size > 0, starts with valid email headers

### Workflow 6: CLI Subprocess — Help
- **Simulates:** Agent verifying CLI is installed correctly
- **Operations:** `cli-anything-mail --help`
- **Verified:** returncode == 0, "mail" in stdout

### Workflow 7: CLI Subprocess — Account List JSON
- **Simulates:** Agent querying accounts programmatically
- **Operations:** `cli-anything-mail --json account list`
- **Verified:** Valid JSON, list with at least one account

### Workflow 8: CLI Subprocess — Mailbox List JSON
- **Simulates:** Agent selecting a mailbox to read
- **Operations:** `cli-anything-mail --json mailbox list --account <first_account>`
- **Verified:** Valid JSON list with name, message_count, unread_count

### Workflow 9: CLI Subprocess — Message List JSON
- **Simulates:** Agent reading inbox
- **Operations:** `cli-anything-mail --json message list --account X --mailbox INBOX --limit 5`
- **Verified:** Valid JSON list

### Workflow 10: CLI Subprocess — Search JSON
- **Simulates:** Agent searching for emails
- **Operations:** `cli-anything-mail --json message search --query "a" --account X`
- **Verified:** Valid JSON list

### Workflow 11: CLI Subprocess — Session Round-trip
- **Simulates:** Agent setting defaults and reading messages
- **Operations:** `session set-account` → `session status` → `message list`
- **Verified:** Session persists between calls

### Workflow 12: Full Agent Workflow
- **Simulates:** Agent reading unread messages, exporting one
- **Operations:** list → pick first → export → verify file
- **Verified:** Complete pipeline works end-to-end

---

## Notes

- All E2E tests require Apple Mail to be installed and running (macOS only)
- Tests use real accounts configured in Mail.app (read-only operations)
- No messages are deleted or modified by tests (flag/mark are idempotent)
- Export tests write to `tmp_path` (cleaned up by pytest)

---

## Test Results

*(Appended after running: `python3 -m pytest cli_anything/mail/tests/ -v --tb=no`)*
