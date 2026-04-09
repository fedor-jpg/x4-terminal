#!/usr/bin/env python3
"""THE DAILY BRIEF — personal morning broadsheet on e-ink"""

import json
import os
import subprocess
import urllib.request
import urllib.parse
from datetime import datetime
from pathlib import Path

CLAUDE_PATH = "/opt/homebrew/bin/claude"
X4_IP = os.environ.get("X4_IP", "crosspoint.local")
TG_TOKEN = os.environ.get("TG_BOT_TOKEN", "")
TG_CHAT_ID = os.environ.get("TG_CHAT_ID", "")
WHOOP_TOKENS_FILE = Path(os.environ.get("WHOOP_TOKENS_FILE", str(Path.home() / ".whoop-tokens.json")))
WHOOP_CLIENT_ID = os.environ.get("WHOOP_CLIENT_ID", "")
WHOOP_CLIENT_SECRET = os.environ.get("WHOOP_CLIENT_SECRET", "")
OC = Path(os.environ.get("CLAUDE_WORKSPACE", str(Path.home())))
PROMPT_FILE = Path.home() / "claude-x4/paper-prompt.txt"


def refresh_whoop_token():
    tokens = json.loads(WHOOP_TOKENS_FILE.read_text())
    data = urllib.parse.urlencode({
        "grant_type": "refresh_token",
        "refresh_token": tokens["refresh_token"],
        "client_id": WHOOP_CLIENT_ID,
        "client_secret": WHOOP_CLIENT_SECRET,
    }).encode()
    req = urllib.request.Request(
        "https://api.prod.whoop.com/oauth/oauth2/token",
        data=data, headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            new_tokens = json.loads(r.read())
        new_tokens["last_refreshed"] = datetime.utcnow().isoformat() + "Z"
        WHOOP_TOKENS_FILE.write_text(json.dumps(new_tokens, indent=2))
        return new_tokens["access_token"]
    except Exception as e:
        print(f"Token refresh failed: {e}")
        return None


def whoop_api(endpoint):
    tokens = json.loads(WHOOP_TOKENS_FILE.read_text())
    headers = {"Authorization": "Bearer " + tokens["access_token"], "User-Agent": "Mozilla/5.0"}
    req = urllib.request.Request(
        "https://api.prod.whoop.com/developer/v1/" + endpoint, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            new_token = refresh_whoop_token()
            if new_token:
                headers = {"Authorization": "Bearer " + new_token, "User-Agent": "Mozilla/5.0"}
                req = urllib.request.Request(
                    "https://api.prod.whoop.com/developer/v1/" + endpoint, headers=headers)
                with urllib.request.urlopen(req, timeout=10) as r:
                    return json.loads(r.read())
        raise


def get_whoop():
    try:
        cycles = whoop_api("cycle?limit=2")["records"]
        today = cycles[0]["score"]
        parts = [
            f"Strain {today.get('strain', 0):.1f}",
            f"Avg HR {today.get('average_heart_rate', 0)}bpm",
            f"Max HR {today.get('max_heart_rate', 0)}bpm",
            f"Burn {round(today.get('kilojoule', 0) / 4.184)}kcal",
        ]
        if len(cycles) > 1:
            y = cycles[1]["score"]
            parts.append(f"Yesterday strain {y.get('strain', 0):.1f}")
        return " | ".join(parts)
    except Exception as e:
        return f"WHOOP bureau offline ({e})"


def main():
    today = datetime.now().strftime("%A, %B %d, %Y")
    whoop = get_whoop()
    prompt = PROMPT_FILE.read_text().replace("{date}", today).replace("{whoop_data}", whoop)

    try:
        r = subprocess.run(
            [CLAUDE_PATH, "-p", "--permission-mode", "bypassPermissions"],
            input=prompt,
            capture_output=True, text=True, timeout=180,
            cwd=str(OC),
            env={**os.environ, "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"},
        )
        paper = r.stdout.strip() if r.returncode == 0 else "PRESS STOPPED."
    except Exception:
        paper = "PRESS STOPPED."

    # Push to X4
    data = json.dumps({"text": paper}).encode("utf-8")
    req = urllib.request.Request(
        f"http://{X4_IP}:80/api/display",
        data=data, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=10)
    except Exception:
        pass

    # Telegram
    tg = json.dumps({"chat_id": TG_CHAT_ID, "text": paper}).encode("utf-8")
    req2 = urllib.request.Request(
        f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
        data=tg, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req2, timeout=10)
    except Exception:
        pass

    print(paper)


if __name__ == "__main__":
    main()
