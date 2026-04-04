"""Build SysEx message sequences from a KatanaPreset."""

from typing import List

from .enums import Bank
from .preset import KatanaPreset
from .protocol import (
    ADDR_DRIVE,
    ADDR_PANEL,
    ADDR_SETTINGS,
    PARAM_AMP_GAIN,
    PARAM_AMP_TYPE,
    PARAM_AMP_VOLUME,
    PARAM_COMP_ATTACK,
    PARAM_COMP_BANK,
    PARAM_COMP_KNOB,
    PARAM_COMP_LEVEL,
    PARAM_COMP_MODE,
    PARAM_COMP_SUSTAIN,
    PARAM_COMP_TONE,
    PARAM_COMP_TYPE,
    PARAM_DRIVE_AMOUNT,
    PARAM_DRIVE_BANK,
    PARAM_DRIVE_BOTTOM,
    PARAM_DRIVE_DIRECT_MIX,
    PARAM_DRIVE_LEVEL,
    PARAM_DRIVE_TONE,
    PARAM_DRIVE_TYPE,
    PARAM_EQ_BASS,
    PARAM_EQ_HIGH_MID,
    PARAM_EQ_HIGH_MID_FREQ,
    PARAM_EQ_LOW_MID,
    PARAM_EQ_LOW_MID_FREQ,
    PARAM_EQ_TREBLE,
    PARAM_PADDING,
    PARAM_SHAPE_SW,
    PARAM_SHAPE_TYPE,
    build_sysex,
)
from .validation import (
    BASS_RANGE,
    COMP_ATTACK_RANGE,
    COMP_LEVEL_RANGE,
    COMP_SUSTAIN_RANGE,
    COMP_TONE_RANGE,
    DRIVE_AMOUNT_RANGE,
    DRIVE_BOTTOM_RANGE,
    DRIVE_DIRECT_MIX_RANGE,
    DRIVE_LEVEL_RANGE,
    DRIVE_TONE_RANGE,
    EQ_FREQ_RANGE,
    GAIN_RANGE,
    HIGH_MID_RANGE,
    LOW_MID_RANGE,
    TREBLE_RANGE,
    VOLUME_RANGE,
)

# Tone offset: human value -50..+50 maps to SysEx byte 0x00..0x64
_TONE_OFFSET = 50


def _encode_tone(value: int) -> int:
    """Convert human tone value (-50..+50) to SysEx byte (0..100)."""
    return value + _TONE_OFFSET


