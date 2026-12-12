#!/usr/bin/env python3
"""Fetch a MineLib instance into the local, git-ignored cache.

MineLib (Espinoza, Goycoolea, Moreno and Newman, Annals of Operations Research 206(1):93-114, 2013,
doi:10.1007/s10479-012-1258-3) grants an ACADEMIC DOWNLOAD. It does not grant redistribution, so:

- instances land under ``$CAOS_DATA_ROOT/minelib/`` (the machine's external data folder);
  ``PHASEFLOW_DATA_DIR`` remains an explicit compatibility alias;
- only AGGREGATE results for a MineLib case are ever committed, never per-block data;
- this script downloads, it does not vendor.

The canonical site (mansci-web.uai.cl/minelib) has an expired TLS certificate and sits behind a web
application firewall that rejects programmatic clients, measured 2026-08-06. The mirrors below are
public GitHub repositories pinned to immutable commits, with an expected SHA-256 digest for every
file. Exactly one instance, ``newman1``, is mirrored WITH its ``.cpit`` and ``.pcpsp`` scheduling
model files; the others are ultimate-pit data only, which is why PhaseFlow declares a scenario for
them and says so on screen. A cached file is reused only after its digest is verified; a corrupt cache
or unexpected download is rejected.

    python scripts/fetch_minelib.py newman1
    python scripts/fetch_minelib.py --all
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def external_path(path: Path) -> Path:
    resolved = path.expanduser().resolve()
    if resolved.is_relative_to(ROOT):
        raise SystemExit("CAOS_DATA_ROOT/PHASEFLOW_DATA_DIR must resolve outside the product repository.")
    return resolved


def cache_root() -> Path:
    configured = os.environ.get("CAOS_DATA_ROOT") or os.environ.get("PHASEFLOW_DATA_DIR")
    if not configured:
        raise SystemExit("Set CAOS_DATA_ROOT to an external data directory before fetching MineLib inputs.")
    return external_path(Path(configured)) / "minelib"


@dataclass(frozen=True)
class Source:
    """Immutable upstream revision and expected digests for one MineLib instance."""

    base_url: str
    revision: str
    repository_path: str
    sha256: dict[str, str]


SOURCES: dict[str, Source] = {
    "newman1": Source(
        base_url="https://raw.githubusercontent.com/ampl/colab.ampl.com",
        revision="a1a1ce5b234cbf470c8c8e098a114eb99247d304",
        repository_path="authors/eduardosalaz/minelib/data",
        sha256={
            "blocks": "e00e193d0bf4f4ec8de4f14ee0fd95e64bd9d894788cbf594606d16c7b471555",
            "prec": "5a2aaa53b8c7843de643ab0f1280b524b047f86aa7c907eae657909116f05942",
            "upit": "ba49aee15b8869b05dd46adc9ec266a0161a186e5bcb4e2951b6c5833bd3fe86",
            "cpit": "b1f08549bf32b3081bb667b1fc0483da95c905a777dd9f7a30cacb5ecf699675",
            "pcpsp": "0c62b5f5d68c6fcfca51c91010d871547f57aa48d00eab026d9da1305641f68c",
        },
    ),
    "zuck_small": Source(
        base_url="https://raw.githubusercontent.com/qarth/whattle",
        revision="0ea3009c2f8610a887d52f4098ca4f16534631e9",
        repository_path="test/minelib",
        sha256={
            "blocks": "6bdd0ca1051a05eaec21090890f8a143ce9d6bc56580fd82682b8d45e1d70f45",
            "prec": "82e64ad53e430807684352b47b7df88f854ff77d79ed9c9d4214c37e212293c9",
            "upit": "9050487bbda7af4d5650e5ccb8ce7ab4008f2af9834a160360e392fce75b8067",
        },
    ),
    "kd": Source(
        base_url="https://raw.githubusercontent.com/qarth/whattle",
        revision="0ea3009c2f8610a887d52f4098ca4f16534631e9",
        repository_path="test/minelib",
        sha256={
            "blocks": "1704987f32de265bb640078cc1e808164326a033fa6341613b93e7acd689f822",
            "prec": "c0b2a0bddb82dbaebbc9e61af777c53749ce932d6d14ef6e91d4229337a4ad13",
            "upit": "bb6ff82f39b0a1c0231d9b21acef82d15798dd818a8b455ede2f62b0647ab19c",
        },
    ),
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_file(path: Path, expected: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError(f"invalid expected SHA-256 for {path.name}")
    actual = sha256_file(path)
    if actual != expected:
        raise ValueError(f"SHA-256 mismatch for {path.name}: expected {expected}, got {actual}")


def fetch(instance: str) -> int:
    if instance not in SOURCES:
        print(f"unknown instance {instance!r}; known: {sorted(SOURCES)}", file=sys.stderr)
        return 2
    source = SOURCES[instance]
    out = external_path(cache_root() / instance)
    out.mkdir(parents=True, exist_ok=True)
    print(f"  source revision {source.revision}")
    for ext, expected_sha256 in source.sha256.items():
        url = f"{source.base_url}/{source.revision}/{source.repository_path}/{instance}/{instance}.{ext}"
        dest = external_path(out / f"{instance}.{ext}")
        if dest.exists():
            verify_file(dest, expected_sha256)
            print(f"  have verified {dest.name} ({dest.stat().st_size:,} bytes)")
            continue
        print(f"  get  {url}")
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(prefix=f".{dest.name}.", suffix=".download", dir=out, delete=False) as staged:
                temporary = Path(staged.name)
                with urllib.request.urlopen(url, timeout=180) as response:  # noqa: S310 (immutable HTTPS source)
                    staged.write(response.read())
            verify_file(temporary, expected_sha256)
            temporary.replace(dest)
            print(f"       -> {dest} ({dest.stat().st_size:,} bytes; SHA-256 verified)")
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="fetch_minelib")
    ap.add_argument("instance", nargs="?", help="newman1 | zuck_small | kd")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    if args.all:
        rc = 0
        for name in SOURCES:
            print(f"{name}:")
            rc |= fetch(name)
        return rc
    if not args.instance:
        ap.error("give an instance or --all")
    print(f"{args.instance}:")
    return fetch(args.instance)


if __name__ == "__main__":
    raise SystemExit(main())
