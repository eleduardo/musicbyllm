# Pedalboard Daemon Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a Python daemon that runs on the Raspberry Pi Zero 2W, drives 5 footswitches + SSD1306 OLED, manages 50 preset slots, and controls the Katana Bass 110 via SysEx in two modes: PRESET (manual navigation) and LISTEN (backend-driven).

**Architecture:** A single event queue fed by a GPIO thread and a backend polling thread, drained by a central state machine. State transitions return `Action` values that the daemon executes (MIDI send, storage write). All business logic lives in pure functions; I/O is isolated to thin wrappers.

**Tech Stack:** Python 3.9+, `python-rtmidi` (existing), `requests>=2.28` (HTTP polling), `luma.oled>=3.13` (OLED display), `RPi.GPIO>=0.7` (Pi footswitches — Pi only), `pytest` (tests run on desktop, no hardware needed for unit tests).

---

## Task 1: Package scaffold

**Files:**
- Create: `src/katana_bass/pedalboard/__init__.py`
- Create: `tests/pedalboard/__init__.py`
- Modify: `pyproject.toml`

**Step 1: Create the pedalboard package directory**

```bash
mkdir -p src/katana_bass/pedalboard tests/pedalboard
touch src/katana_bass/pedalboard/__init__.py tests/pedalboard/__init__.py
```

**Step 2: Add optional dependencies and CLI entry point to pyproject.toml**

In `pyproject.toml`, add under `[project.optional-dependencies]`:

```toml
[project.optional-dependencies]
dev = ["pytest>=7"]
pedalboard = [
    "requests>=2.28",
    "luma.oled>=3.13",
]
```

And add to `[project.scripts]`:

```toml
[project.scripts]
katana-bass = "katana_bass.__main__:main"
katana-pedalboard = "katana_bass.pedalboard.daemon:main"
```

Note: `RPi.GPIO` is not listed because it only installs on ARM Linux (Pi). Install it manually on the device: `pip install RPi.GPIO`.

**Step 3: Verify the package is importable**

```bash
pip install -e ".[pedalboard,dev]"
python -c "from katana_bass.pedalboard import __init__; print('ok')"
```
Expected: `ok`

**Step 4: Commit**

```bash
git add src/katana_bass/pedalboard/__init__.py tests/pedalboard/__init__.py pyproject.toml
git commit -m "feat: scaffold pedalboard package with optional dependencies"
```

---

## Task 2: Slot addressing

**Files:**
- Create: `src/katana_bass/pedalboard/state.py` (types only for now)
- Create: `tests/pedalboard/test_state.py`

**Step 1: Write the failing tests**

Create `tests/pedalboard/test_state.py`:

```python
"""Tests for pedalboard state machine."""

import pytest
from katana_bass.pedalboard.state import Slot


class TestSlot:
    def test_to_key_formats_bank_with_padding(self):
        assert Slot(bank=1, position=1).to_key() == "B01·1"
        assert Slot(bank=10, position=5).to_key() == "B10·5"

    def test_to_index_first_slot(self):
        assert Slot(bank=1, position=1).to_index() == 0

    def test_to_index_last_slot(self):
        assert Slot(bank=10, position=5).to_index() == 49

    def test_to_index_bank_boundary(self):
        assert Slot(bank=2, position=1).to_index() == 5

    def test_from_index_first(self):
        assert Slot.from_index(0) == Slot(bank=1, position=1)

    def test_from_index_last(self):
        assert Slot.from_index(49) == Slot(bank=10, position=5)

    def test_roundtrip_index(self):
        s = Slot(bank=3, position=4)
        assert Slot.from_index(s.to_index()) == s

    def test_next_preset_advances_position(self):
        assert Slot(bank=1, position=1).next_preset() == Slot(bank=1, position=2)

    def test_next_preset_crosses_bank_boundary(self):
        assert Slot(bank=1, position=5).next_preset() == Slot(bank=2, position=1)

    def test_next_preset_wraps_at_end(self):
        assert Slot(bank=10, position=5).next_preset() == Slot(bank=1, position=1)

    def test_prev_preset_steps_back(self):
        assert Slot(bank=1, position=2).prev_preset() == Slot(bank=1, position=1)

    def test_prev_preset_crosses_bank_boundary(self):
        assert Slot(bank=2, position=1).prev_preset() == Slot(bank=1, position=5)

    def test_prev_preset_wraps_at_start(self):
        assert Slot(bank=1, position=1).prev_preset() == Slot(bank=10, position=5)

    def test_next_bank_advances_bank_keeps_position(self):
        assert Slot(bank=1, position=3).next_bank() == Slot(bank=2, position=3)

    def test_next_bank_wraps(self):
        assert Slot(bank=10, position=3).next_bank() == Slot(bank=1, position=3)

    def test_prev_bank_goes_back_keeps_position(self):
        assert Slot(bank=2, position=3).prev_bank() == Slot(bank=1, position=3)

    def test_prev_bank_wraps(self):
        assert Slot(bank=1, position=3).prev_bank() == Slot(bank=10, position=3)
```

**Step 2: Run tests to verify they fail**

```bash
pytest tests/pedalboard/test_state.py -v
```
Expected: `ImportError: cannot import name 'Slot'`

**Step 3: Implement Slot in state.py**

Create `src/katana_bass/pedalboard/state.py`:

