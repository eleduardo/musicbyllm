"""Dataclass models representing a Katana Bass 110 preset configuration."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Optional

from .enums import AmpType, CompressorMode, CompressorType, DriveType


@dataclass
class AmpConfig:
    """Amplifier settings."""

    amp_type: AmpType = AmpType.FLAT
    gain: int = 50
    volume: int = 50


@dataclass
class EQConfig:
    """5-band EQ settings.

    Frequency indices refer to positions in protocol.EQ_FREQ_TABLE.
    """

    bass: int = 50
    low_mid: int = 50
    high_mid: int = 50
    treble: int = 50
    low_mid_freq: int = 0x0E   # 500 Hz
    high_mid_freq: int = 0x15  # 4 kHz


@dataclass
class CompressorConfig:
    """Compressor/limiter settings.

    Tone uses human values: -50 to +50 (encoding handled by builder).
    """

    mode: CompressorMode = CompressorMode.COMP
    comp_type: CompressorType = CompressorType.BOSS_COMP
    sustain: int = 50
    attack: int = 50
    tone: int = 0
    level: int = 50


@dataclass
class DriveConfig:
    """Drive/overdrive settings.

    Tone uses human values: -50 to +50 (encoding handled by builder).
    """

    drive_type: DriveType = DriveType.BLUES_OD
    amount: int = 50
    bottom: int = 50
    tone: int = 0
    level: int = 50
    direct_mix: int = 50


@dataclass
class KatanaPreset:
    """Complete preset for the Katana Bass 110."""

    name: str = "Default"
    amp: AmpConfig = field(default_factory=AmpConfig)
    eq: EQConfig = field(default_factory=EQConfig)
    compressor: CompressorConfig = field(default_factory=CompressorConfig)
    drive: DriveConfig = field(default_factory=DriveConfig)
    padding: bool = False
    shape_enabled: bool = False

    def to_json(self) -> str:
        """Serialize to JSON with enum names (not ints) for LLM readability."""
        d = asdict(self)
        # Replace enum int values with their names
        d["amp"]["amp_type"] = self.amp.amp_type.name
        d["compressor"]["mode"] = self.compressor.mode.name
        d["compressor"]["comp_type"] = self.compressor.comp_type.name
        d["drive"]["drive_type"] = self.drive.drive_type.name
        return json.dumps(d, indent=2)

    @classmethod
    def from_json(cls, json_str: str) -> KatanaPreset:
        """Deserialize from JSON, accepting enum names as strings."""
        d: Dict[str, Any] = json.loads(json_str)
        return cls(
            name=d.get("name", "Default"),
            amp=AmpConfig(
                amp_type=AmpType[d["amp"]["amp_type"]],
                gain=d["amp"]["gain"],
                volume=d["amp"]["volume"],
            ),
            eq=EQConfig(**d["eq"]),
            compressor=CompressorConfig(
                mode=CompressorMode[d["compressor"]["mode"]],
                comp_type=CompressorType[d["compressor"]["comp_type"]],
                sustain=d["compressor"]["sustain"],
                attack=d["compressor"]["attack"],
                tone=d["compressor"]["tone"],
                level=d["compressor"]["level"],
            ),
            drive=DriveConfig(
                drive_type=DriveType[d["drive"]["drive_type"]],
                amount=d["drive"]["amount"],
                bottom=d["drive"]["bottom"],
                tone=d["drive"]["tone"],
                level=d["drive"]["level"],
                direct_mix=d["drive"]["direct_mix"],
            ),
            padding=d.get("padding", False),
            shape_enabled=d.get("shape_enabled", False),
        )
