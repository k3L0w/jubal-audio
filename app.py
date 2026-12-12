#!/usr/bin/env python3
"""
Legacy desktop launcher — Jubal Audio / RiffForge reference UI.

Run from repo root:
    python app.py

Cloud product development continues in apps/web (Sprint 2+).
"""

from __future__ import annotations

import runpy
from pathlib import Path

LEGACY_APP = Path(__file__).resolve().parent / "apps" / "desktop-legacy" / "app.py"

if __name__ == "__main__":
    runpy.run_path(str(LEGACY_APP), run_name="__main__")
