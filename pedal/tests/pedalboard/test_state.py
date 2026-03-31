"""Tests for pedalboard state machine."""

from katana_bass.pedalboard.state import (
    Action, ActionType, ButtonEvent, Mode, PedalboardState, Slot,
    on_button, on_song_changed,
)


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
        assert len(actions) == 1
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
        new_s, actions = on_button(self.s, ButtonEvent.BANK_DOWN)
        assert new_s.cursor_slot == Slot(bank=10, position=1)
        assert new_s.current_slot == self.s.current_slot
        assert actions == []

    def test_preset_up_moves_cursor(self):
        new_s, actions = on_button(self.s, ButtonEvent.PRESET_UP)
        assert new_s.cursor_slot == Slot(bank=1, position=2)
        assert actions == []

    def test_preset_down_moves_cursor(self):
        new_s, actions = on_button(self.s, ButtonEvent.PRESET_DOWN)
        assert new_s.cursor_slot == Slot(bank=10, position=5)
        assert new_s.current_slot == self.s.current_slot
        assert actions == []

    def test_mode_short_returns_to_preset(self):
        new_s, actions = on_button(self.s, ButtonEvent.MODE_SHORT)
        assert new_s.mode == Mode.PRESET
        assert len(actions) == 1
        assert actions[0].type == ActionType.APPLY_SLOT

    def test_mode_short_applies_cursor_slot(self):
        # Move cursor to B02·3 then exit
        s2, _ = on_button(self.s, ButtonEvent.BANK_UP)
        s2, _ = on_button(s2, ButtonEvent.PRESET_UP)
        s2, _ = on_button(s2, ButtonEvent.PRESET_UP)
        new_s, actions = on_button(s2, ButtonEvent.MODE_SHORT)
        assert new_s.current_slot == Slot(bank=2, position=3)
        assert len(actions) == 1
        assert actions[0] == Action(ActionType.APPLY_SLOT, Slot(bank=2, position=3))

    def test_mode_long_emits_save_action(self):
        # Move cursor to B03·2
        s2, _ = on_button(self.s, ButtonEvent.BANK_UP)
        s2, _ = on_button(s2, ButtonEvent.BANK_UP)
        s2, _ = on_button(s2, ButtonEvent.PRESET_UP)
        _, actions = on_button(s2, ButtonEvent.MODE_LONG)
        assert len(actions) == 1
        assert actions[0] == Action(ActionType.SAVE_BACKEND_SONG, Slot(bank=3, position=2))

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
