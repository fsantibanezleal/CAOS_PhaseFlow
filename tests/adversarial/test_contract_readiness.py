"""Adversarial checks for stale and malformed release evidence."""

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline.core.readiness import compute  # noqa: E402

VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
NEXT = "0." + str(int(VERSION.split(".")[1]) + 1).zfill(2) + ".000"


def test_readiness_marks_old_case_index_stale(tmp_path: Path) -> None:
    """An old bake cannot look ready after the product version changes."""
    shutil.copytree(ROOT / "docs/contracts", tmp_path / "docs/contracts")
    (tmp_path / "VERSION").write_text(NEXT + "\n", encoding="utf-8")
    index_path = tmp_path / "data/derived/manifests/index.json"
    index_path.parent.mkdir(parents=True)
    index_path.write_text(json.dumps({
        "schema": "phaseflow.index/v1",
        "engine_version": VERSION,
        "n_cases": 0,
        "cases": [],
    }), encoding="utf-8")
    snapshot = compute(tmp_path)
    case_index = next(item for item in snapshot["contracts"] if item["id"] == "case-index")
    assert case_index["state"] == "stale"
    assert VERSION in case_index["reason"]["en"]


def test_missing_index_fails_closed_for_trace_evidence(tmp_path: Path) -> None:
    """Without an index the expected trace inventory is unknown, not ready."""
    shutil.copytree(ROOT / "docs/contracts", tmp_path / "docs/contracts")
    (tmp_path / "VERSION").write_text(VERSION + "\n", encoding="utf-8")
    snapshot = compute(tmp_path)
    traces = next(item for item in snapshot["contracts"] if item["id"] == "schedule-trace")
    assert traces["state"] == "missing"
    assert traces["missing"] == ["data/derived/manifests/index.json"]


def test_staged_static_documents_are_resolved_from_the_trusted_checkout(tmp_path: Path) -> None:
    """A staged copy cannot supply repository-static evidence that is absent from the trusted source checkout."""
    stage = tmp_path / "stage"
    shutil.copytree(ROOT / "docs/contracts", stage / "docs/contracts")
    (stage / "VERSION").write_text(VERSION + "\n", encoding="utf-8")
    catalog = stage / "docs/contracts/catalog.md"
    lines = catalog.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        if line.startswith("|") and line.split("|")[1].strip() == "expected-time-ablation":
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            cells[5] = "manuscripts/static-evidence.json"
            lines[index] = "| " + " | ".join(cells) + " |"
            break
    else:
        raise AssertionError("the catalog has no expected-time-ablation row")
    catalog.write_text("\n".join(lines) + "\n", encoding="utf-8")

    staged_document = stage / "manuscripts/static-evidence.json"
    staged_document.parent.mkdir(parents=True)
    staged_document.write_text("{}\n", encoding="utf-8")
    trusted = tmp_path / "trusted-source"
    snapshot = compute(stage, static_root=trusted)
    row = next(item for item in snapshot["contracts"] if item["id"] == "expected-time-ablation")
    assert row["state"] == "missing"

    trusted_document = trusted / "manuscripts/static-evidence.json"
    trusted_document.parent.mkdir(parents=True)
    trusted_document.write_text("{}\n", encoding="utf-8")
    snapshot = compute(stage, static_root=trusted)
    row = next(item for item in snapshot["contracts"] if item["id"] == "expected-time-ablation")
    assert row["state"] == "available"
