#!/usr/bin/env python3
"""Recompute the committed readiness snapshot from the contract catalog and current artifacts."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline.core import readiness  # noqa: E402


def main() -> int:
    derived = ROOT / "data" / "derived"
    document = readiness.compute(repo_root=ROOT, derived_root=derived, models_dir=ROOT / "models")
    size = readiness.write(derived, document)
    print(f"readiness: wrote {derived / 'readiness.json'} ({size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
