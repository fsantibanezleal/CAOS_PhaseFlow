"""Frozen paired-cell summaries for the frontier ablation study."""
from __future__ import annotations

import math

import numpy as np

BOOTSTRAP_REPLICATES = 10_000
NULL_REPLICATES = 100_000
INFERENCE_SEED = 5519


def _cell_means(
    differences: np.ndarray, cells: np.ndarray, *, expected_cells: int, min_per_cell: int,
) -> tuple[list[tuple[str, int]], list[np.ndarray]]:
    keys = sorted({(str(family), int(size)) for family, size in cells.tolist()})
    groups = [differences[(cells[:, 0] == family) & (cells[:, 1] == size)] for family, size in keys]
    if len(keys) != expected_cells or any(len(group) < min_per_cell for group in groups):
        raise ValueError(f"the paired statistic requires {expected_cells} cells with at least {min_per_cell} rows each")
    return keys, groups


def paired_cell_statistics(
    full_values: np.ndarray,
    comparison_values: np.ndarray,
    families: list[str],
    sizes: list[int],
    *,
    replicates: int = BOOTSTRAP_REPLICATES,
    null_replicates: int = NULL_REPLICATES,
    seed: int = INFERENCE_SEED,
    expected_cells: int = 20,
    min_per_cell: int = 25,
) -> dict:
    """Return the equal-cell paired mean, stratified interval, and null-centred p-value."""
    full = np.asarray(full_values, dtype=np.float64)
    comparison = np.asarray(comparison_values, dtype=np.float64)
    if (full.ndim != 1 or comparison.shape != full.shape or len(families) != len(full)
            or len(sizes) != len(full) or not np.isfinite(full).all()
            or not np.isfinite(comparison).all() or replicates < 1 or null_replicates < 1):
        raise ValueError("paired finite outcomes, aligned cells, and positive replicate counts are required")
    differences = full - comparison
    cells = np.column_stack((np.asarray(families, dtype=object), np.asarray(sizes, dtype=np.int64)))
    keys, groups = _cell_means(
        differences, cells, expected_cells=expected_cells, min_per_cell=min_per_cell,
    )
    observed = float(np.mean([group.mean() for group in groups]))
    interval_rng = np.random.default_rng(seed)
    null_rng = np.random.default_rng(seed)

    bootstrap = np.empty(replicates, dtype=np.float64)
    batch_size = 1_000
    for start in range(0, replicates, batch_size):
        count = min(batch_size, replicates - start)
        cell_means = np.empty((count, len(groups)), dtype=np.float64)
        for index, group in enumerate(groups):
            picks = interval_rng.integers(0, len(group), size=(count, len(group)))
            cell_means[:, index] = group[picks].mean(axis=1)
        bootstrap[start:start + count] = cell_means.mean(axis=1)

    null_centered = [group - group.mean() for group in groups]
    exceedances = 0
    for start in range(0, null_replicates, batch_size):
        count = min(batch_size, null_replicates - start)
        cell_means = np.empty((count, len(groups)), dtype=np.float64)
        for index, group in enumerate(null_centered):
            picks = null_rng.integers(0, len(group), size=(count, len(group)))
            cell_means[:, index] = group[picks].mean(axis=1)
        exceedances += int(np.count_nonzero(np.abs(cell_means.mean(axis=1)) >= abs(observed)))

    lower, upper = np.quantile(bootstrap, [0.025, 0.975])
    return {
        "unit": "paired-seed-within-family-size-cell",
        "cells": [{"family": family, "size": size, "n": len(groups[index]),
                   "mean_difference": float(groups[index].mean())}
                  for index, (family, size) in enumerate(keys)],
        "seeds": int(len(full)), "min_seeds_per_cell": min(len(group) for group in groups),
        "mean_difference_equal_cell_weight": observed,
        "interval": {"confidence_level": 0.95, "replicates": replicates,
                     "rng_seed": seed, "lower": float(lower), "upper": float(upper)},
        "null_centered_test": {"two_sided": True, "replicates": null_replicates,
                               "rng_seed": seed, "exceedances": exceedances,
                               "p_value": (1 + exceedances) / (null_replicates + 1)},
    }


def paired_cell_interval(
    full_values: np.ndarray,
    comparison_values: np.ndarray,
    families: list[str],
    sizes: list[int],
    *,
    replicates: int = BOOTSTRAP_REPLICATES,
    seed: int = INFERENCE_SEED,
    min_per_cell: int = 25,
) -> dict:
    """Return an equal-cell paired bootstrap interval without a hypothesis test."""
    full = np.asarray(full_values, dtype=np.float64)
    comparison = np.asarray(comparison_values, dtype=np.float64)
    if (full.ndim != 1 or comparison.shape != full.shape or len(families) != len(full)
            or len(sizes) != len(full) or not np.isfinite(full).all()
            or not np.isfinite(comparison).all() or replicates < 1):
        raise ValueError("paired finite outcomes, aligned cells, and positive replicate counts are required")
    differences = full - comparison
    cells = np.column_stack((np.asarray(families, dtype=object), np.asarray(sizes, dtype=np.int64)))
    keys, groups = _cell_means(differences, cells, expected_cells=20, min_per_cell=min_per_cell)
    observed = float(np.mean([group.mean() for group in groups]))
    rng = np.random.default_rng(seed)
    bootstrap = np.empty(replicates, dtype=np.float64)
    batch_size = 1_000
    for start in range(0, replicates, batch_size):
        count = min(batch_size, replicates - start)
        cell_means = np.empty((count, len(groups)), dtype=np.float64)
        for index, group in enumerate(groups):
            picks = rng.integers(0, len(group), size=(count, len(group)))
            cell_means[:, index] = group[picks].mean(axis=1)
        bootstrap[start:start + count] = cell_means.mean(axis=1)
    lower, upper = np.quantile(bootstrap, [0.025, 0.975])
    return {
        "unit": "paired-seed-within-family-size-cell",
        "cells": [{"family": family, "size": size, "n": len(groups[index]),
                   "mean_difference": float(groups[index].mean())}
                  for index, (family, size) in enumerate(keys)],
        "seeds": int(len(full)), "min_seeds_per_cell": min(len(group) for group in groups),
        "mean_difference_equal_cell_weight": observed,
        "interval": {"confidence_level": 0.95, "replicates": replicates,
                     "rng_seed": seed, "lower": float(lower), "upper": float(upper)},
    }


def holm_adjust(p_values: dict[str, float]) -> dict[str, float]:
    """Holm step-down adjusted p-values, returned in the original key order."""
    if not p_values or any(not math.isfinite(value) or not 0 <= value <= 1 for value in p_values.values()):
        raise ValueError("Holm adjustment requires one or more finite p-values in [0, 1]")
    ordered = sorted(p_values, key=p_values.__getitem__)
    adjusted: dict[str, float] = {}
    running_max = 0.0
    count = len(ordered)
    for rank, key in enumerate(ordered):
        running_max = max(running_max, (count - rank) * p_values[key])
        adjusted[key] = min(1.0, running_max)
    return {key: adjusted[key] for key in p_values}
