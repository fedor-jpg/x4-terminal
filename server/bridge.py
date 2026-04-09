#!/usr/bin/env python3
"""Claude X4 Bridge — AI terminal + Telegram mirror + X4 display"""

import os
import subprocess
import json
import logging
import urllib.request
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

X4_IP = os.environ.get("X4_IP", "crosspoint.local")
SERVER_PORT = int(os.environ.get("PORT", "7777"))
CLAUDE_PATH = "/opt/homebrew/bin/claude"
API_KEY = os.environ.get("X4_API_KEY", "changeme")

# Telegram (mirror conversation)
TG_TOKEN = os.environ.get("TG_BOT_TOKEN", "")
TG_CHAT_ID = os.environ.get("TG_CHAT_ID", "")

# Claude workspace context
OC = Path(os.environ.get("CLAUDE_WORKSPACE", str(Path.home())))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("x4")

history = []


def load_context():
    parts = []
    for f in ["SOUL.md", "USER.md", "learnings/corrections.md", "learnings/insights.md"]:
        p = OC / f
        if p.exists():
            parts.append(p.read_text(encoding="utf-8"))
    return "\n\n".join(parts)


def build_prompt(question):
    ctx = load_context()
    lines = [ctx] if ctx else []
    lines.append("\n--- E-ink Terminal ---")
    lines.append("Keep answers concise, 3-5 paragraphs. No emoji, no markdown. Plain text.")
    lines.append("Under 500 words. Match the language of the question.")
    if history:
        lines.append("\n--- Recent ---")
        for h in history[-5:]:
            lines.append("Q: " + h["q"][:100])
            lines.append("A: " + h["a"][:150] + "...")
    lines.append("\nQuestion: " + question)
    return "\n".join(lines)


def ask_claude(question):
    prompt = build_prompt(question)
    try:
        r = subprocess.run(
            [CLAUDE_PATH, "-p", "--continue", "--permission-mode", "bypassPermissions", prompt], cwd=os.environ.get("CLAUDE_WORKSPACE", str(Path.home())),
            capture_output=True, text=True, timeout=120,
            env={**os.environ, "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"},
        )
        if r.returncode != 0:
            return "Error: Claude code " + str(r.returncode)
        answer = r.stdout.strip()
        history.append({"q": question, "a": answer})
        if len(history) > 10:
            history.pop(0)
        return answer
    except subprocess.TimeoutExpired:
        return "Error: timeout"
    except FileNotFoundError:
        return "Error: claude not found"


def push_to_x4(text):
    data = json.dumps({"text": text}).encode("utf-8")
    req = urllib.request.Request(
        "http://{}:80/api/display".format(X4_IP),
        data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except Exception as e:
        log.error("X4: %s", e)
        return False


def send_telegram(text):
    data = json.dumps({
        "chat_id": TG_CHAT_ID,
        "text": text,
        "parse_mode": "HTML"
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.telegram.org/bot{}/sendMessage".format(TG_TOKEN),
        data=data, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=10)
    except Exception as e:
        log.error("TG: %s", e)


class Handler(BaseHTTPRequestHandler):
    def check_auth(self):
        if self.headers.get("Authorization", "") != "Bearer " + API_KEY:
            self.send_json(401, {"error": "unauthorized"})
            return False
        return True

    def do_POST(self):
        if not self.check_auth():
            return
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode("utf-8") if length else ""
        try:
            data = json.loads(body) if body else {}
        except json.JSONDecodeError:
            return self.send_json(400, {"error": "bad json"})

        if self.path == "/ask":
            q = data.get("question", "").strip()
            if not q:
                return self.send_json(400, {"error": "empty"})
            log.info("Q: %s", q[:80])

            answer = ask_claude(q)
            log.info("A: %s...", answer[:80])

            sent = push_to_x4(answer)

            # Mirror to Telegram
            send_telegram("<b>[X4]</b> " + q + "\n\n" + answer)

            self.send_json(200, {
                "status": "sent" if sent else "x4_unreachable",
                "answer": answer
            })

        elif self.path == "/display":
            text = data.get("text", "").strip()
            if not text:
                return self.send_json(400, {"error": "empty"})
            sent = push_to_x4(text)
            self.send_json(200, {"status": "sent" if sent else "x4_unreachable"})

        elif self.path == "/reset":
            history.clear()
            self.send_json(200, {"status": "cleared"})
        else:
            self.send_json(404, {"error": "not found"})

    def do_GET(self):
        if self.path == "/health":
            self.send_json(200, {"status": "ok", "x4": X4_IP, "history": len(history)})
        else:
            self.send_json(404, {"error": "not found"})

    def send_json(self, code, obj):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(obj).encode("utf-8"))

    def log_message(self, *a):
        pass


class S(HTTPServer):
    allow_reuse_address = True


if __name__ == "__main__":
    log.info("Context: %d chars", len(load_context()))
    s = S((os.environ.get("BIND_IP", "127.0.0.1"), SERVER_PORT), Handler)
    log.info("X4 Bridge on :%d → %s + Telegram mirror", SERVER_PORT, X4_IP)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        s.server_close()
