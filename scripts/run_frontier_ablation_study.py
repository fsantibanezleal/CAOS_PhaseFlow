#!/usr/bin/env python3
"""Run the bounded runtime pilot or the single sealed frontier-ablation evaluation."""
from __future__ import annotations

import argparse
from datetime import UTC, datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

PROCESS_STARTED_WALL = time.monotonic()
PROCESS_STARTED_CPU = time.process_time()

import numpy as np  # noqa: E402
import torch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
sys.path.insert(0, str(ROOT / "scripts"))

from pipeline.model.frontier_ablation_conditions import CONDITIONS, CONDITION_IDS  # noqa: E402
from pipeline.model.frontier_ablation_protocol import validate_ablation_manifest  # noqa: E402
from pipeline.model.frontier_ablation_statistics import (  # noqa: E402
    holm_adjust,
    paired_cell_interval,
    paired_cell_statistics,
)
from pipeline.model.frontier_data import GENERATOR_VERSION, generate_graph  # noqa: E402
from pipeline.model.frontier_ppo import (  # noqa: E402
    INFERENCE_CAP_SECONDS,
    FrontierPolicyEnv,
    load_checkpoint,
)
from pipeline.model.frontier_policy import validate_schedule  # noqa: E402
from pipeline.model.frontier_runtime import PeakRSS  # noqa: E402
from pipeline.model.frontier_splits import manifest_sha256  # noqa: E402
from frontier_source_guard import validate_frozen_training_source  # noqa: E402
from evaluate_frontier_policy import _classical_greedy_baseline  # noqa: E402
from train_frontier_policy import _check_environment  # noqa: E402

