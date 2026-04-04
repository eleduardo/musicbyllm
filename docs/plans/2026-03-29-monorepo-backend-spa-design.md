# musicbyllm — Monorepo, Backend & SPA Design

**Date:** 2026-03-29

## Overview

Evolve the repository into a monorepo with three independent components — `pedal`, `backend`, and `spa` — and add a web interface that lets users generate Katana Bass 110 presets via natural language.

---

## Monorepo Structure

```
musicbyllm/
├── pedal/          ← current Python code (src/, tests/, pyproject.toml)
├── backend/        ← Go HTTP API
├── spa/            ← Svelte SPA (independently deployable)
├── messages/       ← MIDI reference data (stays at root)
├── docs/
├── CLAUDE.md
├── README.md
└── Makefile        ← top-level, delegates to each component
```

**What moves into `pedal/`:** `src/`, `tests/`, `pyproject.toml`, `.python-version`, `.venv`, `.pytest_cache`, `features/`, `Makefile` (renamed as pedal-specific).

**What stays at root:** `messages/`, `docs/`, `CLAUDE.md`, `README.md`, top-level `Makefile`.

**Nothing changes inside the pedal code** — all Python import paths, entry points (`katana-bass`, `katana-pedalboard`), and test structure remain identical. Only the directory location changes.

---

## Backend (Go)

**Location:** `backend/`
**Language:** Go, `net/http` stdlib only (no framework)
**Module:** `github.com/eduardosolis/musicbyllm/backend`

### Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/presets` | Accept `{song, artist, bass_type}`, call LLM, store and return preset |
| `GET` | `/current-song` | Pedal polls this; returns current preset JSON |
| `GET` | `/health` | Liveness check |

### JSON Contract

**Request — `POST /presets`:**
```json
{
  "song": "Hysteria",
  "artist": "Muse",
  "bass_type": "active"
}
```

**Response — `POST /presets` and `GET /current-song`:**
```json
{
  "preset": {
    "amp_type": "modern_stack",
    "gain": 72,
    "volume": 80,
    "bass": 60,
    "mid": 50,
    "treble": 65,
    "drive_type": "bass_overdrive",
    "drive_level": 55
  },
  "summary": "Modern Stack with moderate overdrive — tight low-end for Hysteria's aggressive tone"
}
```

### Internal Design

- **`generator` package:** Wraps LLM provider. Builds prompt from `{song, artist, bass_type}`, calls API, parses JSON preset response. Provider is swappable via `LLM_PROVIDER` env var.
- **Storage:** In-memory `current preset` protected by a mutex. Optionally persisted to a JSON file on write so restarts don't lose state.
- **CORS:** Configurable `CORS_ORIGIN` env var for SPA domain.

### Configuration

```
ANTHROPIC_API_KEY=...
LLM_PROVIDER=anthropic        # extensible to openai, etc.
BACKEND_PORT=8080
CORS_ORIGIN=https://your-spa.vercel.app
PRESET_FILE=./current.json    # optional persistence
```

---

## SPA (Svelte)

**Location:** `spa/`
**Stack:** SvelteKit with static adapter, Google Fonts, ~100 lines custom CSS
**Deployment:** Static files (`spa/build/`) — Vercel, Netlify, or any static host

### Configuration

```
PUBLIC_BACKEND_URL=https://your-backend.fly.dev
```

### UI

Single page, single component. Four states: idle → loading → success → error.

```
White page, centered card
  ┌───────────────────────────────┐
  │  musicbyllm                   │  Space Grotesk, bold
  │  Generate your tone           │  Inter, gray subtitle
  │                               │
  │  Song     [_______________]   │
  │  Artist   [_______________]   │
  │  Bass     [_______________]   │
  │                               │
  │       [ Generate Preset ]     │  black button, full-width
  │                               │
  │  ┌─ Result ────────────────┐  │  shown on success
  │  │ Modern Stack · Hysteria │  │
  │  │ Moderate overdrive...   │  │
  │  └─────────────────────────┘  │
  └───────────────────────────────┘
```

**Aesthetic:** White background, black text, high contrast. Space Grotesk for headings, Inter for body. Black CTA button, sharp corners, generous whitespace. No component library.

---

## End-to-End Data Flow

```
┌─────────┐   POST /presets          ┌─────────┐   Anthropic API
│   SPA   │ ──{song,artist,bass}───► │ Backend │ ──────────────────► Claude
│ Svelte  │ ◄── {preset_summary} ─── │  (Go)   │ ◄── preset JSON ───
└─────────┘                          └────┬────┘
                                          │ stores as "current preset"
                                          │
                                     GET /current-song
                                          │
                                     ┌────▼────┐
                                     │  Pedal  │ ── SysEx ──► Katana Bass 110
                                     │ (Pi/CLI)│   (MIDI)
                                     └─────────┘
```

1. User fills form (song, artist, bass type) → hits Generate
2. SPA `POST /presets` → Go backend builds LLM prompt → calls Claude → parses JSON response
3. Backend stores preset, responds with human-readable summary
4. SPA shows summary (amp type, drive, EQ highlights)
5. Pedal in LISTEN mode polls `GET /current-song` → detects change → sends SysEx to amp

---

## Implementation Sessions

### Session 1 — Monorepo Refactor
- Move `src/`, `tests/`, `pyproject.toml`, `.python-version`, `features/` into `pedal/`
- Scaffold empty `backend/` (go.mod + README) and `spa/` (SvelteKit init)
- Update top-level `Makefile`, `CLAUDE.md`, `README.md`
- Verify all pedal tests still pass after the move

### Session 2 — Backend + SPA
Execute sequentially:
1. Define JSON contract (request/response shapes)
2. Build and test Go backend (`/presets`, `/current-song`, LLM integration, storage)
3. Scaffold SvelteKit, wire form to backend contract, apply styling
