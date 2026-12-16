"""Tests for the preflight's seed-only metadata reader."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from check_frontier_seed_reuse import seeds_in_file  # noqa: E402


def test_seed_scanner_extracts_seed_fields_without_returning_outcome_values(tmp_path: Path):
    record = tmp_path / "receipt.json"
    record.write_text(
        '{"seed":720001,"seeds":[720002,720003],"npv":987654321,"accuracy":0.75}\n',
        encoding="utf-8",
    )
    assert seeds_in_file(record, chunk_bytes=16) == {720001, 720002, 720003}
