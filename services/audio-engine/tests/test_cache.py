"""Tests for checksum cache lookup."""

from pathlib import Path

from jubal_engine.cache import build_cache_key, lookup_cache
from jubal_engine.models import get_stem_config


def test_cache_miss_when_empty(tmp_path: Path) -> None:
    config = get_stem_config(6)
    checksum = "a" * 64
    lookup = lookup_cache(tmp_path, checksum, config)
    assert lookup.hit is False
    assert lookup.cache_key == build_cache_key(checksum, config)


def test_cache_hit_when_stems_present(tmp_path: Path) -> None:
    config = get_stem_config(6)
    checksum = "b" * 64
    lookup = lookup_cache(tmp_path, checksum, config)
    for stem in config.stems:
        (lookup.output_dir / f"{stem}.mp3").parent.mkdir(parents=True, exist_ok=True)
        (lookup.output_dir / f"{stem}.mp3").write_bytes(b"mp3")
    second = lookup_cache(tmp_path, checksum, config)
    assert second.hit is True


def test_legacy_filename_cache_hit(tmp_path: Path) -> None:
    config = get_stem_config(6)
    checksum = "c" * 64
    legacy = tmp_path / config.demucs_model / "My Song"
    legacy.mkdir(parents=True)
    for stem in config.stems:
        (legacy / f"{stem}.mp3").write_bytes(b"mp3")
    lookup = lookup_cache(tmp_path, checksum, config, song_name="My Song")
    assert lookup.hit is True
    assert lookup.output_dir == legacy
