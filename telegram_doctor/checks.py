from dataclasses import dataclass, field
import re
import socket

import httpx


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str
    data: dict | None = field(default=None, kw_only=True)


def _redact(token: str) -> str:
    m = re.match(r"^(\d+):", token)
    if m:
        return f"{m.group(1)}:***"
    return "***"


def check_token_format(token: str) -> CheckResult:
    if re.match(r"^\d+:[A-Za-z0-9_-]{35,}$", token):
        return CheckResult(
            name="token format",
            ok=True,
            detail="Token matches expected pattern",
        )
    return CheckResult(
        name="token format",
        ok=False,
        detail="Token does not match expected pattern (<bot_id>:<hash 35+ chars)",
    )


def check_dns(host: str = "api.telegram.org") -> CheckResult:
    try:
        addr = socket.gethostbyname(host)
        return CheckResult(
            name="dns",
            ok=True,
            detail=f"{host} resolves to {addr}",
        )
    except socket.gaierror as exc:
        return CheckResult(
            name="dns",
            ok=False,
            detail=f"DNS resolution failed for {host}: {exc}",
        )


def check_get_me(token: str, *, timeout: int = 10) -> CheckResult:
    try:
        resp = httpx.get(
            f"https://api.telegram.org/bot{token}/getMe",
            timeout=timeout,
        )
    except httpx.TimeoutException:
        return CheckResult(
            name="getMe",
            ok=False,
            detail="Request timed out",
        )
    except httpx.ConnectError:
        return CheckResult(
            name="getMe",
            ok=False,
            detail="Cannot connect to api.telegram.org",
        )
    except Exception as exc:
        return CheckResult(
            name="getMe",
            ok=False,
            detail=f"Network error: {exc}",
        )

    if resp.status_code == 401:
        return CheckResult(
            name="getMe",
            ok=False,
            detail="401 Unauthorized — token is invalid or revoked",
        )

    if resp.status_code >= 400:
        return CheckResult(
            name="getMe",
            ok=False,
            detail=f"HTTP {resp.status_code} from Telegram API",
        )

    try:
        body = resp.json()
    except Exception:
        return CheckResult(
            name="getMe",
            ok=False,
            detail="Non-JSON response from Telegram API",
        )

    if not body.get("ok"):
        return CheckResult(
            name="getMe",
            ok=False,
            detail=f"Telegram API returned ok=false: {body.get('description', 'unknown error')}",
        )

    user = body.get("result", {})
    if not user.get("id") or not user.get("username"):
        return CheckResult(
            name="getMe",
            ok=False,
            detail=f"getMe response missing expected fields: {body}",
        )

    return CheckResult(
        name="getMe",
        ok=True,
        detail=f"Bot @{user['username']} (id={user['id']}) confirmed",
        data=user,
    )


def check_send_message(
    token: str,
    chat_id: int,
    text: str,
    *,
    expected_bot_id: int,
    message_thread_id: int | None = None,
    timeout: int = 10,
) -> CheckResult:
    try:
        payload = {"chat_id": chat_id, "text": text}
        if message_thread_id is not None:
            payload["message_thread_id"] = message_thread_id
        resp = httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json=payload,
            timeout=timeout,
        )
    except httpx.TimeoutException:
        return CheckResult(
            name="sendMessage",
            ok=False,
            detail="Request timed out",
        )
    except httpx.ConnectError:
        return CheckResult(
            name="sendMessage",
            ok=False,
            detail="Cannot connect to api.telegram.org",
        )
    except Exception as exc:
        return CheckResult(
            name="sendMessage",
            ok=False,
            detail=f"Network error: {exc}",
        )

    if resp.status_code >= 400:
        return CheckResult(
            name="sendMessage",
            ok=False,
            detail=f"HTTP {resp.status_code} from Telegram API",
        )

    try:
        body = resp.json()
    except Exception:
        return CheckResult(
            name="sendMessage",
            ok=False,
            detail="Non-JSON response from Telegram API",
        )

    if not body.get("ok"):
        desc = body.get("description", "unknown error")
        if resp.status_code == 400 and "chat not found" in desc.lower():
            return CheckResult(
                name="sendMessage",
                ok=False,
                detail=f"Chat not found (id={chat_id}) — bot hasn't been added or /start hasn't been sent",
            )
        return CheckResult(
            name="sendMessage",
            ok=False,
            detail=f"Telegram API returned ok=false: {desc}",
        )

    result = body.get("result", {})
    if not isinstance(result.get("message_id"), int):
        return CheckResult(
            name="sendMessage",
            ok=False,
            detail="sendMessage response missing message_id",
        )

    return CheckResult(
        name="sendMessage",
        ok=True,
        detail=f"Message delivered (msg_id={result['message_id']})",
        data=result,
    )


def check_get_updates(
    token: str,
    *,
    since_update_id: int | None = None,
    wait: int = 30,
    timeout: int | None = None,
) -> CheckResult:
    params: dict[str, int] = {"timeout": wait}
    if since_update_id is not None:
        params["offset"] = since_update_id
    if timeout is None:
        timeout = wait + 15

    try:
        resp = httpx.get(
            f"https://api.telegram.org/bot{token}/getUpdates",
            params=params,
            timeout=timeout,
        )
    except httpx.TimeoutException:
        return CheckResult(
            name="getUpdates",
            ok=False,
            detail="Request timed out",
        )
    except httpx.ConnectError:
        return CheckResult(
            name="getUpdates",
            ok=False,
            detail="Cannot connect to api.telegram.org",
        )
    except Exception as exc:
        return CheckResult(
            name="getUpdates",
            ok=False,
            detail=f"Network error: {exc}",
        )

    if resp.status_code >= 400:
        return CheckResult(
            name="getUpdates",
            ok=False,
            detail=f"HTTP {resp.status_code} from Telegram API",
        )

    try:
        body = resp.json()
    except Exception:
        return CheckResult(
            name="getUpdates",
            ok=False,
            detail="Non-JSON response from Telegram API",
        )

    if not body.get("ok"):
        return CheckResult(
            name="getUpdates",
            ok=False,
            detail=f"Telegram API returned ok=false: {body.get('description', 'unknown error')}",
        )

    updates = body.get("result", [])
    return CheckResult(
        name="getUpdates",
        ok=True,
        detail=f"Received {len(updates)} update(s)",
        data={"updates": updates},
    )
