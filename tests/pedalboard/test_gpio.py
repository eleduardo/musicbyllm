"""Tests for GPIO button debounce and hold detection.

RPi.GPIO is mocked so these tests run on any platform.
"""

import queue
import sys
import time
from unittest.mock import MagicMock, patch

import pytest

# Inject a mock RPi.GPIO before importing gpio module
_mock_gpio = MagicMock()
_mock_gpio.BCM = "BCM"
_mock_gpio.IN = "IN"
_mock_gpio.PUD_UP = "PUD_UP"
_mock_gpio.FALLING = "FALLING"
sys.modules["RPi"] = MagicMock(GPIO=_mock_gpio)
sys.modules["RPi.GPIO"] = _mock_gpio

from katana_bass.pedalboard.gpio import ButtonHandler, BUTTON_PINS  # noqa: E402
from katana_bass.pedalboard.state import ButtonEvent  # noqa: E402


class TestButtonPins:
    def test_five_physical_buttons_registered(self):
        assert len(BUTTON_PINS) == 5

    def test_bank_up_button_registered(self):
        assert ButtonEvent.BANK_UP in BUTTON_PINS.values()

    def test_bank_down_button_registered(self):
        assert ButtonEvent.BANK_DOWN in BUTTON_PINS.values()

    def test_preset_up_button_registered(self):
        assert ButtonEvent.PRESET_UP in BUTTON_PINS.values()

    def test_preset_down_button_registered(self):
        assert ButtonEvent.PRESET_DOWN in BUTTON_PINS.values()


class TestButtonHandler:
    def test_setup_calls_gpio_setmode(self):
        q = queue.Queue()
        handler = ButtonHandler(q)
        handler.setup()
        assert _mock_gpio.setmode.called

    def test_setup_calls_gpio_setup_for_each_pin(self):
        q = queue.Queue()
        handler = ButtonHandler(q)
        _mock_gpio.setup.reset_mock()
        handler.setup()
        assert _mock_gpio.setup.call_count == len(BUTTON_PINS)

    def test_cleanup_calls_gpio_cleanup(self):
        q = queue.Queue()
        handler = ButtonHandler(q)
        handler.cleanup()
        assert _mock_gpio.cleanup.called

    def test_non_mode_press_emits_event(self):
        """Non-MODE button press emits its ButtonEvent to the queue."""
        q = queue.Queue()
        handler = ButtonHandler(q)
        from katana_bass.pedalboard.gpio import _MODE_PIN
        non_mode_pin = next(p for p, e in BUTTON_PINS.items() if p != _MODE_PIN)
        handler._on_press(non_mode_pin)
        event = q.get_nowait()
        assert event == BUTTON_PINS[non_mode_pin]

    def test_mode_short_press(self):
        """Short duration (< 1s) resolves to MODE_SHORT."""
        q = queue.Queue()
        handler = ButtonHandler(q)
        assert handler._resolve_mode_press(duration=0.5) == ButtonEvent.MODE_SHORT

    def test_mode_long_press(self):
        """Long duration (>= 1s) resolves to MODE_LONG."""
        q = queue.Queue()
        handler = ButtonHandler(q)
        assert handler._resolve_mode_press(duration=1.5) == ButtonEvent.MODE_LONG

    def test_mode_exactly_one_second_is_long(self):
        q = queue.Queue()
        handler = ButtonHandler(q)
        assert handler._resolve_mode_press(duration=1.0) == ButtonEvent.MODE_LONG

    def test_mode_just_under_one_second_is_short(self):
        q = queue.Queue()
        handler = ButtonHandler(q)
        assert handler._resolve_mode_press(duration=0.999) == ButtonEvent.MODE_SHORT
