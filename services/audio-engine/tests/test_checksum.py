"""Tests for checksum utilities."""

from pathlib import Path

from jubal_engine.checksum import compute_checksum


def test_compute_checksum_deterministic(tmp_path: Path) -> None:
    audio = tmp_path / "sample.bin"
    audio.write_bytes(b"jubal-audio-test-bytes")
    first = compute_checksum(audio)
    second = compute_checksum(audio)
    assert first == second
    assert len(first) == 64


def test_compute_checksum_differs_for_different_content(tmp_path: Path) -> None:
    a = tmp_path / "a.bin"
    b = tmp_path / "b.bin"
    a.write_bytes(b"aaa")
    b.write_bytes(b"bbb")
    assert compute_checksum(a) != compute_checksum(b)
