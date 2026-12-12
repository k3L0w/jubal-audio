"""Checksum-based local cache for separation outputs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from jubal_engine.models import StemModeConfig


@dataclass(frozen=True)
class CacheLookup:
    """Result of a cache lookup."""

    hit: bool
    output_dir: Path
    cache_key: str


def build_cache_key(checksum: str, config: StemModeConfig) -> str:
    """Build deterministic cache key from checksum and stem configuration."""
    return f"{checksum}_{config.cache_suffix}"


def cache_root(output_root: str | Path) -> Path:
    """Return the checksum cache root directory."""
    return Path(output_root) / "cache"


def cache_dir(output_root: str | Path, cache_key: str) -> Path:
    """Return directory for a specific cache entry."""
    checksum = cache_key.split("_", 1)[0]
    prefix = checksum[:2]
    return cache_root(output_root) / prefix / checksum / cache_key


def legacy_output_dir(output_root: str | Path, config: StemModeConfig, song_name: str) -> Path:
    """Legacy RiffForge path: backend/output/{model}/{song_name}."""
    return Path(output_root) / config.demucs_model / song_name


def _stems_present(directory: Path, config: StemModeConfig) -> bool:
    if not directory.is_dir():
        return False
    return all((directory / f"{stem}.{config.extension}").is_file() for stem in config.stems)


def lookup_cache(
    output_root: str | Path,
    checksum: str,
    config: StemModeConfig,
    *,
    song_name: str | None = None,
) -> CacheLookup:
    """
    Look up cached separation output.

    Checks checksum cache first, then optional legacy filename path for migration.
    """
    key = build_cache_key(checksum, config)
    cached = cache_dir(output_root, key)
    if _stems_present(cached, config):
        return CacheLookup(hit=True, output_dir=cached, cache_key=key)

    if song_name:
        legacy = legacy_output_dir(output_root, config, song_name)
        if _stems_present(legacy, config):
            return CacheLookup(hit=True, output_dir=legacy, cache_key=key)

    return CacheLookup(hit=False, output_dir=cached, cache_key=key)


def promote_to_cache(source_dir: Path, cache_entry_dir: Path) -> Path:
    """
    Copy or reuse separation output at the checksum cache location.

    If Demucs wrote to *source_dir*, ensure files exist at *cache_entry_dir*.
    Returns the directory containing stem files.
    """
    cache_entry_dir.mkdir(parents=True, exist_ok=True)
    if source_dir.resolve() == cache_entry_dir.resolve():
        return cache_entry_dir

    for item in source_dir.iterdir():
        target = cache_entry_dir / item.name
        if item.is_file() and not target.exists():
            target.write_bytes(item.read_bytes())
    return cache_entry_dir
