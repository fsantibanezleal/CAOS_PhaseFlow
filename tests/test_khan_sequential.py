from __future__ import annotations

import sys
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
import warnings

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline.model import khan_sequential as ks  # noqa: E402


def test_pipeline_import_does_not_require_optional_scipy():
    script = r"""
import builtins
import sys
from pathlib import Path

root = Path.cwd()
sys.path.insert(0, str(root / "data-pipeline"))
original_import = builtins.__import__

def without_scipy(name, *args, **kwargs):
    if name == "scipy" or name.startswith("scipy."):
        raise ModuleNotFoundError("SciPy deliberately unavailable for base-import check")
    return original_import(name, *args, **kwargs)

builtins.__import__ = without_scipy
from pipeline import pipeline
from pipeline.model import khan_sequential
"""
    completed = subprocess.run([sys.executable, "-c", script], cwd=ROOT, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr


def _instance(*, values=(5.0, 9.0, 6.0), capacity=2.0, periods=2):
    values = np.asarray(values, dtype=np.float64)
    n = values.size
    limit = np.full((1, periods), capacity, dtype=np.float64)
    cpit = SimpleNamespace(
        n_blocks=n,
        n_periods=periods,
        n_resources=1,
        value=values,
        coef=np.ones((1, n), dtype=np.float64),
        limit=limit,
        sense=np.full(limit.shape, "L", dtype="<U1"),
        discount_rate=0.1,
        period_one_undiscounted=True,
        discount_factors=lambda: np.asarray([(1.1) ** -t for t in range(periods)]),
    )
    # Block 1 requires block 0; block 2 is independent.
    pstart = np.asarray([0, 0, 1, 1], dtype=np.int64) if n == 3 else np.zeros(n + 1, dtype=np.int64)
    plist = np.asarray([0], dtype=np.int64) if n == 3 else np.empty(0, dtype=np.int64)
    precedence = SimpleNamespace(pstart=pstart, plist=plist)
    return SimpleNamespace(cpit=cpit, precedence=precedence)


def _optimal_result(x, *, status=0):
    return SimpleNamespace(
        status=status,
        x=np.asarray(x, dtype=np.float64) if x is not None else None,
        message="mock solver result",
        mip_dual_bound=0.0,
        mip_gap=0.0,
        mip_node_count=1,
    )


def _forward_threads_warning():
    warnings.warn(
        "Unrecognized options detected: {'threads'}. These will be passed to HiGHS verbatim.",
        RuntimeWarning,
    )


def test_adversarial_objective_equivalence_and_discount_index_discrepancy():
    values = np.asarray([5.0, -3.0, 8.0])
    feasible_sets = [set(), {0}, {1}, {2}, {0, 1}, {0, 2}, {1, 2}]
    for current_factor, residual_factor in ((1.0, 1.0), (1 / 1.1, 1 / 1.1**2)):
        selected_source = max(
            feasible_sets,
            key=lambda chosen: current_factor * sum(values[b] for b in chosen)
            - residual_factor * sum(values[b] for b in range(values.size) if b not in chosen),
        )
        selected_reduced = max(feasible_sets, key=lambda chosen: sum(values[b] for b in chosen))
        assert selected_source == selected_reduced

    result = ks.solve_khan_sequential(_instance(), np.ones(3, dtype=bool), time_budget_s=10.0)
    assert result.complete
    assert result.receipt["sourceEquation"] == 13
    assert result.receipt["discountIndexDiscrepancy"] == {
        "printedEquation": "current and residual terms use exponent t",
        "adjacentProse": "residual reserve is handled at t+1",
        "decisionEquivalentForFixedDestination": True,
    }


def test_adversarial_precedence_capacity_and_unique_assignment(monkeypatch):
    instance = _instance(capacity=2.0)
    allowed = np.ones(3, dtype=bool)

    def invalid_precedence(*, c, integrality, bounds, constraints, options):
        _forward_threads_warning()
        return _optimal_result([0.0, 1.0, 0.0])

    monkeypatch.setattr(ks, "milp", invalid_precedence)
    with pytest.raises(ValueError, match="violates precedence"):
        ks.solve_khan_sequential(instance, allowed, time_budget_s=10.0)

    def invalid_capacity(*, c, integrality, bounds, constraints, options):
        _forward_threads_warning()
        return _optimal_result([1.0, 1.0, 1.0])

    monkeypatch.setattr(ks, "milp", invalid_capacity)
    with pytest.raises(ValueError, match="exceeds resource"):
        ks.solve_khan_sequential(instance, allowed, time_budget_s=10.0)

    period = np.asarray([0, -1, -1], dtype=np.int64)
    with pytest.raises(ValueError, match="forbidden or previously assigned"):
        ks._validate_period_selection(instance, period, np.asarray([0]), 1, allowed)

    with pytest.raises(ValueError, match="outside the allowed pit"):
        ks.solve_khan_sequential(instance, np.asarray([False, True, True]), time_budget_s=10.0)


def test_adversarial_independent_validation_and_canonical_npv():
    instance = _instance()
    result = ks.solve_khan_sequential(instance, np.ones(3, dtype=bool), time_budget_s=10.0)
    assert result.complete
    assert result.period_of_block.tolist() == [0, 0, 1]
    assert result.mined_blocks == 3
    assert result.npv == pytest.approx(5 + 9 + 6 / 1.1)
    assert result.receipt["canonicalNpv"] == pytest.approx(result.npv)
    assert all(row["solverStatus"] == "optimal" for row in result.receipt["periods"])


def test_empty_period_does_not_prevent_later_feasible_extraction():
    instance = _instance(capacity=2.0, periods=2)
    instance.cpit.limit[:, 0] = 0.0
    result = ks.solve_khan_sequential(instance, np.ones(3, dtype=bool), time_budget_s=10.0)
    assert result.period_of_block.tolist() == [1, 1, -1]
    assert result.mined_blocks == 2
    assert result.complete is False
    assert result.optimization_complete is True
    assert result.receipt["scheduleComplete"] is False
    assert result.receipt["optimizationComplete"] is True
    assert result.receipt["termination"] == "horizon-exhausted-with-unassigned-blocks"
    assert [row["selectedBlocks"] for row in result.receipt["periods"]] == [0, 2]


def test_solver_optimality_is_not_schedule_completeness():
    instance = _instance(capacity=0.0, periods=2)
    result = ks.solve_khan_sequential(instance, np.ones(3, dtype=bool), time_budget_s=10.0)
    assert result.complete is False
    assert result.optimization_complete is True
    assert result.receipt["scheduledBlocks"] == 0
    assert result.receipt["unassignedAllowedBlocks"] == 3
    assert result.receipt["termination"] == "horizon-exhausted-with-unassigned-blocks"


def test_adversarial_no_incumbent_is_explicitly_incomplete(monkeypatch):
    def no_incumbent(*, c, integrality, bounds, constraints, options):
        _forward_threads_warning()
        return _optimal_result(None, status=1)

    monkeypatch.setattr(ks, "milp", no_incumbent)
    result = ks.solve_khan_sequential(_instance(), np.ones(3, dtype=bool), time_budget_s=10.0)
    assert not result.complete
    assert result.receipt["termination"] == "solver-limit-at-period-0"
    assert result.receipt["periods"][0]["solverStatus"] == "limit"
    assert not result.receipt["periods"][0]["hasIncumbent"]
    assert result.receipt["scheduledBlocks"] == 0


def test_adversarial_budget_is_aggregate_and_thread_option_is_forwarded(monkeypatch):
    now = [0.0]
    seen_options = []
    outputs = iter(([1.0, 1.0, 0.0], [1.0]))

    monkeypatch.setattr(ks.time, "perf_counter", lambda: now[0])

    def delayed_solver(*, c, integrality, bounds, constraints, options):
        seen_options.append(dict(options))
        _forward_threads_warning()
        now[0] += 0.6
        return _optimal_result(next(outputs))

    monkeypatch.setattr(ks, "milp", delayed_solver)
    result = ks.solve_khan_sequential(_instance(capacity=2.0), np.ones(3, dtype=bool), time_budget_s=1.0)
    assert seen_options[0]["time_limit"] == pytest.approx(1.0)
    assert seen_options[1]["time_limit"] == pytest.approx(0.4)
    assert all(options["threads"] == 1 for options in seen_options)
    assert result.receipt["threadOptionForwarded"] is True
    assert result.complete is True
    assert result.optimization_complete is False
    assert result.receipt["optimizationComplete"] is False
    assert result.receipt["termination"] == "aggregate-time-budget-exceeded-at-period-1"


def test_adversarial_mine_trace_rejects_per_block_data(tmp_path):
    from pipeline.pipeline import _validate

    trace_path = tmp_path / "trace.json"
    manifest_path = tmp_path / "manifest.json"
    trace_path.write_text(
        json.dumps({
            "schema": "phaseflow.schedule-trace/v1",
            "caseId": "licensed-mine",
            "methods": [{"method": "khan-sequential", "npv": 0.0, "bound": 0.0,
                         "periods": [{"resourceUse": [], "resourceLimit": [], "t": 1}]}],
            "scenario": {"periods": 1},
            "instance": {"synthetic": False, "source": "minelib"},
            "blocks": {"periodOfBlock": [0]},
        }),
        encoding="utf-8",
    )
    manifest_path.write_text(json.dumps({"case_id": "licensed-mine"}), encoding="utf-8")

    with pytest.raises(AssertionError, match="must never commit per-block data"):
        _validate(trace_path, manifest_path)

