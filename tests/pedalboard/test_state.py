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
