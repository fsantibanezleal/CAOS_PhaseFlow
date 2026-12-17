from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline.model.frontier_ablation_statistics import (  # noqa: E402
    holm_adjust,
    paired_cell_statistics,
)


def _cells() -> tuple[list[str], list[int]]:
    families: list[str] = []
    sizes: list[int] = []
    for size in range(20):
        families.extend(["funnel"] * 25)
        sizes.extend([size] * 25)
    return families, sizes


def test_paired_cell_summary_has_equal_cell_weight_and_zero_effect_p_one() -> None:
    families, sizes = _cells()
    comparison = np.zeros(500)
    full = np.zeros(500)
    result = paired_cell_statistics(
        full, comparison, families, sizes, replicates=100, null_replicates=500,
    )
    assert result["mean_difference_equal_cell_weight"] == pytest.approx(0.0)
    assert result["null_centered_test"]["p_value"] == 1.0
    assert result["interval"]["lower"] == pytest.approx(0.0)
    assert len(result["cells"]) == 20

    shifted = paired_cell_statistics(
        np.full(500, 0.25), comparison, families, sizes, replicates=100, null_replicates=500,
    )
    assert shifted["mean_difference_equal_cell_weight"] == pytest.approx(0.25)
    assert shifted["interval"]["lower"] == pytest.approx(0.25)


def test_incomplete_or_unbalanced_cells_are_rejected() -> None:
    families, sizes = _cells()
    invalid_sizes = sizes.copy()
    invalid_sizes[-1] = invalid_sizes[0]
    with pytest.raises(ValueError, match="20 cells"):
        paired_cell_statistics(np.zeros(500), np.zeros(500), families, invalid_sizes)


def test_holm_step_down_is_monotone_and_preserves_keys() -> None:
    adjusted = holm_adjust({"a": 0.01, "b": 0.04, "c": 0.03, "d": 0.2})
    assert list(adjusted) == ["a", "b", "c", "d"]
    assert adjusted == {"a": 0.04, "b": 0.09, "c": 0.09, "d": 0.2}


def test_holm_rejects_non_finite_probability() -> None:
    with pytest.raises(ValueError, match="finite p-values"):
        holm_adjust({"bad": float("nan")})