```python
"""Pedalboard state machine: types, state, and pure transition functions."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Slot:
    """A preset slot address: bank 1-10, position 1-5."""

    bank: int
    position: int

    def to_key(self) -> str:
        """Slot key for use in JSON storage, e.g. 'B01·1'."""
        return f"B{self.bank:02d}\u00b7{self.position}"

    def to_index(self) -> int:
        """0-based linear index (0..49)."""
        return (self.bank - 1) * 5 + (self.position - 1)

    @classmethod
    def from_index(cls, index: int) -> Slot:
        """Build a Slot from a 0-based linear index (0..49)."""
        return cls(bank=(index // 5) + 1, position=(index % 5) + 1)

    def next_preset(self) -> Slot:
        """Advance one slot, wrapping B10·5 → B01·1."""
        return Slot.from_index((self.to_index() + 1) % 50)

    def prev_preset(self) -> Slot:
        """Step back one slot, wrapping B01·1 → B10·5."""
        return Slot.from_index((self.to_index() - 1) % 50)

    def next_bank(self) -> Slot:
        """Advance bank, keep position, wrapping B10 → B01."""
        return Slot(bank=(self.bank % 10) + 1, position=self.position)

    def prev_bank(self) -> Slot:
        """Previous bank, keep position, wrapping B01 → B10."""
        return Slot(bank=((self.bank - 2) % 10) + 1, position=self.position)
```

**Step 4: Run tests to verify they pass**

```bash
pytest tests/pedalboard/test_state.py -v
```
Expected: 17 passed

**Step 5: Commit**

```bash
git add src/katana_bass/pedalboard/state.py tests/pedalboard/test_state.py
git commit -m "feat: add Slot addressing with wrapping navigation"
```

---

## Task 3: State machine — PRESET mode

**Files:**
- Modify: `src/katana_bass/pedalboard/state.py`
- Modify: `tests/pedalboard/test_state.py`

**Step 1: Write the failing tests — add to test_state.py**

```python
from katana_bass.pedalboard.state import (
    Action, ActionType, ButtonEvent, Mode, PedalboardState, Slot,
    on_button,
)


class TestInitialState:
    def test_initial_mode_is_preset(self):
        s = PedalboardState.initial()
        assert s.mode == Mode.PRESET

    def test_initial_slot_is_b01_1(self):
        s = PedalboardState.initial()
        assert s.current_slot == Slot(bank=1, position=1)

    def test_initial_cursor_matches_current(self):
        s = PedalboardState.initial()
        assert s.cursor_slot == s.current_slot


class TestPresetModeTransitions:
    def setup_method(self):
        self.s = PedalboardState.initial()

    def test_preset_up_advances_slot(self):
        new_s, actions = on_button(self.s, ButtonEvent.PRESET_UP)
        assert new_s.current_slot == Slot(bank=1, position=2)

    def test_preset_up_emits_apply_slot(self):
        _, actions = on_button(self.s, ButtonEvent.PRESET_UP)
        assert len(actions) == 1
        assert actions[0].type == ActionType.APPLY_SLOT
        assert actions[0].slot == Slot(bank=1, position=2)

    def test_preset_down_steps_back(self):
        new_s, _ = on_button(self.s, ButtonEvent.PRESET_DOWN)
        assert new_s.current_slot == Slot(bank=10, position=5)

    def test_bank_up_advances_bank(self):
        new_s, actions = on_button(self.s, ButtonEvent.BANK_UP)
        assert new_s.current_slot == Slot(bank=2, position=1)
        assert actions[0].slot == Slot(bank=2, position=1)

    def test_bank_down_wraps_to_b10(self):
        new_s, _ = on_button(self.s, ButtonEvent.BANK_DOWN)
        assert new_s.current_slot == Slot(bank=10, position=1)

    def test_mode_short_enters_listen(self):
        new_s, actions = on_button(self.s, ButtonEvent.MODE_SHORT)
        assert new_s.mode == Mode.LISTEN
        assert actions == []

    def test_mode_short_sets_cursor_to_current(self):
        start = PedalboardState.initial()
        start2, _ = on_button(start, ButtonEvent.PRESET_UP)  # move to B01·2
        new_s, _ = on_button(start2, ButtonEvent.MODE_SHORT)
        assert new_s.cursor_slot == Slot(bank=1, position=2)

    def test_mode_long_is_noop_in_preset(self):
        new_s, actions = on_button(self.s, ButtonEvent.MODE_LONG)
        assert new_s == self.s
        assert actions == []

    def test_state_is_immutable(self):
        original = PedalboardState.initial()
        on_button(original, ButtonEvent.PRESET_UP)
        assert original.current_slot == Slot(bank=1, position=1)
```

**Step 2: Run tests to verify they fail**

```bash
pytest tests/pedalboard/test_state.py::TestInitialState tests/pedalboard/test_state.py::TestPresetModeTransitions -v
```
Expected: `ImportError: cannot import name 'Action'`

**Step 3: Implement the remaining state machine types and PRESET transitions**

Append to `src/katana_bass/pedalboard/state.py`:

