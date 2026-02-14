"""Tests for SysEx protocol functions, verified against captured .midi messages."""

import pytest

from katana_bass.protocol import (
    ADDR_DRIVE,
    ADDR_PANEL,
    ADDR_SETTINGS,
    EQ_FREQ_TABLE,
    SYSEX_HEADER,
    build_sysex,
    roland_checksum,
)


class TestRolandChecksum:
    """Checksum tests parameterized against captured device messages."""

    @pytest.mark.parametrize(
        "addr_and_data, expected_checksum",
        [
            # Amp Type: Vintage
            ([0x7F, 0x01, 0x01, 0x12, 0x00], 0x6D),
            # Amp Type: Flat
            ([0x7F, 0x01, 0x01, 0x12, 0x01], 0x6C),
            # Amp Type: Modern
            ([0x7F, 0x01, 0x01, 0x12, 0x02], 0x6B),
            # Amp Gain 50
            ([0x7F, 0x01, 0x01, 0x13, 0x32], 0x3A),
            # Amp Gain 100
            ([0x7F, 0x01, 0x01, 0x13, 0x64], 0x08),
            # Amp Volume 50
            ([0x7F, 0x01, 0x01, 0x14, 0x32], 0x39),
            # Amp Volume 100
            ([0x7F, 0x01, 0x01, 0x14, 0x64], 0x07),
            # Drive Bank Green
            ([0x60, 0x00, 0x00, 0x33, 0x00], 0x6D),
            # Drive Bank Red
            ([0x60, 0x00, 0x00, 0x33, 0x01], 0x6C),
            # Drive Type: Blues OD
            ([0x60, 0x00, 0x01, 0x00, 0x00], 0x1F),
            # Drive Type: Bass DI
            ([0x60, 0x00, 0x01, 0x00, 0x0C], 0x13),
            # Drive Amount 50
            ([0x60, 0x00, 0x01, 0x01, 0x32], 0x6C),
            # Drive Tone 0 (encoded as 0x32)
            ([0x60, 0x00, 0x01, 0x03, 0x32], 0x6A),
            # Comp Bank Green
            ([0x60, 0x00, 0x00, 0x31, 0x00], 0x6F),
            # Comp Mode: COMP (Green)
            ([0x60, 0x00, 0x00, 0x50, 0x00], 0x50),
            # Comp Mode: LIMITER (Green)
            ([0x60, 0x00, 0x00, 0x50, 0x01], 0x4F),
            # Comp Type: HI-BAND (Green)
            ([0x60, 0x00, 0x00, 0x51, 0x01], 0x4E),
            # Comp Sustain 50
            ([0x60, 0x00, 0x00, 0x52, 0x32], 0x1C),
            # Comp Sustain 100
            ([0x60, 0x00, 0x00, 0x52, 0x64], 0x6A),
            # Comp Tone 0 (encoded as 0x32)
            ([0x60, 0x00, 0x00, 0x54, 0x32], 0x1A),
            # Padding On
            ([0x60, 0x00, 0x00, 0x34, 0x01], 0x6B),
            # Padding Off
            ([0x60, 0x00, 0x00, 0x34, 0x00], 0x6C),
            # EQ Bass 50
            ([0x7F, 0x01, 0x01, 0x16, 0x32], 0x37),
            # EQ Treble 25
            ([0x7F, 0x01, 0x01, 0x19, 0x19], 0x4D),
            # Low Mid Freq 20Hz (index 0x00)
            ([0x60, 0x00, 0x01, 0x50, 0x00], 0x4F),
            # High Mid Freq 1kHz (index 0x11)
            ([0x60, 0x00, 0x01, 0x53, 0x11], 0x3B),
        ],
        ids=[
            "amp_vintage", "amp_flat", "amp_modern",
            "gain_50", "gain_100",
            "volume_50", "volume_100",
            "drive_bank_green", "drive_bank_red",
            "drive_blues_od", "drive_bass_di",
            "drive_amount_50", "drive_tone_0",
            "comp_bank_green",
            "comp_mode_comp", "comp_mode_limiter",
            "comp_type_hiband",
            "comp_sustain_50", "comp_sustain_100",
            "comp_tone_0",
            "padding_on", "padding_off",
            "eq_bass_50", "eq_treble_25",
            "eq_lm_freq_20hz", "eq_hm_freq_1khz",
        ],
    )
    def test_checksum_matches_captured(self, addr_and_data, expected_checksum):
        assert roland_checksum(addr_and_data) == expected_checksum


class TestBuildSysex:
    def test_message_length(self):
        msg = build_sysex(ADDR_PANEL, 0x12, 0x00)
        assert len(msg) == 16

    def test_starts_with_header(self):
        msg = build_sysex(ADDR_PANEL, 0x12, 0x00)
        assert msg[:9] == SYSEX_HEADER

    def test_ends_with_f7(self):
        msg = build_sysex(ADDR_PANEL, 0x12, 0x00)
        assert msg[-1] == 0xF7

    def test_byte_exact_amp_vintage(self):
        """Verify against captured: F0 41 00 00 00 00 00 13 12 7F 01 01 12 00 6D F7"""
        msg = build_sysex(ADDR_PANEL, 0x12, 0x00)
        expected = bytes.fromhex("F0 41 00 00 00 00 00 13 12 7F 01 01 12 00 6D F7".replace(" ", ""))
        assert msg == expected

    def test_byte_exact_drive_bass_di(self):
        """Verify against captured: F0 41 00 00 00 00 00 13 12 60 00 01 00 0C 13 F7"""
        msg = build_sysex(ADDR_DRIVE, 0x00, 0x0C)
        expected = bytes.fromhex("F04100000000001312600001000C13F7")
        assert msg == expected

    def test_byte_exact_comp_bank_green(self):
        """Verify against captured: F0 41 00 00 00 00 00 13 12 60 00 00 31 00 6F F7"""
        msg = build_sysex(ADDR_SETTINGS, 0x31, 0x00)
        expected = bytes.fromhex("F0410000000000131260000031006FF7")
        assert msg == expected

    def test_byte_exact_padding_on(self):
        """Verify against captured: F0 41 00 00 00 00 00 13 12 60 00 00 34 01 6B F7"""
        msg = build_sysex(ADDR_SETTINGS, 0x34, 0x01)
        expected = bytes.fromhex("F041000000000013126000003401 6BF7".replace(" ", ""))
        assert msg == expected


class TestEQFreqTable:
    def test_length(self):
        assert len(EQ_FREQ_TABLE) == 28

    def test_starts_at_20hz(self):
        assert EQ_FREQ_TABLE[0] == 20

    def test_ends_at_10khz(self):
        assert EQ_FREQ_TABLE[-1] == 10000

    def test_monotonically_increasing(self):
        for i in range(1, len(EQ_FREQ_TABLE)):
            assert EQ_FREQ_TABLE[i] > EQ_FREQ_TABLE[i - 1]
