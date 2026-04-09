# musicbyllm

LLM-based utilities to configure the Boss Katana Bass 110 amp via MIDI. You describe a song and artist, and the system generates a bass tone preset and programs the amplifier over USB.

## How it works

1. **SPA** — A web form where you enter a song, artist, and bass type.
2. **Backend** — A Go API that takes the request, calls Claude to generate a Katana Bass 110 preset (amp model, drive, EQ, effects), stores it, and exposes it at `GET /current-song`.
3. **Pedal** — A Python package that reads the preset from the backend and sends it to the amp via MIDI SysEx over USB. On a Raspberry Pi Zero 2W, a daemon drives a physical pedalboard with an OLED display and footswitches for navigating and saving presets.

```
[Browser SPA] → POST /presets → [Go Backend + Claude API]
                                        ↓ GET /current-song
                               [Raspberry Pi pedalboard daemon]
                                        ↓ USB MIDI SysEx
                               [Boss Katana Bass 110]
```

## Repository layout

| Directory | Description |
|-----------|-------------|
| `pedal/`  | Python package — Katana Bass 110 CLI and Raspberry Pi pedalboard daemon |
| `backend/`| Go HTTP API — LLM-driven preset generation via Claude |
| `spa/`    | Svelte SPA — web form for generating presets |
| `messages/` | Reverse-engineered MIDI SysEx definitions for the Katana Bass 110 |
| `docs/plans/` | Design documents and implementation plans |

---

## Local setup

Each component runs independently. For the full local loop you need all three running at the same time.

### Prerequisites

| Tool | Version |
|------|---------|
| Python | >= 3.9 |
| Go | >= 1.21 |
| Node.js / pnpm | Node 18+, pnpm 8+ |

You also need an **Anthropic API key** for the backend to call Claude.

---

### 1. Backend (Go API)

```bash
cd backend
export ANTHROPIC_API_KEY=sk-ant-...   # required for preset generation
go run ./...
```

The server starts on `http://localhost:8080`.

Environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | — | Required. Anthropic API key |
| `BACKEND_PORT` | `8080` | Port to listen on |
| `CORS_ORIGIN` | `*` | Allowed CORS origin |
| `PRESET_FILE` | _(none)_ | Path to persist the current preset as JSON |

See [`backend/README.md`](backend/README.md) for full details.

---

### 2. SPA (Svelte web form)

```bash
cd spa
pnpm install
pnpm dev
```

The dev server starts on `http://localhost:5173`. It proxies API calls to the backend at `http://localhost:8080` (see `vite.config.ts`).

See [`spa/README.md`](spa/README.md) for full details.

---

### 3. Pedal (Python CLI / pedalboard daemon)

#### macOS

```bash
cd pedal
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

#### Raspberry Pi / Linux

```bash
sudo apt-get update && sudo apt-get install libasound2-dev
cd pedal
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,pedalboard]"
sudo usermod -aG audio "$USER"   # USB MIDI without root; log out and back in
```

**CLI usage:**

```bash
# List available MIDI output ports
katana-bass ports

# Show connected Katana device info
katana-bass connect_details

# Send a preset JSON file to the amp
katana-bass send preset.json

# Factory reset the amp
katana-bass reset
```

See [`pedal/README.md`](pedal/README.md) for the full CLI reference, pedalboard daemon setup, and GPIO wiring.

---

## Running tests

```bash
# All components from the repo root
make pedal-test
make backend-test

# Or per-component
cd pedal && make test
cd backend && go test ./...
```

---

## Deployment — Raspberry Pi pedalboard

See [`pedal/README.md`](pedal/README.md) for:
- Hardware bill of materials and GPIO wiring
- Installation on Raspberry Pi OS
- `systemd` service for auto-start on boot
- Preset bank layout and footswitch mode reference
