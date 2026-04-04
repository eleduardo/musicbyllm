"""Parameter range validation for Katana Bass 110."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ParamRange:
    """Validates that a value falls within an allowed range.

    Args:
        name: Human-readable parameter name.
        min_val: Minimum allowed value (inclusive).
        max_val: Maximum allowed value (inclusive).
    """

    name: str
    min_val: int
    max_val: int

    def validate(self, value: int) -> int:
        """Validate and return the value, raising ValueError if out of range."""
        if not isinstance(value, int):
            raise TypeError(
                f"{self.name}: expected int, got {type(value).__name__}"
            )
        if value < self.min_val or value > self.max_val:
            raise ValueError(
                f"{self.name}: {value} out of range "
                f"[{self.min_val}, {self.max_val}]"
            )
        return value


# --- Pre-built validators ---

# Amp
GAIN_RANGE = ParamRange("gain", 0, 100)
VOLUME_RANGE = ParamRange("volume", 0, 100)

# EQ knobs
BASS_RANGE = ParamRange("bass", 0, 100)
LOW_MID_RANGE = ParamRange("low_mid", 0, 100)
HIGH_MID_RANGE = ParamRange("high_mid", 0, 100)
TREBLE_RANGE = ParamRange("treble", 0, 100)
EQ_FREQ_RANGE = ParamRange("eq_freq", 0, 0x1B)

# Drive
DRIVE_AMOUNT_RANGE = ParamRange("drive_amount", 0, 100)
DRIVE_BOTTOM_RANGE = ParamRange("drive_bottom", 0, 100)
DRIVE_TONE_RANGE = ParamRange("drive_tone", -50, 50)
DRIVE_LEVEL_RANGE = ParamRange("drive_level", 0, 100)
DRIVE_DIRECT_MIX_RANGE = ParamRange("drive_direct_mix", 0, 100)

# Compressor
COMP_SUSTAIN_RANGE = ParamRange("comp_sustain", 0, 100)
COMP_ATTACK_RANGE = ParamRange("comp_attack", 0, 100)
COMP_TONE_RANGE = ParamRange("comp_tone", -50, 50)
COMP_LEVEL_RANGE = ParamRange("comp_level", 0, 100)
