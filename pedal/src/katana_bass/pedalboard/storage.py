"""Local JSON preset store for the pedalboard daemon."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from katana_bass.preset import KatanaPreset
from katana_bass.pedalboard.state import Slot

logger = logging.getLogger(__name__)

_ALL_SLOTS = [Slot(bank=b, position=p) for b in range(1, 11) for p in range(1, 6)]


@dataclass
class PresetEntry:
    song_name: str
    preset: KatanaPreset


class PresetStore:
    """In-memory preset store backed by a JSON file.

    Load happens at construction. Call save() to persist after mutations.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._slots: Dict[str, Optional[PresetEntry]] = {
            slot.to_key(): None for slot in _ALL_SLOTS
        }
        self._load()

    def get(self, slot: Slot) -> Optional[PresetEntry]:
        return self._slots.get(slot.to_key())

    def set(self, slot: Slot, entry: Optional[PresetEntry]) -> None:
        self._slots[slot.to_key()] = entry

    def save(self) -> None:
        """Atomically write the store to disk."""
        data = {
            "version": 1,
            "slots": {
                key: (
                    {"song_name": entry.song_name, "preset": json.loads(entry.preset.to_json())}
                    if entry is not None
                    else None
                )
                for key, entry in self._slots.items()
            },
        }
        tmp = self._path.with_suffix(self._path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=2))
        tmp.replace(self._path)

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            data = json.loads(self._path.read_text())
            for key, raw in data.get("slots", {}).items():
                if raw is None or key not in self._slots:
                    continue
                self._slots[key] = PresetEntry(
                    song_name=raw["song_name"],
                    preset=KatanaPreset.from_json(json.dumps(raw["preset"])),
                )
        except Exception:
            logger.warning("Failed to load presets.json — starting empty", exc_info=True)
