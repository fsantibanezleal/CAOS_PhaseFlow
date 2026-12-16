"""Clean-room PhaseFlow adapter for Khan, Asad and Topal's sequential CPIT heuristic.

The upstream article is cited in the SDD amendment. For PhaseFlow's single fixed-destination
cashflow, Equation (13) reduces to maximizing the selected current-period value: the unselected
reserve term is constant for the period subproblem. The residual discount-index ambiguity is
recorded in the receipt; it does not change the selected set under this contract.
"""

from __future__ import annotations

import time
import warnings
from dataclasses import dataclass

import numpy as np


_STATUS = {0: "optimal", 1: "limit", 2: "infeasible", 3: "unbounded", 4: "solver-error"}


def milp(*args, **kwargs):
    """Load the optional SciPy solver only when the comparator is actually invoked."""
    from scipy.optimize import milp as scipy_milp

    return scipy_milp(*args, **kwargs)


@dataclass(frozen=True)
class KhanSequentialResult:
    period_of_block: np.ndarray
    npv: float
    mined_blocks: int
    complete: bool
    optimization_complete: bool
    receipt: dict


def _period_model(instance, remaining: np.ndarray, period: int, period_of_block: np.ndarray):
    """Build sparse closure and resource constraints on original block indices."""
    # SciPy is an optional offline-solver dependency. Keep importing the pipeline and its
    # artifact/guard tooling possible in the lightweight base environment.
    from scipy.sparse import csc_matrix, coo_matrix, vstack

    cpit = instance.cpit
    n = cpit.n_blocks
    local = np.full(n, -1, dtype=np.int64)
    local[remaining] = np.arange(remaining.size, dtype=np.int64)

    starts = np.asarray(instance.precedence.pstart, dtype=np.int64)
    pred = np.asarray(instance.precedence.plist, dtype=np.int64)
    owner = np.repeat(np.arange(n, dtype=np.int64), np.diff(starts))
    owner_local = local[owner]
    pred_local = local[pred]
    active = (owner_local >= 0) & (pred_local >= 0)
    missing = (owner_local >= 0) & (pred_local < 0) & (period_of_block[pred] < 0)
    if missing.any():
        bad = int(np.flatnonzero(missing)[0])
        raise ValueError(
            f"allowed block {int(owner[bad])} has unassigned predecessor {int(pred[bad])} outside the allowed pit"
        )

    edge_owner = owner_local[active]
    edge_pred = pred_local[active]
    edge_count = edge_owner.size
    if edge_count:
        rows = np.arange(edge_count, dtype=np.int64)
        edge_matrix = coo_matrix(
            (
                np.concatenate((np.ones(edge_count), -np.ones(edge_count))),
                (np.concatenate((rows, rows)), np.concatenate((edge_owner, edge_pred))),
            ),
            shape=(edge_count, remaining.size),
        ).tocsc()
    else:
        edge_matrix = csc_matrix((0, remaining.size), dtype=np.float64)

    coef = np.asarray(cpit.coef, dtype=np.float64).reshape(cpit.n_resources, n)
    limit = np.asarray(cpit.limit, dtype=np.float64).reshape(cpit.n_resources, cpit.n_periods)
    sense = np.asarray(cpit.sense).reshape(-1)
    if sense.size == 0 or np.any(sense != "L"):
        raise ValueError("the sequential CPIT comparator supports only upper-bound resource rows")
    if not np.isfinite(coef[:, remaining]).all() or (coef[:, remaining] < 0).any():
        raise ValueError("allowed resource coefficients must be finite and nonnegative")
    if not np.isfinite(limit[:, period]).all() or (limit[:, period] < 0).any():
        raise ValueError("period resource limits must be finite and nonnegative")
    resource_matrix = csc_matrix(coef[:, remaining])
    matrix = vstack((edge_matrix, resource_matrix), format="csc")
    lower = np.full(edge_count + cpit.n_resources, -np.inf, dtype=np.float64)
    upper = np.concatenate((np.zeros(edge_count, dtype=np.float64), limit[:, period]))
    return matrix, lower, upper, edge_count


def _canonical_npv(cpit, values: np.ndarray, period_of_block: np.ndarray) -> float:
    period = np.asarray(period_of_block, dtype=np.int64)
    mined = period >= 0
    if np.any(period[mined] >= cpit.n_periods):
        raise ValueError("sequential schedule contains an assignment outside the horizon")
    discounts = np.asarray(cpit.discount_factors(), dtype=np.float64).reshape(-1)
    if discounts.size != cpit.n_periods or not np.isfinite(discounts).all():
        raise ValueError("CPIT discount factors do not match its declared horizon")
    return float(np.dot(values[mined], discounts[period[mined]]))