def build_preset_messages(preset: KatanaPreset) -> List[bytes]:
    """Convert a KatanaPreset into a sequence of SysEx messages.

    Message ordering:
      1. Bank selections (compressor, drive)
      2. Amp settings (type, gain, volume)
      3. Padding and shape
      4. Compressor parameters
      5. Drive parameters
      6. EQ parameters (knobs + frequencies)

    All values are validated before encoding. Tone parameters are
    offset-encoded (+50). Always uses Green bank for compressor and drive.

    Returns:
        List of complete SysEx messages as bytes objects.
    """
    msgs: List[bytes] = []

    # --- Bank selections (always Green) ---
    msgs.append(build_sysex(ADDR_SETTINGS, PARAM_COMP_BANK, Bank.GREEN))
    msgs.append(build_sysex(ADDR_SETTINGS, PARAM_DRIVE_BANK, Bank.GREEN))

    # --- Amp ---
    msgs.append(build_sysex(ADDR_PANEL, PARAM_AMP_TYPE, int(preset.amp.amp_type)))
    msgs.append(build_sysex(ADDR_PANEL, PARAM_AMP_GAIN, GAIN_RANGE.validate(preset.amp.gain)))
    msgs.append(build_sysex(ADDR_PANEL, PARAM_AMP_VOLUME, VOLUME_RANGE.validate(preset.amp.volume)))

    # --- Padding ---
    msgs.append(build_sysex(ADDR_SETTINGS, PARAM_PADDING, 0x01 if preset.padding else 0x00))

    # --- Shape ---
    if preset.shape_enabled:
        msgs.append(build_sysex(ADDR_SETTINGS, PARAM_SHAPE_SW, 0x01))
        msgs.append(build_sysex(ADDR_SETTINGS, PARAM_SHAPE_TYPE, Bank.GREEN))
    else:
        msgs.append(build_sysex(ADDR_SETTINGS, PARAM_SHAPE_SW, 0x00))
        msgs.append(build_sysex(ADDR_SETTINGS, PARAM_SHAPE_TYPE, 0x03))

    # --- Compressor (Green bank) ---
    msgs.append(build_sysex(ADDR_SETTINGS, PARAM_COMP_MODE, int(preset.compressor.mode)))
    msgs.append(build_sysex(ADDR_SETTINGS, PARAM_COMP_TYPE, int(preset.compressor.comp_type)))
    msgs.append(build_sysex(ADDR_SETTINGS, PARAM_COMP_SUSTAIN, COMP_SUSTAIN_RANGE.validate(preset.compressor.sustain)))
    msgs.append(build_sysex(ADDR_SETTINGS, PARAM_COMP_ATTACK, COMP_ATTACK_RANGE.validate(preset.compressor.attack)))
    msgs.append(build_sysex(ADDR_SETTINGS, PARAM_COMP_TONE, _encode_tone(COMP_TONE_RANGE.validate(preset.compressor.tone))))
    msgs.append(build_sysex(ADDR_SETTINGS, PARAM_COMP_LEVEL, COMP_LEVEL_RANGE.validate(preset.compressor.level)))

    # --- Drive (Green bank) ---
    msgs.append(build_sysex(ADDR_DRIVE, PARAM_DRIVE_TYPE, int(preset.drive.drive_type)))
    msgs.append(build_sysex(ADDR_DRIVE, PARAM_DRIVE_AMOUNT, DRIVE_AMOUNT_RANGE.validate(preset.drive.amount)))
    msgs.append(build_sysex(ADDR_DRIVE, PARAM_DRIVE_BOTTOM, DRIVE_BOTTOM_RANGE.validate(preset.drive.bottom)))
    msgs.append(build_sysex(ADDR_DRIVE, PARAM_DRIVE_TONE, _encode_tone(DRIVE_TONE_RANGE.validate(preset.drive.tone))))
    msgs.append(build_sysex(ADDR_DRIVE, PARAM_DRIVE_LEVEL, DRIVE_LEVEL_RANGE.validate(preset.drive.level)))
    msgs.append(build_sysex(ADDR_DRIVE, PARAM_DRIVE_DIRECT_MIX, DRIVE_DIRECT_MIX_RANGE.validate(preset.drive.direct_mix)))

    # --- EQ knobs ---
    msgs.append(build_sysex(ADDR_PANEL, PARAM_EQ_BASS, BASS_RANGE.validate(preset.eq.bass)))
    msgs.append(build_sysex(ADDR_PANEL, PARAM_EQ_LOW_MID, LOW_MID_RANGE.validate(preset.eq.low_mid)))
    msgs.append(build_sysex(ADDR_PANEL, PARAM_EQ_HIGH_MID, HIGH_MID_RANGE.validate(preset.eq.high_mid)))
    msgs.append(build_sysex(ADDR_PANEL, PARAM_EQ_TREBLE, TREBLE_RANGE.validate(preset.eq.treble)))

    # --- EQ frequencies ---
    msgs.append(build_sysex(ADDR_DRIVE, PARAM_EQ_LOW_MID_FREQ, EQ_FREQ_RANGE.validate(preset.eq.low_mid_freq)))
    msgs.append(build_sysex(ADDR_DRIVE, PARAM_EQ_HIGH_MID_FREQ, EQ_FREQ_RANGE.validate(preset.eq.high_mid_freq)))

    return msgs
