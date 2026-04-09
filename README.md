# X4 Terminal

Turn a $69 Xteink X4 e-ink reader into a Claude AI terminal, personal newspaper, and deep reading device.

No API costs. No cloud. No subscriptions. Just an e-ink screen that does useful things.

## What it does

**Claude Terminal** -- Ask questions by voice from iPhone, answers appear on e-ink. Full conversation with memory. Powered by Claude Code CLI on a Mac Mini.

**Morning Paper** -- Daily personal newspaper at 6am: AI/SaaS news, WHOOP health data, moon phase, quote of the day. Delivered to your e-ink screen.

**Book Reader** -- Upload EPUBs over WiFi, read on e-ink. Calibre integration for format conversion. Remote book loading from command line.

**Anti-phone** -- E-ink has no notifications, no scroll, no blue light. When you reach for your phone, reach for this instead.

## Architecture

```
iPhone (voice) --> Mac Mini (Claude Code CLI) --> X4 (e-ink display)
                         |
                    Telegram (mirror)
```

- iPhone Shortcut: Action Button -> dictate -> HTTP POST to Mac Mini
- Mac Mini bridge server: receives question, runs Claude Code CLI, pushes answer to X4
- X4 firmware: modified CrossPoint Reader with /api/display endpoint
- All communication over local WiFi (Tailscale for remote access)

## Hardware

- **Xteink X4** ($69) -- 4.3" e-ink, ESP32-C3, WiFi, microSD, 650mAh
- **Mac Mini** (or any always-on Mac) -- runs Claude Code CLI 24/7
- **iPhone** with Action Button -- voice input via Shortcuts
- **MagSafe ring** (optional) -- stick X4 to back of iPhone

## Setup

### 1. Flash X4 with modified CrossPoint

```bash
cd crosspoint-reader
git submodule update --init --recursive
pip3 install platformio
pio run                          # build
pio run -t upload                # flash via USB-C
```

The firmware adds:
- Background WiFi (auto-connects on boot, reconnects on drop)
- `/api/display` endpoint (POST text -> saves as .txt, opens in reader with pagination)
- `/api/status` endpoint (check if X4 is alive)
- Battery-optimized (WiFi modem sleep, no WebSocket in background mode)

### 2. Connect X4 to WiFi

On X4: Menu -> File Transfer -> Join Network -> select your WiFi.
X4 remembers the network and auto-connects on every boot.

### 3. Set up Mac Mini bridge server

```bash
# Install dependencies (none beyond Python stdlib)
cp server/bridge.py ~/claude-x4/

# Configure
export X4_IP="192.168.1.xxx"          # your X4's IP
export X4_API_KEY=$(openssl rand -hex 16)  # generate a key
export TG_BOT_TOKEN="xxx"              # optional: Telegram mirror
export TG_CHAT_ID="xxx"                # optional: your chat ID

# Run
python3 ~/claude-x4/bridge.py

# Or install as LaunchAgent (auto-start, auto-restart)
cp launchagents/com.claude.x4.plist ~/Library/LaunchAgents/
# Edit paths and env vars in the plist
launchctl load ~/Library/LaunchAgents/com.claude.x4.plist
```

### 4. iPhone Shortcut

Create "Ask Claude" shortcut:
1. **Dictate Text** (language: your language, stop: On Tap)
2. **Get Contents of URL**: `http://MAC_MINI_TAILSCALE_IP:7777/ask`
   - Method: POST
   - Headers: `Authorization: Bearer YOUR_API_KEY`, `Content-Type: application/json`
   - Body: JSON, key `question`, value: Dictated Text
3. **Vibrate Device**
4. Assign to Action Button

### 5. Morning Paper (optional)

```bash
cp scripts/morning-paper.py ~/claude-x4/
cp scripts/paper-prompt.txt ~/claude-x4/
# Configure WHOOP credentials if you have one
cp launchagents/com.claude.x4.morning-paper.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.claude.x4.morning-paper.plist
```

### 6. News Digest (optional)

```bash
cp scripts/news-collector.py ~/claude-x4/
# Edit Telegram channels in the script
cp launchagents/com.claude.x4.news.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.claude.x4.news.plist
```

### 7. Books

```bash
# Upload a book
./scripts/upload-book.sh ~/Books/book.epub

# Convert and upload (Kindle, FB2, PDF, etc)
brew install --cask calibre
./scripts/convert-book.sh ~/Downloads/book.azw3

# Or just curl
curl -X POST http://X4_IP/upload -F "file=@book.epub" -F "path=/"
```

## API Reference

### X4 Endpoints (on the device)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/display` | POST | Send text to display. `{"text": "..."}` Saves as .txt and opens in reader. |
| `/api/status` | GET | Device status (version, IP, battery, uptime) |
| `/upload` | POST | Upload file (multipart form) |
| `/api/files` | GET | List files on SD card |

### Bridge Server Endpoints (on Mac Mini)

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/ask` | POST | Bearer token | Send question to Claude, push answer to X4 |
| `/display` | POST | Bearer token | Push raw text to X4 |
| `/reset` | POST | Bearer token | Clear conversation history |
| `/health` | GET | None | Server status |

## Firmware Changes

Modified files in CrossPoint Reader fork:

- `src/network/CrossPointWebServer.cpp` -- added `/api/display` endpoint
- `src/network/CrossPointWebServer.h` -- background mode flag
- `src/network/BackgroundWifi.h` -- header for WiFi functions
- `src/main.cpp` -- background WiFi on boot, auto-reconnect
- `src/activities/network/CrossPointWebServerActivity.cpp` -- WiFi handoff

Key design decisions:
- WiFi modem sleep enabled in background (battery vs latency tradeoff)
- WebSocket server disabled in background mode (saves RAM + sockets)
- Text saved as .txt and opened via TxtReaderActivity for full pagination
- Non-blocking WiFi connection (doesn't delay boot)

## Limitations

- X4 only works on WiFi (no cellular). At home: WiFi. Outside: iPhone hotspot.
- Claude responses limited to ~15KB per display (firmware limit 64KB, but larger texts need pagination)
- E-ink refresh takes 1-2 seconds
- Battery ~2 days with background WiFi (vs 14 days stock CrossPoint)
- Bridge server needs Mac Mini always on

## License

- Firmware fork: MIT (same as CrossPoint Reader)
- Server scripts: MIT
