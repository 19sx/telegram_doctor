import json
import os
import sys
from dataclasses import dataclass
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Literal
from urllib.parse import parse_qs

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

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Telegram Doctor</title>
<style>
:root {
  --bg: #0f0f17;
  --surface: #1a1a24;
  --border: #2a2a3a;
  --text: #e0e0e8;
  --muted: #777;
  --pass: #10a37f;
  --fail: #da5552;
  --skip: #555;
  --accent: #4a90d9;
}
* { margin:0; padding:0; box-sizing:border-box; }
body {
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 2rem 1rem;
}
.header {
  text-align: center;
  margin-bottom: 2rem;
}
.header h1 {
  font-size: 1.8rem;
  font-weight: 700;
  letter-spacing: -0.02em;
}
.header h1 span { color: var(--accent); }
.header p { color: var(--muted); font-size: 0.9rem; margin-top: 0.3rem; }
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 1.5rem;
  width: 100%;
  max-width: 560px;
  margin-bottom: 1rem;
}
.card h2 {
  font-size: 1rem;
  font-weight: 600;
  margin-bottom: 1rem;
  color: var(--text);
}
.form-group { margin-bottom: 0.9rem; }
.form-group label {
  display: block;
  font-size: 0.8rem;
  color: var(--muted);
  margin-bottom: 0.3rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.form-group input {
  width: 100%;
  padding: 0.6rem 0.8rem;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 8px;
  color: var(--text);
  font-size: 0.9rem;
  outline: none;
  transition: border-color 0.2s;
}
.form-group input:focus { border-color: var(--accent); }
.form-row { display: flex; gap: 0.8rem; }
.form-row .form-group { flex: 1; }
.actions { margin-top: 1.2rem; display: flex; gap: 0.6rem; }
.btn {
  flex: 1;
  padding: 0.7rem 1.2rem;
  border: none;
  border-radius: 8px;
  font-size: 0.9rem;
  font-weight: 600;
  cursor: pointer;
  transition: opacity 0.2s, transform 0.1s;
}
.btn:hover { opacity: 0.9; }
.btn:active { transform: scale(0.98); }
.btn-primary { background: var(--accent); color: #fff; }
.btn-secondary { background: var(--border); color: var(--text); }
.btn:disabled { opacity: 0.4; cursor: not-allowed; }
.results { width: 100%; max-width: 560px; }
.result-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 0.9rem 1rem;
  margin-bottom: 0.5rem;
  display: flex;
  align-items: center;
  gap: 0.8rem;
}
.result-icon {
  width: 28px; height: 28px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.85rem;
  font-weight: 700;
  flex-shrink: 0;
}
.result-icon.pass { background: color-mix(in srgb,var(--pass)20%,transparent); color: var(--pass); }
.result-icon.fail { background: color-mix(in srgb,var(--fail)20%,transparent); color: var(--fail); }
.result-icon.skip { background: color-mix(in srgb,var(--skip)20%,transparent); color: var(--skip); }
.result-body { flex: 1; min-width: 0; }
.result-name { font-weight: 600; font-size: 0.85rem; }
.result-detail { font-size: 0.78rem; color: var(--muted); margin-top: 0.15rem; word-break: break-all; }
.summary {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 0.8rem 1rem;
  text-align: center;
  font-size: 0.85rem;
  font-weight: 600;
  margin-top: 0.5rem;
}
.summary .pass { color: var(--pass); }
.summary .fail { color: var(--fail); }
.summary .skip { color: var(--skip); }
.spinner {
  display: none;
  width: 20px; height: 20px;
  border: 2px solid var(--border);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
  margin-right: 0.5rem;
}
.spinner.active { display: inline-block; }
@keyframes spin { to { transform: rotate(360deg); } }
#status { font-size: 0.8rem; color: var(--muted); display: flex; align-items: center; }
.error-msg {
  background: color-mix(in srgb,var(--fail)15%,transparent);
  border: 1px solid var(--fail);
  border-radius: 8px;
  padding: 0.8rem 1rem;
  color: var(--fail);
  font-size: 0.85rem;
  margin-bottom: 0.5rem;
}
</style>
</head>
<body>
<div class="header">
  <h1>Telegram <span>Doctor</span></h1>
  <p>Validate your bot token and connectivity</p>
</div>
<div class="card">
  <h2>Configuration</h2>
  <div class="form-group">
    <label>Bot Token</label>
    <input type="text" id="token" placeholder="123456789:ABCdefGHIjklMNOpqrsTUVwxyz" autocomplete="off">
  </div>
  <div class="form-row">
    <div class="form-group">
      <label>Chat ID (optional)</label>
      <input type="text" id="chatId" placeholder="e.g. -1001234567890">
    </div>
    <div class="form-group">
      <label>Topic ID (optional)</label>
      <input type="text" id="threadId" placeholder="e.g. 5">
    </div>
  </div>
  <div class="form-row">
    <div class="form-group">
      <label>Wait Reply (seconds, optional)</label>
      <input type="number" id="waitReply" value="0" min="0" max="120">
    </div>
  </div>
  <div class="actions">
    <button class="btn btn-primary" id="runBtn" onclick="runChecks()">
      <span class="spinner" id="spinner"></span>Run Checks
    </button>
    <button class="btn btn-secondary" onclick="clearResults()">Clear</button>
  </div>
  <div id="status"></div>
</div>
<div class="results" id="results"></div>
<script>
async function runChecks() {
  const token = document.getElementById('token').value.trim();
  const chatId = document.getElementById('chatId').value.trim();
  const threadId = document.getElementById('threadId').value.trim();
  const waitReply = document.getElementById('waitReply').value;

  if (!token) {
    showError('Please enter a bot token.');
    return;
  }

  const btn = document.getElementById('runBtn');
  const spinner = document.getElementById('spinner');
  const status = document.getElementById('status');
  const resultsDiv = document.getElementById('results');

  btn.disabled = true;
  spinner.classList.add('active');
  status.textContent = 'Running checks...';
  resultsDiv.innerHTML = '';

  try {
    const resp = await fetch('/api/check', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        token,
        chat_id: chatId ? parseInt(chatId) : null,
        message_thread_id: threadId ? parseInt(threadId) : null,
        wait_reply: parseInt(waitReply) || 0,
      }),
    });

    const data = await resp.json();

    if (data.error) {
      showError(data.error);
      return;
    }

    let html = '';
    for (const r of data.results) {
      const iconClass = r.status;
      const icon = r.status === 'pass' ? '\u2713' : r.status === 'fail' ? '\u2717' : '\u2013';
      html += `<div class="result-card">
        <div class="result-icon ${iconClass}">${icon}</div>
        <div class="result-body">
          <div class="result-name">${esc(r.name)}</div>
          <div class="result-detail">${esc(r.detail)}</div>
        </div>
      </div>`;
    }

    html += `<div class="summary">
      <span class="pass">${data.passed} passed</span>
      &middot; <span class="fail">${data.failed} failed</span>
      &middot; <span class="skip">${data.skipped} skipped</span>
    </div>`;

    resultsDiv.innerHTML = html;
    status.textContent = data.failed === 0 ? 'All checks passed!' : `${data.failed} check(s) failed.`;
    status.style.color = data.failed === 0 ? 'var(--pass)' : 'var(--fail)';
  } catch (e) {
    showError('Failed to connect to server: ' + e.message);
  } finally {
    btn.disabled = false;
    spinner.classList.remove('active');
  }
}