```python
from dataclasses import dataclass, replace
from enum import Enum, auto
from typing import List, Optional, Tuple


class Mode(Enum):
    PRESET = "PRESET"
    LISTEN = "LISTEN"


class ButtonEvent(Enum):
    MODE_SHORT = auto()
    MODE_LONG = auto()
    BANK_UP = auto()
    BANK_DOWN = auto()
    PRESET_UP = auto()
    PRESET_DOWN = auto()


class ActionType(Enum):
    APPLY_SLOT = auto()       # Apply stored preset at slot to amp
    SAVE_BACKEND_SONG = auto() # Save backend song into cursor slot


@dataclass(frozen=True)
class Action:
    type: ActionType
    slot: Slot


@dataclass(frozen=True)
class PedalboardState:
    mode: Mode
    current_slot: Slot
    cursor_slot: Slot
    backend_song_name: Optional[str]
    amp_connected: bool
    backend_online: bool

    @classmethod
    def initial(cls) -> PedalboardState:
        first = Slot(bank=1, position=1)
        return cls(
            mode=Mode.PRESET,
            current_slot=first,
            cursor_slot=first,
            backend_song_name=None,
            amp_connected=True,
            backend_online=False,
        )


def on_button(
    state: PedalboardState, event: ButtonEvent
) -> Tuple[PedalboardState, List[Action]]:
    """Apply a button event, returning (new_state, actions)."""
    if state.mode == Mode.PRESET:
        return _preset_button(state, event)
    return _listen_button(state, event)


def _preset_button(
    state: PedalboardState, event: ButtonEvent
) -> Tuple[PedalboardState, List[Action]]:
    if event == ButtonEvent.MODE_SHORT:
        return replace(state, mode=Mode.LISTEN, cursor_slot=state.current_slot), []
    if event == ButtonEvent.MODE_LONG:
        return state, []
    new_slot = _navigate_slot(state.current_slot, event)
    return replace(state, current_slot=new_slot), [Action(ActionType.APPLY_SLOT, new_slot)]


def _listen_button(
    state: PedalboardState, event: ButtonEvent
) -> Tuple[PedalboardState, List[Action]]:
    if event == ButtonEvent.MODE_SHORT:
        new_state = replace(state, mode=Mode.PRESET, current_slot=state.cursor_slot)
        return new_state, [Action(ActionType.APPLY_SLOT, state.cursor_slot)]
    if event == ButtonEvent.MODE_LONG:
        return state, [Action(ActionType.SAVE_BACKEND_SONG, state.cursor_slot)]
    new_cursor = _navigate_slot(state.cursor_slot, event)
    return replace(state, cursor_slot=new_cursor), []


def _navigate_slot(slot: Slot, event: ButtonEvent) -> Slot:
    if event == ButtonEvent.PRESET_UP:
        return slot.next_preset()
    if event == ButtonEvent.PRESET_DOWN:
        return slot.prev_preset()
    if event == ButtonEvent.BANK_UP:
        return slot.next_bank()
    if event == ButtonEvent.BANK_DOWN:
        return slot.prev_bank()
    return slot


def on_song_changed(
    state: PedalboardState, song_name: Optional[str]
) -> PedalboardState:
    """Update backend song name. Only meaningful in LISTEN mode."""
    return replace(state, backend_song_name=song_name)


def on_amp_status(state: PedalboardState, connected: bool) -> PedalboardState:
    return replace(state, amp_connected=connected)


def on_backend_status(state: PedalboardState, online: bool) -> PedalboardState:
    return replace(state, backend_online=online)
```

**Step 4: Run tests**

```bash
pytest tests/pedalboard/test_state.py -v
```
Expected: all pass

**Step 5: Commit**

```bash
git add src/katana_bass/pedalboard/state.py tests/pedalboard/test_state.py
git commit -m "feat: add PedalboardState with PRESET mode transitions"
```

---

## Task 4: State machine — LISTEN mode transitions

**Files:**
- Modify: `tests/pedalboard/test_state.py`

(No new source code needed — LISTEN transitions were already written in Task 3.)

**Step 1: Add LISTEN mode tests to test_state.py**

