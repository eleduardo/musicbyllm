"""Tests for preset dataclass and JSON serialization."""

import json

from katana_bass.enums import AmpType, CompressorMode, CompressorType, DriveType
from katana_bass.preset import (
    AmpConfig,
    CompressorConfig,
    DriveConfig,
    EQConfig,
    KatanaPreset,
)


class TestDefaults:
    def test_default_preset_has_name(self):
        p = KatanaPreset()
        assert p.name == "Default"

    def test_default_amp(self):
        p = KatanaPreset()
        assert p.amp.amp_type == AmpType.FLAT
        assert p.amp.gain == 50
        assert p.amp.volume == 50

    def test_default_eq(self):
        p = KatanaPreset()
        assert p.eq.bass == 50
        assert p.eq.low_mid_freq == 0x0E  # 500 Hz

    def test_default_compressor(self):
        p = KatanaPreset()
        assert p.compressor.mode == CompressorMode.COMP
        assert p.compressor.tone == 0

    def test_default_drive(self):
        p = KatanaPreset()
        assert p.drive.drive_type == DriveType.BLUES_OD
        assert p.drive.tone == 0

    def test_default_padding_off(self):
        p = KatanaPreset()
        assert p.padding is False

    def test_default_shape_off(self):
        p = KatanaPreset()
        assert p.shape_enabled is False


class TestJSONRoundTrip:
    def test_default_roundtrip(self):
        original = KatanaPreset()
        restored = KatanaPreset.from_json(original.to_json())
        assert restored == original

    def test_custom_roundtrip(self):
        original = KatanaPreset(
            name="Heavy Bass",
            amp=AmpConfig(amp_type=AmpType.MODERN, gain=80, volume=70),
            eq=EQConfig(bass=90, low_mid=60, high_mid=40, treble=30,
                        low_mid_freq=0x11, high_mid_freq=0x15),
            compressor=CompressorConfig(
                mode=CompressorMode.LIMITER,
                comp_type=CompressorType.FAT,
                sustain=70, attack=30, tone=-20, level=80,
            ),
            drive=DriveConfig(
                drive_type=DriveType.BASS_MT,
                amount=75, bottom=60, tone=25, level=85, direct_mix=40,
            ),
            padding=True,
            shape_enabled=True,
        )
        restored = KatanaPreset.from_json(original.to_json())
        assert restored == original

    def test_json_uses_enum_names(self):
        p = KatanaPreset(amp=AmpConfig(amp_type=AmpType.MODERN))
        d = json.loads(p.to_json())
        assert d["amp"]["amp_type"] == "MODERN"
        assert isinstance(d["amp"]["amp_type"], str)

    def test_json_uses_comp_type_name(self):
        p = KatanaPreset(
            compressor=CompressorConfig(comp_type=CompressorType.ORANGE)
        )
        d = json.loads(p.to_json())
        assert d["compressor"]["comp_type"] == "ORANGE"

    def test_json_uses_drive_type_name(self):
        p = KatanaPreset(drive=DriveConfig(drive_type=DriveType.MUFF_FUZZ))
        d = json.loads(p.to_json())
        assert d["drive"]["drive_type"] == "MUFF_FUZZ"