function clearResults() {
  document.getElementById('results').innerHTML = '';
  document.getElementById('status').textContent = '';
}

function showError(msg) {
  document.getElementById('results').innerHTML = `<div class="error-msg">${esc(msg)}</div>`;
  document.getElementById('status').textContent = '';
  document.getElementById('runBtn').disabled = false;
  document.getElementById('spinner').classList.remove('active');
}

function esc(s) {
  const d = document.createElement('div');
  d.textContent = s;
  return d.innerHTML;
}
</script>
</body>
</html>"""


def _redact_token(token: str) -> str:
    if not token or ":" not in token:
        return "***"
    parts = token.split(":", 1)
    return f"{parts[0]}:***"


def _run_checks(token: str, chat_id: int | None, message_thread_id: int | None, wait_reply: int) -> dict:
    entries: list[Entry] = []

    res_format = check_token_format(token)
    entries.append(Entry(res_format, "pass" if res_format.ok else "fail"))
    short_circuit = not res_format.ok

    if not short_circuit:
        res_dns = check_dns()
        entries.append(Entry(res_dns, "pass" if res_dns.ok else "fail"))
        short_circuit = not res_dns.ok
    else:
        entries.append(Entry(CheckResult(name="dns", ok=False, detail="Skipped due to previous failure", data=None), "skip"))

    bot_id = None
    if not short_circuit:
        res_getme = check_get_me(token)
        entries.append(Entry(res_getme, "pass" if res_getme.ok else "fail"))
        short_circuit = not res_getme.ok
        if res_getme.ok and res_getme.data:
            bot_id = res_getme.data.get("id")
    else:
        entries.append(Entry(CheckResult(name="getMe", ok=False, detail="Skipped due to previous failure", data=None), "skip"))

    run_send = chat_id is not None
    if run_send:
        if not short_circuit and bot_id is not None:
            text = "Telegram Doctor: Test Message"
            res_send = check_send_message(token, chat_id, text, expected_bot_id=bot_id, message_thread_id=message_thread_id)
            entries.append(Entry(res_send, "pass" if res_send.ok else "fail"))
            short_circuit = not res_send.ok
        else:
            entries.append(Entry(CheckResult(name="sendMessage", ok=False, detail="Skipped due to previous failure", data=None), "skip"))

    if wait_reply > 0:
        if not short_circuit and run_send:
            res_updates = check_get_updates(token, wait=wait_reply)
            entries.append(Entry(res_updates, "pass" if res_updates.ok else "fail"))
        else:
            entries.append(Entry(CheckResult(name="getUpdates", ok=False, detail="Skipped due to previous failure or no chat-id provided", data=None), "skip"))

    passed = sum(1 for e in entries if e.status == "pass")
    failed = sum(1 for e in entries if e.status == "fail")
    skipped = sum(1 for e in entries if e.status == "skip")

    results = []
    for e in entries:
        detail = e.result.detail.replace(token, _redact_token(token))
        results.append({
            "name": e.result.name,
            "ok": e.result.ok,
            "status": e.status,
            "detail": detail,
            "data": e.result.data,
        })

    return {
        "results": results,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(HTML.encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path == "/api/check":
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length)
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                self._json({"error": "Invalid JSON"}, 400)
                return

            token = data.get("token", "").strip()
            if not token:
                self._json({"error": "No token provided"}, 400)
                return

            chat_id_raw = data.get("chat_id")
            chat_id = int(chat_id_raw) if chat_id_raw is not None else None

            thread_id_raw = data.get("message_thread_id")
            message_thread_id = int(thread_id_raw) if thread_id_raw is not None else None

            wait_reply = int(data.get("wait_reply", 0))

            try:
                result = _run_checks(token, chat_id, message_thread_id, wait_reply)
                self._json(result, 200)
            except Exception as exc:
                self._json({"error": f"Internal error: {exc}"}, 500)
        else:
            self.send_response(404)
            self.end_headers()

    def _json(self, data: dict, status: int):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


def main():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), Handler)
    print(f"Telegram Doctor Web UI: http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.server_close()


if __name__ == "__main__":
    main()