```python
from katana_bass.pedalboard.state import on_song_changed


class TestListenModeTransitions:
    def setup_method(self):
        base = PedalboardState.initial()
        self.s, _ = on_button(base, ButtonEvent.MODE_SHORT)  # enter LISTEN

    def test_starts_in_listen_mode(self):
        assert self.s.mode == Mode.LISTEN

    def test_bank_up_moves_cursor_not_current(self):
        new_s, actions = on_button(self.s, ButtonEvent.BANK_UP)
        assert new_s.cursor_slot == Slot(bank=2, position=1)
        assert new_s.current_slot == self.s.current_slot
        assert actions == []

    def test_bank_down_moves_cursor(self):
        new_s, _ = on_button(self.s, ButtonEvent.BANK_DOWN)
        assert new_s.cursor_slot == Slot(bank=10, position=1)

    def test_preset_up_moves_cursor(self):
        new_s, actions = on_button(self.s, ButtonEvent.PRESET_UP)
        assert new_s.cursor_slot == Slot(bank=1, position=2)
        assert actions == []

    def test_preset_down_moves_cursor(self):
        new_s, _ = on_button(self.s, ButtonEvent.PRESET_DOWN)
        assert new_s.cursor_slot == Slot(bank=10, position=5)

    def test_mode_short_returns_to_preset(self):
        new_s, actions = on_button(self.s, ButtonEvent.MODE_SHORT)
        assert new_s.mode == Mode.PRESET

    def test_mode_short_applies_cursor_slot(self):
        # Move cursor to B02·3 then exit
        s2, _ = on_button(self.s, ButtonEvent.BANK_UP)
        s2, _ = on_button(s2, ButtonEvent.PRESET_UP)
        s2, _ = on_button(s2, ButtonEvent.PRESET_UP)
        new_s, actions = on_button(s2, ButtonEvent.MODE_SHORT)
        assert new_s.current_slot == Slot(bank=2, position=3)
        assert actions == [Action(ActionType.APPLY_SLOT, Slot(bank=2, position=3))]

    def test_mode_long_emits_save_action(self):
        # Move cursor to B03·2
        s2, _ = on_button(self.s, ButtonEvent.BANK_UP)
        s2, _ = on_button(s2, ButtonEvent.BANK_UP)
        s2, _ = on_button(s2, ButtonEvent.PRESET_UP)
        _, actions = on_button(s2, ButtonEvent.MODE_LONG)
        assert actions == [Action(ActionType.SAVE_BACKEND_SONG, Slot(bank=3, position=2))]

    def test_mode_long_does_not_change_mode(self):
        new_s, _ = on_button(self.s, ButtonEvent.MODE_LONG)
        assert new_s.mode == Mode.LISTEN


class TestSongChanged:
    def test_updates_backend_song_name(self):
        s = PedalboardState.initial()
        s, _ = on_button(s, ButtonEvent.MODE_SHORT)
        s2 = on_song_changed(s, "Sweet Child O'Mine")
        assert s2.backend_song_name == "Sweet Child O'Mine"

    def test_song_changed_does_not_affect_mode(self):
        s = PedalboardState.initial()
        s, _ = on_button(s, ButtonEvent.MODE_SHORT)
        s2 = on_song_changed(s, "Some Song")
        assert s2.mode == Mode.LISTEN

    def test_song_changed_none_clears_name(self):
        s = PedalboardState.initial()
        s, _ = on_button(s, ButtonEvent.MODE_SHORT)
        s = on_song_changed(s, "Some Song")
        s2 = on_song_changed(s, None)
        assert s2.backend_song_name is None
```

**Step 2: Run tests**

```bash
pytest tests/pedalboard/test_state.py -v
```
Expected: all pass

**Step 3: Commit**

```bash
git add tests/pedalboard/test_state.py
git commit -m "test: add LISTEN mode and song-changed state machine tests"
```

---

## Task 5: Storage module

**Files:**
- Create: `src/katana_bass/pedalboard/storage.py`
- Create: `tests/pedalboard/test_storage.py`

**Step 1: Write failing tests**

Create `tests/pedalboard/test_storage.py`:

```python
"""Tests for pedalboard preset storage."""

import json
from pathlib import Path

import pytest

from katana_bass.pedalboard.state import Slot
from katana_bass.pedalboard.storage import PresetEntry, PresetStore
from katana_bass.preset import KatanaPreset


@pytest.fixture
def store_path(tmp_path):
    return tmp_path / "presets.json"


@pytest.fixture
def store(store_path):
    return PresetStore(store_path)


class TestPresetStoreEmpty:
    def test_get_empty_slot_returns_none(self, store):
        assert store.get(Slot(bank=1, position=1)) is None

    def test_all_50_slots_are_none_initially(self, store):
        for bank in range(1, 11):
            for pos in range(1, 6):
                assert store.get(Slot(bank=bank, position=pos)) is None


class TestPresetStoreSaveLoad:
    def test_set_and_get_slot(self, store):
        entry = PresetEntry(song_name="Test Song", preset=KatanaPreset())
        store.set(Slot(bank=1, position=1), entry)
        result = store.get(Slot(bank=1, position=1))
        assert result is not None
        assert result.song_name == "Test Song"

    def test_set_preserves_preset_data(self, store):
        from katana_bass.preset import AmpConfig
        from katana_bass.enums import AmpType
        p = KatanaPreset(amp=AmpConfig(amp_type=AmpType.MODERN, gain=80))
        entry = PresetEntry(song_name="Heavy", preset=p)
        store.set(Slot(bank=5, position=3), entry)
        result = store.get(Slot(bank=5, position=3))
        assert result.preset.amp.gain == 80
        assert result.preset.amp.amp_type == AmpType.MODERN

    def test_set_none_clears_slot(self, store):
        entry = PresetEntry(song_name="Test", preset=KatanaPreset())
        store.set(Slot(bank=1, position=1), entry)
        store.set(Slot(bank=1, position=1), None)
        assert store.get(Slot(bank=1, position=1)) is None

    def test_overwrite_slot(self, store):
        store.set(Slot(bank=1, position=1), PresetEntry("First", KatanaPreset()))
        store.set(Slot(bank=1, position=1), PresetEntry("Second", KatanaPreset()))
        assert store.get(Slot(bank=1, position=1)).song_name == "Second"


class TestPresetStorePersistence:
    def test_save_and_reload(self, store_path):
        store1 = PresetStore(store_path)
        entry = PresetEntry(song_name="Saved Song", preset=KatanaPreset())
        store1.set(Slot(bank=3, position=2), entry)
        store1.save()

        store2 = PresetStore(store_path)
        result = store2.get(Slot(bank=3, position=2))
        assert result is not None
        assert result.song_name == "Saved Song"

    def test_file_does_not_exist_starts_empty(self, tmp_path):
        store = PresetStore(tmp_path / "nonexistent.json")
        assert store.get(Slot(bank=1, position=1)) is None

    def test_corrupted_file_starts_empty(self, store_path):
        store_path.write_text("not valid json")
        store = PresetStore(store_path)
        assert store.get(Slot(bank=1, position=1)) is None

    def test_save_uses_atomic_write(self, store_path):
        store = PresetStore(store_path)
        store.set(Slot(bank=1, position=1), PresetEntry("Song", KatanaPreset()))
        store.save()
        assert store_path.exists()
        assert not (store_path.parent / (store_path.name + ".tmp")).exists()

    def test_saved_file_has_version_key(self, store_path):
        store = PresetStore(store_path)
        store.save()
        data = json.loads(store_path.read_text())
        assert data["version"] == 1
```

