"""Tests for the SysEx message builder."""

import pytest

from katana_bass.builder import build_preset_messages
from katana_bass.enums import AmpType, CompressorType, DriveType
from katana_bass.preset import (
    AmpConfig,
    CompressorConfig,
    DriveConfig,
    EQConfig,
    KatanaPreset,
)
from katana_bass.protocol import SYSEX_HEADER, roland_checksum


class TestBuildPresetMessages:
    def test_default_preset_message_count(self):
        msgs = build_preset_messages(KatanaPreset())
        # 2 banks + 3 amp + 1 padding + 2 shape + 6 comp + 6 drive + 4 eq + 2 freq = 26
        assert len(msgs) == 26

    def test_all_messages_start_with_header(self):
        msgs = build_preset_messages(KatanaPreset())
        for i, msg in enumerate(msgs):
            assert msg[:9] == SYSEX_HEADER, f"Message {i} missing header"

    def test_all_messages_end_with_f7(self):
        msgs = build_preset_messages(KatanaPreset())
        for i, msg in enumerate(msgs):
            assert msg[-1] == 0xF7, f"Message {i} missing F7 terminator"

    def test_all_messages_are_16_bytes(self):
        msgs = build_preset_messages(KatanaPreset())
        for i, msg in enumerate(msgs):
            assert len(msg) == 16, f"Message {i} is {len(msg)} bytes, expected 16"

    def test_all_checksums_valid(self):
        """Recompute checksums for every generated message."""
        msgs = build_preset_messages(KatanaPreset())
        for i, msg in enumerate(msgs):
            addr_and_data = list(msg[9:14])  # 4 addr bytes + 1 data byte
            expected_cs = roland_checksum(addr_and_data)
            actual_cs = msg[14]
            assert actual_cs == expected_cs, (
                f"Message {i}: checksum {actual_cs:#04x} != expected {expected_cs:#04x}"
            )


class TestByteExactMessages:
    """Verify specific messages against captured SysEx byte sequences."""

    def _find_message(self, msgs, addr_prefix, param):
        """Find a message by its address prefix and parameter offset."""
        for msg in msgs:
            if msg[9:12] == bytes(addr_prefix) and msg[12] == param:
                return msg
        pytest.fail(f"No message found for addr {addr_prefix} param {param:#04x}")

    def test_amp_type_flat(self):
        msgs = build_preset_messages(KatanaPreset())
        msg = self._find_message(msgs, [0x7F, 0x01, 0x01], 0x12)
        expected = bytes.fromhex("F041000000000013127F010112016CF7")
        assert msg == expected

    def test_amp_gain_50(self):
        msgs = build_preset_messages(KatanaPreset())
        msg = self._find_message(msgs, [0x7F, 0x01, 0x01], 0x13)
        expected = bytes.fromhex("F041000000000013127F01011332 3AF7".replace(" ", ""))
        assert msg == expected

    def test_drive_bank_green(self):
        msgs = build_preset_messages(KatanaPreset())
        msg = self._find_message(msgs, [0x60, 0x00, 0x00], 0x33)
        expected = bytes.fromhex("F04100000000001312600000 3300 6DF7".replace(" ", ""))
        assert msg == expected

    def test_drive_type_blues_od(self):
        msgs = build_preset_messages(KatanaPreset())
        msg = self._find_message(msgs, [0x60, 0x00, 0x01], 0x00)
        expected = bytes.fromhex("F04100000000001312600001 0000 1FF7".replace(" ", ""))
        assert msg == expected

    def test_drive_tone_zero_encoded_as_0x32(self):
        """Tone 0 should be encoded as 0x32 (0 + 50 offset)."""
        msgs = build_preset_messages(KatanaPreset())
        msg = self._find_message(msgs, [0x60, 0x00, 0x01], 0x03)
        assert msg[13] == 0x32  # data byte = 50

    def test_comp_tone_zero_encoded_as_0x32(self):
        """Compressor tone 0 should be encoded as 0x32."""
        msgs = build_preset_messages(KatanaPreset())
        msg = self._find_message(msgs, [0x60, 0x00, 0x00], 0x54)
        assert msg[13] == 0x32

    def test_padding_off_by_default(self):
        msgs = build_preset_messages(KatanaPreset())
        msg = self._find_message(msgs, [0x60, 0x00, 0x00], 0x34)
        expected = bytes.fromhex("F041000000000013126000003400 6CF7".replace(" ", ""))
        assert msg == expected

    def test_padding_on(self):
        preset = KatanaPreset(padding=True)
        msgs = build_preset_messages(preset)
        msg = self._find_message(msgs, [0x60, 0x00, 0x00], 0x34)
        expected = bytes.fromhex("F041000000000013126000003401 6BF7".replace(" ", ""))
        assert msg == expected

    def test_shape_off_sends_correct_type(self):
        msgs = build_preset_messages(KatanaPreset())
        msg = self._find_message(msgs, [0x60, 0x00, 0x00], 0x36)
        assert msg[13] == 0x03  # shape type = 0x03 when off


class TestCustomPreset:
    def test_modern_amp_gain_100(self):
        preset = KatanaPreset(
            amp=AmpConfig(amp_type=AmpType.MODERN, gain=100, volume=75)
        )
        msgs = build_preset_messages(preset)
        # Find amp type message
        amp_msg = None
        for msg in msgs:
            if msg[9:13] == bytes([0x7F, 0x01, 0x01, 0x12]):
                amp_msg = msg
                break
        assert amp_msg is not None
        assert amp_msg[13] == 0x02  # MODERN

    def test_negative_tone(self):
        preset = KatanaPreset(
            drive=DriveConfig(tone=-50)
        )
        msgs = build_preset_messages(preset)
        # Drive tone message
        for msg in msgs:
            if msg[9:13] == bytes([0x60, 0x00, 0x01, 0x03]):
                assert msg[13] == 0x00  # -50 + 50 = 0
                break

    def test_positive_tone(self):
        preset = KatanaPreset(
            drive=DriveConfig(tone=50)
        )
        msgs = build_preset_messages(preset)
        for msg in msgs:
            if msg[9:13] == bytes([0x60, 0x00, 0x01, 0x03]):
                assert msg[13] == 0x64  # +50 + 50 = 100
                break


class TestValidationInBuilder:
    def test_gain_out_of_range(self):
        preset = KatanaPreset(amp=AmpConfig(gain=101))
        with pytest.raises(ValueError):
            build_preset_messages(preset)

    def test_negative_volume(self):
        preset = KatanaPreset(amp=AmpConfig(volume=-1))
        with pytest.raises(ValueError):
            build_preset_messages(preset)

    def test_tone_out_of_range(self):
        preset = KatanaPreset(drive=DriveConfig(tone=51))
        with pytest.raises(ValueError):
            build_preset_messages(preset)
