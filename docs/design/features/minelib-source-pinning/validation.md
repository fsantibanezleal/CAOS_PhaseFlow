# Adversarial validation: MineLib source pinning and cache integrity

The requirements in this record are exercised through mutations and failure inputs; the tests never schedule a case or contact a network service. The data and artifact validators remain separate gates.

| requirement | adversarial check | gate |
|---|---|---|
| MLP-001 | Remove the immutable commit shape or one expected file digest from the registry: the source-registry assertion fails. | `tests/test_fetch_minelib.py::test_adversarial_source_registry_uses_immutable_commits_and_digests` |
| MLP-002 | Plant corrupted bytes in a cache entry and make any network request fail the test: fetch must refuse with expected and observed hashes without touching the cached bytes. | `tests/test_fetch_minelib.py::test_adversarial_fetch_refuses_corrupt_cached_file_without_network` |
| MLP-003 | Return valid bytes and then wrong bytes from a mocked pinned URL: the valid file is installed; the mismatch is refused and leaves neither a destination nor a temporary file. | `tests/test_fetch_minelib.py::test_adversarial_download_is_pinned_and_verified`; `tests/test_fetch_minelib.py::test_adversarial_download_digest_mismatch_leaves_no_file` |
| MLP-004 | Give the root or an input path that resolves inside the checkout: the fetcher must reject it before creating a cache directory or file. | `tests/test_fetch_minelib.py::test_adversarial_cache_paths_must_resolve_external` |

## Input identity evidence

On 2026-12-12, `scripts/fetch_minelib.py` fetched `newman1` into the external academic-download cache at `D:\_Training\CAOS_PhaseFlow\minelib`. The three case inputs were parsed with the installed `oreblocks` reader and compared to the immutable upstream commits. This did not call a scheduler, recompute a result, or touch the sealed frontier evaluation.

- `newman1`: 1,060 blocks, 3,922 precedence arcs, five files; commit `ampl/colab.ampl.com@a1a1ce5b234cbf470c8c8e098a114eb99247d304`; every digest matched.
- `zuck_small`: 9,400 blocks, 145,640 arcs, three files; commit `qarth/whattle@0ea3009c2f8610a887d52f4098ca4f16534631e9`; every digest matched.
- `kd`: 14,153 blocks, 219,778 arcs, three files; same whattle commit; every digest matched.

## Execution record

- `.venv/Scripts/python.exe -m pytest tests/test_fetch_minelib.py tests/test_pipeline.py -q`: passed, 23 tests.
- `.venv/Scripts/ruff.exe check scripts/fetch_minelib.py tests/test_fetch_minelib.py`: passed.
- `CAOS_DATA_ROOT=D:\_Training\CAOS_PhaseFlow .venv/Scripts/python.exe scripts/fetch_minelib.py --all`: verified all 11 cached files at pinned revisions with no network request or schedule bake.
- `.venv/Scripts/python.exe scripts/check_artifacts.py`: passed, 13 cases, schemas and controls consistent; no raw MineLib data entered Git.
- `scripts/check_documents.py`: passed, 37 documents valid (two ONNX files are outside JSON validation by design).
- `scripts/check_sdd.py`: passed, SDD complete, 81 live requirements with real gates.
- `scripts/check_doc_paths.py`: passed, every named path exists.
- The first exact-head CI run, `49007574487` on `c7dcdb4`, correctly failed on em dashes in this validation file and the obsolete MLP-004 test name. Both documentation defects are fixed in the follow-up; the relevant local content and SDD guards now pass.
- Complete CI on the PR head and independent PR review remain required before merge.
