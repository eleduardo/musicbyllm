"""GPIO footswitch handler for the pedalboard.

Requires RPi.GPIO, available only on Raspberry Pi.
Install with: pip install RPi.GPIO
"""

from __future__ import annotations

import logging
import queue
import time
from typing import Dict, Optional

import RPi.GPIO as GPIO

from katana_bass.pedalboard.state import ButtonEvent

logger = logging.getLogger(__name__)

HOLD_THRESHOLD = 1.0   # seconds: >= this → long press
DEBOUNCE_MS = 50       # milliseconds

# Maps GPIO BCM pin → ButtonEvent for all 5 physical buttons.
# Pin 17 is the physical MODE button; it appears here so GPIO.setup()
# configures it, but _on_press() skips it — MODE events are generated
# by the separate _on_mode_edge callback which times press duration.
BUTTON_PINS: Dict[int, Optional[ButtonEvent]] = {
    17: None,          # MODE button — handled separately by _on_mode_edge
    27: ButtonEvent.BANK_UP,
    22: ButtonEvent.BANK_DOWN,
    10: ButtonEvent.PRESET_UP,
     9: ButtonEvent.PRESET_DOWN,
}

_MODE_PIN = 17


class ButtonHandler:
    """Register GPIO callbacks and push ButtonEvents to a queue."""

    def __init__(self, event_queue: queue.Queue) -> None:
        self._q = event_queue
        self._mode_press_time: float = 0.0

    def setup(self) -> None:
        """Configure GPIO pins and register interrupt callbacks."""
        GPIO.setmode(GPIO.BCM)
        for pin in BUTTON_PINS:
            GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
        # Non-MODE pins: detect falling edge (press only)
        for pin in BUTTON_PINS:
            if pin == _MODE_PIN:
                continue
            GPIO.add_event_detect(
                pin, GPIO.FALLING, callback=self._on_press, bouncetime=DEBOUNCE_MS
            )
        # MODE pin: detect both edges so we can time the hold duration
        GPIO.add_event_detect(
            _MODE_PIN, GPIO.BOTH, callback=self._on_mode_edge, bouncetime=DEBOUNCE_MS
        )

    def cleanup(self) -> None:
        """Release GPIO resources."""
        GPIO.cleanup()

    def _on_press(self, pin: int) -> None:
        """Callback for non-MODE falling-edge events."""
        if pin == _MODE_PIN:
            return
        event = BUTTON_PINS.get(pin)
        if event is not None:
            self._q.put(event)

    def _on_mode_edge(self, pin: int) -> None:
        """Callback for MODE pin both-edge events. Times press duration."""
        if GPIO.input(pin) == 0:        # falling edge = pressed
            self._mode_press_time = time.monotonic()
        else:                           # rising edge = released
            if self._mode_press_time > 0:
                duration = time.monotonic() - self._mode_press_time
                self._mode_press_time = 0.0
                self._q.put(self._resolve_mode_press(duration))

    def _resolve_mode_press(self, duration: float) -> ButtonEvent:
        """Return MODE_SHORT or MODE_LONG based on press duration."""
        if duration >= HOLD_THRESHOLD:
            return ButtonEvent.MODE_LONG
        return ButtonEvent.MODE_SHORT
