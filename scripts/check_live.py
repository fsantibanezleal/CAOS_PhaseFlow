#!/usr/bin/env python3
"""T9: after a deploy, the live site is this build (failure classes 2, 13, 21).

Checks the deployed origin, retrying for a bounded time while the host's cache catches up:
  - build.json names the expected commit (the site serves the build that was pushed, not an older one);
  - every standard route answers 200 with HTML, with and without its trailing slash;
  - a file that does not exist answers 404 (no fallback that would hide a missing artifact);
  - the artifact index answers JSON.
Stdlib only. Usage: python scripts/check_live.py --url https://<site>/ --sha <commit> [--tries 20 --wait 15]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROUTES = ("", "introduction", "app", "methodology", "implementation", "experiments", "benchmark")
CASE_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def get(url: str) -> tuple[int, str, bytes]:
    req = urllib.request.Request(url, headers={"Cache-Control": "no-cache", "User-Agent": "caos-check-live"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("content-type", "") if e.headers else "", e.read() if e.fp else b""
    except urllib.error.URLError as e:
        return 0, str(e.reason), b""


def case_ids_from_index(body: bytes) -> list[str]:
    """Parse the public case catalog and reject absent, malformed or duplicate routes."""
    try:
        index = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("the case catalog is not valid JSON") from exc
    cases = index.get("cases") if isinstance(index, dict) else None
    if not isinstance(cases, list) or not cases:
        raise ValueError("the case catalog has no cases")
    ids = [case.get("case_id") if isinstance(case, dict) else None for case in cases]
    if any(not isinstance(case_id, str) or not CASE_ID.fullmatch(case_id) for case_id in ids):
        raise ValueError("the case catalog has a missing or invalid case_id")
    if len(set(ids)) != len(ids):
        raise ValueError("the case catalog contains duplicate case_id values")
    return ids


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--url", required=True)
    p.add_argument("--sha", required=True)
    p.add_argument("--tries", type=int, default=10)
    p.add_argument("--wait", type=float, default=5.0)
    a = p.parse_args()
    base = a.url if a.url.endswith("/") else a.url + "/"

    for attempt in range(1, a.tries + 1):
        status, _, body = get(f"{base}build.json?t={time.time():.0f}")
        sha = ""
        if status == 200:
            try:
                sha = json.loads(body).get("sha", "")
            except ValueError:
                sha = ""
        if sha == a.sha:
            break
        print(f"live: attempt {attempt}: build.json answered {status} with sha {sha[:12] or 'none'}; waiting")
        time.sleep(a.wait)
    else:
        print(f"live: the site never served build {a.sha[:12]} ({a.tries} attempts)")
        return 1

    errs: list[str] = []
    case_count = 0
    for route in ROUTES:
        forms = [route] if route == "" else [route, route + "/"]
        for form in forms:
            status, ctype, _ = get(base + form)
            if status != 200 or "text/html" not in ctype:
                errs.append(f"/{form} answered {status} {ctype}")
    status, _, _ = get(base + "__caos_live_missing__.json")
    if status != 404:
        errs.append(f"a missing file answered {status}, not 404")
    status, ctype, body = get(base + "data/manifests/index.json")
    if status != 200 or "json" not in ctype:
        errs.append(f"the artifact index answered {status} {ctype}")
    else:
        try:
            case_ids = case_ids_from_index(body)
        except ValueError as exc:
            errs.append(str(exc))
        else:
            case_count = len(case_ids)
            expected_index = Path(__file__).resolve().parents[1] / "data" / "derived" / "manifests" / "index.json"
            try:
                expected_ids = case_ids_from_index(expected_index.read_bytes())
            except (OSError, ValueError) as exc:
                errs.append(f"the committed case catalog is unavailable: {exc}")
            else:
                if case_ids != expected_ids:
                    errs.append("the live case IDs differ from the committed main-branch catalog")
            case_routes = [f"focus/{case_id}{suffix}" for case_id in case_ids for suffix in ("", "/")]
            with ThreadPoolExecutor(max_workers=8) as pool:
                responses = list(pool.map(lambda route: (route, get(base + route)), case_routes))
            for route, (status, route_type, _) in responses:
                if status != 200 or "text/html" not in route_type:
                    errs.append(f"case route /{route} answered {status} {route_type}")
    for e in errs:
        print(f"live: {e}")
    if not errs:
        print(f"live: OK, {base} serves build {a.sha[:12]}; every route answers, a missing file is a 404")
        print(f"live: {case_count} catalog cases match the committed manifest; every focus route answers 200")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
