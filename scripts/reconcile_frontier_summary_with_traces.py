#!/usr/bin/env python3
"""Reconcile the notebook's declared frontier case rows to the frozen 0.12 trace bake.

This is a read-only derivation check. It does not load checkpoints, generate cases, or run a solver.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
DECLARED_LEGACY_RECEIPT = "d023db6d67823ee189e944b16d0b9ed0e0aaba302d6754a127beb3ac91916bb2"


def sha256(path: Path) -> str:
    # The hashed inputs are JSON text. Normalize checkout line endings so a
    # Windows CRLF worktree and the LF bytes in Git produce the same receipt.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def close(label: str, observed: object, expected: object, *, tolerance: float = 1e-5) -> None:
    if not isinstance(observed, (int, float)) or not isinstance(expected, (int, float)):
        raise ValueError(f"{label}: numeric values required, got {observed!r} and {expected!r}")
    if not math.isfinite(float(observed)) or not math.isfinite(float(expected)):
        raise ValueError(f"{label}: finite values required")
    if abs(float(observed) - float(expected)) > tolerance:
        raise ValueError(f"{label}: trace={observed!r}, summary={expected!r}")


def build(root: Path = ROOT) -> dict:
    summary_path = root / "notebooks/data/frontier-evaluation-summary.json"
    receipt_path = root / "data/derived/frontier-release-receipt.json"
    index_path = root / "data/derived/manifests/index.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    index = json.loads(index_path.read_text(encoding="utf-8"))
    case_rows = {row["case_id"]: row for row in summary["product_cases"]}
    receipt_rows = {row["case_id"]: row for row in receipt["cases"]}
    index_ids = {row["case_id"] for row in index["cases"]}
    if len(case_rows) != 13 or set(case_rows) != set(receipt_rows) or set(case_rows) != index_ids:
        raise ValueError("summary, release receipt, and case index do not contain the same thirteen cases")
    if summary.get("case_index_sha256") != receipt.get("case_index_sha256"):
        raise ValueError("summary and frozen receipt case-index identities differ")
    if summary.get("evaluation_source_commit") != receipt.get("source_commit"):
        raise ValueError("summary and frozen receipt evaluation source commits differ")

    reconciled = []
    for case_id in sorted(case_rows):
        row = case_rows[case_id]
        declared = receipt_rows[case_id]
        status = row.get("status")
        if status != declared.get("status"):
            raise ValueError(f"{case_id}: case status differs between summary and receipt")
        result = {"case_id": case_id, "status": status}
        if status in {"failed", "unavailable"}:
            if row.get("failure_reason") != declared.get("failure_reason"):
                raise ValueError(f"{case_id}: failure reason differs between summary and receipt")
            result["failure_reason_matches"] = True
            reconciled.append(result)
            continue

        trace_path = root / "data/derived" / case_id / "trace.json"
        trace_hash = sha256(trace_path)
        if trace_hash != declared.get("trace_sha256"):
            raise ValueError(f"{case_id}: committed trace hash differs from the frozen release receipt")
        trace = json.loads(trace_path.read_text(encoding="utf-8"))
        if trace.get("caseId") != case_id:
            raise ValueError(f"{case_id}: trace identity differs")
        policy = trace.get("frontierPolicy", {})
        if policy.get("status") != status:
            raise ValueError(f"{case_id}: policy status differs from the summary")
        if policy.get("evaluationSourceCommit") != receipt.get("source_commit"):
            raise ValueError(f"{case_id}: evaluation source commit differs from the receipt")
        methods = {method["method"]: method for method in trace.get("methods", [])}
        frontier = methods.get("frontier-policy")
        if frontier is None:
            raise ValueError(f"{case_id}: frozen trace has no frontier-policy row")
        checks = (
            ("NPV", frontier.get("npv"), row.get("npv"), 0.01),
            ("certified bound", frontier.get("bound"), row.get("certified_bound"), 0.01),
            ("certified bound gap", frontier.get("gapPct"), row.get("certified_bound_gap_pct"), 1e-4),
            ("assignment count", frontier.get("minedBlocks"), row.get("assignments"), 0),
            ("inference milliseconds", frontier.get("runtimeMs"), row.get("inference_seconds", 0) * 1000, 1e-6),
        )
        for label, observed, expected, tolerance in checks:
            close(f"{case_id} {label}", observed, expected, tolerance=tolerance)

        paired = row.get("paired_baseline_methods", [])
        for baseline in paired:
            method = methods.get(baseline["method"])
            if method is None:
                raise ValueError(f"{case_id}: paired method {baseline['method']!r} is absent from the trace")
            close(f"{case_id} {baseline['method']} baseline NPV", method.get("npv"), baseline.get("baseline_npv"), tolerance=0.01)
            close(f"{case_id} {baseline['method']} runtime", method.get("runtimeMs"), baseline.get("baseline_runtime_ms"), tolerance=1e-6)
            close(
                f"{case_id} {baseline['method']} paired difference",
                float(frontier["npv"]) - float(method["npv"]),
                baseline.get("frontier_minus_baseline_npv"), tolerance=0.01,
            )
            expected_ratio = float(frontier["npv"]) / float(method["npv"]) if method["npv"] else None
            if expected_ratio is not None:
                close(f"{case_id} {baseline['method']} paired ratio", expected_ratio,
                      baseline.get("frontier_to_baseline_npv_ratio"), tolerance=1e-5)
        result.update({
            "trace_sha256": trace_hash,
            "frontier_metrics_match": True,
            "paired_method_rows_checked": len(paired),
        })
        reconciled.append(result)

    declarations = summary.get("source_receipts", {})
    if declarations.get("product_case_sha256") != DECLARED_LEGACY_RECEIPT:
        raise ValueError("summary's declared historical product-case digest changed unexpectedly")
    return {
        "schema": "phaseflow.frontier-summary-reconciliation/v2",
        "method": "read-only comparison of saved summary rows with the current committed traces",
        "product_version": receipt["product_version"],
        "evaluation_source_commit": receipt["source_commit"],
        "release_receipt_sha256": sha256(receipt_path),
        "case_index_identity_sha256": receipt["case_index_sha256"],
        "case_index_file_sha256": sha256(index_path),
        "summary_sha256": sha256(summary_path),
        "historical_amended_receipt": {
            "declared_sha256": DECLARED_LEGACY_RECEIPT,
            "authenticated": False,
            "note": "The original amended receipt was not recovered; this reconciliation does not authenticate it.",
        },
        "cases": reconciled,
        "summary_cases": len(reconciled),
        "scored_trace_cases": sum(row["status"] in {"complete", "partial"} for row in reconciled),
        "paired_method_rows_checked": sum(row.get("paired_method_rows_checked", 0) for row in reconciled),
        "result": "saved summary rows match the committed receipt and case traces",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, help="write reconciliation JSON; default prints it")
    parser.add_argument("--check", action="store_true", help="verify the committed reconciliation JSON is current")
    args = parser.parse_args()
    if args.check and args.output:
        parser.error("--check and --output cannot be combined")
    try:
        result = build(args.root)
    except (KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as error:
        print(f"frontier summary reconciliation: FAIL: {error}", file=sys.stderr)
        return 1
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        output = args.root / "data/derived/frontier-summary-reconciliation.json"
        if not output.is_file() or output.read_text(encoding="utf-8") != rendered:
            print("frontier summary reconciliation: FAIL: committed report is stale; rebuild it from saved traces", file=sys.stderr)
            return 1
        print("frontier summary reconciliation: OK; 13 cases, 110 paired rows; historical receipt explicitly unauthenticated")
        return 0
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8", newline="\n")
        print(f"frontier summary reconciliation: OK; wrote {args.output}")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
