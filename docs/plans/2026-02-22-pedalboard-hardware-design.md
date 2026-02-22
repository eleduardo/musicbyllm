# Pedalboard Hardware Design

**Date:** 2026-02-22
**Status:** Approved

---

## Overview

A physical pedalboard unit built around the Raspberry Pi Zero 2W that acts as an intelligent controller for the Boss Katana Bass 110. The unit connects to the amp via USB MIDI (SysEx), displays state on a small OLED, and operates in two modes: manual preset selection and backend-driven "listening" mode where song changes on a remote server are automatically applied to the amp.

---

## Hardware

### Bill of Materials

| Component | Part | Notes |
|---|---|---|
| Compute | Raspberry Pi Zero 2W | Main controller |
| Display | 0.96"–1.3" SSD1306 OLED (128×64, I2C) | Self-illuminating, ~$4 |
| Footswitches | 5× momentary normally-open switches | Standard 16mm stomp switch |
| USB OTG | Micro-USB OTG adapter | Pi USB data port → Katana Bass 110 |
| Power | 5V/2.5A USB power supply | Via Pi PWR IN micro-USB |
| Enclosure | Aluminum stomp box (Hammond 1590XX or similar) | 5 switch holes + OLED cutout |

### Wiring

```
Pi Zero 2W GPIO
│
├── GPIO 2 (SDA) ──── OLED SDA
├── GPIO 3 (SCL) ──── OLED SCL
├── 3.3V ──────────── OLED VCC
├── GND ───────────── OLED GND
│
├── GPIO 17 ── [MODE switch]    ── GND
├── GPIO 27 ── [BANK UP]        ── GND
├── GPIO 22 ── [BANK DOWN]      ── GND
├── GPIO 10 ── [PRESET UP]      ── GND
└── GPIO  9 ── [PRESET DOWN]    ── GND

PWR IN (micro-USB) ── 5V power supply
USB (micro-USB OTG) ── Katana Bass 110 USB
```

All switches use internal Pi pull-ups (switch shorts pin to GND when pressed). No external resistors required.

---

## Preset Layout

- **10 banks × 5 slots = 50 total preset slots**
- Each slot stores one song (name + full `KatanaPreset` configuration)
- Slots are addressed as `B01·1` through `B10·5`
- Empty slots display `"Empty"` and do not change the amp state when selected

---

## UX State Machine

The pedalboard operates in one of two modes. **MODE button short press (<1s)** toggles between them.

### PRESET Mode (default on power-on)

```
Display:
┌────────────────────────────┐
│ Sweet Child O'Mine         │
│                            │
│                            │
│ PRESET          B02·3      │
└────────────────────────────┘
```

| Button | Action |
|---|---|
| BANK UP | Advance to next bank (B1→B10, wraps) |
| BANK DOWN | Go to previous bank (B10→B1, wraps) |
| PRESET UP | Advance one slot across all 50 (B10·5 wraps to B1·1), immediately applies preset to amp |
| PRESET DOWN | Reverse step across all 50 slots, immediately applies preset to amp |
| MODE short press | Enter LISTEN mode |
| MODE long press | No action |

Any navigation in PRESET mode immediately sends SysEx to the Katana for the selected slot. Empty slots leave the amp unchanged.

### LISTEN Mode

```
Display:
┌────────────────────────────┐
│ Interstate Song            │
│                            │
│                            │
│ LISTEN          B02·3      │
└────────────────────────────┘
```

The pedalboard polls the backend every **5 seconds** for the currently active song. When the song changes, the amp is automatically configured. The bank/slot indicator shows the **save cursor** — an independent pointer used to choose where to save the current backend song.

| Button | Action |
|---|---|
| BANK UP | Move save cursor to next bank |
| BANK DOWN | Move save cursor to previous bank |
| PRESET UP | Move save cursor forward one slot |
| PRESET DOWN | Move save cursor backward one slot |
| MODE short press | Return to PRESET mode; amp plays whatever the cursor slot contains |
| MODE long press (>1s) | Save current backend song into the cursor slot; display confirms `"Saved to B02·3"` |

