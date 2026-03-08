"""Tests for backend song poller."""

import json
from unittest.mock import MagicMock, patch

import pytest

from katana_bass.pedalboard.backend import BackendPoller, SongResponse
from katana_bass.preset import KatanaPreset


def _make_response(song_name, preset=None):
    """Build a mock requests.Response for a given song."""
    if preset is None:
        preset = KatanaPreset()
    body = {
        "song_name": song_name,
        "preset": json.loads(preset.to_json()) if song_name else None,
    }
    mock = MagicMock()
    mock.json.return_value = body
    mock.raise_for_status = MagicMock()
    return mock


class TestSongResponseParse:
    def test_parse_active_song(self):
        resp = _make_response("Sweet Child O'Mine")
        with patch("katana_bass.pedalboard.backend.requests.get", return_value=resp):
            poller = BackendPoller("http://localhost:8000")
            result = poller.fetch()
        assert result is not None
        assert result.song_name == "Sweet Child O'Mine"
        assert isinstance(result.preset, KatanaPreset)

    def test_parse_no_active_song(self):
        resp = _make_response(None)
        with patch("katana_bass.pedalboard.backend.requests.get", return_value=resp):
            poller = BackendPoller("http://localhost:8000")
            result = poller.fetch()
        assert result is not None
        assert result.song_name is None
        assert result.preset is None

    def test_fetch_returns_none_on_connection_error(self):
        import requests
        with patch("requests.get", side_effect=requests.ConnectionError("down")):
            poller = BackendPoller("http://localhost:8000")
            result = poller.fetch()
        assert result is None

    def test_fetch_returns_none_on_http_error(self):
        import requests
        mock = MagicMock()
        mock.raise_for_status.side_effect = requests.HTTPError("500")
        with patch("requests.get", return_value=mock):
            poller = BackendPoller("http://localhost:8000")
            result = poller.fetch()
        assert result is None

    def test_song_changed_detected(self):
        poller = BackendPoller("http://localhost:8000")
        resp1 = _make_response("Song A")
        resp2 = _make_response("Song B")
        with patch("katana_bass.pedalboard.backend.requests.get", return_value=resp1):
            r1 = poller.fetch()
        poller.acknowledge(r1.song_name)
        with patch("katana_bass.pedalboard.backend.requests.get", return_value=resp2):
            r2 = poller.fetch()
        assert poller.has_changed(r2)

    def test_same_song_not_detected_as_changed(self):
        poller = BackendPoller("http://localhost:8000")
        resp = _make_response("Same Song")
        with patch("katana_bass.pedalboard.backend.requests.get", return_value=resp):
            r = poller.fetch()
        poller.acknowledge(r.song_name)
        with patch("katana_bass.pedalboard.backend.requests.get", return_value=resp):
            r2 = poller.fetch()
        assert not poller.has_changed(r2)

    def test_has_changed_returns_false_for_none_response(self):
        poller = BackendPoller("http://localhost:8000")
        assert poller.has_changed(None) is False
