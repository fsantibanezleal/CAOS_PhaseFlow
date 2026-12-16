#!/usr/bin/env python3
"""Metadata-only scan for reused frontier-study seeds; never parses score or outcome fields."""
from __future__ import annotations

import argparse
from datetime import UTC, datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from collections.abc import Iterable

ROOT = Path(__file__).resolve().parents[1]
EXTENSIONS = {".json", ".ipynb", ".md", ".yaml", ".yml", ".txt", ".csv"}
SINGLE_SEED = re.compile(rb"(?i)(?:\"seed\"|\bseed(?:_id)?)\s*[:=]\s*(\d{1,12})")
SEED_LIST = re.compile(rb"(?i)\"seeds\"\s*:\s*\[([\s\d,]{0,131072})\]")


def seeds_in_file(path: Path, *, chunk_bytes: int = 1024 * 1024) -> set[int]:
    """Read only ASCII seed key/value or seed-list tokens from a byte stream."""
    found: set[int] = set()
    overlap = 131_100
    carry = b""
    with path.open("rb") as stream:
        while chunk := stream.read(chunk_bytes):
            data = carry + chunk
            for match in SINGLE_SEED.finditer(data):
                found.add(int(match.group(1)))
            for match in SEED_LIST.finditer(data):
                found.update(int(value) for value in re.findall(rb"\d{1,12}", match.group(1)))
            carry = data[-overlap:]
    return found


def tracked_metadata_files(root: Path) -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True,
    )
    return [root / name for name in result.stdout.decode("utf-8").split("\0")
            if name and Path(name).suffix.lower() in EXTENSIONS]


def external_metadata_files(roots: Iterable[Path]) -> list[Path]:
    files: list[Path] = []
    for root in roots:
        if root.is_dir():
            files.extend(path for path in root.rglob("*")
                         if path.is_file() and path.suffix.lower() in EXTENSIONS)
    return files


def scan_seed_metadata(root: Path, external_roots: Iterable[Path]) -> dict[int, list[str]]:
    inventory: dict[int, list[str]] = {}
    files = tracked_metadata_files(root) + external_metadata_files(external_roots)
    seen_paths: set[Path] = set()
    for path in files:
        canonical = path.resolve()
        if canonical in seen_paths:
            continue
        seen_paths.add(canonical)
        for seed in seeds_in_file(path):
            inventory.setdefault(seed, []).append(str(canonical))
    return inventory


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument("--external-root", action="append", type=Path, default=[])
    parser.add_argument("--receipt", type=Path, help="persist a seed-only scan receipt below CAOS_DATA_ROOT")
    args = parser.parse_args()
    roots = [Path(text).expanduser() for text in (
        os.environ.get("CAOS_DATA_ROOT", ""), os.environ.get("CAOS_MODELS_ROOT", ""),
    ) if text.strip()]
    roots.extend(args.external_root)
    roots.extend((
        Path("E:/_Training/CAOS_PhaseFlow/data"),
        Path("E:/_Training/CAOS_PhaseFlow/models"),
        Path("D:/_Training/CAOS_PhaseFlow/data"),
        Path("D:/_Training/CAOS_PhaseFlow/models"),
    ))
    inventory = scan_seed_metadata(args.repo_root.resolve(), roots)
    files = tracked_metadata_files(args.repo_root.resolve()) + external_metadata_files(roots)
    proposed = set(range(700_000, 701_000)) | set(range(710_000, 710_200))
    proposed |= set(range(720_000, 720_500)) | set(range(730_000, 730_040))
    reused = sorted(proposed & inventory.keys())
    print(f"metadata-only frontier seed scan: {len(inventory)} distinct seeds across tracked and external receipts")
    if reused:
        for seed in reused:
            print(f"reused seed {seed}: {len(inventory[seed])} metadata references")
        return 1
    print("proposed train, validation, test and pilot seed ranges have no recorded reuse")
    if args.receipt:
        data_root_text = os.environ.get("CAOS_DATA_ROOT", "").strip()
        if not data_root_text:
            raise SystemExit("set CAOS_DATA_ROOT before writing the scan receipt")
        data_root = Path(data_root_text).expanduser().resolve()
        receipt = args.receipt.expanduser().resolve()
        if not _under(receipt, data_root) or _under(receipt, ROOT):
            raise SystemExit("the scan receipt must be below external CAOS_DATA_ROOT")
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=args.repo_root.resolve(),
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        payload = {
            "schema_version": "1.0.0", "scan_type": "seed-fields-only-no-outcome-parse",
            "created_at_utc": datetime.now(UTC).isoformat(),
            "source_commit": commit,
            "scanner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "scanned_file_count": len({path.resolve() for path in files}),
            "distinct_seed_metadata_count": len(inventory),
            "proposed_ranges": [[700_000, 700_999], [710_000, 710_199],
                                [720_000, 720_499], [730_000, 730_039]],
            "collisions": [],
        }
        receipt.parent.mkdir(parents=True, exist_ok=True)
        if receipt.exists():
            raise SystemExit(f"refusing to overwrite seed scan receipt: {receipt}")
        temporary = receipt.with_suffix(receipt.suffix + ".pending")
        temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(temporary, receipt)
        print(f"seed-only preflight receipt: {receipt}")
    return 0


def _under(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


if __name__ == "__main__":
    raise SystemExit(main())
