"""Headless Demucs separation core."""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from jubal_engine.cache import cache_dir, lookup_cache, promote_to_cache
from jubal_engine.checksum import compute_checksum
from jubal_engine.models import StemModeConfig, get_stem_config

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[float], None]


@dataclass
class SeparationResult:
    """Outcome of a separation run."""

    success: bool
    cache_hit: bool
    output_dir: Path
    checksum: str
    cache_key: str
    config: StemModeConfig
    duration_sec: float
    stem_paths: dict[str, Path] = field(default_factory=dict)
    error: str | None = None

    def to_job_payload(self, job_id: str, user_id: str) -> dict:
        """Serialize result fields for worker/API job updates."""
        return {
            "jobId": job_id,
            "userId": user_id,
            "uploadChecksum": self.checksum,
            "model": self.config.demucs_model,
            "stemMode": str(self.config.stem_mode),
            "cacheHit": self.cache_hit,
            "success": self.success,
            "durationSec": round(self.duration_sec, 3),
            "outputDir": str(self.output_dir),
            "stems": {name: str(path) for name, path in self.stem_paths.items()},
            "error": self.error,
        }


def _resolve_python_executable() -> str:
    return sys.executable


def _build_demucs_command(
    input_path: Path,
    output_dir: Path,
    config: StemModeConfig,
    *,
    mp3: bool,
    python_executable: str | None,
) -> list[str]:
    python = python_executable or _resolve_python_executable()
    cmd: list[str] = [python, "-m", "demucs", "-n", config.demucs_model, "-o", str(output_dir)]
    if mp3:
        cmd.append("--mp3")
    if config.two_stems:
        cmd.extend(["--two-stems", config.two_stems])
    cmd.append(str(input_path))
    return cmd


def _wrap_with_nice(cmd: list[str], nice_level: int | None) -> list[str]:
    if nice_level is None:
        return cmd
    if shutil.which("nice") is None:
        return cmd
    return ["nice", "-n", str(nice_level), *cmd]


def _run_demucs(
    cmd: list[str],
    progress_callback: ProgressCallback | None = None,
    timeout_sec: float | None = None,
) -> tuple[int, str]:
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    log_lines: list[str] = []
    assert process.stdout is not None

    def consume_output() -> None:
        for line in process.stdout:
            log_lines.append(line.rstrip())
            if progress_callback:
                match = re.search(r"(\d+)%", line)
                if match:
                    progress_callback(int(match.group(1)) / 100.0)

    reader = threading.Thread(target=consume_output, daemon=True)
    reader.start()
    try:
        return_code = process.wait(timeout=timeout_sec)
    except subprocess.TimeoutExpired:
        process.kill()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.terminate()
        tail = "\n".join(log_lines)[-1500:]
        return -9, f"{tail}\nWORKER_TIMEOUT: demucs subprocess exceeded limit"
    reader.join(timeout=5)
    return return_code, "\n".join(log_lines)


def _demucs_song_output_dir(output_root: Path, config: StemModeConfig, song_name: str) -> Path:
    return output_root / config.demucs_model / song_name


def _collect_stem_paths(
    directory: Path,
    config: StemModeConfig,
    *,
    extension: str | None = None,
) -> dict[str, Path]:
    ext = extension or config.extension
    paths: dict[str, Path] = {}
    for stem in config.stems:
        path = directory / f"{stem}.{ext}"
        if path.is_file():
            paths[stem] = path
    return paths