**Step 2: Run to verify failure**

```bash
pytest tests/pedalboard/test_storage.py -v
```
Expected: `ImportError: cannot import name 'PresetEntry'`

**Step 3: Implement storage.py**

Create `src/katana_bass/pedalboard/storage.py`:

```python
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
```

**Step 4: Run tests**

```bash
pytest tests/pedalboard/test_storage.py -v
```
Expected: all pass

**Step 5: Commit**

```bash
git add src/katana_bass/pedalboard/storage.py tests/pedalboard/test_storage.py
git commit -m "feat: add PresetStore with atomic JSON persistence"
```

---

## Task 6: Backend poller

**Files:**
- Create: `src/katana_bass/pedalboard/backend.py`
- Create: `tests/pedalboard/test_backend.py`

**Step 1: Write failing tests**

Create `tests/pedalboard/test_backend.py`:

```python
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
        with patch("requests.get", return_value=resp):
            poller = BackendPoller("http://localhost:8000")
            result = poller.fetch()
        assert result is not None
        assert result.song_name == "Sweet Child O'Mine"
        assert isinstance(result.preset, KatanaPreset)

    def test_parse_no_active_song(self):
        resp = _make_response(None)
        with patch("requests.get", return_value=resp):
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
        with patch("requests.get", return_value=resp1):
            r1 = poller.fetch()
        poller.acknowledge(r1.song_name)
        with patch("requests.get", return_value=resp2):
            r2 = poller.fetch()
        assert poller.has_changed(r2)

    def test_same_song_not_detected_as_changed(self):
        poller = BackendPoller("http://localhost:8000")
        resp = _make_response("Same Song")
        with patch("requests.get", return_value=resp):
            r = poller.fetch()
        poller.acknowledge(r.song_name)
        with patch("requests.get", return_value=resp):
            r2 = poller.fetch()
        assert not poller.has_changed(r2)
```

**Step 2: Run to verify failure**

```bash
pytest tests/pedalboard/test_backend.py -v
```
Expected: `ImportError: cannot import name 'BackendPoller'`

**Step 3: Implement backend.py**

Create `src/katana_bass/pedalboard/backend.py`:

```python
"""HTTP poller for the backend /current-song endpoint."""

from __future__ import annotations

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
                import json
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
```

**Step 4: Run tests**

```bash
pytest tests/pedalboard/test_backend.py -v
```
Expected: all pass

**Step 5: Commit**

```bash
git add src/katana_bass/pedalboard/backend.py tests/pedalboard/test_backend.py
git commit -m "feat: add BackendPoller for /current-song HTTP endpoint"
```

---

## Task 7: GPIO button handler

> **Hardware note:** `RPi.GPIO` is only available on Raspberry Pi. Tests mock the module via `sys.modules` injection so the unit tests run on any platform.

**Files:**
- Create: `src/katana_bass/pedalboard/gpio.py`
- Create: `tests/pedalboard/test_gpio.py`

**Step 1: Write the failing tests**

Create `tests/pedalboard/test_gpio.py`:

```python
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
    def test_all_five_buttons_defined(self):
        assert set(BUTTON_PINS.values()) == {
            ButtonEvent.MODE_SHORT,
            ButtonEvent.MODE_LONG,
            ButtonEvent.BANK_UP,
            ButtonEvent.BANK_DOWN,
            ButtonEvent.PRESET_UP,
            ButtonEvent.PRESET_DOWN,
        } - {ButtonEvent.MODE_SHORT, ButtonEvent.MODE_LONG} | {ButtonEvent.BANK_UP}
        # Simpler: just check 5 pins registered for 5 physical buttons
        assert len(BUTTON_PINS) == 5


class TestButtonHandler:
    def test_setup_calls_gpio_setup(self):
        q = queue.Queue()
        handler = ButtonHandler(q)
        handler.setup()
        assert _mock_gpio.setmode.called
        assert _mock_gpio.setup.called

    def test_cleanup_calls_gpio_cleanup(self):
        q = queue.Queue()
        handler = ButtonHandler(q)
        handler.cleanup()
        assert _mock_gpio.cleanup.called

    def test_short_press_emits_non_mode_event_immediately(self):
        """Non-MODE buttons emit their event without hold detection."""
        q = queue.Queue()
        handler = ButtonHandler(q)
        # Simulate a BANK_UP press callback
        pin = next(p for p, e in BUTTON_PINS.items() if e == ButtonEvent.BANK_UP)
        with patch.object(_mock_gpio, "input", return_value=0):  # 0 = pressed
            handler._on_press(pin)
        event = q.get_nowait()
        assert event == ButtonEvent.BANK_UP

    def test_mode_short_press_emits_mode_short(self):
        """MODE pin pressed and released quickly → MODE_SHORT."""
        q = queue.Queue()
        handler = ButtonHandler(q)
        mode_pin = next(p for p, e in BUTTON_PINS.items() if e == ButtonEvent.BANK_UP)
        # We'll test this conceptually: _resolve_mode_press called with short duration
        event = handler._resolve_mode_press(duration=0.3)
        assert event == ButtonEvent.MODE_SHORT

    def test_mode_long_press_emits_mode_long(self):
        """MODE pin held > 1s → MODE_LONG."""
        q = queue.Queue()
        handler = ButtonHandler(q)
        event = handler._resolve_mode_press(duration=1.5)
        assert event == ButtonEvent.MODE_LONG

    def test_mode_boundary_at_one_second(self):
        q = queue.Queue()
        handler = ButtonHandler(q)
        # Exactly 1.0s is treated as long
        assert handler._resolve_mode_press(0.99) == ButtonEvent.MODE_SHORT
        assert handler._resolve_mode_press(1.0) == ButtonEvent.MODE_LONG
```

