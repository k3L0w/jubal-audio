"""Tests for stem mode model registry."""

import pytest

from jubal_engine.models import STEM_MODES, get_stem_config


def test_stem_modes_registered() -> None:
    assert set(STEM_MODES.keys()) == {2, 4, 6}


def test_six_stem_config_matches_legacy() -> None:
    config = get_stem_config(6)
    assert config.demucs_model == "htdemucs_6s"
    assert config.stems == ("vocals", "drums", "bass", "guitar", "piano", "other")


def test_two_stem_uses_vocals_split() -> None:
    config = get_stem_config(2)
    assert config.two_stems == "vocals"
    assert config.stems == ("vocals", "no_vocals")


def test_invalid_stem_mode_raises() -> None:
    with pytest.raises(ValueError, match="Unsupported stem mode"):
        get_stem_config(8)
