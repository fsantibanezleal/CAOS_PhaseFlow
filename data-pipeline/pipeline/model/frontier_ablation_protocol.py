"""Frozen fresh-split allocation and input digests for the frontier component study."""
from __future__ import annotations

import hashlib
import json
import re

import numpy as np

from .frontier_data import GENERATOR_VERSION, generate_graph
from .frontier_policy import validate_split_manifest
from .frontier_splits import manifest_sha256

TRAIN_SEED_OFFSET = 600_000
VALIDATION_SEED_OFFSET = 510_000
TEST_SEED_START = 720_000
PILOT_SEED_START = 730_000
_SIZE_RANGES = ((32, 2047), (2048, 4095), (4096, 6143), (6144, 8192))
_DIGEST = re.compile(r"^[0-9a-f]{64}$")


def _size_points(lower: int, upper: int) -> tuple[int, ...]:
    span = upper - lower
    return (
        lower,
        lower + span // 4,
        lower + span // 2,
        lower + (3 * span) // 4,
        upper,
    )


def allocate_ablation_rows(base_manifest: dict) -> dict[str, list[dict]]:
    """Allocate new train/validation seeds, 20 paired test cells, and a non-result pilot."""
    rows: dict[str, list[dict]] = {}
    for split, offset in (("train", TRAIN_SEED_OFFSET), ("validation", VALIDATION_SEED_OFFSET)):
        source_rows = base_manifest.get(split)
        if not isinstance(source_rows, list):
            raise ValueError(f"base manifest must declare {split} rows")
        rows[split] = [
            {"seed": int(row["seed"]) + offset, "family": row["family"], "size": row["size"],
             "generator_version": GENERATOR_VERSION}
            for row in source_rows
        ]

    test: list[dict] = []
    pilot: list[dict] = []
    for stratum_index, (lower, upper) in enumerate(_SIZE_RANGES):
        sizes = _size_points(lower, upper)
        test_seed_start = TEST_SEED_START + stratum_index * 125
        pilot_seed_start = PILOT_SEED_START + stratum_index * 10
        for size_index, size in enumerate(sizes):
            for seed in range(test_seed_start + size_index * 25,
                              test_seed_start + (size_index + 1) * 25):
                test.append({"seed": seed, "family": "funnel", "size": size,
                             "generator_version": GENERATOR_VERSION})
            for seed in range(pilot_seed_start + size_index * 2,
                              pilot_seed_start + (size_index + 1) * 2):
                pilot.append({"seed": seed, "family": "funnel", "size": size,
                              "generator_version": GENERATOR_VERSION})
    rows["test"] = test
    rows["pilot"] = pilot
    return rows


