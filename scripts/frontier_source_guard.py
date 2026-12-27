"""Source-lineage checks for external PhaseFlow frontier training and evaluation runs."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FROZEN_SCIENTIFIC_PATHS = (
    "data-pipeline/pipeline/model/frontier_ablation_conditions.py",
    "data-pipeline/pipeline/model/frontier_ablation_protocol.py",
    "data-pipeline/pipeline/model/frontier_ablation_statistics.py",
    "data-pipeline/pipeline/model/frontier_data.py",
    "data-pipeline/pipeline/model/frontier_features.py",
    "data-pipeline/pipeline/model/frontier_policy.py",
    "data-pipeline/pipeline/model/frontier_ppo.py",
    "data-pipeline/pipeline/model/frontier_runtime.py",
    "data-pipeline/pipeline/model/frontier_splits.py",
    "data/derived/manifests/index.json",
    "docs/design/features/learned-frontier/ablation-protocol-proposal-01.md",
    "requirements-frontier-training.txt",
    "scripts/build_frontier_ablation_manifest.py",
    "scripts/evaluate_frontier_policy.py",
    "scripts/train_frontier_ablations.py",
    "scripts/train_frontier_policy.py",
)


def validate_frozen_training_source(training_commit: str, evaluation_commit: str) -> None:
    """Allow release/document changes only when fitted-policy inputs remain byte-identical."""
    if not re.fullmatch(r"[0-9a-f]{40}", training_commit):
        raise ValueError("training receipt must bind a full immutable source commit")
    ancestor = subprocess.run(
        ["git", "merge-base", "--is-ancestor", training_commit, evaluation_commit],
        cwd=ROOT, capture_output=True, text=True,
    )
    if ancestor.returncode != 0:
        raise ValueError("training source must be an ancestor of the frozen evaluation source")
    changed = subprocess.run(
        ["git", "diff", "--name-only", training_commit, evaluation_commit, "--", *FROZEN_SCIENTIFIC_PATHS],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    if changed:
        raise ValueError("frozen training method, data, environment or protocol changed: " + ", ".join(changed))
