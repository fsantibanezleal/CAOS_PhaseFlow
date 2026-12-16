#!/usr/bin/env python3
"""Train the frozen reference and four frontier ablations, serially and outside CI."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import sys
import time

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
sys.path.insert(0, str(ROOT / "scripts"))

from pipeline.model.frontier_ablation_protocol import validate_ablation_manifest  # noqa: E402
from pipeline.model.frontier_data import FEATURE_NAMES, GENERATOR_VERSION  # noqa: E402
from pipeline.model.frontier_features import (  # noqa: E402
    feature_contract_sha256,
    fit_training_normalizer,
    normalizer_contract,
)
from pipeline.model.frontier_ppo import (  # noqa: E402
    MaskedGraphActorCritic,
    PPOConfig,
    configure_determinism,
    train_member,
)
from pipeline.model.frontier_splits import manifest_sha256  # noqa: E402
from train_frontier_policy import (  # noqa: E402
    MAX_CPU_SECONDS,
    MAX_TOTAL_WALL_SECONDS,
    _atomic_json,
    _episode_factory,
    _validate_member,
)

PROTOCOL = ROOT / "docs/design/features/learned-frontier/ablation-protocol-proposal-01.md"
CASE_INDEX = ROOT / "data/derived/manifests/index.json"
MEMBER_SEEDS = (1103, 2207, 3301, 4409, 5519)
RUN_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
CONDITIONS = {
    "full-policy": {
        "policy_options": {
            "use_dynamic_state": True, "use_message_passing": True,
            "enforce_action_mask": True, "use_stop_actions": True,
        },
        "env_options": {},
    },
    "no-dynamic-state": {
        "policy_options": {
            "use_dynamic_state": False, "use_message_passing": True,
            "enforce_action_mask": True, "use_stop_actions": True,
        },
        "env_options": {},
    },
    "no-message-passing": {
        "policy_options": {
            "use_dynamic_state": True, "use_message_passing": False,
            "enforce_action_mask": True, "use_stop_actions": True,
        },
        "env_options": {},
    },
    "no-action-mask": {
        "policy_options": {
            "use_dynamic_state": True, "use_message_passing": True,
            "enforce_action_mask": False, "use_stop_actions": True,
        },
        "env_options": {"penalize_invalid_actions": True},
    },
    "no-stop-actions": {
        "policy_options": {
            "use_dynamic_state": True, "use_message_passing": True,
            "enforce_action_mask": True, "use_stop_actions": False,
        },
        "env_options": {"stop_actions": False},
    },
}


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


def _environment_check() -> None:
    if sys.version_info[:3] != (3, 12, 10):
        raise ValueError(f"the frozen run requires Python 3.12.10, found {sys.version.split()[0]}")
    if not torch.__version__.startswith("2.14.1") or torch.cuda.is_available():
        raise ValueError(f"the frozen run requires CPU PyTorch 2.14.1, found {torch.__version__}")
    if importlib.metadata.version("oreblocks") != "0.6.6":
        raise ValueError("the frozen run requires OreBlocks 0.6.6")


def _load_manifest(path: Path) -> tuple[dict, str, str]:
    if not path.is_file() or not CASE_INDEX.is_file() or not PROTOCOL.is_file():
        raise ValueError("the external split, product index, and exact protocol are required")
    payload = json.loads(path.read_text(encoding="utf-8"))
    manifest = payload.get("manifest")
    if not isinstance(manifest, dict) or payload.get("manifest_sha256") != manifest_sha256(manifest):
        raise ValueError("the external ablation manifest digest is invalid")
    if payload.get("protocol_sha256") != _sha256(PROTOCOL):
        raise ValueError("the ablation manifest is not bound to the current exact protocol bytes")
    scan_receipt = path.parent / "seed-reuse-preflight.json"
    if (not scan_receipt.is_file()
            or payload.get("seed_scan_receipt_sha256") != _sha256(scan_receipt)):
        raise ValueError("the manifest's seed-reuse preflight receipt is missing or changed")
    receipt = json.loads(scan_receipt.read_text(encoding="utf-8"))
    if receipt.get("collisions") != [] or receipt.get("scan_type") != "seed-fields-only-no-outcome-parse":
        raise ValueError("the metadata-only seed-reuse scan did not pass")
    validate_ablation_manifest(manifest)
    index = json.loads(CASE_INDEX.read_text(encoding="utf-8"))
    case_ids = sorted(row["case_id"] for row in index["cases"])
    if manifest["product_case_ids"] != case_ids:
        raise ValueError("the fresh study manifest does not preserve the sealed product-case inventory")
    return manifest, payload["manifest_sha256"], payload["protocol_sha256"]


def _validate_roots(args: argparse.Namespace) -> tuple[Path, Path]:
    model_root = Path(args.model_root).expanduser().resolve()
    approved_model_root = Path(args.approved_model_root).expanduser().resolve()
    data_root = Path(args.data_root).expanduser().resolve()
    approved_data_root = Path(args.approved_data_root).expanduser().resolve()
    if (not _under(model_root, approved_model_root) or not _under(data_root, approved_data_root)
            or _under(model_root, ROOT) or _under(data_root, ROOT)):
        raise ValueError("checkpoints and receipts must stay below external E: model/data roots")
    if _under(model_root, data_root) or _under(data_root, model_root):
        raise ValueError("checkpoint and experiment-receipt roots must be separate")
    if not RUN_NAME.fullmatch(args.run_name):
        raise ValueError("run name must contain 1 to 64 alphanumeric, dot, underscore or dash characters")
    model_run = model_root / args.run_name
    data_run = data_root / args.run_name
    if model_run.exists() or data_run.exists():
        raise ValueError("run output exists; immutable evidence cannot be overwritten")
    return model_run, data_run


def check_contract(args: argparse.Namespace) -> tuple[dict, str, str]:
    _environment_check()
    manifest, digest, protocol_digest = _load_manifest(args.manifest.expanduser().resolve())
    counts = {split: len(manifest[split]) for split in ("train", "validation", "test", "pilot")}
    print(
        "frontier ablation training contract: OK; "
        f"generator={GENERATOR_VERSION}; manifest={digest}; protocol={protocol_digest}; "
        f"train={counts['train']}; validation={counts['validation']}; test rows sealed={counts['test']}"
    )
    return manifest, digest, protocol_digest


def train(args: argparse.Namespace) -> int:
    manifest, split_digest, protocol_digest = check_contract(args)
    status = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True,
                            text=True, check=True)
    if status.stdout.strip():
        raise ValueError("training requires a clean committed source snapshot")
    source_commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                   capture_output=True, text=True, check=True).stdout.strip()
    branch = subprocess.run(["git", "branch", "--show-current"], cwd=ROOT,
                            capture_output=True, text=True, check=True).stdout.strip()
    develop = subprocess.run(["git", "rev-parse", "origin/develop"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout.strip()
    if branch != "develop" or source_commit != develop:
        raise ValueError("the pre-run training source must be the exact merged develop commit")
    model_run, data_run = _validate_roots(args)
    train_rows = manifest["train"]
    validation_rows = manifest["validation"]
    normalizer, training_data_digest = fit_training_normalizer(train_rows)
    feature_digest = feature_contract_sha256(normalizer, training_data_digest)
    normalization = normalizer_contract(normalizer)
    started = time.monotonic()
    run_record = {
        "schema_version": "1.0.0", "run_name": args.run_name, "source_commit": source_commit,
        "protocol_sha256": protocol_digest, "split_sha256": split_digest,
        "training_data_sha256": training_data_digest, "feature_contract_sha256": feature_digest,
        "generator_version": GENERATOR_VERSION, "engine": "oreblocks==0.6.6",
        "runtime": {"python": sys.version.split()[0], "torch": torch.__version__,
                    "numpy": np.__version__, "device": "cpu"},
        "seeds": list(MEMBER_SEEDS), "conditions": {}, "complete": False,
        "started_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    data_run.mkdir(parents=True, exist_ok=False)
    model_run.mkdir(parents=True, exist_ok=False)
    for condition_id, condition in CONDITIONS.items():
        condition_started = time.monotonic()
        model_condition = model_run / condition_id
        data_condition = data_run / condition_id
        members: list[dict] = []
        config = PPOConfig()
        for seed in MEMBER_SEEDS:
            elapsed = time.monotonic() - condition_started
            remaining_wall = MAX_TOTAL_WALL_SECONDS - elapsed
            if remaining_wall <= 0:
                members.append({"seed": seed, "status": "not-started-wall-cap"})
                _atomic_json(data_condition / "member-ledger.json", {
                    "source_commit": source_commit, "condition": condition_id,
                    "policy_options": condition["policy_options"], "members": members,
                })
                continue
            try:
                configure_determinism(seed)
                model = MaskedGraphActorCritic(
                    len(FEATURE_NAMES), 5, **condition["policy_options"],
                )
                model.set_feature_normalizer(normalizer.mean, normalizer.scale)
                env_options = condition["env_options"]

                def validate(candidate, budget, rows=validation_rows, options=env_options):
                    return _validate_member(candidate, rows, budget, env_options=options)

                member_run = train_member(
                    model, _episode_factory(train_rows, env_options=env_options), validate,
                    seed=seed, model_root=model_condition,
                    approved_model_root=Path(args.approved_model_root).expanduser().resolve(),
                    repository_root=ROOT, max_cpu_seconds=MAX_CPU_SECONDS,
                    max_wall_seconds=remaining_wall, config=config,
                    validation_interval=32_768, first_validation_after=8_192, patience=5,
                    training_contract={
                        "generator_version": GENERATOR_VERSION,
                        "feature_names": list(FEATURE_NAMES),
                        "feature_contract_sha256": feature_digest,
                        "training_split_sha256": split_digest,
                        "training_data_sha256": training_data_digest,
                        "normalization": normalization,
                        "condition": condition_id,
                        "policy_options": condition["policy_options"],
                    },
                    validation_metric="mean_selection_utility",
                )
                validation_complete = bool(member_run.validation_history) and any(
                    np.isfinite(float(row.get("mean_selection_utility", float("nan"))))
                    for row in member_run.validation_history
                )
                members.append({
                    "seed": seed,
                    "status": "trained-to-stop-rule" if validation_complete else "incomplete-validation",
                    "transitions": member_run.transitions, "cpu_seconds": member_run.cpu_seconds,
                    "wall_seconds": member_run.wall_seconds, "stop_reason": member_run.stop_reason,
                    "checkpoint": member_run.selected_checkpoint,
                    "checkpoint_sha256": member_run.selected_checkpoint_sha256,
                    "validation_history": list(member_run.validation_history),
                })
            except Exception as exc:  # preserve member failures and do not open test rows
                members.append({"seed": seed, "status": "failed",
                                "failure_type": type(exc).__name__, "failure_reason": str(exc)})
            _atomic_json(data_condition / "member-ledger.json", {
                "source_commit": source_commit, "condition": condition_id,
                "policy_options": condition["policy_options"], "members": members,
            })
        complete = len(members) == len(MEMBER_SEEDS) and all(
            row.get("status") == "trained-to-stop-rule" and row.get("checkpoint_sha256")
            and row.get("validation_history")
            for row in members
        )
        _atomic_json(data_condition / "ensemble-receipt.json", {
            "schema_version": "1.0.0", "condition": condition_id,
            "source_commit": source_commit, "protocol_sha256": protocol_digest,
            "split_sha256": split_digest, "training_data_sha256": training_data_digest,
            "feature_contract_sha256": feature_digest,
            "policy_options": condition["policy_options"], "env_options": condition["env_options"],
            "normalization": normalization, "seeds": list(MEMBER_SEEDS),
            "ppo_config": asdict(config), "validation_metric": "mean_selection_utility",
            "members": members, "elapsed_wall_seconds": time.monotonic() - condition_started,
            "complete": complete,
        })
        run_record["conditions"][condition_id] = {"members": members, "complete": complete}
        _atomic_json(data_run / "training-run.json", run_record)
    run_record["elapsed_wall_seconds"] = time.monotonic() - started
    run_record["complete"] = all(row["complete"] for row in run_record["conditions"].values())
    run_record["completed_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _atomic_json(data_run / "training-run.json", run_record)
    print(f"frontier ablation training recorded below {data_run}; complete={run_record['complete']}")
    return 0 if run_record["complete"] else 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify environment and frozen inputs without training")
    parser.add_argument("--manifest", type=Path, default=Path("E:/_Training/CAOS_PhaseFlow/data/frontier-ablations/split-manifest.json"))
    parser.add_argument("--run-name", help="new immutable run identifier, required for training")
    parser.add_argument("--model-root", type=Path, help="external checkpoint run root")
    parser.add_argument("--approved-model-root", type=Path, help="external device model root")
    parser.add_argument("--data-root", type=Path, help="external training receipt run root")
    parser.add_argument("--approved-data-root", type=Path, help="external device data root")
    args = parser.parse_args()
    try:
        if args.check:
            check_contract(args)
            return 0
        required = (args.run_name, args.model_root, args.approved_model_root,
                    args.data_root, args.approved_data_root)
        if any(value is None for value in required):
            parser.error("training requires --run-name and the four external model/data root arguments")
        return train(args)
    except (ValueError, OSError, subprocess.SubprocessError, KeyError, TypeError) as exc:
        print(f"frontier ablation training: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