def solve_khan_sequential(instance, allowed: np.ndarray, *, time_budget_s: float = 300.0) -> KhanSequentialResult:
    """Solve the sequential one-period closure MIP with an aggregate wall-clock budget.

    Each incumbent is revalidated before assignment. A non-optimal termination retains its valid
    incumbent internally but marks the overall method incomplete; callers must not rank it as a
    completed method result.
    """
    if not np.isfinite(time_budget_s) or time_budget_s <= 0:
        raise ValueError("time_budget_s must be finite and positive")

    # Loading the comparator is cheap without SciPy; require the optional solver stack only
    # when a user actually selects this method for an offline solve.
    import scipy
    from scipy.optimize import Bounds, LinearConstraint

    cpit = instance.cpit
    n = cpit.n_blocks
    periods = cpit.n_periods
    allowed_mask = np.asarray(allowed, dtype=bool)
    values = np.asarray(cpit.value, dtype=np.float64).reshape(-1)
    if allowed_mask.shape != (n,) or values.shape != (n,):
        raise ValueError("allowed mask and CPIT values must have one entry per block")
    if not np.isfinite(values[allowed_mask]).all():
        raise ValueError("allowed CPIT block values must be finite")

    period_of_block = np.full(n, -1, dtype=np.int64)
    start = time.perf_counter()
    records: list[dict] = []
    termination = "horizon-complete"
    optimization_complete = True
    threads_forwarded = False

    try:
        for period in range(periods):
            remaining = np.flatnonzero(allowed_mask & (period_of_block < 0))
            if remaining.size == 0:
                termination = "no-allowed-blocks-remain"
                break

            build_start = time.perf_counter()
            matrix, lower, upper, edge_count = _period_model(instance, remaining, period, period_of_block)
            build_ms = (time.perf_counter() - build_start) * 1000.0
            elapsed = time.perf_counter() - start
            remaining_budget = time_budget_s - elapsed
            if remaining_budget <= 0:
                termination = "aggregate-time-budget-exhausted-before-period"
                optimization_complete = False
                records.append({
                    "period": period,
                    "remainingBlocks": int(remaining.size),
                    "activePrecedenceArcs": int(edge_count),
                    "modelBuildMs": round(build_ms, 3),
                    "solverStatus": "not-started-budget-exhausted",
                    "hasIncumbent": False,
                    "selectedBlocks": 0,
                })
                break

            scale = float(np.max(np.abs(values[remaining]), initial=0.0))
            objective = values[remaining] / scale if scale > 0 else np.zeros(remaining.size)
            options = {
                "disp": False,
                "presolve": True,
                "time_limit": max(0.001, remaining_budget),
                "mip_rel_gap": 0.0,
                "threads": 1,
            }
            solve_start = time.perf_counter()
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter("always", RuntimeWarning)
                result = milp(
                    c=-objective,
                    integrality=np.ones(remaining.size, dtype=np.int8),
                    bounds=Bounds(np.zeros(remaining.size), np.ones(remaining.size)),
                    constraints=LinearConstraint(matrix, lower, upper),
                    options=options,
                )
            solve_ms = (time.perf_counter() - solve_start) * 1000.0
            thread_messages = [str(w.message) for w in captured if "threads" in str(w.message).lower()]
            threads_forwarded = any("passed to highs verbatim" in message.lower() for message in thread_messages)
            if not threads_forwarded:
                termination = "thread-option-forwarding-unverified"
                optimization_complete = False
                records.append({
                    "period": period,
                    "remainingBlocks": int(remaining.size),
                    "activePrecedenceArcs": int(edge_count),
                    "modelBuildMs": round(build_ms, 3),
                    "solveMs": round(solve_ms, 3),
                    "solverStatus": "unverified-thread-option",
                    "threadOptionWarnings": thread_messages,
                    "hasIncumbent": False,
                    "selectedBlocks": 0,
                })
                break

            status_code = int(result.status)
            status = _STATUS.get(status_code, f"unknown-{status_code}")
            x = getattr(result, "x", None)
            has_incumbent = x is not None and np.asarray(x).shape == (remaining.size,)
            selected = np.empty(0, dtype=np.int64)
            if has_incumbent:
                raw = np.asarray(x, dtype=np.float64)
                rounded = np.rint(raw)
                if not np.isfinite(raw).all() or np.max(np.abs(raw - rounded), initial=0.0) > 1e-6:
                    raise ValueError("HiGHS returned a non-integral or non-finite block incumbent")
                selected = remaining[rounded.astype(bool)]
                _validate_period_selection(instance, period_of_block, selected, period, allowed_mask)

            dual_bound = getattr(result, "mip_dual_bound", None)
            mip_gap = getattr(result, "mip_gap", None)
            nodes = getattr(result, "mip_node_count", None)
            row = {
                "period": period,
                "remainingBlocks": int(remaining.size),
                "activePrecedenceArcs": int(edge_count),
                "modelBuildMs": round(build_ms, 3),
                "solveMs": round(solve_ms, 3),
                "solverStatus": status,
                "solverStatusCode": status_code,
                "solverMessage": str(getattr(result, "message", ""))[:300],
                "hasIncumbent": bool(has_incumbent),
                "selectedBlocks": int(selected.size),
                "selectedCashValue": float(values[selected].sum()) if selected.size else 0.0,
                "mipGap": _optional_finite_float(mip_gap),
                "nodeCount": None if nodes is None else int(nodes),
                "dualBoundCashValue": _optional_finite_float(None if dual_bound is None else -dual_bound * scale),
                "threadOptionForwarded": True,
            }
            records.append(row)

            if has_incumbent and selected.size:
                period_of_block[selected] = period
            if time.perf_counter() - start > time_budget_s:
                row["aggregateBudgetExceeded"] = True
                termination = f"aggregate-time-budget-exceeded-at-period-{period}"
                optimization_complete = False
                break
            if status_code != 0:
                termination = f"solver-{status}-at-period-{period}"
                optimization_complete = False
                break
            if not has_incumbent:
                termination = f"solver-{status}-without-incumbent-at-period-{period}"
                optimization_complete = False
                break
            if selected.size == 0:
                # A low-capacity period can be empty while a later period is feasible.
                # Keep the remaining blocks available to the next period.
                continue
        else:
            termination = "horizon-complete"
    finally:
        pass

    npv = _canonical_npv(cpit, values, period_of_block)
    unassigned = int(np.count_nonzero(allowed_mask & (period_of_block < 0)))
    schedule_complete = unassigned == 0
    if termination == "horizon-complete" and unassigned:
        termination = "horizon-exhausted-with-unassigned-blocks"
    receipt = {
        "method": "khan-sequential",
        "source": "Khan, Asad and Topal (2024), DOI 10.1080/17480930.2023.2281201",
        "profile": "single-fixed-destination-cpit-adaptation",
        "objective": "maximize selected current-period fixed cash value under precedence closure and capacities",
        "sourceEquation": 13,
        "discountIndexDiscrepancy": {
            "printedEquation": "current and residual terms use exponent t",
            "adjacentProse": "residual reserve is handled at t+1",
            "decisionEquivalentForFixedDestination": True,
        },
        "solver": "scipy.optimize.milp / HiGHS",
        "scipyVersion": scipy.__version__,
        "threads": 1,
        "threadOptionForwarded": bool(threads_forwarded),
        "timeBudgetSeconds": float(time_budget_s),
        "elapsedMs": round((time.perf_counter() - start) * 1000.0, 3),
        "optimizationComplete": bool(optimization_complete),
        "scheduleComplete": bool(schedule_complete),
        "termination": termination,
        "scheduledBlocks": int(np.count_nonzero(period_of_block >= 0)),
        "unassignedAllowedBlocks": unassigned,
        "canonicalNpv": float(npv),
        "periods": records,
    }
    return KhanSequentialResult(
        period_of_block=period_of_block,
        npv=npv,
        mined_blocks=int(np.count_nonzero(period_of_block >= 0)),
        complete=schedule_complete,
        optimization_complete=optimization_complete,
        receipt=receipt,
    )


