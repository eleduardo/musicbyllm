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

    def test_save_and_reload_preserves_preset_data(self, store_path):
        from katana_bass.preset import AmpConfig
        from katana_bass.enums import AmpType
        p = KatanaPreset(amp=AmpConfig(amp_type=AmpType.MODERN, gain=80))
        store1 = PresetStore(store_path)
        store1.set(Slot(bank=2, position=4), PresetEntry("Heavy Song", p))
        store1.save()
        store2 = PresetStore(store_path)
        result = store2.get(Slot(bank=2, position=4))
        assert result is not None
        assert result.song_name == "Heavy Song"
        assert result.preset.amp.gain == 80
        assert result.preset.amp.amp_type == AmpType.MODERN
