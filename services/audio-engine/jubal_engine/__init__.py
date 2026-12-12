"""Jubal Audio separation engine — headless Demucs wrapper."""

from jubal_engine.models import STEM_MODES, get_stem_config
from jubal_engine.separate import SeparationResult, separate_audio

__all__ = [
    "STEM_MODES",
    "get_stem_config",
    "SeparationResult",
    "separate_audio",
]

__version__ = "0.1.0"
