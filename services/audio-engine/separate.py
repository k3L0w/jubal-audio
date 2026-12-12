#!/usr/bin/env python3
"""CLI entry point for Jubal Audio stem separation."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

# Allow running without package install: `python services/audio-engine/separate.py`
_ENGINE_ROOT = Path(__file__).resolve().parent
if str(_ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(_ENGINE_ROOT))

from jubal_engine.separate import separate_audio  # noqa: E402


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Jubal Audio — separate audio into stems using Demucs.",
    )
    parser.add_argument("--input", "-i", required=True, help="Path to input audio file")
    parser.add_argument(
        "--output",
        "-o",
        default="backend/output",
        help="Output root directory (default: backend/output)",
    )
    parser.add_argument(
        "--stems",
        type=int,
        choices=[2, 4, 6],
        default=6,
        help="Stem mode: 2, 4, or 6 (default: 6)",
    )
    parser.add_argument(
        "--model",
        help="Deprecated — stem mode selects the Demucs model automatically",
    )
    parser.add_argument(
        "--no-mp3",
        action="store_true",
        help="Emit WAV instead of MP3",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Skip checksum cache lookup",
    )
    parser.add_argument(
        "--no-nice",
        action="store_true",
        help="Do not lower process priority with nice(1)",
    )
    parser.add_argument(
        "--job-id",
        default="cli",
        help="Job identifier for structured logs (default: cli)",
    )
    parser.add_argument(
        "--user-id",
        default="local",
        help="User identifier for structured logs (default: local)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print SeparationResult as JSON on stdout",
    )
    parser.add_argument("--verbose", "-v", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    _configure_logging(args.verbose)

    def on_progress(value: float) -> None:
        pct = int(value * 100)
        print(f"\rProgress: {pct:3d}%", end="", flush=True)

    try:
        result = separate_audio(
            args.input,
            args.output,
            stem_mode=args.stems,
            mp3=not args.no_mp3,
            nice_level=None if args.no_nice else 10,
            progress_callback=on_progress if sys.stdout.isatty() else None,
            skip_cache=args.no_cache,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if sys.stdout.isatty():
        print()

    payload = result.to_job_payload(args.job_id, args.user_id)

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        status = "OK" if result.success else "FAILED"
        cache = "cache_hit" if result.cache_hit else "processed"
        print(f"{status} ({cache}) — {len(result.stem_paths)} stems in {result.duration_sec:.1f}s")
        print(f"Output: {result.output_dir}")
        if result.error:
            print(f"Error: {result.error}", file=sys.stderr)

    return 0 if result.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
