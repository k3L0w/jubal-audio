"""Demucs model registry and stem mode definitions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

StemMode = Literal[2, 4, 6]


@dataclass(frozen=True)
class StemModeConfig:
    """Configuration for a supported separation mode."""

    stem_mode: StemMode
    demucs_model: str
    stems: tuple[str, ...]
    two_stems: str | None = None
    extension: str = "mp3"

    @property
    def cache_suffix(self) -> str:
        return f"{self.demucs_model}_{self.stem_mode}"


STEM_MODES: dict[StemMode, StemModeConfig] = {
    2: StemModeConfig(
        stem_mode=2,
        demucs_model="htdemucs",
        stems=("vocals", "no_vocals"),
        two_stems="vocals",
    ),
    4: StemModeConfig(
        stem_mode=4,
        demucs_model="htdemucs",
        stems=("vocals", "drums", "bass", "other"),
    ),
    6: StemModeConfig(
        stem_mode=6,
        demucs_model="htdemucs_6s",
        stems=("vocals", "drums", "bass", "guitar", "piano", "other"),
    ),
}

# Legacy RiffForge desktop UI labels (6-stem only).
LEGACY_STEM_UI: dict[str, dict[str, str]] = {
    "vocals": {"name": "🎤 VOZ", "color": "#ff00ff"},
    "drums": {"name": "🥁 BATERIA", "color": "#00d4ff"},
    "bass": {"name": "🎸 BAIXO", "color": "#00ffcc"},
    "guitar": {"name": "🎸 GUITARRA", "color": "#ffff00"},
    "piano": {"name": "🎹 TECLADO", "color": "#00ffff"},
    "other": {"name": "🎼 OUTROS", "color": "#7000ff"},
}


def get_stem_config(stem_mode: int) -> StemModeConfig:
    """Return stem configuration for *stem_mode* (2, 4, or 6)."""
    if stem_mode not in STEM_MODES:
        raise ValueError(f"Unsupported stem mode: {stem_mode}. Use 2, 4, or 6.")
    return STEM_MODES[stem_mode]  # type: ignore[index]
