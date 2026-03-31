"""Tests for parameter validation."""

import pytest

from katana_bass.validation import (
    COMP_TONE_RANGE,
    DRIVE_TONE_RANGE,
    EQ_FREQ_RANGE,
    GAIN_RANGE,
    VOLUME_RANGE,
    ParamRange,
)


class TestParamRange:
    def test_valid_min(self):
        assert GAIN_RANGE.validate(0) == 0

    def test_valid_max(self):
        assert GAIN_RANGE.validate(100) == 100

    def test_valid_mid(self):
        assert VOLUME_RANGE.validate(50) == 50

    def test_below_min_raises(self):
        with pytest.raises(ValueError, match="out of range"):
            GAIN_RANGE.validate(-1)

    def test_above_max_raises(self):
        with pytest.raises(ValueError, match="out of range"):
            GAIN_RANGE.validate(101)

    def test_wrong_type_raises(self):
        with pytest.raises(TypeError, match="expected int"):
            GAIN_RANGE.validate(50.0)  # type: ignore

    def test_frozen(self):
        with pytest.raises(AttributeError):
            GAIN_RANGE.min_val = 10  # type: ignore


class TestToneRange:
    def test_drive_tone_min(self):
        assert DRIVE_TONE_RANGE.validate(-50) == -50

    def test_drive_tone_max(self):
        assert DRIVE_TONE_RANGE.validate(50) == 50

    def test_drive_tone_zero(self):
        assert DRIVE_TONE_RANGE.validate(0) == 0

    def test_drive_tone_below_raises(self):
        with pytest.raises(ValueError):
            DRIVE_TONE_RANGE.validate(-51)

    def test_drive_tone_above_raises(self):
        with pytest.raises(ValueError):
            DRIVE_TONE_RANGE.validate(51)

    def test_comp_tone_range(self):
        assert COMP_TONE_RANGE.validate(-50) == -50
        assert COMP_TONE_RANGE.validate(50) == 50


class TestEQFreqRange:
    def test_min(self):
        assert EQ_FREQ_RANGE.validate(0) == 0

    def test_max(self):
        assert EQ_FREQ_RANGE.validate(0x1B) == 0x1B

    def test_above_max_raises(self):
        with pytest.raises(ValueError):
            EQ_FREQ_RANGE.validate(0x1C)