---

## Software Architecture

The daemon runs as a single Python process on Raspberry Pi OS Lite with three concurrent threads communicating through the central state machine.

```
┌───────────────────────────────────────────────┐
│               pedalboard daemon               │
│                                               │
│  ┌─────────────┐   ┌──────────────────────┐  │
│  │ GPIO thread  │   │   Backend poller     │  │
│  │             │   │   (LISTEN mode only) │  │
│  │ Debounce +  │   │   HTTP GET /current  │  │
│  │ hold detect │   │   every ~5s          │  │
│  │ → events    │   │   → SongChangedEvent │  │
│  └──────┬──────┘   └──────────┬───────────┘  │
│         │                     │               │
│         ▼                     ▼               │
│  ┌──────────────────────────────────────────┐ │
│  │            State machine                 │ │
│  │  (mode, cursor bank/slot, current slot)  │ │
│  └────────────┬──────────────┬──────────────┘ │
│               │              │                │
│               ▼              ▼                │
│      ┌──────────────┐  ┌──────────────┐       │
│      │  MIDI sender │  │ OLED renderer│       │
│      │  (rtmidi)    │  │ (luma.oled)  │       │
│      └──────────────┘  └──────────────┘       │
└───────────────────────────────────────────────┘
```

### Modules

| Module | Responsibility |
|---|---|
| `gpio.py` | RPi.GPIO setup, 50ms debounce, hold timer (>1s = long press), emits `ButtonEvent` |
| `state.py` | `PedalboardState` dataclass + transition logic. Pure, no I/O |
| `storage.py` | Read/write 50-slot preset store to `~/.katana/presets.json` with atomic writes |
| `backend.py` | HTTP polling of `/current-song`; emits `SongChangedEvent`; exponential backoff on failure |
| `display.py` | Renders state to OLED via `luma.oled`; song name zone + status bar zone |
| `daemon.py` | Main entry point, wires threads, runs event loop |

---

## Data Model

### Local Preset Store — `~/.katana/presets.json`

```json
{
  "version": 1,
  "slots": {
    "B01·1": {
      "song_name": "Sweet Child O'Mine",
      "preset": { "...KatanaPreset fields..." }
    },
    "B01·2": null,
    "B10·5": null
  }
}
```

- `null` = empty slot
- Writes are atomic: write to `.tmp` then rename to protect against power-loss corruption
- `KatanaPreset` uses existing `to_json()` / `from_json()` serialization

### Backend API Contract

```
GET /current-song
→ 200 { "song_name": "Sweet Child O'Mine", "preset": { ...KatanaPreset... } }
→ 200 { "song_name": null }   # no song active
```

The backend API is out of scope for this repository. The daemon only consumes it.

---

## Error Handling

| Scenario | Behavior |
|---|---|
| Katana not connected at startup | Retry every 10s; display `"No Amp"` |
| Katana disconnects mid-session | Detect rtmidi failure, show `"No Amp"`, retry |
| Wi-Fi / backend unreachable | Show offline indicator (`✗`), keep current amp state, retry with backoff (up to ~60s) |
| Empty slot selected in PRESET mode | Display `"Empty"`, no amp change |
| Corrupted `presets.json` | Log error, start with empty store |
| Long press save to occupied slot | Overwrite silently |

---

## Testing Strategy

- **Unit tests** (desktop, no hardware): `state.py` transition logic, `storage.py` read/write, `backend.py` response parsing — extends existing `pytest` suite
- **Integration tests** (Pi hardware): GPIO events → state transitions → OLED and MIDI output, verified manually
- **System test script**: Mocks the backend with a local HTTP server, exercises all 50 slots, both modes, and edge cases (empty slots, Wi-Fi drop)
