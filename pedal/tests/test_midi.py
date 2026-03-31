"""Tests for the USB MIDI transport layer."""

from unittest.mock import MagicMock, patch

import pytest

from katana_bass.midi import (
    DeviceNotFoundError,
    KatanaError,
    find_katana_port,
    open_katana,
    send_messages,
)


class TestFindKatanaPort:
    def test_finds_katana_case_insensitive(self):
        midi_out = MagicMock()
        midi_out.get_ports.return_value = [
            "USB Audio:0",
            "KATANA BASS:1",
        ]
        assert find_katana_port(midi_out) == "KATANA BASS:1"

    def test_finds_lowercase_katana(self):
        midi_out = MagicMock()
        midi_out.get_ports.return_value = ["Some Katana Port"]
        assert find_katana_port(midi_out) == "Some Katana Port"

    def test_returns_first_match(self):
        midi_out = MagicMock()
        midi_out.get_ports.return_value = [
            "KATANA BASS:0",
            "KATANA BASS:1",
        ]
        assert find_katana_port(midi_out) == "KATANA BASS:0"

    def test_raises_when_no_ports(self):
        midi_out = MagicMock()
        midi_out.get_ports.return_value = []
        with pytest.raises(DeviceNotFoundError, match="No Katana device found"):
            find_katana_port(midi_out)

    def test_raises_when_no_match(self):
        midi_out = MagicMock()
        midi_out.get_ports.return_value = ["USB Audio:0", "Virtual MIDI:1"]
        with pytest.raises(DeviceNotFoundError, match="No Katana device found"):
            find_katana_port(midi_out)

    def test_error_message_lists_ports(self):
        midi_out = MagicMock()
        midi_out.get_ports.return_value = ["PortA", "PortB"]
        with pytest.raises(DeviceNotFoundError, match="PortA, PortB"):
            find_katana_port(midi_out)


class TestOpenKatana:
    @patch("katana_bass.midi.rtmidi")
    def test_auto_detect(self, mock_rtmidi):
        mock_out = MagicMock()
        mock_out.get_ports.return_value = ["KATANA BASS:0"]
        mock_rtmidi.MidiOut.return_value = mock_out

        result = open_katana()
        assert result is mock_out
        mock_out.open_port.assert_called_once_with(0)

    @patch("katana_bass.midi.rtmidi")
    def test_explicit_port(self, mock_rtmidi):
        mock_out = MagicMock()
        mock_out.get_ports.return_value = ["PortA", "KATANA BASS:1"]
        mock_rtmidi.MidiOut.return_value = mock_out

        result = open_katana(port_name="KATANA BASS:1")
        assert result is mock_out
        mock_out.open_port.assert_called_once_with(1)

    @patch("katana_bass.midi.rtmidi")
    def test_explicit_port_not_found(self, mock_rtmidi):
        mock_out = MagicMock()
        mock_out.get_ports.return_value = ["PortA"]
        mock_rtmidi.MidiOut.return_value = mock_out

        with pytest.raises(KatanaError, match="Port not found"):
            open_katana(port_name="Nonexistent")


class TestSendMessages:
    def test_sends_all_messages(self):
        midi_out = MagicMock()
        messages = [b"\xF0\x41\x00\xF7", b"\xF0\x41\x01\xF7"]

        count = send_messages(midi_out, messages, delay=0)
        assert count == 2
        assert midi_out.send_message.call_count == 2

    def test_converts_bytes_to_list(self):
        midi_out = MagicMock()
        msg = b"\xF0\x41\x00\xF7"

        send_messages(midi_out, [msg], delay=0)
        midi_out.send_message.assert_called_once_with([0xF0, 0x41, 0x00, 0xF7])

    def test_empty_messages(self):
        midi_out = MagicMock()
        count = send_messages(midi_out, [], delay=0)
        assert count == 0
        midi_out.send_message.assert_not_called()

    @patch("katana_bass.midi.time.sleep")
    def test_delay_between_messages(self, mock_sleep):
        midi_out = MagicMock()
        messages = [b"\xF0\xF7", b"\xF0\xF7", b"\xF0\xF7"]

        send_messages(midi_out, messages, delay=0.05)
        assert mock_sleep.call_count == 3
        mock_sleep.assert_called_with(0.05)

    @patch("katana_bass.midi.time.sleep")
    def test_no_delay_when_zero(self, mock_sleep):
        midi_out = MagicMock()
        send_messages(midi_out, [b"\xF0\xF7"], delay=0)
        mock_sleep.assert_not_called()
