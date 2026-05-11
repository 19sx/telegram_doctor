# Telegram Doctor

A Python CLI tool to validate Telegram Bot API inputs and check end-to-end system health. It helps diagnose network, token format, and permission issues when setting up a new Telegram bot.

## Quickstart

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Get a bot token from [@BotFather](https://t.me/botfather).
3. Run the doctor:
   ```bash
   python -m telegram_doctor 123456789:ABCDefghIJKLmnopQRSTuvwxYZ123456789
   ```

## Usage

Test token and basic connectivity:
```bash
python -m telegram_doctor $TELEGRAM_BOT_TOKEN
```

Test sending a message to a specific chat ID (verifies the bot has permission to post):
```bash
python -m telegram_doctor $TELEGRAM_BOT_TOKEN --chat-id 123456789
```

Test sending to a forum topic (specify `--message-thread-id` for supergroup topics):
```bash
python -m telegram_doctor $TELEGRAM_BOT_TOKEN --chat-id -1001234567890 --message-thread-id 5
```

Test sending and waiting for a reply (verifies round-trip `getUpdates` visibility):
```bash
python -m telegram_doctor $TELEGRAM_BOT_TOKEN --chat-id 123456789 --wait-reply 30
```

Machine-readable JSON output for CI pipelines (exit code 0 if all tests pass):
```bash
python -m telegram_doctor $TELEGRAM_BOT_TOKEN --json
```

## Web UI

Launch an interactive web interface for running checks:
```bash
python -m telegram_doctor.web
```
Then open `http://localhost:8080` in your browser. The UI supports all CLI options including forum topics.

## Checks Explained & Common Failure Modes

* **Token Format:** Ensures the token matches the standard structure (`<bot_id>:<hash>`).
  * *Failure:* You pasted a webhook URL, MTProto hash, or malformed string instead of a Bot API token.
* **DNS Check:** Resolves `api.telegram.org`.
  * *Failure:* No internet connection or a DNS issue.
* **getMe:** Validates the token against Telegram servers.
  * *Failure (401 Unauthorized):* Token is revoked or invalid.
* **sendMessage:** Tries to send a test message to the specified `--chat-id`.
  * *Failure (400 Bad Request):* The bot has not been added to the chat, or the user hasn't clicked `/start` in DMs.
* **getUpdates:** Listens for a reply back.
  * *Failure:* Webhooks are currently configured for the bot (so `getUpdates` fails with 409 Conflict), or the timeout expires.

## CI Integration

The doctor sets an exit code of `0` when all checked stages pass, making it useful as a pre-flight validation in CI pipelines. The `--json` flag ensures clean, easily parsed output, with all sensitive token data redacted.