"""Contract tests for the fresh frontier-component study allocation."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline.model.frontier_ablation_protocol import (  # noqa: E402
    allocate_ablation_rows,
    graph_input_digest,
    validate_ablation_manifest,
)
from pipeline.model.frontier_data import generate_graph  # noqa: E402
from pipeline.model.frontier_splits import build_split_manifest  # noqa: E402


def _manifest():
    base = build_split_manifest(["case-a"])
    rows = allocate_ablation_rows(base)
    for split in ("train", "validation", "test", "pilot"):
        for row in rows[split]:
            row["row_digest"] = "a" * 64
    return {
        "generator_version": "frontier-graphs/1.0.0",
        "product_case_ids": ["case-a"],
        "size_contract": {"train": [32, 4096], "validation": [32, 4096],
                           "test": [32, 8192], "pilot": [32, 8192]},
        **rows,
    }


def test_fresh_ablation_allocation_has_disjoint_seed_ranges_and_exact_cells():
    manifest = _manifest()
    counts = validate_ablation_manifest(manifest)
    assert counts == {"train": 1000, "validation": 200, "test": 500, "pilot": 40}
    assert {row["seed"] for row in manifest["train"]} == set(range(700_000, 701_000))
    assert {row["seed"] for row in manifest["validation"]} == set(range(710_000, 710_200))
    assert {row["seed"] for row in manifest["test"]} == set(range(720_000, 720_500))
    assert {row["seed"] for row in manifest["pilot"]} == set(range(730_000, 730_040))


def test_ablation_allocation_rejects_changed_test_size_points():
    manifest = _manifest()
    manifest["test"][0]["size"] += 1
    with pytest.raises(ValueError, match="20 complete family-size cells"):
        validate_ablation_manifest(manifest)


def test_generated_graph_digest_is_stable_and_binds_graph_input():
    first = {"seed": 720_000, "family": "funnel", "size": 32}
    digest = graph_input_digest(first)
    assert digest == graph_input_digest(first)
    assert digest != graph_input_digest({**first, "seed": first["seed"] + 1})
    graph = generate_graph(first["seed"], first["family"], first["size"])
    assert graph.instance.values.shape == (32,)
