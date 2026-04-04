"""SSD1306 OLED display renderer for the pedalboard daemon."""

from __future__ import annotations

from typing import Optional

from luma.core.interface.serial import i2c
from luma.core.render import canvas
from luma.oled.device import ssd1306
from PIL import ImageFont

from katana_bass.pedalboard.state import Mode, PedalboardState
from katana_bass.pedalboard.storage import PresetEntry

# Use default bitmap font — no external font file needed
_FONT = ImageFont.load_default()
_MAX_SONG_CHARS = 20


def render_state(device, state: PedalboardState, slot_entry: Optional[PresetEntry]) -> None:
    """Draw the current state to an luma OLED device.

    Layout (128×64):
    - Line 0: song name (top zone)
    - Line 48-63: status bar — mode label + bank·slot
    """
    with canvas(device) as draw:
        # Song name zone
        if state.mode == Mode.LISTEN:
            song = state.backend_song_name or "(No song)"
        else:
            song = slot_entry.song_name if slot_entry else "Empty"

        draw.text((0, 0), song[:_MAX_SONG_CHARS], font=_FONT, fill="white")

        # Status bar (bottom)
        if state.mode == Mode.PRESET:
            mode_label = "PRESET"
            slot = state.current_slot
        else:
            mode_label = "LISTEN"
            slot = state.cursor_slot

        if state.mode == Mode.LISTEN and not state.backend_online:
            status = f"LISTEN \u2717  {slot.to_key()}"
        else:
            status = f"{mode_label}  {slot.to_key()}"

        draw.text((0, 48), status, font=_FONT, fill="white")


class OLEDDisplay:
    """Thin wrapper around luma ssd1306 device."""

    def __init__(self, i2c_port: int = 1, i2c_address: int = 0x3C) -> None:
        serial = i2c(port=i2c_port, address=i2c_address)
        self._device = ssd1306(serial)

    def update(self, state: PedalboardState, slot_entry: Optional[PresetEntry]) -> None:
        """Render the current state to the OLED screen."""
        render_state(self._device, state, slot_entry=slot_entry)
