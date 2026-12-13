#!/usr/bin/env python3
"""Generate field-level manuscript tables from the versioned contract catalog."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


def tex(value: str) -> str:
    replacements = {
        "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
        "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
        "^": r"\textasciicircum{}", "~": r"\textasciitilde{}",
    }
    return "".join(replacements.get(character, character) for character in value)


def field_path_tex(value: str) -> str:
    """Preserve field names and break only at visible path/name boundaries."""
    parts: list[str] = []
    for index, character in enumerate(value):
        if index and character.isupper() and (value[index - 1].islower() or value[index - 1].isdigit()):
            parts.append(r"\allowbreak{}")
        parts.append(tex(character))
        if character in "_./-":
            parts.append(r"\allowbreak{}")
    return rf"\texttt{{{''.join(parts)}}}"


def contract_identifier_voice_marker(value: str) -> str:
    """Exempt exact schema identifiers that contain words reserved for process narration."""
    tokens = re.findall(r"[A-Z]+(?=[A-Z][a-z]|[0-9]|$)|[A-Z]?[a-z]+|[0-9]+", value)
    sensitive = {"receipt", "receipts"}
    if any(token.casefold() in sensitive for token in tokens):
        return " % voice-ok: literal schema field identifier"
    return ""


def read_catalog(path: Path) -> dict[str, list[str]]:
    rows: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip().replace("`", "") for cell in line.strip("|").split("|")]
        if len(cells) == 13 and cells[0] not in {"id", "---"} and set(cells[0]) - {"-", ":"}:
            rows[cells[0]] = cells
    return rows


def type_name(schema: dict[str, Any]) -> str:
    if "type" in schema:
        value = schema["type"]
        return " or ".join(value) if isinstance(value, list) else value
    if "enum" in schema:
        return "enum"
    if "const" in schema:
        return "constant"
    if "$ref" in schema:
        return "object definition"
    return "object" if "properties" in schema else "JSON value"


def constraints_tex(schema: dict[str, Any]) -> str:
    """Render long enum tokens as breakable paths in the fixed-width contract table."""
    labels = {
        "format": "format", "pattern": "pattern", "minLength": "min length",
        "maxLength": "max length", "minimum": "minimum", "maximum": "maximum",
        "exclusiveMinimum": "exclusive minimum", "exclusiveMaximum": "exclusive maximum",
        "minItems": "min items", "maxItems": "max items", "minProperties": "min properties",
        "maxProperties": "max properties", "multipleOf": "multiple of",
    }
    parts = [f"{label}: {tex(str(schema[key]))}" for key, label in labels.items() if key in schema]
    for key in ("const", "enum"):
        if key not in schema:
            continue
        value = schema[key]
        if key == "enum" and isinstance(value, list) and all(isinstance(item, str) for item in value):
            rendered = r",\allowbreak{} ".join(rf"\path{{{item}}}" for item in value)
        elif key == "enum" and isinstance(value, list) and all(
            isinstance(item, (int, float)) and not isinstance(item, bool) for item in value
        ):
            rendered = r"\path{[}" + r",\allowbreak{} ".join(rf"\path{{{item}}}" for item in value) + r"\path{]}"
        else:
            rendered = tex(json.dumps(value, ensure_ascii=False, separators=(",", ":")))
        parts.append(f"{key}: {rendered}")
    if not parts:
        parts.append("no additional range declared")
    description = schema.get("description")
    if isinstance(description, str) and description.strip():
        parts.append(tex(description.strip()))
    return "; ".join(parts)


def unit_hint(path: str, schema: dict[str, Any]) -> str:
    schema_type = type_name(schema)
    if schema_type in {"boolean", "string", "enum", "constant", "object", "array", "null"}:
        return "not applicable"
    description = schema.get("description")
    if isinstance(description, str) and re.search(r"\b(unit|seconds?|milliseconds?|tonnes?|tons?|grade|NPV|currency|USD|dollars?)\b", description, re.I):
        return description
    name = path.lower()
    raw_leaf = path.rsplit(".", 1)[-1].replace("[]", "")
    leaf = raw_leaf.lower()
    if "surrogate-parity.json" in name:
        if ".rows" in name:
            return "block-row index"
        if leaf in {"x", "values"}:
            return "normalized model input features"
        if leaf in {"y", "prediction"}:
            return "dimensionless model target or prediction"
    if "sha256" in leaf or "digest" in leaf:
        return "64-character lowercase hexadecimal digest"
    if "bytes" in leaf:
        return "bytes"
    # Match actual time-unit suffixes only. A bare ``endswith("ms")`` also
    # classifies the unrelated word ``dims`` as milliseconds.
    if leaf.endswith("_ms") or raw_leaf.endswith("Ms") or leaf == "ms":
        return "milliseconds"
    if leaf.endswith("_seconds") or leaf.endswith("_s") or leaf == "seconds":
        return "seconds"
    if any(key in leaf for key in ("pct", "percent", "ratio", "fraction", "coverage", "precision", "recall", "probability", "probabilities", "rate", "normalized", "spearman", "correlation", "rel_err", "gap", "share", "mipgap", "vs_true", "vs_exact", "over_exact")):
        return "dimensionless ratio or percentage as named"
    if any(key in leaf for key in ("runtime", "elapsed", "seconds")):
        return "time; unit follows field suffix or description"
    if any(key in leaf for key in ("tonnage", "tonnes", "tons", "capacity", "resourceuse", "resourcelimit", "cap_mining", "cap_processing", "limit_per_period")):
        return "case-specific resource unit"
    if "grade" in leaf:
        return "case/source grade unit"
    if leaf in {"seed", "seeds", "seedbase"}:
        return "integer seed identifier"
    if any(key in leaf for key in ("period", "horizon")):
        return "planning-period index or count"
    if "instance.dims" in name and type_name(schema) in {"integer", "number"}:
        return "block-grid dimension (count)"
    if any(key in leaf for key in ("n_blocks", "nblocks", "n_cases", "n_rows", "n_arcs", "n_precedence", "count", "iterations", "solves", "nodes", "edges", "rounds", "realisation", "realization", "components", "minwidthblocks")) or leaf in {"n", "rows", "flagged", "failures", "false_positive", "false_negative", "true_positive", "true_negative"}:
        return "count"
    if leaf in {"x", "y", "level", "index", "indices"} and any(key in name for key in ("blocks.", "instance.dims")):
        return "block-grid index"
    if any(key in leaf for key in ("mean_absolute_error", "_mae")):
        return "target unit; normalized target where specified"
    if any(key in leaf for key in ("npv", "value", "revenue", "cost", "bound", "algorithm4", "upit_optimum", "best_known", "dualitybounderror", "orderinvarianceerror")):
        return "case economic unit"
    if "seed" in name:
        return "integer seed identifier"
    if type_name(schema) == "integer":
        return "count"
    return "numeric field; unit is not declared by this schema"


def schema_fields(schema: dict[str, Any]) -> list[tuple[str, dict[str, Any], bool]]:
    fields: list[tuple[str, dict[str, Any], bool]] = []

    def resolve(node: dict[str, Any]) -> dict[str, Any]:
        ref = node.get("$ref")
        if not isinstance(ref, str) or not ref.startswith("#/"):
            return node
        current: Any = schema
        for token in ref[2:].split("/"):
            current = current.get(token, {}) if isinstance(current, dict) else {}
        return current if isinstance(current, dict) else node

    def walk(node: dict[str, Any], prefix: str, required: bool, visited: frozenset[str]) -> None:
        ref = node.get("$ref")
        if isinstance(ref, str) and ref in visited:
            fields.append((prefix, node, required))
            return
        resolved = resolve(node)
        visited = visited | ({ref} if isinstance(ref, str) else set())
        node = {**resolved, **{k: v for k, v in node.items() if k != "$ref"}}
        fields.append((prefix, node, required))
        for branch_key in ("allOf", "oneOf", "anyOf"):
            for index, branch in enumerate(node.get(branch_key, [])):
                branch_name = branch.get("title") or f"({branch_key} {index + 1})"
                branch_prefix = f"{prefix}.{branch_name}" if prefix else branch_name
                walk(branch, branch_prefix, required, frozenset(visited))
        req = set(node.get("required", []))
        for key, child in node.get("properties", {}).items():
            walk(child, f"{prefix}.{key}" if prefix else key, key in req, frozenset(visited))
        if isinstance(node.get("items"), dict):
            walk(node["items"], f"{prefix}[]", False, frozenset(visited))

    if schema.get("properties") or any(key in schema for key in ("allOf", "oneOf", "anyOf", "items")):
        for key, child in schema.get("properties", {}).items():
            walk(child, key, key in set(schema.get("required", [])), frozenset())
        for branch_key in ("allOf", "oneOf", "anyOf"):
            for index, branch in enumerate(schema.get(branch_key, [])):
                branch_name = branch.get("title") or f"$ ({branch_key} {index + 1})"
                walk(branch, branch_name, True, frozenset())
        if isinstance(schema.get("items"), dict):
            walk(schema["items"], "$[]", False, frozenset())
    else:
        walk(schema, "$", True, frozenset())
    return fields


def observed_fields(root: Path, documents: str) -> list[tuple[str, str]]:
    paths = [part.strip() for part in documents.split(",")]
    result = []
    for item in paths:
        if "*" in item or item.startswith("!"):
            continue
        path = root / item
        if not path.is_file() or path.suffix != ".json":
            continue
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(value, dict):
            for key, child in value.items():
                result.append((f"{path.name}.{key}", type(child).__name__))
    return result


def contract_caption(contract_id: str) -> str:
    descriptions = {
        "case-index": "registered cases and their manifest references",
        "case-manifest": "case identity, scenario assumptions, provenance, artifact references and result summaries",
        "schedule-trace": "case-level methods, measured outcomes, feasibility status, runtime and replay data",
        "frontier-release": "frozen model identity, evaluation partitions, per-case outcomes and trace provenance",
        "learned-model": "model inputs, normalization, architecture, outputs and inference metadata",
        "learned-study": "training, validation, parity, failure-mode and timing evidence documents",
        "readiness": "catalog freshness, contract availability, provenance and missing-data status",
    }
    detail = descriptions.get(contract_id, "fields and their declared data constraints")
    return (
        f"Fields, types, requiredness and schema constraints for {contract_id}, covering {detail} "
        "in the PhaseFlow pipeline."
    )


def build(root: Path) -> None:
    catalog = read_catalog(root / "docs/contracts/catalog.md")
    lock = json.loads((root / "docs/contracts/versions.lock.json").read_text(encoding="utf-8"))
    rows = [
        r"\begingroup\small\setlength{\tabcolsep}{3pt}",
        r"\subsection{Field-level contract reference}",
        r"\label{sec:data-contract-fields}",
        "The tables below are generated from the catalog, locked versions, and JSON Schemas. Producer, consumer, and missing-data behavior reproduce the catalog entries. The field rows report JSON types, required status, declared structural constraints, and the physical-unit convention where it is encoded. Internal display-classification metadata are omitted from these reader-facing tables; the versioned JSON Schemas retain the exact serialized contract. For fields whose physical unit depends on a case, the table says so rather than assigning a unit not present in the schema.",
    ]
    for contract_id, catalog_row in catalog.items():
        version = lock[contract_id]["version"]
        owner, schema_rel, documents = catalog_row[2], catalog_row[3], catalog_row[5]
        missing = catalog_row[8]
        rows.extend([
            rf"Table~\ref{{tab:contract-{tex(contract_id)}}} lists the versioned fields and structural constraints for {tex(contract_id)}; "
            "the table also records observed fields where the shared schema intentionally leaves document detail open.",
            r"\begin{longtable}{>{\raggedright\arraybackslash}p{0.23\textwidth}>{\raggedright\arraybackslash}p{0.09\textwidth}>{\raggedright\arraybackslash}p{0.07\textwidth}>{\raggedright\arraybackslash}p{0.19\textwidth}>{\raggedright\arraybackslash}p{0.29\textwidth}}",
            rf"\caption{{{tex(contract_caption(contract_id))} Schema identifier {tex(version)}.}}\label{{tab:contract-{tex(contract_id)}}}\\",
            r"\toprule Field & Type & Req. & Unit/domain & Constraints or meaning \\",
            r"\midrule\endfirsthead",
            r"\toprule Field & Type & Req. & Unit/domain & Constraints or meaning \\",
            r"\midrule\endhead",
        ])
        if schema_rel == "-":
            fields = []
        else:
            schema = json.loads((root / schema_rel).read_text(encoding="utf-8"))
            fields = schema_fields(schema)
        if fields and len(fields) == 1 and fields[0][0] == "$" and not fields[0][1].get("properties"):
            fields = []
        if fields:
            for path, node, required in fields:
                if path.endswith(".rung"):
                    continue
                field = path
                row = (
                    rf"{field_path_tex(field)} & {tex(type_name(node))} & {'yes' if required else 'no'} & "
                    rf"{tex(unit_hint(path, node))} & {constraints_tex(node)} \\")
                row += contract_identifier_voice_marker(field)
                # This literal machine status value is not manuscript prose.
                literal_value = node.get("const")
                if (path.endswith(".honesty") or
                        isinstance(literal_value, str) and "committed receipt" in literal_value.lower()):
                    row += " % voice-ok: literal machine status value"
                rows.append(row)
        else:
            rows.append(r"No property-level schema is declared; see observed study document fields below. & object & - & mixed & The shared schema enforces only the outer object shape. \\")
            for path, kind in observed_fields(root, documents):
                row = rf"{field_path_tex(path)} & {tex(kind)} & - & source-defined & Observed top-level field; shape is not constrained by the shared schema. \\"
                if path.endswith(".honesty"):
                    row += " % voice-ok: literal source field name"
                rows.append(row)
        metadata_line = (
            rf"\textbf{{Schema:}} \path{{{schema_rel}}}; contract identifier {tex(version)}. "
            rf"\textbf{{Documents:}} \path{{{documents}}}. \textbf{{Producer check:}} \path{{{catalog_row[6]}}}. "
            rf"\textbf{{Consumer check:}} \path{{{catalog_row[7]}}}. \textbf{{Missing-data behavior:}} {tex(missing)}."
        )
        if "receipt" in metadata_line.lower():
            metadata_line += " % voice-ok: literal artifact path from the contract catalog"
        rows.extend([
            r"\bottomrule\end{longtable}",
            rf"\noindent\textbf{{Implementation:}} \path{{{owner}}}.\par",
            rf"\noindent\textbf{{Data provider:}} \path{{{catalog_row[9]}}}.\par",
            metadata_line,
        ])
    rows.append(r"\endgroup")
    target = root / "manuscripts/_shared/generated/contract-reference.tex"
    target.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {target.relative_to(root)} for {len(catalog)} contracts.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    build(parser.parse_args().root.resolve())
