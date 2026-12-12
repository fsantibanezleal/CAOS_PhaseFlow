# Requirements: MineLib source pinning and cache integrity

## User need and research evidence

A reproducible PhaseFlow bake must read identical MineLib bytes after public mirror branches change. The current `scripts/fetch_minelib.py` used moving `master` URLs and reused existing cache entries without checking them. On 2026-12-12, the external academic-download cache was compared to immutable commits in both mirrors; all 11 source files matched. The installed `oreblocks` reader parsed 1,060, 9,400 and 14,153 blocks with 3,922, 145,640 and 219,778 immediate precedence arcs. The external files remain academic-download material and are not committed.

## Requirements

| ID | Requirement | Gate |
|---|---|---|
| MLP-001 | THE source registry SHALL bind every supported MineLib file to an immutable 40-character upstream commit, repository-relative path and declared 64-character digest. | `tests/test_fetch_minelib.py::test_adversarial_source_registry_uses_immutable_commits_and_digests` |
| MLP-002 | THE fetcher SHALL verify each existing cache file before reuse and SHALL stop with expected and observed digests when they differ. | `tests/test_fetch_minelib.py::test_adversarial_fetch_refuses_corrupt_cached_file_without_network` |
| MLP-003 | THE fetcher SHALL stage each download under the external cache, verify its digest, move it into place only on success, and remove its staged file on any failure. | `tests/test_fetch_minelib.py::test_adversarial_download_is_pinned_and_verified`; `tests/test_fetch_minelib.py::test_adversarial_download_digest_mismatch_leaves_no_file` |
| MLP-004 | THE fetcher SHALL refuse any data root inside the product repository so that raw MineLib input files cannot enter the product tree through this command. | `tests/test_fetch_minelib.py::test_adversarial_cache_root_refuses_product_repository` |

## Alternatives and implementation decision

Leaving the mirror branch floating would allow a future mirror change to alter case inputs without changing PhaseFlow code. Pinning only a commit makes the source tree stable but does not detect local file corruption. The chosen design pins each commit and checks every file's checksum both after download and before reusing the external cache.

The implementation uses Python standard-library `hashlib`, `tempfile`, and `urllib`; hashing streams 1 MiB chunks to bound memory. Network access is not part of unit tests. This ingestion change does not alter the scheduling method, data schema, or deployment runtime and needs no new dependency, GPU, native kernel, or browser path. A future data refresh requires review of the source change and corresponding digest update.
