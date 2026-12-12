"""SHA-256 checksum utilities for cache keys."""

from __future__ import annotations

import hashlib
from pathlib import Path

CHUNK_SIZE = 1024 * 1024


def compute_checksum(file_path: str | Path) -> str:
    """Return lowercase hex SHA-256 of *file_path* contents."""
    path = Path(file_path)
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()