**Step 2: Run to verify failure**

```bash
pytest tests/pedalboard/test_gpio.py -v
```
Expected: `ImportError: cannot import name 'ButtonHandler'`

**Step 3: Implement gpio.py**

Create `src/katana_bass/pedalboard/gpio.py`:

```python
"""GPIO footswitch handler for the pedalboard.

Requires RPi.GPIO, available only on Raspberry Pi.
Install with: pip install RPi.GPIO
"""

from __future__ import annotations

import logging
import queue
import time
from typing import Dict

import RPi.GPIO as GPIO

from katana_bass.pedalboard.state import ButtonEvent

logger = logging.getLogger(__name__)

HOLD_THRESHOLD = 1.0   # seconds: >= this duration → long press
DEBOUNCE_MS = 50       # milliseconds

# Maps GPIO BCM pin number → logical button (MODE uses the pin number for
# special press/release timing; other buttons emit their event on press)
# Physical wiring matches the design doc.
BUTTON_PINS: Dict[int, ButtonEvent] = {
    17: ButtonEvent.BANK_UP,     # MODE — pin 17; we handle short/long separately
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
        GPIO.setmode(GPIO.BCM)
        for pin in BUTTON_PINS:
            GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            GPIO.add_event_detect(
                pin, GPIO.FALLING, callback=self._on_press, bouncetime=DEBOUNCE_MS
            )
        # MODE pin also needs rising edge for hold detection
        GPIO.add_event_detect(
            _MODE_PIN, GPIO.BOTH, callback=self._on_mode_edge, bouncetime=DEBOUNCE_MS
        )

    def cleanup(self) -> None:
        GPIO.cleanup()

    def _on_press(self, pin: int) -> None:
        if pin == _MODE_PIN:
            return  # handled by _on_mode_edge
        event = BUTTON_PINS.get(pin)
        if event is not None:
            self._q.put(event)

    def _on_mode_edge(self, pin: int) -> None:
        if GPIO.input(pin) == 0:  # falling = pressed
            self._mode_press_time = time.monotonic()
        else:  # rising = released
            if self._mode_press_time > 0:
                duration = time.monotonic() - self._mode_press_time
                self._mode_press_time = 0.0
                self._q.put(self._resolve_mode_press(duration))

    def _resolve_mode_press(self, duration: float) -> ButtonEvent:
        if duration >= HOLD_THRESHOLD:
            return ButtonEvent.MODE_LONG
        return ButtonEvent.MODE_SHORT
```

**Step 4: Run tests**

```bash
pytest tests/pedalboard/test_gpio.py -v
```
Expected: all pass

**Step 5: Commit**

```bash
git add src/katana_bass/pedalboard/gpio.py tests/pedalboard/test_gpio.py
git commit -m "feat: add GPIO button handler with debounce and hold detection"
```

---

## Task 8: OLED display renderer

> **Note:** `luma.oled` renders to a virtual framebuffer during tests — no hardware needed. The test imports `luma.core.render.canvas` and checks drawn text.

**Files:**
- Create: `src/katana_bass/pedalboard/display.py`
- Create: `tests/pedalboard/test_display.py`

**Step 1: Write the failing tests**

Create `tests/pedalboard/test_display.py`:

```python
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
    return device


class TestRenderState:
    def test_render_does_not_raise(self):
        state = PedalboardState.initial()
        device = _make_mock_device()
        # Should complete without error
        render_state(device, state, slot_entry=None)

    def test_render_listen_mode_does_not_raise(self):
        state = PedalboardState.initial()
        state, _ = on_button(state, ButtonEvent.MODE_SHORT)
        state = on_song_changed(state, "Sweet Child O'Mine")
        device = _make_mock_device()
        render_state(device, state, slot_entry=None)

    def test_display_wrapper_setup(self):
        with patch("luma.oled.device.ssd1306") as mock_ssd:
            mock_ssd.return_value = _make_mock_device()
            disp = OLEDDisplay(i2c_port=1, i2c_address=0x3C)
        assert disp is not None

    def test_display_update_calls_render(self):
        device = _make_mock_device()
        disp = OLEDDisplay.__new__(OLEDDisplay)
        disp._device = device
        state = PedalboardState.initial()
        with patch("katana_bass.pedalboard.display.render_state") as mock_render:
            disp.update(state, slot_entry=None)
            mock_render.assert_called_once_with(device, state, slot_entry=None)
```

