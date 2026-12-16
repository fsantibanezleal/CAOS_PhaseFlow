#!/usr/bin/env python3
"""Create or verify the externally stored, hash-bound fresh ablation split manifest."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline.model.frontier_ablation_protocol import build_ablation_manifest  # noqa: E402
from pipeline.model.frontier_splits import manifest_sha256  # noqa: E402

BASE_SPLIT = ROOT / "docs/design/features/learned-frontier/split-manifest.json"
CASE_INDEX = ROOT / "data/derived/manifests/index.json"
PROTOCOL = ROOT / "docs/design/features/learned-frontier/ablation-protocol-proposal-01.md"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _under(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="generate and freeze one new manifest outside the repository")
    group.add_argument("--check", action="store_true", help="rebuild and compare with an existing frozen manifest")
    parser.add_argument("--output", type=Path, help="external manifest path; defaults below CAOS_DATA_ROOT")
    parser.add_argument("--seed-scan-receipt", type=Path,
                        help="metadata-only seed-reuse preflight receipt from check_frontier_seed_reuse.py")
    args = parser.parse_args()
    data_root_text = os.environ.get("CAOS_DATA_ROOT", "").strip()
    if not data_root_text:
        raise SystemExit("Set CAOS_DATA_ROOT to the external E: data root before building or checking the manifest.")
    data_root = Path(data_root_text).expanduser().resolve()
    output = (args.output or data_root / "frontier-ablations" / "split-manifest.json").expanduser().resolve()
    scan_receipt = (args.seed_scan_receipt or data_root / "frontier-ablations" / "seed-reuse-preflight.json").expanduser().resolve()
    if not _under(output, data_root) or _under(output, ROOT):
        raise SystemExit("the ablation manifest must stay below external CAOS_DATA_ROOT and outside the repository")
    if (not _under(scan_receipt, data_root) or _under(scan_receipt, ROOT)
            or not scan_receipt.is_file()):
        raise SystemExit("a prior seed-only reuse receipt below CAOS_DATA_ROOT is required")
    scan_payload = json.loads(scan_receipt.read_text(encoding="utf-8"))
    if scan_payload.get("collisions") != [] or scan_payload.get("scan_type") != "seed-fields-only-no-outcome-parse":
        raise SystemExit("the seed metadata receipt is incomplete or reports reused seeds")
    if not CASE_INDEX.is_file() or not BASE_SPLIT.is_file() or not PROTOCOL.is_file():
        raise SystemExit("the product case index, baseline split and frozen protocol are required")
    base_payload = json.loads(BASE_SPLIT.read_text(encoding="utf-8"))
    base_manifest = base_payload.get("manifest")
    if not isinstance(base_manifest, dict) or base_payload.get("sha256") != manifest_sha256(base_manifest):
        raise SystemExit("the committed base split manifest digest is invalid")
    index = json.loads(CASE_INDEX.read_text(encoding="utf-8"))
    case_ids = [row["case_id"] for row in index["cases"]]
    manifest = build_ablation_manifest(base_manifest, case_ids)
    payload = {
        "protocol_sha256": _sha256(PROTOCOL),
        "seed_scan_receipt_sha256": _sha256(scan_receipt),
        "manifest_sha256": manifest_sha256(manifest),
        "manifest": manifest,
    }
    rendered = json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if not output.is_file() or output.read_text(encoding="utf-8") != rendered:
            raise SystemExit("the external ablation manifest differs from the exact protocol, generator or case index")
        print(f"frontier ablation manifest verified: {payload['manifest_sha256']}")
        return 0
    if output.exists():
        raise SystemExit(f"refusing to overwrite a frozen manifest: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".pending")
    temporary.write_text(rendered, encoding="utf-8")
    os.replace(temporary, output)
    print(f"frontier ablation manifest frozen: {payload['manifest_sha256']}; rows=1740; file={output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
