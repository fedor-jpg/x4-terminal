#!/usr/bin/env python3
"""X4 News Collector — daily AI/tech digest"""

import json
import os
import subprocess
import tempfile
import urllib.request
from datetime import datetime
from pathlib import Path

CLAUDE_PATH = os.environ.get("CLAUDE_PATH", "/opt/homebrew/bin/claude")
X4_IP = os.environ.get("X4_IP", "crosspoint.local")
TG_TOKEN = os.environ.get("TG_BOT_TOKEN", "")
TG_CHAT_ID = os.environ.get("TG_CHAT_ID", "")
OC = Path(os.environ.get("CLAUDE_WORKSPACE", str(Path.home())))

# Customize: add your Telegram channels, competitors, industry keywords
TG_CHANNELS = os.environ.get("NEWS_TG_CHANNELS", "").split(",")  # comma-separated
COMPETITORS = os.environ.get("NEWS_COMPETITORS", "")  # e.g. "Intercom OR Drift OR Zendesk"
INDUSTRY = os.environ.get("NEWS_INDUSTRY", "AI SaaS")


def x4_alive():
    try:
        req = urllib.request.Request(f"http://{X4_IP}:80/api/status",
            headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status == 200
    except Exception:
        return False


def x4_upload_txt(content, remote_path, filename):
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write(content)
        tmp = f.name
    try:
        subprocess.run(["curl", "-s", "-X", "POST", f"http://{X4_IP}:80/upload",
            "-F", f"file=@{tmp};filename={filename}",
            "-F", f"path={remote_path}"], timeout=30, capture_output=True)
    except Exception:
        pass
    finally:
        os.unlink(tmp)


def x4_open_reader(text):
    data = json.dumps({"text": text[:15000]}).encode("utf-8")
    req = urllib.request.Request(f"http://{X4_IP}:80/api/display",
        data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status == 200
    except Exception:
        return False


def send_telegram(text):
    if not TG_TOKEN or not TG_CHAT_ID:
        return
    for i in range(0, len(text), 4000):
        data = json.dumps({"chat_id": TG_CHAT_ID, "text": text[i:i+4000]}).encode("utf-8")
        req = urllib.request.Request(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
            data=data, headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=10)
        except Exception:
            pass


def main():
    today = datetime.now()
    date_str = today.strftime("%A, %B %d, %Y")
    file_date = today.strftime("%Y-%m-%d")

    # Build channel fetch instructions
    channel_instructions = ""
    for ch in TG_CHANNELS:
        ch = ch.strip()
        if ch:
            channel_instructions += f"- WebFetch https://t.me/s/{ch} (last 5-10 posts)\n"

    competitor_line = ""
    if COMPETITORS:
        competitor_line = f'5. WebSearch "{COMPETITORS} news 2026"\n'

    prompt = f"""You are a news editor compiling a daily {INDUSTRY} digest.
Today is {date_str}.

Use WebSearch and WebFetch to gather real news.

STEPS:
{channel_instructions}
1. WebSearch "{INDUSTRY} news today {date_str}"
2. WebSearch "AI funding startup news {date_str}"
3. Check TechCrunch, Hacker News, Reddit r/artificial
{competitor_line}

FORMAT (plain text, no markdown, no emoji):

{INDUSTRY.upper()} DAILY
{date_str}
==========================================

TOP STORIES (3-4 items)
[HEADLINE IN CAPS]
[2-3 sentences. Facts, names, numbers. Source.]

---

WORTH WATCHING
* headline -- one sentence
* headline -- one sentence
* headline -- one sentence

==========================================

RULES:
- Only real news from sources you actually read. Never fabricate.
- Names, numbers, dates. No filler.
- Under 500 words.
"""

    try:
        r = subprocess.run(
            [CLAUDE_PATH, "-p", "--permission-mode", "bypassPermissions"],
            input=prompt,
            capture_output=True, text=True, timeout=300,
            cwd=str(OC),
            env={**os.environ, "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"},
        )
        digest = r.stdout.strip() if r.returncode == 0 else None
        if r.returncode != 0:
            print(f"Claude error: {r.stderr[:200]}")
    except Exception as e:
        print(f"Error: {e}")
        digest = None

    if not digest or len(digest) < 200:
        print("FAILED to generate digest")
        return False

    print(digest)
    send_telegram(f"[X4 News {file_date}]\n\n{digest}")

    if x4_alive():
        x4_upload_txt(digest, "/News", f"news-{file_date}.txt")
        x4_open_reader(digest)
        print(f"\nDelivered: /News/news-{file_date}.txt")
        return True
    else:
        print("\nX4 offline — Telegram only")
        return False


if __name__ == "__main__":
    main()