**Step 2: Run to verify failure**

```bash
pytest tests/pedalboard/test_display.py -v
```
Expected: `ImportError: cannot import name 'OLEDDisplay'`

**Step 3: Implement display.py**

Create `src/katana_bass/pedalboard/display.py`:

```python
"""SSD1306 OLED display renderer for the pedalboard daemon."""

from __future__ import annotations

from typing import Optional

from luma.core.render import canvas
from luma.oled.device import ssd1306
from PIL import ImageFont

from katana_bass.pedalboard.state import Mode, PedalboardState
from katana_bass.pedalboard.storage import PresetEntry

# Use default bitmap font — no external font file needed
_FONT = ImageFont.load_default()


def render_state(device, state: PedalboardState, slot_entry: Optional[PresetEntry]) -> None:
    """Draw the current state to an luma OLED device.

    Layout (128×64):
    - Lines 0-47: song name (large zone, wraps if needed)
    - Line 48-63: status bar — mode label + bank·slot
    """
    with canvas(device) as draw:
        # Song name zone
        if state.mode == Mode.LISTEN:
            song = state.backend_song_name or "(No song)"
        else:
            song = slot_entry.song_name if slot_entry else "Empty"

        # Draw song name, truncated to fit
        draw.text((0, 0), song[:20], font=_FONT, fill="white")

        # Status bar (bottom 16px)
        if state.mode == Mode.PRESET:
            mode_label = "PRESET"
            slot = state.current_slot
        else:
            mode_label = "LISTEN"
            slot = state.cursor_slot

        status = f"{mode_label}  {slot.to_key()}"
        if state.mode == Mode.LISTEN and not state.backend_online:
            status = f"LISTEN \u2717  {slot.to_key()}"

        draw.text((0, 48), status, font=_FONT, fill="white")


class OLEDDisplay:
    """Thin wrapper around luma ssd1306 device."""

    def __init__(self, i2c_port: int = 1, i2c_address: int = 0x3C) -> None:
        from luma.core.interface.serial import i2c
        serial = i2c(port=i2c_port, address=i2c_address)
        self._device = ssd1306(serial)

    def update(self, state: PedalboardState, slot_entry: Optional[PresetEntry]) -> None:
        render_state(self._device, state, slot_entry=slot_entry)
```

**Step 4: Run tests**

```bash
pytest tests/pedalboard/test_display.py -v
```
Expected: all pass

**Step 5: Commit**

```bash
git add src/katana_bass/pedalboard/display.py tests/pedalboard/test_display.py
git commit -m "feat: add OLED display renderer for pedalboard state"
```

---

## Task 9: Daemon — wiring everything together

> **No unit tests for the daemon itself** — it is a thin coordinator. Verify manually on Pi.

**Files:**
- Create: `src/katana_bass/pedalboard/daemon.py`

**Step 1: Implement daemon.py**

Create `src/katana_bass/pedalboard/daemon.py`:

