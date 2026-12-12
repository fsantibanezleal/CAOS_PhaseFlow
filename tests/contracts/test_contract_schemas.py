"""The published schemas describe the JSON documents consumed by PhaseFlow."""

import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]


def test_every_catalogued_document_matches_its_schema() -> None:
    """Keep the standalone release gate exercised through pytest as well."""
    import subprocess
    import sys

    subprocess.run([sys.executable, "scripts/check_contracts.py", "docs/contracts/catalog.md", "--repo-root", "."], cwd=ROOT, check=True)


def test_manifest_schema_rejects_missing_identity() -> None:
    """A document without its case identity must never pass as a manifest."""
    schema = json.loads((ROOT / "docs/contracts/schemas/manifest.schema.json").read_text())
    validator = Draft202012Validator(schema)
    assert list(validator.iter_errors({"schema": "phaseflow.manifest/v1"}))


def test_expected_time_ablation_schema_requires_complete_synthetic_case_data() -> None:
    """The manuscript supplement keeps its split, case inventory and claim boundary explicit."""
    schema = json.loads((ROOT / "docs/contracts/schemas/expected-time-ablation.schema.json").read_text())
    validator = Draft202012Validator(schema)
    record_path = ROOT / "manuscripts/bs1-expected-time-policy/supplement/expected-time-ablations.json"
    record = json.loads(record_path.read_text(encoding="utf-8"))
    assert not list(validator.iter_errors(record))

    missing_case = json.loads(json.dumps(record))
    missing_case["paired_case_ratios"].pop(next(iter(missing_case["paired_case_ratios"])))
    assert list(validator.iter_errors(missing_case))

    altered_scope = json.loads(json.dumps(record))
    altered_scope["claim_boundary"] = "MineLib product cases and operational outcomes"
    assert list(validator.iter_errors(altered_scope))
