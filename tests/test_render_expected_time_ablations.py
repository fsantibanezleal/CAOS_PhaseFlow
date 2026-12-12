from __future__ import annotations

import sys
from itertools import product
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.render_expected_time_ablations import (  # noqa: E402
    EXPECTED_ARCHETYPES, EXPECTED_CANDIDATES, EXPECTED_SCENARIOS, EXPECTED_SEEDS,
    EXPECTED_SIZES, render, validate_record,
)


def make_record() -> dict:
    names = EXPECTED_CANDIDATES
    rows = {}
    for archetype, seed, (period, rate), (size, n_blocks) in product(
        EXPECTED_ARCHETYPES, sorted(EXPECTED_SEEDS), EXPECTED_SCENARIOS, EXPECTED_SIZES
    ):
        key = f"train-{archetype}-{seed}-{period}-{rate:g}-{size}"
        rows[key] = {
            "seed": seed, "archetype": archetype, "n_blocks": n_blocks,
            "periods": period, "rate": rate,
            "ratios": {name: -0.151 if name == "drop_depth_grade_radial" else 0.94 for name in names},
        }
    summaries = {}
    for name in names:
        value = -0.151 if name == "drop_depth_grade_radial" else 0.94
        summaries[name] = {
            "mean": value,
            "median": value,
            "p10": value,
            "minimum": value,
            "failure_count_below_0_90": 432 if value < 0.90 else 0,
            "failure_fraction_below_0_90": 1.0 if value < 0.90 else 0.0,
            "deposit_seed_mean_ratios": {str(seed): value for seed in (211, 223, 227, 229, 233, 239)},
            "deposit_seed_mean_cluster_bootstrap_95_percentile_interval": [value, value],
        }
    return {
        "schema": "phaseflow.expected-time-ablations/v1",
        "holdout_seeds": sorted(EXPECTED_SEEDS),
        "paired_case_ratios": rows,
        "results": summaries,
        "candidate_model_sha256": {name: "a" * 64 for name in names},
        "cache_sha256": {"train": "b" * 64, "holdout": "c" * 64},
        "source_sha256": {"ablation_runner": "d" * 64, "training_program": "e" * 64},
        "baseline_model_sha256": "f" * 64,
    }


def test_render_table_preserves_cluster_interval_and_negative_case_values():
    output = render(make_record(), "f" * 64)

    assert "0.940 [0.940, 0.940]" in output
    assert "-0.151" in output
    assert r"432/432 (100.0\%)" in output
    assert "record_sha256=" + "f" * 64 in output
    assert r"\begin{table}[!htbp]" in output
    assert r"\footnotesize" in output
    assert r"\setlength{\tabcolsep}{2pt}" in output


def test_validate_record_rejects_missing_holdout_case():
    record = make_record()
    record["paired_case_ratios"].pop(next(iter(record["paired_case_ratios"])))

    with pytest.raises(ValueError, match="432 frozen holdout cases"):
        validate_record(record)


def test_validate_record_rejects_a_failed_case_instead_of_omitting_it():
    record = make_record()
    record["paired_case_ratios"][next(iter(record["paired_case_ratios"]))]["failure"] = "infeasible"

    with pytest.raises(ValueError, match="failed held-out case"):
        validate_record(record)


def test_validate_record_rejects_forged_bootstrap_interval():
    record = make_record()
    record["results"]["full_ensemble"]["deposit_seed_mean_cluster_bootstrap_95_percentile_interval"] = [0.1, 0.2]

    with pytest.raises(ValueError, match="bootstrap interval does not reconcile"):
        validate_record(record)


def test_validate_record_rejects_invalid_recorded_source_digest():
    record = make_record()
    record["source_sha256"]["ablation_runner"] = "not-a-digest"

    with pytest.raises(ValueError, match="invalid source SHA-256"):
        validate_record(record)
