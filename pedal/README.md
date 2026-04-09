# pedal

Python package for the Boss Katana Bass 110. Provides a CLI to send presets and MIDI commands over USB, and a Raspberry Pi pedalboard daemon that drives a physical floor controller.

## Local setup

### macOS

```bash
cd pedal
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### Raspberry Pi / Linux

Install the ALSA development headers first (required to build `python-rtmidi`):

```bash
sudo apt-get update && sudo apt-get install libasound2-dev
```

Then:

```bash
cd pedal
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,pedalboard]"
pip install RPi.GPIO          # not available on non-Pi platforms
sudo usermod -aG audio "$USER"  # USB MIDI without root
```

Log out and back in after the group change.

## CLI reference

```bash
# List available MIDI output ports
katana-bass ports

# Show connected Katana device and port info
katana-bass connect_details

# Send a preset JSON file to the amp
katana-bass send preset.json

# Factory reset the amp
katana-bass reset
```

The `reset` and `send` commands auto-detect the Katana port. Use `--port` to specify manually.

## Tests

```bash
make test
# or with coverage
make test-cov
```

---

## Pedalboard daemon (Raspberry Pi Zero 2W)

`katana-pedalboard` is a daemon that turns a Raspberry Pi Zero 2W into a dedicated floor controller. It drives a 128×64 OLED display and 5 footswitches, and polls the backend for new presets.

### Hardware

| Component | Part |
|-----------|------|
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
sudo apt-get update && sudo apt-get install libasound2-dev i2c-tools

# Enable I2C: raspi-config → Interface Options → I2C

cd pedal
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[pedalboard]"
pip install RPi.GPIO
sudo usermod -aG audio "$USER"
```

### Running

```bash
katana-pedalboard --backend http://<server>:8080
```

| Flag | Default | Description |
|------|---------|-------------|
| `--backend URL` | `http://localhost:8080` | Backend server base URL |
| `--store PATH` | `~/.katana/presets.json` | Local preset store path |

### Preset layout

50 slots arranged as **10 banks × 5 slots** (B01·1 – B10·5). Each slot holds one song name and its full amp configuration.

### Footswitch modes

**PRESET mode** (default on power-on)

| Button | Action |
|--------|--------|
| BANK UP / DOWN | Page through banks 1–10 |
| PRESET UP / DOWN | Step through all 50 slots sequentially |
| MODE (short press) | Enter LISTEN mode |

Navigating to a slot immediately applies its preset to the amp.

**LISTEN mode** (activated by short-pressing MODE)

| Button | Action |
|--------|--------|
| BANK UP / DOWN | Move save cursor (no amp change) |
| PRESET UP / DOWN | Move save cursor (no amp change) |
| MODE (short press) | Return to PRESET mode; apply cursor slot |
| MODE (hold ≥ 1 s) | Save current backend song to cursor slot |

The pedal polls the backend every 5 seconds. When the active song changes, the amp is configured automatically.

### Auto-start on boot

Create `/etc/systemd/system/katana-pedalboard.service`:

```ini
[Unit]
Description=Katana Bass pedalboard daemon
After=network.target

[Service]
ExecStart=/home/pi/musicbyllm/pedal/.venv/bin/katana-pedalboard --backend http://<server>:8080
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