def graph_input_digest(row: dict) -> str:
    """Hash one generated scheduling input, including graph, capacities and feature bytes."""
    graph = generate_graph(row["seed"], row["family"], row["size"])
    digest = hashlib.sha256()
    metadata = {
        "seed": graph.seed, "family": graph.family, "size": graph.size,
        "family_parameters": graph.family_parameters, "generator_version": GENERATOR_VERSION,
        "discount_rate": graph.instance.discount_rate,
        "period_one_undiscounted": graph.instance.period_one_undiscounted,
    }
    digest.update(json.dumps(metadata, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    arrays = (
        ("values", graph.instance.values), ("resources", graph.instance.resources),
        ("capacities", graph.instance.capacities), ("tonnage", graph.tonnage),
        ("node_features", graph.node_features),
    )
    for name, value in arrays:
        array = np.asarray(value)
        little_endian = array.dtype.newbyteorder("<")
        canonical = np.ascontiguousarray(array.astype(little_endian, copy=False))
        digest.update(name.encode("ascii"))
        digest.update(json.dumps({"dtype": canonical.dtype.str, "shape": canonical.shape},
                                 separators=(",", ":")).encode("ascii"))
        digest.update(canonical.tobytes(order="C"))
    precedence = json.dumps(graph.instance.predecessors, separators=(",", ":"))
    digest.update(precedence.encode("ascii"))
    return digest.hexdigest()


def build_ablation_manifest(base_manifest: dict, product_case_ids: list[str]) -> dict:
    """Build the hashable pre-run manifest. This function does not write or open results."""
    if not product_case_ids or len(set(product_case_ids)) != len(product_case_ids):
        raise ValueError("product case IDs must be non-empty and unique")
    allocated = allocate_ablation_rows(base_manifest)
    for split in ("train", "validation", "test", "pilot"):
        for row in allocated[split]:
            row["row_digest"] = graph_input_digest(row)
    manifest = {
        "schema_version": "1.0.0",
        "generator_version": GENERATOR_VERSION,
        "base_split_sha256": manifest_sha256(base_manifest),
        "product_case_ids": sorted(product_case_ids),
        "train": allocated["train"],
        "validation": allocated["validation"],
        "test": allocated["test"],
        "pilot": allocated["pilot"],
        "size_contract": {
            "train": [32, 4096], "validation": [32, 4096], "test": [32, 8192], "pilot": [32, 8192],
        },
        "family_contract": {
            "train": ["benched", "branching"], "validation": ["crosscut"],
            "test": ["funnel"], "pilot": ["funnel"],
        },
        "test_cell_contract": {"family": "funnel", "seeds_per_family_size_cell": 25,
                                "size_points_per_stratum": 5, "strata": [list(x) for x in _SIZE_RANGES]},
        "pilot_cell_contract": {"family": "funnel", "seeds_per_family_size_cell": 2,
                                "size_points_per_stratum": 5, "strata": [list(x) for x in _SIZE_RANGES]},
    }
    validate_ablation_manifest(manifest)
    return manifest


def validate_ablation_manifest(manifest: dict) -> dict[str, int]:
    """Fail closed on reused seeds/families, changed cells, incomplete rows, or bad digests."""
    if not isinstance(manifest, dict) or manifest.get("generator_version") != GENERATOR_VERSION:
        raise ValueError("ablation manifest must pin the current graph generator")
    validate_split_manifest({
        "train": manifest.get("train"), "validation": manifest.get("validation"),
        "test": manifest.get("test"), "product_case_ids": manifest.get("product_case_ids"),
    })
    expected_counts = {"train": 1000, "validation": 200, "test": 500, "pilot": 40}
    for split, expected in expected_counts.items():
        rows = manifest.get(split)
        if not isinstance(rows, list) or len(rows) != expected:
            raise ValueError(f"{split} must contain exactly {expected} rows")
        seeds: set[int] = set()
        for row in rows:
            if (not isinstance(row, dict) or row.get("generator_version") != GENERATOR_VERSION
                    or not isinstance(row.get("seed"), int) or isinstance(row.get("seed"), bool)
                    or not _DIGEST.fullmatch(str(row.get("row_digest", "")))):
                raise ValueError(f"{split} rows require a valid seed, generator version, and input digest")
            if row["seed"] in seeds:
                raise ValueError(f"{split} contains a duplicate seed")
            seeds.add(row["seed"])
    all_seeds = [row["seed"] for split in expected_counts for row in manifest[split]]
    if len(all_seeds) != len(set(all_seeds)):
        raise ValueError("train, validation, test, and pilot seed ranges must be disjoint")
    for i, left in enumerate(("train", "validation", "test", "pilot")):
        for right in ("train", "validation", "test", "pilot")[i + 1:]:
            left_families = {row["family"] for row in manifest[left]}
            right_families = {row["family"] for row in manifest[right]}
            if left_families & right_families and {left, right} != {"test", "pilot"}:
                raise ValueError(f"graph families overlap between {left} and {right}")
    for split, expected_seeds, expected_families in (
        ("train", set(range(700_000, 701_000)), {"benched", "branching"}),
        ("validation", set(range(710_000, 710_200)), {"crosscut"}),
        ("test", set(range(720_000, 720_500)), {"funnel"}),
        ("pilot", set(range(730_000, 730_040)), {"funnel"}),
    ):
        rows = manifest[split]
        if {row["seed"] for row in rows} != expected_seeds:
            raise ValueError(f"{split} seed allocation differs from the frozen protocol")
        if {row["family"] for row in rows} != expected_families:
            raise ValueError(f"{split} family allocation differs from the frozen protocol")
        bounds = manifest["size_contract"][split]
        if any(not bounds[0] <= row["size"] <= bounds[1] for row in rows):
            raise ValueError(f"{split} graph size is outside its declared contract")
    for split, per_cell in (("test", 25), ("pilot", 2)):
        counts: dict[tuple[str, int], int] = {}
        for row in manifest[split]:
            key = row["family"], row["size"]
            counts[key] = counts.get(key, 0) + 1
        expected_cells = {
            ("funnel", size) for lower, upper in _SIZE_RANGES for size in _size_points(lower, upper)
        }
        if set(counts) != expected_cells or set(counts.values()) != {per_cell}:
            raise ValueError(f"{split} must contain 20 complete family-size cells with {per_cell} seeds each")
    return expected_counts