PROTOCOL = ROOT / "docs/design/features/learned-frontier/ablation-protocol-proposal-01.md"
CASE_INDEX = ROOT / "data/derived/manifests/index.json"
EVALUATOR = Path(__file__).resolve()
SOURCE_GUARD = Path(__file__).with_name("frontier_source_guard.py")
STATISTICS = ROOT / "data-pipeline/pipeline/model/frontier_ablation_statistics.py"
POLICY_ENGINE = ROOT / "data-pipeline/pipeline/model/frontier_ppo.py"
MAX_PILOT_WALL_SECONDS = 7_200.0
MAX_PILOT_RSS_BYTES = 24 * 1024**3
MAX_TEST_WALL_SECONDS = 86_400.0
MAX_TEST_RSS_BYTES = 24 * 1024**3
MAX_TEST_FORECAST_SECONDS = 43_200.0
RUN_NAME_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _under(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _append_event(path: Path, event: dict) -> None:
    rendered = json.dumps(event, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(rendered)
        stream.flush()
        os.fsync(stream.fileno())


def _read_events(path: Path, identity: dict) -> tuple[dict[str, dict], set[str], datetime]:
    if not path.is_file():
        raise ValueError("the one-shot study ledger is missing")
    entries = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    if (not entries or entries[0].get("event") != "sealed"
            or entries[0].get("identity") != identity
            or not isinstance(entries[0].get("sealed_at_utc"), str)):
        raise ValueError("the study ledger identity differs from this frozen run")
    sealed_at = datetime.fromisoformat(entries[0]["sealed_at_utc"])
    if sealed_at.tzinfo is None:
        raise ValueError("the sealed study timestamp must include a timezone")
    results: dict[str, dict] = {}
    started: set[str] = set()
    for event in entries[1:]:
        key = event.get("key")
        if not isinstance(key, str):
            raise ValueError("the study ledger contains an event without a row key")
        if event.get("event") == "started":
            if key in started or key in results:
                raise ValueError("the study ledger contains a duplicate started row")
            started.add(key)
        elif event.get("event") == "result":
            if key not in started or key in results or not isinstance(event.get("result"), dict):
                raise ValueError("the study ledger contains a result without one unique start")
            results[key] = event["result"]
        else:
            raise ValueError("the study ledger contains an unknown event type")
    return results, started, sealed_at.astimezone(UTC)


def _load_inputs(args: argparse.Namespace) -> tuple[dict, str, str, Path, Path, dict]:
    data_root = Path(args.data_root).expanduser().resolve()
    model_root = Path(args.model_root).expanduser().resolve()
    approved_data = Path(args.approved_data_root).expanduser().resolve()
    approved_models = Path(args.approved_model_root).expanduser().resolve()
    if not _under(data_root, approved_data) or not _under(model_root, approved_models):
        raise ValueError("study receipts and checkpoints must stay under their approved external roots")
    if _under(data_root, ROOT) or _under(model_root, ROOT) or _under(data_root, model_root) or _under(model_root, data_root):
        raise ValueError("study data and models must use separate external roots")
    if not args.run_name or len(args.run_name) > 64 or any(char not in RUN_NAME_CHARS for char in args.run_name):
        raise ValueError("run name must contain 1 to 64 safe alphanumeric, dot, underscore or dash characters")
    manifest_path = Path(args.manifest).expanduser().resolve()
    if not manifest_path.is_file() or not _under(manifest_path, data_root):
        raise ValueError("the frozen ablation manifest must exist below the external data root")
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = payload.get("manifest")
    split_digest = manifest_sha256(manifest) if isinstance(manifest, dict) else ""
    scan_path = manifest_path.parent / "seed-reuse-preflight.json"
    if (payload.get("manifest_sha256") != split_digest or not scan_path.is_file()
            or payload.get("seed_scan_receipt_sha256") != _sha256(scan_path)
            or payload.get("protocol_sha256") != _sha256(PROTOCOL)):
        raise ValueError("manifest, protocol, or metadata-only seed scan binding is invalid")
    scan = json.loads(scan_path.read_text(encoding="utf-8"))
    if scan.get("collisions") != [] or scan.get("scan_type") != "seed-fields-only-no-outcome-parse":
        raise ValueError("the metadata-only seed scan did not pass without collisions")
    validate_ablation_manifest(manifest)
    index = json.loads(CASE_INDEX.read_text(encoding="utf-8"))
    if manifest["product_case_ids"] != sorted(row["case_id"] for row in index["cases"]):
        raise ValueError("fresh manifest case inventory differs from the current product index")

    training_data = data_root / args.run_name
    training_models = model_root / args.run_name
    run_record_path = training_data / "training-run.json"
    if not run_record_path.is_file():
        raise ValueError("all five frozen condition ensembles must finish before pilot or test evaluation")
    training_run = json.loads(run_record_path.read_text(encoding="utf-8"))
    branch = subprocess.run(["git", "branch", "--show-current"], cwd=ROOT,
                            capture_output=True, text=True, check=True).stdout.strip()
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True, check=True).stdout.strip()
    develop = subprocess.run(["git", "rev-parse", "origin/develop"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.strip()
    if branch != "develop" or commit != develop or dirty:
        raise ValueError("pilot and evaluation require a clean source snapshot exactly at merged origin/develop")
    training_commit = training_run.get("source_commit")
    if not isinstance(training_commit, str):
        raise ValueError("complete training receipt must identify its source commit")
    validate_frozen_training_source(training_commit, commit)
    if (training_run.get("complete") is not True
            or training_run.get("protocol_sha256") != _sha256(PROTOCOL)
            or training_run.get("split_sha256") != split_digest):
        raise ValueError("five-condition training receipt does not match this protocol, split, and source")

    conditions: dict[str, list] = {}
    receipt_hashes: dict[str, str] = {}
    for condition_id in CONDITION_IDS:
        receipt_path = training_data / condition_id / "ensemble-receipt.json"
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        if (receipt.get("complete") is not True or receipt.get("condition") != condition_id
                or receipt.get("source_commit") != training_commit or receipt.get("split_sha256") != split_digest
                or receipt.get("protocol_sha256") != _sha256(PROTOCOL)
                or receipt.get("policy_options") != CONDITIONS[condition_id]["policy_options"]
                or receipt.get("env_options") != CONDITIONS[condition_id]["env_options"]):
            raise ValueError(f"{condition_id}: complete condition receipt differs from the frozen contract")
        models = []
        for member in receipt["members"]:
            checkpoint = Path(member["checkpoint"]).resolve()
            if not _under(checkpoint, training_models) or not checkpoint.is_file():
                raise ValueError(f"{condition_id}: selected checkpoint is absent or outside the model root")
            model = load_checkpoint(
                checkpoint, expected_sha256=member["checkpoint_sha256"],
                expected_policy_options=CONDITIONS[condition_id]["policy_options"],
            )
            model.set_feature_normalizer(receipt["normalization"]["mean"], receipt["normalization"]["scale"])
            models.append(model)
        if len(models) != 5:
            raise ValueError(f"{condition_id}: exactly five frozen members are required")
        conditions[condition_id] = models
        receipt_hashes[condition_id] = _sha256(receipt_path)
    return manifest, split_digest, commit, training_data, training_models, {
        "conditions": conditions, "receipt_hashes": receipt_hashes,
        "data_root": data_root, "model_root": model_root,
        "training_run_sha256": _sha256(run_record_path),
        "training_source_commit": training_commit,
    }


def _policy_episode(graph, models: list, condition_id: str) -> dict:
    options = CONDITIONS[condition_id]
    env = FrontierPolicyEnv(graph.instance, graph.node_features, **options["env_options"])
    observation = env.observation()
    embeddings = [model.encode_graph(observation) for model in models]
    for model in models:
        model.eval()
    started = time.monotonic()
    cpu_started = time.process_time()
    while not env.terminated:
        if time.monotonic() - started >= INFERENCE_CAP_SECONDS:
            raise TimeoutError(f"one ensemble episode exceeded {INFERENCE_CAP_SECONDS:g} seconds")
        logits = [model(observation, apply_mask=False, graph_embedding=embedding)[0]
                  for model, embedding in zip(models, embeddings, strict=True)]
        mean_logits = torch.stack(logits).mean(dim=0)
        if CONDITIONS[condition_id]["policy_options"]["enforce_action_mask"]:
            mean_logits = mean_logits.masked_fill(~observation.admissible[:len(mean_logits)], -torch.inf)
        admissible = observation.admissible[:len(mean_logits)]
        if not torch.isfinite(mean_logits[admissible]).all():
            raise ValueError("ensemble scores are non-finite on an admissible action")
        if condition_id == "no-action-mask" and not __import__("torch").isfinite(mean_logits[:env.action_count]).all():
            raise ValueError("no-mask ensemble failed to emit a finite score for every action")
        action = int(torch.argmax(mean_logits).item())
        observation, _, _, info = env.step(action)
        if info.get("kind") == "invalid-action":
            return {
                "status": "invalid-action", "feasible": False, "utility": -1.0,
                "npv": None, "normalized_npv": None, "assignments": None,
                "invalid_action": action, "inference_seconds": time.monotonic() - started,
                "cpu_seconds": time.process_time() - cpu_started,
            }
    result = env.result(graph.tonnage)
    value_scale = max(float(np.abs(graph.instance.values).sum()), 1e-12)
    complete = len(result.assignments) == len(graph.instance.values) and result.stopped == "horizon-complete"
    return {
        "status": "complete" if complete else "partial", "feasible": True,
        "utility": result.npv / value_scale, "npv": result.npv,
        "normalized_npv": result.npv / value_scale, "assignments": len(result.assignments),
        "tonnage_coverage": result.tonnage_coverage,
        "positive_value_coverage": result.positive_value_coverage,
        "stop_reason": result.stopped, "inference_seconds": time.monotonic() - started,
        "cpu_seconds": time.process_time() - cpu_started,
    }


def _pilot(args: argparse.Namespace) -> int:
    pilot_entry_wall = time.monotonic()
    pilot_entry_cpu = time.process_time()
    manifest, split_hash, commit, _, _, state = _load_inputs(args)
    setup_wall_seconds = time.monotonic() - pilot_entry_wall
    setup_cpu_seconds = time.process_time() - pilot_entry_cpu
    data_root = state["data_root"]
    output = data_root / args.run_name / "runtime-only-pilot.json"
    if output.exists():
        raise ValueError("the runtime-only pilot is immutable and cannot be rerun or overwritten")
    rows = []
    worst: dict[tuple[str, int], float] = {}
    max_rss = 0
    started = time.monotonic()
    for row in manifest["pilot"]:
        for condition_id in CONDITION_IDS:
            if time.monotonic() - started >= MAX_PILOT_WALL_SECONDS:
                raise TimeoutError("the two-hour pilot cap was reached before completion")
            graph = generate_graph(row["seed"], row["family"], row["size"])
            memory = PeakRSS()
            cpu_started = time.process_time()
            wall_started = time.monotonic()
            with memory:
                _policy_episode(graph, state["conditions"][condition_id], condition_id)
            elapsed = time.monotonic() - wall_started
            max_rss = max(max_rss, memory.peak_bytes)
            rows.append({"condition": condition_id, "seed": row["seed"], "size": row["size"],
                         "elapsed_cpu_seconds": time.process_time() - cpu_started,
                         "elapsed_wall_seconds": elapsed, "peak_rss_bytes": memory.peak_bytes})
            key = condition_id, int(row["size"])
            worst[key] = max(worst.get(key, 0.0), elapsed)
            if elapsed > INFERENCE_CAP_SECONDS:
                raise TimeoutError(f"{condition_id} exceeded the per-call cap during the pilot")
            if max_rss > MAX_PILOT_RSS_BYTES:
                raise MemoryError("pilot peak resident memory exceeded 24 GiB")
        if time.monotonic() - started >= MAX_PILOT_WALL_SECONDS:
            raise TimeoutError("the two-hour pilot cap was reached before completion")
        graph = generate_graph(row["seed"], row["family"], row["size"])
        memory = PeakRSS()
        cpu_started = time.process_time()
        wall_started = time.monotonic()
        with memory:
            _classical_greedy_baseline(graph)
        elapsed = time.monotonic() - wall_started
        rows.append({"condition": "toposort-greedy", "seed": row["seed"], "size": row["size"],
                     "elapsed_cpu_seconds": time.process_time() - cpu_started,
                     "elapsed_wall_seconds": elapsed, "peak_rss_bytes": memory.peak_bytes})
        max_rss = max(max_rss, memory.peak_bytes)
        key = "toposort-greedy", int(row["size"])
        worst[key] = max(worst.get(key, 0.0), elapsed)
        if elapsed > INFERENCE_CAP_SECONDS or max_rss > MAX_PILOT_RSS_BYTES:
            raise ValueError("greedy baseline exceeded the per-call time or pilot memory cap")
    cell_sizes = sorted({int(row["size"]) for row in manifest["pilot"]})
    forecast_seconds = 2 * sum(
        25 * sum(worst[(condition, size)] for condition in (*CONDITION_IDS, "toposort-greedy"))
        for size in cell_sizes
    )
    pilot = {
        "schema_version": "1.1.0", "status": "complete",
        "training_source_commit": state["training_source_commit"],
        "evaluation_source_commit": commit,
        "protocol_sha256": _sha256(PROTOCOL), "split_sha256": split_hash,
        "training_run_sha256": state["training_run_sha256"],
        "condition_receipt_sha256": state["receipt_hashes"], "rows": rows,
        "evaluator_sha256": _sha256(EVALUATOR), "statistics_sha256": _sha256(STATISTICS),
        "source_guard_sha256": _sha256(SOURCE_GUARD),
        "policy_engine_sha256": _sha256(POLICY_ENGINE),
        "process_startup_wall_seconds": time.monotonic() - PROCESS_STARTED_WALL,
        "process_startup_cpu_seconds": time.process_time() - PROCESS_STARTED_CPU,
        "study_setup_wall_seconds": setup_wall_seconds, "study_setup_cpu_seconds": setup_cpu_seconds,
        "elapsed_wall_seconds": time.monotonic() - started, "max_peak_rss_bytes": max_rss,
        "cpu_utilization_fraction": (time.process_time() - pilot_entry_cpu)
        / max(time.monotonic() - pilot_entry_wall, 1e-12),
        "projected_test_wall_seconds": forecast_seconds,
        "test_gate_passed": forecast_seconds <= MAX_TEST_FORECAST_SECONDS and max_rss <= MAX_TEST_RSS_BYTES,
        "interpretation": "runtime-only pilot; no schedule, objective, coverage, or failure-quality outcomes retained",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(pilot, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"runtime-only pilot frozen at {output}; projected_hours={forecast_seconds / 3600:.2f}; "
          f"test_gate_passed={pilot['test_gate_passed']}")
    return 0 if pilot["test_gate_passed"] else 2


def _empty_stop_result(graph) -> dict:
    npv = validate_schedule(graph.instance, ())
    if npv != 0.0:
        raise ValueError("the analytic stop-only comparator must have exactly zero NPV")
    normalized = npv / max(float(np.abs(graph.instance.values).sum()), 1e-12)
    return {"status": "partial", "feasible": True, "utility": normalized, "npv": npv,
            "normalized_npv": normalized, "assignments": 0, "tonnage_coverage": 0.0,
            "positive_value_coverage": 0.0, "stop_reason": "analytic-stop-only"}


def _summarize(rows_by_method: dict[str, dict[int, dict]], manifest: dict) -> dict:
    seeds = {int(row["seed"]): row for row in manifest["test"]}
    expected = set(seeds)
    if any(set(rows) != expected for rows in rows_by_method.values()):
        return {"status": "incomplete", "reason": "at least one method lacks a durable row for every test seed"}
    failures = {method: [seed for seed, row in rows.items()
                         if row["status"] not in {"complete", "partial", "invalid-action"}]
                for method, rows in rows_by_method.items()}
    if any(failures.values()):
        return {"status": "incomplete", "infrastructure_failures": failures}
    families = [seeds[seed]["family"] for seed in sorted(expected)]
    sizes = [int(seeds[seed]["size"]) for seed in sorted(expected)]
    results: dict[str, dict] = {}
    p_values: dict[str, float] = {}
    full = rows_by_method["full-policy"]
    for condition_id in CONDITION_IDS[1:]:
        comparison = rows_by_method[condition_id]
        utility = paired_cell_statistics(
            np.asarray([float(full[s]["utility"]) for s in sorted(expected)]),
            np.asarray([float(comparison[s]["utility"]) for s in sorted(expected)]),
            families, sizes,
        )
        p_values[condition_id] = utility["null_centered_test"]["p_value"]
        paired_valid = [s for s in sorted(expected) if full[s]["feasible"] and comparison[s]["feasible"]]
        if paired_valid:
            common_sizes = [int(seeds[s]["size"]) for s in paired_valid]
            common_families = [seeds[s]["family"] for s in paired_valid]
            common_cells = {(f, z) for f, z in zip(common_families, common_sizes, strict=True)}
            conditional = None
            if len(common_cells) == 20:
                conditional = paired_cell_statistics(
                    np.asarray([float(full[s]["normalized_npv"]) for s in paired_valid]),
                    np.asarray([float(comparison[s]["normalized_npv"]) for s in paired_valid]),
                    common_families, common_sizes, expected_cells=20, min_per_cell=1,
                )
            else:
                conditional = {"status": "descriptive-only", "paired_valid_denominator": len(paired_valid),
                               "reason": "confirmatory cell bootstrap requires 25 valid pairs in each declared cell"}
        else:
            conditional = {"status": "undefined", "paired_valid_denominator": 0}
        validator_difference = paired_cell_interval(
            np.asarray([float(full[seed]["feasible"] is True) for seed in sorted(expected)]),
            np.asarray([float(comparison[seed]["feasible"] is True) for seed in sorted(expected)]),
            families, sizes,
        )
        invalid_full = sum(full[seed]["status"] == "invalid-action" for seed in expected)
        invalid_comparison = sum(comparison[seed]["status"] == "invalid-action" for seed in expected)
        invalid_difference = paired_cell_interval(
            np.asarray([float(full[seed]["status"] == "invalid-action") for seed in sorted(expected)]),
            np.asarray([float(comparison[seed]["status"] == "invalid-action") for seed in sorted(expected)]),
            families, sizes,
        )
        results[condition_id] = {
            "primary_penalized_utility": utility,
            "conditional_normalized_npv": conditional,
            "validator_passing_yield_difference_full_minus_comparison": validator_difference,
            "invalid_action_yield_difference_full_minus_comparison": invalid_difference,
            "validator_passing_full": sum(full[s]["feasible"] is True for s in expected),
            "validator_passing_comparison": sum(comparison[s]["feasible"] is True for s in expected),
            "validator_passing_yield_full": sum(full[s]["feasible"] is True for s in expected) / len(expected),
            "validator_passing_yield_comparison": sum(comparison[s]["feasible"] is True for s in expected) / len(expected),
            "invalid_action_full": invalid_full,
            "invalid_action_yield_full": invalid_full / len(expected),
            "invalid_action_comparison": invalid_comparison,
            "invalid_action_yield_comparison": invalid_comparison / len(expected),
            "complete_partial_full": {
                status: sum(full[s]["status"] == status for s in expected)
                for status in ("complete", "partial")
            },
            "complete_partial_comparison": {
                status: sum(comparison[s]["status"] == status for s in expected)
                for status in ("complete", "partial")
            },
        }
    adjusted = holm_adjust(p_values)
    for key, value in adjusted.items():
        results[key]["primary_penalized_utility"]["holm_adjusted_p_value"] = value
    coverage_valid = [seed for seed in sorted(expected) if full[seed]["feasible"] is True]
    coverage_cells = {(seeds[seed]["family"], int(seeds[seed]["size"])) for seed in coverage_valid}
    coverage = {"paired_valid_denominator": len(coverage_valid), "cells_with_valid_pairs": len(coverage_cells),
                "stop_only_positive_value_coverage": 0.0}
    if len(coverage_cells) == 20:
        difference = paired_cell_interval(
            np.asarray([float(full[seed]["positive_value_coverage"]) for seed in coverage_valid]),
            np.zeros(len(coverage_valid)),
            [seeds[seed]["family"] for seed in coverage_valid],
            [int(seeds[seed]["size"]) for seed in coverage_valid],
            min_per_cell=1,
        )
        coverage.update(difference)
        coverage["full_policy_coverage_higher"] = difference["interval"]["lower"] > 0
    else:
        coverage.update({"status": "descriptive-only",
                         "reason": "at least one declared cell has no validator-passing full-policy schedule"})
    results["full-policy_vs_stop-only_positive_value_coverage"] = coverage
    return {"status": "complete", "primary_contrasts": results,
            "interpretation": "conditional on the five fitted ensembles and synthetic graph population; no requirement to win"}


def _test(args: argparse.Namespace) -> int:
    evaluation_entry_wall = time.monotonic()
    evaluation_entry_cpu = time.process_time()
    manifest, split_hash, commit, training_data, _, state = _load_inputs(args)
    data_root = state["data_root"]
    pilot_path = training_data / "runtime-only-pilot.json"
    if not pilot_path.is_file():
        raise ValueError("complete the runtime-only pilot before the sealed test split may be opened")
    pilot = json.loads(pilot_path.read_text(encoding="utf-8"))
    if (pilot.get("status") != "complete" or pilot.get("test_gate_passed") is not True
            or pilot.get("training_source_commit") != state["training_source_commit"]
            or pilot.get("evaluation_source_commit") != commit or pilot.get("split_sha256") != split_hash
            or pilot.get("protocol_sha256") != _sha256(PROTOCOL)
            or pilot.get("evaluator_sha256") != _sha256(EVALUATOR)
            or pilot.get("statistics_sha256") != _sha256(STATISTICS)
            or pilot.get("source_guard_sha256") != _sha256(SOURCE_GUARD)
            or pilot.get("policy_engine_sha256") != _sha256(POLICY_ENGINE)
            or pilot.get("projected_test_wall_seconds", MAX_TEST_FORECAST_SECONDS + 1) > MAX_TEST_FORECAST_SECONDS
            or pilot.get("max_peak_rss_bytes", MAX_PILOT_RSS_BYTES + 1) > MAX_TEST_RSS_BYTES):
        raise ValueError("runtime pilot identity, forecast, or memory gate failed; test data stays sealed")
    ledger_path = data_root / args.run_name / "sealed-ablation-test.jsonl"
    result_path = data_root / args.run_name / "ablation-test-summary.json"
    if result_path.exists():
        raise ValueError("the one-shot ablation test summary already exists")
    identity = {
        "run_name": args.run_name,
        "training_source_commit": state["training_source_commit"],
        "evaluation_source_commit": commit,
        "protocol_sha256": _sha256(PROTOCOL), "split_sha256": split_hash,
        "training_run_sha256": state["training_run_sha256"],
        "condition_receipt_sha256": state["receipt_hashes"],
        "pilot_sha256": _sha256(pilot_path), "generator_version": GENERATOR_VERSION,
        "evaluator_sha256": _sha256(EVALUATOR), "source_guard_sha256": _sha256(SOURCE_GUARD),
        "statistics_sha256": _sha256(STATISTICS),
        "policy_engine_sha256": _sha256(POLICY_ENGINE),
        "test_seed_range": [820_000, 820_499], "rows": 3_500,
    }
    if not ledger_path.exists():
        sealed_at = datetime.now(UTC)
        _append_event(ledger_path, {"event": "sealed", "identity": identity,
                                    "sealed_at_utc": sealed_at.isoformat()})
    results, started, sealed_at = _read_events(ledger_path, identity)
    # A started row is never rerun. Make its unavailability durable before proceeding.
    for key in sorted(started - results.keys()):
        _append_event(ledger_path, {"event": "result", "key": key, "result": {
            "status": "unavailable", "failure_reason": "process ended after row start; reruns are prohibited",
        }})
        results[key] = {"status": "unavailable", "failure_reason": "process ended after row start; reruns are prohibited"}

    expected: set[str] = set()
    for row in manifest["test"]:
        seed = int(row["seed"])
        expected.update((f"greedy:{seed}", f"stop-only:{seed}"))
        expected.update(f"policy:{condition_id}:{seed}" for condition_id in CONDITION_IDS)
    if (set(results) - expected) or (started - expected):
        raise ValueError("the sealed study ledger contains rows outside the frozen test manifest")
    test_rows = {int(row["seed"]): row for row in manifest["test"]}
    for key, saved in results.items():
        try:
            seed = int(key.rsplit(":", 1)[1])
            expected_row = test_rows[seed]
        except (ValueError, IndexError, KeyError) as exc:
            raise ValueError("the sealed study ledger contains an unparseable row identity") from exc
        if (saved.get("seed") != seed or saved.get("family") not in (None, expected_row["family"])
                or saved.get("size") not in (None, expected_row["size"])):
            raise ValueError(f"the sealed result row {key} differs from the frozen manifest")
    elapsed_start = time.monotonic()
    prior_elapsed = max(0.0, (datetime.now(UTC) - sealed_at).total_seconds())
    max_rss = max((int(row.get("peak_rss_bytes", 0)) for row in results.values()), default=0)
    rows_by_method: dict[str, dict[int, dict]] = {name: {} for name in (*CONDITION_IDS, "toposort-greedy", "stop-only")}
    row_by_seed = {int(row["seed"]): row for row in manifest["test"]}
    stop_at_cap = False
    for seed in sorted(row_by_seed):
        row = row_by_seed[seed]
        graph = None
        for method in ("greedy", "stop-only", *CONDITION_IDS):
            key = f"{method}:{seed}" if method in {"greedy", "stop-only"} else f"policy:{method}:{seed}"
            if key in results:
                saved = results[key]
                if method == "greedy":
                    rows_by_method["toposort-greedy"][seed] = saved
                elif method == "stop-only":
                    rows_by_method["stop-only"][seed] = saved
                else:
                    rows_by_method[method][seed] = saved
                continue
            if prior_elapsed + time.monotonic() - elapsed_start >= MAX_TEST_WALL_SECONDS or max_rss > MAX_TEST_RSS_BYTES:
                stop_at_cap = True
                break
            _append_event(ledger_path, {"event": "started", "key": key})
            call_started, cpu_started = time.monotonic(), time.process_time()
            memory = PeakRSS()
            try:
                if method == "stop-only":
                    graph = graph or generate_graph(seed, row["family"], row["size"])
                    outcome = _empty_stop_result(graph)
                else:
                    graph = graph or generate_graph(seed, row["family"], row["size"])
                    with memory:
                        if method == "greedy":
                            outcome = _classical_greedy_baseline(graph)
                            outcome.update({"utility": outcome["normalized_npv"], "npv": outcome["npv"]})
                            outcome["status"] = "complete" if outcome["all_blocks_scheduled"] else "partial"
                        else:
                            outcome = _policy_episode(graph, state["conditions"][method], method)
                outcome.update({"seed": seed, "family": row["family"], "size": row["size"],
                                "elapsed_wall_seconds": time.monotonic() - call_started,
                                "elapsed_cpu_seconds": time.process_time() - cpu_started,
                                "peak_rss_bytes": memory.peak_bytes})
                if outcome["elapsed_wall_seconds"] > INFERENCE_CAP_SECONDS and method != "stop-only":
                    raise TimeoutError("row exceeded the declared 900-second cap")
                if prior_elapsed + time.monotonic() - elapsed_start > MAX_TEST_WALL_SECONDS:
                    raise TimeoutError("the one-run 24-hour wall-clock cap was exceeded during this row")
                max_rss = max(max_rss, memory.peak_bytes)
                if max_rss > MAX_TEST_RSS_BYTES:
                    raise MemoryError("evaluation peak resident memory exceeded 24 GiB")
                _append_event(ledger_path, {"event": "result", "key": key, "result": outcome})
                results[key] = outcome
            except TimeoutError as exc:
                outcome = {"status": "unavailable", "failure_reason": str(exc), "seed": seed,
                           "family": row["family"], "size": row["size"],
                           "elapsed_wall_seconds": time.monotonic() - call_started,
                           "elapsed_cpu_seconds": time.process_time() - cpu_started,
                           "peak_rss_bytes": memory.peak_bytes}
                _append_event(ledger_path, {"event": "result", "key": key, "result": outcome})
                results[key] = outcome
            except (ValueError, RuntimeError, MemoryError, FloatingPointError, OSError) as exc:
                outcome = {"status": "failed", "failure_reason": f"{type(exc).__name__}: {exc}",
                           "seed": seed, "family": row["family"], "size": row["size"],
                           "elapsed_wall_seconds": time.monotonic() - call_started,
                           "elapsed_cpu_seconds": time.process_time() - cpu_started,
                           "peak_rss_bytes": memory.peak_bytes}
                _append_event(ledger_path, {"event": "result", "key": key, "result": outcome})
                results[key] = outcome
        if stop_at_cap:
            break

    for row in manifest["test"]:
        seed = int(row["seed"])
        for method in ("greedy", "stop-only", *CONDITION_IDS):
            key = f"{method}:{seed}" if method in {"greedy", "stop-only"} else f"policy:{method}:{seed}"
            saved = results.get(key)
            if saved is None:
                saved = {"status": "unavailable", "failure_reason": "global evaluation cap reached before row start",
                         "seed": seed, "family": row["family"], "size": row["size"]}
                _append_event(ledger_path, {"event": "started", "key": key})
                _append_event(ledger_path, {"event": "result", "key": key, "result": saved})
                results[key] = saved
            name = "toposort-greedy" if method == "greedy" else "stop-only" if method == "stop-only" else method
            rows_by_method[name][seed] = saved

    summary = _summarize(rows_by_method, manifest)
    output = {
        "schema_version": "1.0.0", "identity": identity,
        "created_at_utc": datetime.now(UTC).isoformat(),
        "elapsed_wall_seconds": prior_elapsed + time.monotonic() - elapsed_start,
        "max_peak_rss_bytes": max_rss,
        "process_startup_wall_seconds": time.monotonic() - PROCESS_STARTED_WALL,
        "process_startup_cpu_seconds": time.process_time() - PROCESS_STARTED_CPU,
        "study_setup_wall_seconds": elapsed_start - evaluation_entry_wall,
        "study_setup_cpu_seconds": time.process_time() - evaluation_entry_cpu,
        "evaluation_process_cpu_seconds": time.process_time() - evaluation_entry_cpu,
        "cpu_utilization_fraction": (time.process_time() - evaluation_entry_cpu)
        / max(time.monotonic() - evaluation_entry_wall, 1e-12),
        "status": summary["status"], "summary": summary,
        "row_counts": {name: len(rows) for name, rows in rows_by_method.items()},
        "rows": {name: [rows[seed] for seed in sorted(rows)] for name, rows in rows_by_method.items()},
        "ledger_sha256": _sha256(ledger_path),
        "interpretation": "synthetic fresh-split evidence conditional on five fitted ensembles; failures remain visible",
    }
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(output, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"ablation evaluation summary saved at {result_path}; status={summary['status']}; rows={output['row_counts']}")
    return 0 if summary["status"] == "complete" else 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--pilot", action="store_true", help="run only the quality-blind runtime pilot")
    mode.add_argument("--test", action="store_true", help="open the one-shot test after all preconditions pass")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--manifest", type=Path, default=Path("E:/_Training/CAOS_PhaseFlow/data/frontier-ablations/split-manifest.json"))
    parser.add_argument("--data-root", type=Path, default=Path("E:/_Training/CAOS_PhaseFlow/data"))
    parser.add_argument("--approved-data-root", type=Path, default=Path("E:/_Training/CAOS_PhaseFlow/data"))
    parser.add_argument("--model-root", type=Path, default=Path("E:/_Training/CAOS_PhaseFlow/models"))
    parser.add_argument("--approved-model-root", type=Path, default=Path("E:/_Training/CAOS_PhaseFlow/models"))
    args = parser.parse_args()
    try:
        _check_environment()
        return _pilot(args) if args.pilot else _test(args)
    except (ValueError, OSError, TimeoutError, MemoryError, subprocess.SubprocessError, KeyError, TypeError) as exc:
        print(f"frontier ablation study: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
