"""Tests for separation core (mocked Demucs subprocess)."""

from pathlib import Path
from unittest.mock import patch

import pytest

from jubal_engine.models import get_stem_config
from jubal_engine.separate import separate_audio


def _fake_demucs_output(
    output_root: Path, config, song_name: str, *, extension: str = "mp3"
) -> None:
    target = output_root / config.demucs_model / song_name
    target.mkdir(parents=True, exist_ok=True)
    for stem in config.stems:
        (target / f"{stem}.{extension}").write_bytes(b"fake-stem")


def test_separate_audio_cache_hit_skips_subprocess(tmp_path: Path) -> None:
    input_file = tmp_path / "song.mp3"
    input_file.write_bytes(b"fake-audio-content-for-cache-test")
    config = get_stem_config(6)
    output_root = tmp_path / "out"

    def fake_run(cmd, progress_callback=None, timeout_sec=None):
        _fake_demucs_output(output_root, config, "song")
        return 0, ""

    with patch("jubal_engine.separate._run_demucs", side_effect=fake_run) as run_demucs:
        first = separate_audio(input_file, output_root, stem_mode=6)
        assert first.success is True
        assert first.cache_hit is False
        assert run_demucs.call_count == 1

        second = separate_audio(input_file, output_root, stem_mode=6)
        assert second.success is True
        assert second.cache_hit is True
        assert run_demucs.call_count == 1


def test_separate_audio_failure_returns_error(tmp_path: Path) -> None:
    input_file = tmp_path / "fail.mp3"
    input_file.write_bytes(b"will-fail")

    with patch("jubal_engine.separate._run_demucs", return_value=(1, "boom")):
        result = separate_audio(input_file, tmp_path / "out", stem_mode=6, skip_cache=True)
    assert result.success is False
    assert result.error is not None


def test_separate_audio_success_collects_stems(tmp_path: Path) -> None:
    input_file = tmp_path / "ok.mp3"
    input_file.write_bytes(b"ok-audio")
    config = get_stem_config(6)
    output_root = tmp_path / "out"

    def fake_run(cmd, progress_callback=None, timeout_sec=None):
        song_name = "ok"
        _fake_demucs_output(output_root, config, song_name)
        if progress_callback:
            progress_callback(1.0)
        return 0, "100%"

    with patch("jubal_engine.separate._run_demucs", side_effect=fake_run):
        result = separate_audio(input_file, output_root, stem_mode=6, skip_cache=True)

    assert result.success is True
    assert len(result.stem_paths) == 6
    assert result.stem_paths["vocals"].is_file()


def test_job_payload_shape(tmp_path: Path) -> None:
    input_file = tmp_path / "payload.mp3"
    input_file.write_bytes(b"x")

    with patch("jubal_engine.separate._run_demucs") as run_demucs:
        config = get_stem_config(6)
        def fake_run(cmd, progress_callback=None, timeout_sec=None):
            _fake_demucs_output(tmp_path / "out", config, "payload")
            return 0, ""
        run_demucs.side_effect = fake_run
        result = separate_audio(input_file, tmp_path / "out", stem_mode=6, skip_cache=True)

    payload = result.to_job_payload("job-1", "user-1")
    assert payload["jobId"] == "job-1"
    assert payload["userId"] == "user-1"
    assert payload["stemMode"] == "6"
    assert payload["success"] is True
    assert "vocals" in payload["stems"]


@pytest.mark.parametrize("stem_mode,extension", [(2, "wav"), (4, "wav"), (6, "wav")])
def test_separate_audio_wav_output_discovery(tmp_path: Path, stem_mode: int, extension: str) -> None:
    input_file = tmp_path / "wav_input.wav"
    input_file.write_bytes(b"wav-audio-content")
    config = get_stem_config(stem_mode)
    output_root = tmp_path / "out"

    def fake_run(cmd, progress_callback=None, timeout_sec=None):
        _fake_demucs_output(output_root, config, "wav_input", extension=extension)
        return 0, "100%"

    with patch("jubal_engine.separate._run_demucs", side_effect=fake_run):
        result = separate_audio(
            input_file,
            output_root,
            stem_mode=stem_mode,
            mp3=False,
            skip_cache=True,
        )

    assert result.success is True
    assert len(result.stem_paths) == len(config.stems)
    for stem in config.stems:
        assert result.stem_paths[stem].suffix == f".{extension}"


def test_separate_audio_missing_wav_stems_returns_error(tmp_path: Path) -> None:
    input_file = tmp_path / "partial.wav"
    input_file.write_bytes(b"partial")
    config = get_stem_config(2)
    output_root = tmp_path / "out"

    def fake_run(cmd, progress_callback=None, timeout_sec=None):
        target = output_root / config.demucs_model / "partial"
        target.mkdir(parents=True, exist_ok=True)
        (target / "vocals.wav").write_bytes(b"x")
        return 0, ""

    with patch("jubal_engine.separate._run_demucs", side_effect=fake_run):
        result = separate_audio(input_file, output_root, stem_mode=2, mp3=False, skip_cache=True)

    assert result.success is False
    assert "Missing stems" in (result.error or "")
    assert "no_vocals" in (result.error or "")


def test_separate_audio_timeout_error(tmp_path: Path) -> None:
    input_file = tmp_path / "slow.wav"
    input_file.write_bytes(b"slow")

    with patch(
        "jubal_engine.separate._run_demucs",
        return_value=(-9, "WORKER_TIMEOUT: demucs subprocess exceeded limit"),
    ):
        result = separate_audio(input_file, tmp_path / "out", stem_mode=2, mp3=False, skip_cache=True)

    assert result.success is False
    assert "WORKER_TIMEOUT" in (result.error or "")
