# musicbyllm

LLM-based utilities to configure the Boss Katana Bass 110 amp via MIDI SysEx over USB.

## Repository layout

| Directory | Description |
|-----------|-------------|
| `pedal/`  | Python package — Katana Bass 110 CLI and Raspberry Pi pedalboard |
| `backend/`| Go HTTP API — LLM-driven preset generation |
| `spa/`    | Svelte SPA — web interface for generating presets |
| `messages/` | Reverse-engineered MIDI SysEx definitions |

## Requirements

- Python >= 3.9
- Boss Katana Bass 110 connected via USB

## Installation

### macOS

```bash
cd pedal
python3 -m venv .venv
source .venv/bin/activate
pip install .
```

### Raspberry Pi / Linux

Install the ALSA development headers (required to build `python-rtmidi`):

```bash
sudo apt-get update
sudo apt-get install libasound2-dev
```

Then create a venv and install:

```bash
cd pedal
python3 -m venv .venv
source .venv/bin/activate
pip install .
```

To access USB MIDI devices without root, add your user to the `audio` group:

```bash
sudo usermod -aG audio "$USER"
```

Log out and back in for the group change to take effect.

## Usage

```bash
# List available MIDI output ports
katana-bass ports

# Show connected Katana device and port info
katana-bass connect_details

# Send a factory reset to the amp
katana-bass reset

# Send a preset JSON file to the amp
katana-bass send preset.json
```

The `reset` and `send` commands auto-detect the Katana port. Use `--port` to specify a port name manually.

## Development

```bash
cd pedal
pip install -e ".[dev,pedalboard]"
make test
```

---

## Pedalboard (Raspberry Pi Zero 2W)

The `katana-pedalboard` daemon turns a Raspberry Pi Zero 2W into a dedicated
floor controller for the Katana Bass 110. It drives a 128×64 OLED display and
5 footswitches, and optionally syncs presets from a backend server.

### Hardware

| Component | Part |
|---|---|
| Compute | Raspberry Pi Zero 2W |
| Display | SSD1306 128×64 OLED (I2C) |
| Footswitches | 5× momentary normally-open switches |
| USB | Micro-USB OTG adapter (Pi USB → Katana) |
| Power | 5V/2.5A USB supply via Pi PWR IN |

**GPIO wiring (BCM numbering):**

```
GPIO 2 (SDA) → OLED SDA          GPIO 17 → MODE switch → GND
GPIO 3 (SCL) → OLED SCL          GPIO 27 → BANK UP    → GND
3.3V         → OLED VCC           GPIO 22 → BANK DOWN  → GND
GND          → OLED GND           GPIO 10 → PRESET UP  → GND
                                  GPIO  9 → PRESET DOWN → GND
```

All switches use the Pi's internal pull-ups (no external resistors needed).
See `docs/plans/2026-02-22-pedalboard-hardware-design.md` for the full schematic.

### Installation on the Pi

```bash
sudo apt-get update
sudo apt-get install libasound2-dev i2c-tools

# Enable I2C in raspi-config → Interface Options → I2C

cd pedal
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[pedalboard]"
pip install RPi.GPIO        # not on PyPI for non-Pi platforms
sudo usermod -aG audio "$USER"
```

Log out and back in after the group change.

### Running

```bash
katana-pedalboard --backend http://<server>:8000
```

Options:

| Flag | Default | Description |
|---|---|---|
| `--backend URL` | `http://localhost:8000` | Backend server base URL |
| `--store PATH` | `~/.katana/presets.json` | Local preset store location |

Press **Ctrl-C** to stop.

### Preset layout

The pedal stores 50 slots arranged as **10 banks × 5 slots** (B01·1 – B10·5).
Each slot holds one song name and its full amp configuration.

### Modes

**PRESET mode** (default on power-on)

| Button | Action |
|---|---|
| BANK UP / DOWN | Page through banks 1–10 (position kept) |
| PRESET UP / DOWN | Step through all 50 slots sequentially, wrapping |
| MODE (short press) | Enter LISTEN mode |

Navigating to a slot immediately applies its preset to the amp.
Empty slots leave the amp unchanged.

**LISTEN mode** (activated by short-pressing MODE)

| Button | Action |
|---|---|
| BANK UP / DOWN | Move save cursor (no amp change) |
| PRESET UP / DOWN | Move save cursor (no amp change) |
| MODE (short press) | Return to PRESET mode; apply cursor slot |
| MODE (hold ≥ 1 s) | Save current backend song to cursor slot |

The pedal polls the backend every 5 seconds. When the active song changes,
the amp is configured automatically. The bank/slot indicator shows the
**save cursor** — navigate it to choose where to save the current song.

### Auto-start on boot

```bash
# /etc/systemd/system/katana-pedalboard.service
[Unit]
Description=Katana Bass pedalboard daemon
After=network.target

[Service]
ExecStart=/home/pi/musicbyllm/pedal/.venv/bin/katana-pedalboard --backend http://<server>:8000
WorkingDirectory=/home/pi/musicbyllm/pedal
Restart=on-failure
User=pi

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable katana-pedalboard
sudo systemctl start katana-pedalboard
```
