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
