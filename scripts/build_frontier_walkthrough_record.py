#!/usr/bin/env python3
"""Rebuild the small, hash-bound trained-policy teaching trace.

The selected model weights stay in the external model store. This script writes
only the reproducible synthetic graph, validated assignments, and their hashes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED, FAMILY, SIZE, PERIODS = 20_261_206, "crosscut", 96, 8


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_record(model_root: Path) -> dict:
    import numpy as np

    sys.path.insert(0, str(ROOT / "data-pipeline"))
    from pipeline.model.frontier_data import FEATURE_NAMES, GENERATOR_VERSION, generate_graph
    from pipeline.model.frontier_ppo import FrontierPolicyEnv, load_checkpoint, replay_frontier_ensemble
    from pipeline.model.frontier_policy import validate_schedule
    from pipeline.model.frontier_ppo import select_ensemble_action

    records = ROOT / "docs/design/features/learned-frontier/records"
    summary = json.loads((records / "training-summary.json").read_text(encoding="utf-8"))
    split = json.loads((ROOT / "docs/design/features/learned-frontier/split-manifest.json").read_text(encoding="utf-8"))["manifest"]
    split_seeds = {row["seed"] for part in ("train", "validation", "test") for row in split[part]}
    if SEED in split_seeds:
        raise ValueError("teaching graph seed overlaps the frozen train, validation, or test manifest")

    model_root = model_root.expanduser().resolve()
    models, member_receipts = [], []
    for row in summary["members"]:
        checkpoint = model_root / f"seed-{row['seed']}" / "best.pt"
        digest = row["checkpoint_sha256"]
        if sha256(checkpoint) != digest:
            raise ValueError(f"seed {row['seed']}: checkpoint differs from selected training digest")
        models.append(load_checkpoint(checkpoint, expected_sha256=digest))
        member_receipts.append({"seed": row["seed"], "checkpoint_sha256": digest})

    graph = generate_graph(SEED, FAMILY, SIZE, periods=PERIODS)
    policy_env = FrontierPolicyEnv(graph.instance, graph.node_features)
    observation = policy_env.observation()
    member_logits = []
    for model in models:
        model.eval()
        member_logits.append(model(observation, apply_mask=False)[0].detach().cpu().numpy())
    mean_logits = np.mean(np.stack(member_logits), axis=0)
    feasible_actions = np.flatnonzero(observation.admissible.cpu().numpy())
    action_names = {
        len(graph.instance.values): "stop-period",
        len(graph.instance.values) + 1: "stop-schedule",
    }
    feasible_action_rows = [
        {
            "action": action_names.get(int(index), f"block-{index}"),
            "member_logits": [float(row[index]) for row in member_logits],
            "mean_logit": float(mean_logits[index]),
        }
        for index in feasible_actions
    ]
    selected_action, masked_logits = select_ensemble_action(models, observation)
    selected_name = action_names.get(selected_action, f"block-{selected_action}")
    result = replay_frontier_ensemble(graph.instance, graph.node_features, models, tonnage=graph.tonnage)
    independent_npv = validate_schedule(graph.instance, result.assignments)
    if abs(independent_npv - result.npv) > 1e-10:
        raise ValueError("independently recomputed NPV differs from policy output")

    fingerprint_payload = {
        "family_parameters": graph.family_parameters,
        "values": graph.instance.values.tolist(),
        "resources": graph.instance.resources.tolist(),
        "capacities": graph.instance.capacities.tolist(),
        "predecessors": [list(row) for row in graph.instance.predecessors],
        "discount_rate": graph.instance.discount_rate,
        "period_one_undiscounted": graph.instance.period_one_undiscounted,
    }
    fingerprint = hashlib.sha256(
        json.dumps(fingerprint_payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return {
        "schema": "phaseflow.frontier-teaching-walkthrough/v2",
        "purpose": "single deterministic teaching example; not benchmark evidence",
        "training": {
            "run": summary["run"],
            "product_version": summary["product_version"],
            "training_source_commit": summary["training_source_commit"],
            "split_sha256": summary["split_sha256"],
            "members": member_receipts,
        },
        "graph": {
            "generator": GENERATOR_VERSION,
            "family_parameters": graph.family_parameters,
            "seed": SEED,
            "family": FAMILY,
            "size": SIZE,
            "periods": PERIODS,
            "feature_names": list(FEATURE_NAMES),
            "instance_sha256": fingerprint,
        },
        "initial_decision": {
            "source": "executed frozen-ensemble output from the authorized research archive",
            "graph_instance_sha256": fingerprint,
            "checkpoint_sha256": {str(row["seed"]): row["checkpoint_sha256"] for row in member_receipts},
            "feasible_actions": feasible_action_rows,
            "selected_action": selected_name,
            "selected_mean_logit": float(masked_logits[selected_action]),
            "note": "This sanitized decision snapshot exposes the real saved ensemble outputs. It cannot reproduce new inference without the restricted checkpoint archive.",
        },
        "outcome": {
            "assignments": [{"block": a.block, "period": a.period} for a in result.assignments],
            "stop_reason": result.stopped,
            "npv": result.npv,
            "independent_npv": independent_npv,
            "tonnage_coverage": result.tonnage_coverage,
            "positive_value_coverage": result.positive_value_coverage,
            "assignment_count": len(result.assignments),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-root", type=Path, required=True)
    args = parser.parse_args()
    record = build_record(args.model_root)
    output = ROOT / "notebooks/data/frontier-policy-walkthrough.json"
    output.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {output.relative_to(ROOT)} after validating all selected checkpoints and the schedule.")


if __name__ == "__main__":
    main()
