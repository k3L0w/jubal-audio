"""Tests for subprocess timeout in Demucs runner."""

from unittest.mock import MagicMock, patch

from jubal_engine.separate import _run_demucs


def test_run_demucs_timeout_kills_child() -> None:
    process = MagicMock()
    process.stdout = iter([])
    process.wait.side_effect = [
        __import__("subprocess").TimeoutExpired(cmd=["demucs"], timeout=1),
        0,
    ]

    with patch("jubal_engine.separate.subprocess.Popen", return_value=process):
        code, logs = _run_demucs(["demucs"], timeout_sec=1)

    process.kill.assert_called_once()
    assert code == -9
    assert "WORKER_TIMEOUT" in logs