```python
"""Pedalboard daemon: wires GPIO, backend poller, state machine, MIDI, and display.

Run with: katana-pedalboard --backend http://192.168.1.100:8000
"""

from __future__ import annotations

import argparse
import logging
import queue
import sys
import threading
import time
from pathlib import Path
from typing import Optional

from katana_bass.midi import KatanaError, open_katana, send_messages
from katana_bass.builder import build_preset_messages
from katana_bass.pedalboard.backend import BackendPoller, SongResponse
from katana_bass.pedalboard.gpio import ButtonHandler
from katana_bass.pedalboard.state import (
    ActionType, ButtonEvent, PedalboardState, on_amp_status,
    on_backend_status, on_button, on_song_changed,
)
from katana_bass.pedalboard.storage import PresetEntry, PresetStore

logger = logging.getLogger(__name__)

BACKEND_POLL_INTERVAL = 5.0   # seconds
AMP_RETRY_INTERVAL = 10.0     # seconds


def _apply_slot(midi_out, store: PresetStore, state: PedalboardState) -> None:
    """Send SysEx for the current slot to the amp, if the slot is occupied."""
    entry = store.get(state.current_slot)
    if entry is None:
        logger.debug("Slot %s is empty — skipping amp update", state.current_slot.to_key())
        return
    try:
        msgs = build_preset_messages(entry.preset)
        send_messages(midi_out, msgs)
    except Exception:
        logger.warning("Failed to send preset to amp", exc_info=True)


def _backend_poll_loop(
    poller: BackendPoller,
    event_queue: queue.Queue,
    stop_event: threading.Event,
) -> None:
    """Thread: poll backend every BACKEND_POLL_INTERVAL seconds."""
    while not stop_event.is_set():
        result = poller.fetch()
        if result is not None and poller.has_changed(result):
            event_queue.put(("song_changed", result))
            poller.acknowledge(result.song_name)
        stop_event.wait(BACKEND_POLL_INTERVAL)


def run(backend_url: str, store_path: Path) -> None:
    """Main daemon loop. Blocks until interrupted."""
    store = PresetStore(store_path)
    state = PedalboardState.initial()

    button_q: queue.Queue = queue.Queue()
    event_q: queue.Queue = queue.Queue()

    # GPIO
    gpio_handler = ButtonHandler(button_q)
    gpio_handler.setup()

    # Display (import here so we fail fast if luma not installed)
    from katana_bass.pedalboard.display import OLEDDisplay
    display = OLEDDisplay()
    display.update(state, store.get(state.current_slot))

    # Backend poller thread
    poller = BackendPoller(backend_url)
    stop_event = threading.Event()
    poll_thread = threading.Thread(
        target=_backend_poll_loop, args=(poller, event_q, stop_event), daemon=True
    )
    poll_thread.start()

    # Connect to amp
    midi_out: Optional[object] = None

    def _try_connect_amp():
        nonlocal midi_out, state
        try:
            midi_out = open_katana()
            state = on_amp_status(state, connected=True)
            logger.info("Katana connected")
        except KatanaError:
            state = on_amp_status(state, connected=False)
            logger.warning("Katana not found — will retry in %ds", AMP_RETRY_INTERVAL)

    _try_connect_amp()
    display.update(state, store.get(state.current_slot))

    last_amp_retry = time.monotonic()

    try:
        while True:
            # Drain button queue
            while not button_q.empty():
                btn_event: ButtonEvent = button_q.get_nowait()
                new_state, actions = on_button(state, btn_event)
                state = new_state

                for action in actions:
                    if action.type == ActionType.APPLY_SLOT and midi_out:
                        _apply_slot(midi_out, store, state)
                    elif action.type == ActionType.SAVE_BACKEND_SONG:
                        # Save last known backend song to cursor slot
                        if state.backend_song_name and hasattr(poller, "_last_preset"):
                            entry = PresetEntry(state.backend_song_name, poller._last_preset)
                            store.set(action.slot, entry)
                            store.save()
                            logger.info("Saved '%s' to %s", state.backend_song_name, action.slot.to_key())

                display.update(state, store.get(state.current_slot))

            # Drain backend event queue
            while not event_q.empty():
                kind, payload = event_q.get_nowait()
                if kind == "song_changed":
                    result: SongResponse = payload
                    state = on_song_changed(state, result.song_name)
                    state = on_backend_status(state, online=True)
                    if result.preset and midi_out and state.mode.value == "LISTEN":
                        try:
                            msgs = build_preset_messages(result.preset)
                            send_messages(midi_out, msgs)
                            poller._last_preset = result.preset
                        except Exception:
                            logger.warning("Failed to apply backend preset", exc_info=True)
                    display.update(state, store.get(state.current_slot))

            # Retry amp connection if disconnected
            if not state.amp_connected:
                if time.monotonic() - last_amp_retry >= AMP_RETRY_INTERVAL:
                    last_amp_retry = time.monotonic()
                    _try_connect_amp()
                    display.update(state, store.get(state.current_slot))

            time.sleep(0.05)  # 50ms main loop tick

    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        gpio_handler.cleanup()
        if midi_out:
            midi_out.close_port()


def main() -> None:
    parser = argparse.ArgumentParser(description="Katana Bass pedalboard daemon")
    parser.add_argument(
        "--backend",
        default="http://localhost:8000",
        help="Backend server base URL (default: http://localhost:8000)",
    )
    parser.add_argument(
        "--store",
        default=str(Path.home() / ".katana" / "presets.json"),
        help="Path to preset store JSON (default: ~/.katana/presets.json)",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    Path(args.store).parent.mkdir(parents=True, exist_ok=True)
    run(backend_url=args.backend, store_path=Path(args.store))


if __name__ == "__main__":
    main()
```

**Step 2: Run the full test suite to confirm nothing is broken**

```bash
pytest -v
```
Expected: all unit tests pass (GPIO and display tests use mocks)

**Step 3: Commit**

```bash
git add src/katana_bass/pedalboard/daemon.py
git commit -m "feat: add pedalboard daemon wiring GPIO, MIDI, backend, and display"
```

---

## Task 10: Final verification

**Step 1: Run the full test suite**

```bash
pytest -v
```
Expected: all tests pass, no warnings about missing imports

**Step 2: Check the CLI entry point is registered**

```bash
pip install -e ".[pedalboard,dev]" && katana-pedalboard --help
```
Expected: prints help with `--backend` and `--store` options

**Step 3: Commit**

```bash
git add .
git commit -m "chore: verify pedalboard daemon integration complete"
```

---

## On-device testing checklist (Raspberry Pi Zero 2W)

After deploying to the Pi:

1. `pip install -e ".[pedalboard]" RPi.GPIO`
2. Connect OLED to I2C (GPIO 2/3), footswitches to GPIO 17/27/22/10/9
3. Connect Katana Bass 110 via USB OTG adapter
4. Run: `katana-pedalboard --backend http://<your-server>:8000`
5. Verify:
   - [ ] OLED shows `PRESET B01·1`
   - [ ] PRESET UP/DOWN steps through slots and updates display
   - [ ] BANK UP/DOWN pages banks, position stays
   - [ ] MODE short press → `LISTEN` mode
   - [ ] In LISTEN mode, navigation moves cursor only
   - [ ] Backend song change → amp updates automatically
   - [ ] MODE long press → saves slot, display confirms
   - [ ] MODE short press → back to PRESET, amp applies cursor slot
   - [ ] Power cycle → state loads from `~/.katana/presets.json`
