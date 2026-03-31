"""Tests for Katana Bass 110 enum definitions."""

from katana_bass.enums import (
    AmpType,
    Bank,
    CompressorMode,
    CompressorType,
    DriveType,
)


class TestAmpType:
    def test_member_count(self):
        assert len(AmpType) == 3

    def test_values(self):
        assert AmpType.VINTAGE == 0x00
        assert AmpType.FLAT == 0x01
        assert AmpType.MODERN == 0x02


class TestBank:
    def test_member_count(self):
        assert len(Bank) == 3

    def test_values(self):
        assert Bank.GREEN == 0x00
        assert Bank.RED == 0x01
        assert Bank.YELLOW == 0x02


class TestCompressorMode:
    def test_member_count(self):
        assert len(CompressorMode) == 2

    def test_values(self):
        assert CompressorMode.COMP == 0x00
        assert CompressorMode.LIMITER == 0x01


class TestCompressorType:
    def test_member_count(self):
        assert len(CompressorType) == 7

    def test_values(self):
        assert CompressorType.BOSS_COMP == 0x00
        assert CompressorType.MILD == 0x06

    def test_all_values_sequential(self):
        values = [m.value for m in CompressorType]
        assert values == list(range(7))


class TestDriveType:
    def test_member_count(self):
        assert len(DriveType) == 13

    def test_first_and_last(self):
        assert DriveType.BLUES_OD == 0x00
        assert DriveType.BASS_DI == 0x0C

    def test_all_values_sequential(self):
        values = [m.value for m in DriveType]
        assert values == list(range(13))
