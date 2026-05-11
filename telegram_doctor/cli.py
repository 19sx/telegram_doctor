import argparse
import json
import os
import sys
from dataclasses import dataclass
from typing import Literal

try:
    from rich.console import Console
    from rich.theme import Theme
except ImportError:
    # Fallback if rich is not installed, though requirements.txt should pin it
    Console = None
    Theme = None

from .checks import (
    check_token_format,
    check_dns,
    check_get_me,
    check_send_message,
    check_get_updates,
    CheckResult,
)

@dataclass
class Entry:
    result: CheckResult
    status: Literal["pass", "fail", "skip"]

def redact_token(token: str) -> str:
    """Redact token for safe logging (e.g. 123456789:AA... -> 123456789:***)"""
    if not token or ":" not in token:
        return "***"
    parts = token.split(":", 1)
    return f"{parts[0]}:***"

def main() -> int:
    parser = argparse.ArgumentParser(description="Telegram Doctor - Validate Telegram Bot API setup.")
    parser.add_argument(
        "token",
        nargs="?",
        default=os.environ.get("TELEGRAM_BOT_TOKEN"),
        help="Telegram Bot Token (defaults to TELEGRAM_BOT_TOKEN env var)",
    )
    parser.add_argument("--chat-id", type=int, help="Chat ID to send a test message to")
    parser.add_argument("--message-thread-id", type=int, help="Message thread (topic) ID for forum supergroups")
    parser.add_argument("--wait-reply", type=int, default=0, help="Seconds to wait for a reply in the chat")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    args = parser.parse_args()

    if not args.token:
        if args.json:
            print(json.dumps({"error": "No token provided"}))
            return 1
        parser.error("No token provided. Pass it as an argument or set TELEGRAM_BOT_TOKEN.")

    token = args.token

    entries = []
    
    # Check 1: Token Format
    res_format = check_token_format(token)
    entries.append(Entry(res_format, "pass" if res_format.ok else "fail"))
    short_circuit = not res_format.ok

    # Check 2: DNS
    if not short_circuit:
        res_dns = check_dns()
        entries.append(Entry(res_dns, "pass" if res_dns.ok else "fail"))
        short_circuit = not res_dns.ok
    else:
        entries.append(Entry(CheckResult(name="dns", ok=False, detail="Skipped due to previous failure", data=None), "skip"))

    # Check 3: getMe
    bot_id = None
    if not short_circuit:
        res_getme = check_get_me(token)
        entries.append(Entry(res_getme, "pass" if res_getme.ok else "fail"))
        short_circuit = not res_getme.ok
        if res_getme.ok and res_getme.data:
            bot_id = res_getme.data.get("id")
    else:
        entries.append(Entry(CheckResult(name="getMe", ok=False, detail="Skipped due to previous failure", data=None), "skip"))

    # Check 4: sendMessage
    run_send = args.chat_id is not None
    if run_send:
        if not short_circuit and bot_id is not None:
            text = "Telegram Doctor: Test Message"
            res_send = check_send_message(token, args.chat_id, text, expected_bot_id=bot_id, message_thread_id=args.message_thread_id)
            entries.append(Entry(res_send, "pass" if res_send.ok else "fail"))
            short_circuit = not res_send.ok
        else:
            entries.append(Entry(CheckResult(name="sendMessage", ok=False, detail="Skipped due to previous failure", data=None), "skip"))

    # Check 5: getUpdates (wait reply)
    run_wait = args.wait_reply > 0
    if run_wait:
        if not short_circuit and run_send: # Makes sense only if we sent a message
            res_updates = check_get_updates(token, wait=args.wait_reply)
            entries.append(Entry(res_updates, "pass" if res_updates.ok else "fail"))
        else:
            entries.append(Entry(CheckResult(name="getUpdates", ok=False, detail="Skipped due to previous failure or no chat-id provided", data=None), "skip"))

    passed = sum(1 for e in entries if e.status == "pass")
    skipped = sum(1 for e in entries if e.status == "skip")
    failed = sum(1 for e in entries if e.status == "fail")

    if args.json:
        out = {
            "results": [
                {
                    "name": e.result.name, 
                    "ok": e.result.ok, 
                    "status": e.status, 
                    "detail": e.result.detail, 
                    "data": e.result.data
                } 
                for e in entries
            ],
            "passed": passed,
            "failed": failed,
            "skipped": skipped
        }
        print(json.dumps(out))
        return 0 if failed == 0 else 1

    # Rich Output
    if Console:
        custom_theme = Theme({"success": "green", "error": "red", "skipped": "dim"})
        console = Console(theme=custom_theme)
        
        for e in entries:
            r = e.result
            safe_detail = r.detail.replace(token, redact_token(token))
            
            if e.status == "skip":
                console.print(f"[skipped][–] {r.name} — {safe_detail}[/skipped]")
            elif e.status == "pass":
                console.print(f"[success][✓] {r.name} — {safe_detail}[/success]")
            else:
                console.print(f"[error][✗] {r.name} — {safe_detail}[/error]")
                
        console.print(f"\nSummary: {passed} passed, {failed} failed, {skipped} skipped.")
    else:
        # Fallback to plain text
        for e in entries:
            r = e.result
            safe_detail = r.detail.replace(token, redact_token(token))
            if e.status == "skip":
                print(f"[–] {r.name} — {safe_detail}")
            elif e.status == "pass":
                print(f"[✓] {r.name} — {safe_detail}")
            else:
                print(f"[✗] {r.name} — {safe_detail}")
        print(f"\nSummary: {passed} passed, {failed} failed, {skipped} skipped.")

    return 0 if failed == 0 else 1

