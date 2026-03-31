"""Enumerated types for Katana Bass 110 parameters.

Each member's int value corresponds to the SysEx data byte sent to the device.
"""

from enum import IntEnum


class AmpType(IntEnum):
    VINTAGE = 0x00
    FLAT = 0x01
    MODERN = 0x02


class Bank(IntEnum):
    GREEN = 0x00
    RED = 0x01
    YELLOW = 0x02


class CompressorMode(IntEnum):
    COMP = 0x00
    LIMITER = 0x01


class CompressorType(IntEnum):
    BOSS_COMP = 0x00
    HI_BAND = 0x01
    LIGHT = 0x02
    DIGITAL_COMP = 0x03
    ORANGE = 0x04
    FAT = 0x05
    MILD = 0x06


class DriveType(IntEnum):
    BLUES_OD = 0x00
    NATURAL = 0x01
    GUV = 0x02
    METAL_ZONE = 0x03
    MUFF_FUZZ = 0x04
    BOOSTER = 0x05
    OVERDRIVE = 0x06
    DISTORTION = 0x07
    BASS_MT = 0x08
    BASS_FUZZ = 0x09
    HI_BAND_DRV = 0x0A
    BASS_DRV = 0x0B
    BASS_DI = 0x0C
