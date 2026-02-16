"""Tests for the CLI subcommands."""

from unittest.mock import MagicMock, patch

import pytest

from katana_bass.__main__ import main


class TestPortsCommand:
    @patch("katana_bass.__main__.rtmidi")
    def test_lists_ports(self, mock_rtmidi, capsys):
        mock_out = MagicMock()
        mock_out.get_ports.return_value = ["PortA", "KATANA BASS:0"]
        mock_rtmidi.MidiOut.return_value = mock_out

        with patch("sys.argv", ["katana-bass", "ports"]):
            main()

        output = capsys.readouterr().out
        assert "PortA" in output
        assert "KATANA BASS:0" in output

    @patch("katana_bass.__main__.rtmidi")
    def test_no_ports(self, mock_rtmidi, capsys):
        mock_out = MagicMock()
        mock_out.get_ports.return_value = []
        mock_rtmidi.MidiOut.return_value = mock_out

        with patch("sys.argv", ["katana-bass", "ports"]):
            main()

        assert "No MIDI output ports found" in capsys.readouterr().out


class TestResetCommand:
    @patch("katana_bass.__main__.send_messages", return_value=39)
    @patch("katana_bass.__main__.open_katana")
    def test_reset_sends_messages(self, mock_open, mock_send, capsys):
        mock_out = MagicMock()
        mock_open.return_value = mock_out

        with patch("sys.argv", ["katana-bass", "reset"]):
            main()

        mock_open.assert_called_once_with(port_name=None)
        mock_send.assert_called_once()
        assert "39 reset messages" in capsys.readouterr().out
        mock_out.close_port.assert_called_once()


class TestNoCommand:
    def test_no_args_exits(self):
        with patch("sys.argv", ["katana-bass"]):
            with pytest.raises(SystemExit, match="1"):
                main()
