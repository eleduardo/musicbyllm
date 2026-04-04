"""Pedalboard state machine: types, state, and pure transition functions."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum, auto
from typing import List, Optional, Tuple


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
    APPLY_SLOT = auto()        # Apply stored preset at slot to amp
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
