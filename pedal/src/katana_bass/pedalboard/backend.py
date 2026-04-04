"""HTTP poller for the backend /current-song endpoint."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Optional

import requests

from katana_bass.preset import KatanaPreset

logger = logging.getLogger(__name__)


@dataclass
class SongResponse:
    song_name: Optional[str]
    preset: Optional[KatanaPreset]


class BackendPoller:
    """Polls GET <base_url>/current-song and tracks song changes.

    Usage:
        poller = BackendPoller("http://192.168.1.100:8000")
        result = poller.fetch()          # returns SongResponse or None on error
        if result and poller.has_changed(result):
            poller.acknowledge(result.song_name)
            # apply result.preset to amp
    """

    def __init__(self, base_url: str, timeout: float = 5.0) -> None:
        self._url = base_url.rstrip("/") + "/current-song"
        self._timeout = timeout
        self._last_song_name: Optional[str] = None

    def fetch(self) -> Optional[SongResponse]:
        """Fetch the current song from the backend.

        Returns SongResponse on success, None on any network or HTTP error.
        """
        try:
            resp = requests.get(self._url, timeout=self._timeout)
            resp.raise_for_status()
            data = resp.json()
            song_name = data.get("song_name")
            preset = None
            if song_name and data.get("preset"):
                preset = KatanaPreset.from_json(json.dumps(data["preset"]))
            return SongResponse(song_name=song_name, preset=preset)
        except Exception:
            logger.debug("Backend fetch failed", exc_info=True)
            return None

    def has_changed(self, response: Optional[SongResponse]) -> bool:
        """Return True if the response contains a different song than last acknowledged."""
        if response is None:
            return False
        return response.song_name != self._last_song_name

    def acknowledge(self, song_name: Optional[str]) -> None:
        """Mark song_name as the last known song (suppresses repeated change events)."""
        self._last_song_name = song_name
