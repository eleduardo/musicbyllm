"""Tests for OLED display renderer."""

from unittest.mock import MagicMock, patch, call

import pytest

from katana_bass.pedalboard.display import OLEDDisplay, render_state
from katana_bass.pedalboard.state import (
    ButtonEvent, Mode, PedalboardState, Slot, on_button, on_song_changed,
)


def _make_mock_device():
    device = MagicMock()
    device.width = 128
    device.height = 64
    device.size = (128, 64)
    device.mode = "1"
    return device


class TestRenderState:
    def test_render_preset_mode_shows_empty_for_no_entry(self):
        """PRESET mode with no slot entry draws 'Empty'."""
        state = PedalboardState.initial()
        device = _make_mock_device()
        with patch("katana_bass.pedalboard.display.canvas") as mock_canvas:
            mock_draw = MagicMock()
            mock_canvas.return_value.__enter__ = MagicMock(return_value=mock_draw)
            mock_canvas.return_value.__exit__ = MagicMock(return_value=False)
            render_state(device, state, slot_entry=None)
        first_call_text = mock_draw.text.call_args_list[0][0][1]
        assert first_call_text == "Empty"

    def test_render_listen_mode_shows_no_song_when_none(self):
        """LISTEN mode with no backend song draws '(No song)'."""
        state = PedalboardState.initial()
        state, _ = on_button(state, ButtonEvent.MODE_SHORT)
        # backend_song_name is None at this point
        device = _make_mock_device()
        with patch("katana_bass.pedalboard.display.canvas") as mock_canvas:
            mock_draw = MagicMock()
            mock_canvas.return_value.__enter__ = MagicMock(return_value=mock_draw)
            mock_canvas.return_value.__exit__ = MagicMock(return_value=False)
            render_state(device, state, slot_entry=None)
        first_call_text = mock_draw.text.call_args_list[0][0][1]
        assert first_call_text == "(No song)"

    def test_render_calls_canvas(self):
        """render_state uses luma canvas to draw."""
        state = PedalboardState.initial()
        device = _make_mock_device()
        with patch("katana_bass.pedalboard.display.canvas") as mock_canvas:
            mock_draw = MagicMock()
            mock_canvas.return_value.__enter__ = MagicMock(return_value=mock_draw)
            mock_canvas.return_value.__exit__ = MagicMock(return_value=False)
            render_state(device, state, slot_entry=None)
        mock_canvas.assert_called_once_with(device)

    def test_render_draws_text_twice(self):
        """render_state draws song name + status bar (2 draw.text calls)."""
        state = PedalboardState.initial()
        device = _make_mock_device()
        with patch("katana_bass.pedalboard.display.canvas") as mock_canvas:
            mock_draw = MagicMock()
            mock_canvas.return_value.__enter__ = MagicMock(return_value=mock_draw)
            mock_canvas.return_value.__exit__ = MagicMock(return_value=False)
            render_state(device, state, slot_entry=None)
        assert mock_draw.text.call_count == 2


class TestOLEDDisplay:
    def test_display_update_calls_render(self):
        device = _make_mock_device()
        disp = OLEDDisplay.__new__(OLEDDisplay)
        disp._device = device
        state = PedalboardState.initial()
        with patch("katana_bass.pedalboard.display.render_state") as mock_render:
            disp.update(state, slot_entry=None)
            mock_render.assert_called_once_with(device, state, slot_entry=None)

    def test_oled_display_construction_with_mock_luma(self):
        """OLEDDisplay can be constructed when luma i2c + ssd1306 are mocked."""
        with patch("katana_bass.pedalboard.display.i2c") as mock_i2c, \
             patch("katana_bass.pedalboard.display.ssd1306") as mock_ssd:
            mock_ssd.return_value = _make_mock_device()
            disp = OLEDDisplay(i2c_port=1, i2c_address=0x3C)
        assert disp._device is not None
