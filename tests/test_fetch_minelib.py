from __future__ import annotations

import hashlib
import io
import re
from pathlib import Path

import pytest

from scripts import fetch_minelib


class Response(io.BytesIO):
    def __enter__(self) -> Response:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()


def source_for(payload: bytes) -> fetch_minelib.Source:
    return fetch_minelib.Source(
        base_url="https://example.invalid",
        revision="0123456789abcdef0123456789abcdef01234567",
        repository_path="mirror/minelib",
        sha256={"blocks": hashlib.sha256(payload).hexdigest()},
    )


def test_adversarial_source_registry_uses_immutable_commits_and_digests() -> None:
    assert set(fetch_minelib.SOURCES) == {"newman1", "zuck_small", "kd"}
    for source in fetch_minelib.SOURCES.values():
        assert re.fullmatch(r"[0-9a-f]{40}", source.revision)
        assert source.sha256
        assert all(re.fullmatch(r"[0-9a-f]{64}", digest) for digest in source.sha256.values())


def test_adversarial_download_is_pinned_and_verified(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    payload = b"block data\n"
    source = source_for(payload)
    monkeypatch.setitem(fetch_minelib.SOURCES, "fixture", source)
    monkeypatch.setattr(fetch_minelib, "cache_root", lambda: tmp_path)
    requests: list[tuple[str, int]] = []

    def open_url(url: str, timeout: int) -> Response:
        requests.append((url, timeout))
        return Response(payload)

    monkeypatch.setattr(fetch_minelib.urllib.request, "urlopen", open_url)

    assert fetch_minelib.fetch("fixture") == 0

    assert requests == [(
        "https://example.invalid/0123456789abcdef0123456789abcdef01234567/mirror/minelib/fixture/fixture.blocks",
        180,
    )]
    assert (tmp_path / "fixture" / "fixture.blocks").read_bytes() == payload
    assert not list((tmp_path / "fixture").glob("*.download"))


def test_adversarial_fetch_refuses_corrupt_cached_file_without_network(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = source_for(b"expected\n")
    monkeypatch.setitem(fetch_minelib.SOURCES, "fixture", source)
    monkeypatch.setattr(fetch_minelib, "cache_root", lambda: tmp_path)
    out = tmp_path / "fixture"
    out.mkdir()
    cached = out / "fixture.blocks"
    cached.write_bytes(b"corrupt\n")

    def unexpected_network(*_args: object, **_kwargs: object) -> None:
        pytest.fail("a corrupt cache must fail closed instead of being silently reused")

    monkeypatch.setattr(fetch_minelib.urllib.request, "urlopen", unexpected_network)

    with pytest.raises(ValueError, match="SHA-256 mismatch for fixture.blocks"):
        fetch_minelib.fetch("fixture")
    assert cached.read_bytes() == b"corrupt\n"


def test_adversarial_download_digest_mismatch_leaves_no_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = source_for(b"expected\n")
    monkeypatch.setitem(fetch_minelib.SOURCES, "fixture", source)
    monkeypatch.setattr(fetch_minelib, "cache_root", lambda: tmp_path)
    monkeypatch.setattr(fetch_minelib.urllib.request, "urlopen", lambda *_args, **_kwargs: Response(b"wrong\n"))

    with pytest.raises(ValueError, match="SHA-256 mismatch for .fixture.blocks."):
        fetch_minelib.fetch("fixture")

    out = tmp_path / "fixture"
    assert not (out / "fixture.blocks").exists()
    assert not list(out.iterdir())


def test_adversarial_cache_paths_must_resolve_external(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("CAOS_DATA_ROOT", str(fetch_minelib.ROOT / "raw"))

    with pytest.raises(SystemExit, match="must resolve outside the product repository"):
        fetch_minelib.cache_root()
    with pytest.raises(SystemExit, match="must resolve outside the product repository"):
        fetch_minelib.external_path(fetch_minelib.ROOT / "raw" / "newman1")
    assert fetch_minelib.external_path(tmp_path / "minelib" / "newman1").is_relative_to(tmp_path)
