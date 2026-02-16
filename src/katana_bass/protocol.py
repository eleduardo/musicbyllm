"""Roland SysEx protocol constants and message construction for Katana Bass 110."""

from typing import Sequence, Tuple

# --- SysEx framing ---

SYSEX_HEADER = bytes([0xF0, 0x41, 0x00, 0x00, 0x00, 0x00, 0x00, 0x13, 0x12])
SYSEX_END = 0xF7

# --- Address prefixes (3 bytes each) ---

# Panel-level controls: amp type, gain, volume, EQ knobs, compressor knob
ADDR_PANEL = (0x7F, 0x01, 0x01)

# Settings space: bank selections, padding, shape, compressor params
ADDR_SETTINGS = (0x60, 0x00, 0x00)

# Drive parameters (type, amount, bottom, tone, level, direct mix)
ADDR_DRIVE = (0x60, 0x00, 0x01)

# --- Panel parameter offsets (ADDR_PANEL) ---

PARAM_COMP_KNOB = 0x10
PARAM_AMP_TYPE = 0x12
PARAM_AMP_GAIN = 0x13
PARAM_AMP_VOLUME = 0x14
PARAM_EQ_BASS = 0x16
PARAM_EQ_LOW_MID = 0x17
PARAM_EQ_HIGH_MID = 0x18
PARAM_EQ_TREBLE = 0x19

# --- Settings parameter offsets (ADDR_SETTINGS) ---

PARAM_COMP_BANK = 0x31
PARAM_DRIVE_BANK = 0x33
PARAM_PADDING = 0x34
PARAM_SHAPE_SW = 0x35
PARAM_SHAPE_TYPE = 0x36
PARAM_FX1_BANK = 0x3D

# Green bank compressor offsets (ADDR_SETTINGS)
PARAM_COMP_MODE = 0x50
PARAM_COMP_TYPE = 0x51
PARAM_COMP_SUSTAIN = 0x52
PARAM_COMP_ATTACK = 0x53
PARAM_COMP_TONE = 0x54
PARAM_COMP_LEVEL = 0x55

# --- Drive parameter offsets (ADDR_DRIVE) ---

PARAM_DRIVE_TYPE = 0x00
PARAM_DRIVE_AMOUNT = 0x01
PARAM_DRIVE_BOTTOM = 0x02
PARAM_DRIVE_TONE = 0x03
PARAM_DRIVE_LEVEL = 0x04
PARAM_DRIVE_DIRECT_MIX = 0x05

# --- EQ frequency offsets (ADDR_DRIVE prefix: 60 00 01) ---

PARAM_EQ_LOW_MID_FREQ = 0x50
PARAM_EQ_HIGH_MID_FREQ = 0x53

# --- EQ frequency table (ISO R10 series, index -> Hz) ---

EQ_FREQ_TABLE: Tuple[int, ...] = (
    20, 25, 31, 40, 50, 63, 80, 100,
    125, 160, 200, 250, 315, 400, 500, 630,
    800, 1000, 1250, 1600, 2000, 2500, 3150, 4000,
    5000, 6300, 8000, 10000,
)


def roland_checksum(addr_and_data: Sequence[int]) -> int:
    """Compute Roland SysEx checksum over address + data bytes.

    Formula: (128 - (sum_of_bytes % 128)) % 128
    """
    return (128 - (sum(addr_and_data) % 128)) % 128


def build_sysex_multi(address: Sequence[int], data: Sequence[int]) -> bytes:
    """Build a complete SysEx DT1 message with a multi-byte payload.

    Args:
        address: 4-byte address (e.g. [0x60, 0x00, 0x00, 0x10]).
        data: One or more data bytes.

    Returns:
        Complete SysEx message as bytes.
    """
    addr_and_data = list(address) + list(data)
    checksum = roland_checksum(addr_and_data)
    return SYSEX_HEADER + bytes(addr_and_data) + bytes([checksum, SYSEX_END])


def build_sysex(addr_prefix: Tuple[int, ...], param: int, value: int) -> bytes:
    """Build a complete SysEx message for a single parameter write.

    Args:
        addr_prefix: 3-byte address prefix tuple, e.g. ADDR_PANEL.
        param: Parameter offset byte.
        value: Data value byte (0x00-0x7F).

    Returns:
        Complete SysEx message as bytes (16 bytes total).
    """
    addr_and_data = list(addr_prefix) + [param, value]
    checksum = roland_checksum(addr_and_data)
    return SYSEX_HEADER + bytes(addr_and_data) + bytes([checksum, SYSEX_END])