def separate_audio(
    input_path: str | Path,
    output_root: str | Path,
    *,
    stem_mode: int = 6,
    mp3: bool = True,
    nice_level: int | None = 10,
    python_executable: str | None = None,
    progress_callback: ProgressCallback | None = None,
    song_name: str | None = None,
    skip_cache: bool = False,
    timeout_sec: float | None = None,
) -> SeparationResult:
    """
    Separate *input_path* into stems using Demucs.

    Uses checksum cache under ``{output_root}/cache/`` unless *skip_cache* is True.
    """
    started = time.monotonic()
    input_file = Path(input_path).resolve()
    if not input_file.is_file():
        raise FileNotFoundError(f"Input file not found: {input_file}")

    config = get_stem_config(stem_mode)
    output_ext = "mp3" if mp3 else "wav"
    checksum = compute_checksum(input_file)
    resolved_song_name = song_name or input_file.stem
    out_root = Path(output_root).resolve()
    out_root.mkdir(parents=True, exist_ok=True)

    lookup = lookup_cache(out_root, checksum, config, song_name=resolved_song_name)
    if not skip_cache and lookup.hit:
        duration = time.monotonic() - started
        stem_paths = _collect_stem_paths(lookup.output_dir, config, extension=output_ext)
        logger.info(
            "cache_hit job checksum=%s key=%s stems=%d duration=%.2fs",
            checksum[:12],
            lookup.cache_key,
            len(stem_paths),
            duration,
        )
        return SeparationResult(
            success=True,
            cache_hit=True,
            output_dir=lookup.output_dir,
            checksum=checksum,
            cache_key=lookup.cache_key,
            config=config,
            duration_sec=duration,
            stem_paths=stem_paths,
        )

    demucs_out = out_root
    cmd = _build_demucs_command(
        input_file,
        demucs_out,
        config,
        mp3=mp3,
        python_executable=python_executable,
    )
    cmd = _wrap_with_nice(cmd, nice_level)

    logger.info(
        "separation_start checksum=%s model=%s stem_mode=%s mp3=%s timeoutSec=%s",
        checksum[:12],
        config.demucs_model,
        config.stem_mode,
        mp3,
        timeout_sec,
    )
    logger.info(
        "demucs_command model=%s stem_mode=%s two_stems=%s mp3=%s",
        config.demucs_model,
        config.stem_mode,
        config.two_stems,
        mp3,
    )
    return_code, logs = _run_demucs(cmd, progress_callback, timeout_sec=timeout_sec)
    duration = time.monotonic() - started

    if return_code == -9:
        logger.error("separation_timeout return_code=%s", return_code)
    elif return_code != 0:
        logger.error("separation_failed return_code=%s", return_code)

    if return_code != 0:
        return SeparationResult(
            success=False,
            cache_hit=False,
            output_dir=lookup.output_dir,
            checksum=checksum,
            cache_key=lookup.cache_key,
            config=config,
            duration_sec=duration,
            error=logs[-2000:] if logs else f"demucs exited with code {return_code}",
        )

    raw_output = _demucs_song_output_dir(demucs_out, config, resolved_song_name)
    if not raw_output.is_dir():
        return SeparationResult(
            success=False,
            cache_hit=False,
            output_dir=lookup.output_dir,
            checksum=checksum,
            cache_key=lookup.cache_key,
            config=config,
            duration_sec=duration,
            error=f"Expected Demucs output directory missing: {raw_output}",
        )

    final_dir = promote_to_cache(raw_output, cache_dir(out_root, lookup.cache_key))
    stem_paths = _collect_stem_paths(final_dir, config, extension=output_ext)
    missing = [stem for stem in config.stems if stem not in stem_paths]
    if missing:
        return SeparationResult(
            success=False,
            cache_hit=False,
            output_dir=final_dir,
            checksum=checksum,
            cache_key=lookup.cache_key,
            config=config,
            duration_sec=duration,
            stem_paths=stem_paths,
            error=f"Missing stems after separation: {', '.join(missing)}",
        )

    logger.info(
        "separation_complete checksum=%s duration=%.2fs stems=%d",
        checksum[:12],
        duration,
        len(stem_paths),
    )
    return SeparationResult(
        success=True,
        cache_hit=False,
        output_dir=final_dir,
        checksum=checksum,
        cache_key=lookup.cache_key,
        config=config,
        duration_sec=duration,
        stem_paths=stem_paths,
    )