def _optional_finite_float(value):
    if value is None:
        return None
    result = float(value)
    return result if np.isfinite(result) else None


def _validate_period_selection(instance, period_of_block, selected, period, allowed):
    """Fail closed on the incumbent before it can extend the cumulative schedule."""
    cpit = instance.cpit
    n = cpit.n_blocks
    is_selected = np.zeros(n, dtype=bool)
    is_selected[selected] = True
    if not allowed[selected].all() or np.any(period_of_block[selected] >= 0):
        raise ValueError("period incumbent selected a forbidden or previously assigned block")

    starts = np.asarray(instance.precedence.pstart, dtype=np.int64)
    pred = np.asarray(instance.precedence.plist, dtype=np.int64)
    owner = np.repeat(np.arange(n, dtype=np.int64), np.diff(starts))
    chosen_edges = is_selected[owner]
    bad = chosen_edges & (period_of_block[pred] < 0) & ~is_selected[pred]
    if bad.any():
        k = int(np.flatnonzero(bad)[0])
        raise ValueError(f"period incumbent violates precedence at block {int(owner[k])}")

    coef = np.asarray(cpit.coef, dtype=np.float64).reshape(cpit.n_resources, n)
    use = coef[:, selected].sum(axis=1) if selected.size else np.zeros(cpit.n_resources)
    limit = np.asarray(cpit.limit, dtype=np.float64).reshape(cpit.n_resources, cpit.n_periods)[:, period]
    if np.any(use > limit * (1 + 1e-9) + 1e-6):
        resource = int(np.flatnonzero(use > limit * (1 + 1e-9) + 1e-6)[0])
        raise ValueError(f"period incumbent exceeds resource {resource} capacity")
