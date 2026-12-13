# PhaseFlow contract catalog

This catalog names the committed data boundaries between the Python bake, the replay bundle, and the browser. The
schemas are versioned independently from the application. A breaking shape change increments a major version; an
optional field increments a minor version; a description-only change increments a patch version. The digest lock is
checked by `scripts/check_contract_versions.py`; `scripts/check_contracts.py` validates every committed document
against its row's schema. The readiness snapshot is recomputed from these rows and the files on disk.

## Contracts

| id | version | owner | schema file | example | documents | producer test | consumer test | missing-data behavior | provider | model io | swap test | status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| case-index | 1.0.0 | `data-pipeline/pipeline/core/manifest.py` | docs/contracts/schemas/index.schema.json | - | `data/derived/manifests/index.json` | `tests/contracts/test_contract_schemas.py::test_every_catalogued_document_matches_its_schema` | `frontend/test/contract.test.ts` | missing: release gates fail before deployment; stale: the index engine version differs from `VERSION` | simulator:`data-pipeline/pipeline` | - | - | real |
| case-manifest | 1.1.0 | `data-pipeline/pipeline/core/manifest.py` | docs/contracts/schemas/manifest.schema.json | - | `data/derived/manifests/*.json, !data/derived/manifests/index.json` | `tests/contracts/test_contract_schemas.py::test_every_catalogued_document_matches_its_schema` | `frontend/test/contract.test.ts` | missing: the release gate reports the missing manifest and blocks promotion | simulator:`data-pipeline/pipeline` | - | - | real |
| schedule-trace | 1.5.0 | `data-pipeline/pipeline/core/trace.py` | docs/contracts/schemas/trace.schema.json | - | `data/derived/*/trace.json` | `tests/contracts/test_contract_schemas.py::test_every_catalogued_document_matches_its_schema` | `frontend/test/contract.test.ts` | missing: the release gate reports the missing trace and blocks promotion; unavailable solver node counts are null, never negative sentinels; frontier-policy outcomes carry their source and checkpoint receipt | simulator:`data-pipeline/pipeline` | - | - | real |
| frontier-release | 3.0.0 | `scripts/build_frontier_release_candidate.py` | docs/contracts/schemas/frontier-release.schema.json | - | `data/derived/frontier-release-receipt.json` | `tests/test_build_frontier_release_candidate.py` | `scripts/check_frontier_release.py` | missing or mixed source/case/checkpoint/split/partial coverage: the 0.12 release gate fails before promotion | simulator:`scripts/build_frontier_release_candidate.py` | - | case index, source commit, distinct frozen training and synthetic-test split hashes, five ordered checkpoint hashes, trace hashes and explicit partial-schedule coverage; weights and licensed block schedules are not redistributed | real |
| frontier-summary-reconciliation | 2.0.0 | `scripts/reconcile_frontier_summary_with_traces.py` | docs/contracts/schemas/frontier-summary-reconciliation.schema.json | - | `data/derived/frontier-summary-reconciliation.json` | `scripts/reconcile_frontier_summary_with_traces.py` | `scripts/run_notebooks.py` | missing or mismatched summary, release receipt, case index, trace, assignment, metric, or paired row: the reconciliation fails closed | simulator:`scripts/reconcile_frontier_summary_with_traces.py` | - | frozen summary hash, receipt and case-index identity, one trace digest per scored case, explicit unauthenticated historical-receipt status, and paired-row counts | real |
| expected-time-ablation | 1.0.0 | `scripts/run_expected_time_ablations.py` and `scripts/render_expected_time_ablations.py` | docs/contracts/schemas/expected-time-ablation.schema.json | - | `manuscripts/bs1-expected-time-policy/supplement/expected-time-ablations.json` | `scripts/render_expected_time_ablations.py` | `tests/contracts/test_contract_schemas.py::test_every_catalogued_document_matches_its_schema` | missing: the case-level ablation results and their published summary cannot be verified; the expected-time manuscript is not publication-ready | baseline:`manuscripts/bs1-expected-time-policy/supplement` | Per-case learned-to-exact-ExTS discounted NPV ratio; dimensionless; synthetic deposit-disjoint study only | raw-record SHA-256, six frozen holdout seeds, four archetypes, 432 unique cases, nine candidate ratios per case, and source/cache digests; contains no MineLib data or weights | real |
| learned-model | 1.0.0 | `data-pipeline/pipeline/model/learned.py` | docs/contracts/schemas/learned-model.schema.json | - | `models/expected-time.json, models/bound.json, models/expected-time.onnx, models/bound.onnx` | `tests/contracts/test_contract_schemas.py::test_every_catalogued_document_matches_its_schema` | `frontend/test/contract.test.ts` | missing: learned parity and model checks fail; the exact lane remains authoritative | baseline:`models` | ONNX inputs are normalized case features; outputs are bounded estimates; JSON reports retain training provenance | - | real |
| learned-study | 2.0.1 | `scripts/train_learned.py` and evaluation scripts | docs/contracts/schemas/learned-study.schema.json | - | `models/training-report.json, models/guard-validation.json, models/learned-failure-modes.json, models/surrogate-parity.json, models/learned-preview-timing.json` | `tests/contracts/test_contract_schemas.py::test_every_catalogued_document_matches_its_schema` | `frontend/test/contract.test.ts` | missing: release evidence gate reports absent study evidence and blocks promotion; malformed nested types or missing required fields fail contract validation | baseline:`models` | - | - | real |
| readiness | 1.0.0 | `data-pipeline/pipeline/core/readiness.py` | docs/contracts/schemas/readiness.schema.json | - | `data/derived/readiness.json` | `tests/contracts/test_readiness.py::test_committed_snapshot_is_reproducible` | `scripts/check_readiness.py` | missing or stale: the release gate fails | simulator:`data-pipeline/pipeline` | - | - | real |

No API contract is listed: [`app/`](../../app/) is a reserved, dormant boundary. PhaseFlow serves committed documents
from a static site.

## History

| contract | version | date | change | kind |
|---|---|---|---|---|
| case-index | 1.0.0 | 2026-10-28 | Versioned case inventory and its engine-version freshness boundary | initial |
| case-manifest | 1.0.0 | 2026-10-28 | Versioned per-case provenance, metrics, controls, and lane evidence | initial |
| case-manifest | 1.1.0 | 2026-11-11 | Declare all produced manifest fields for generated TypeScript contract types | minor |
| schedule-trace | 1.0.0 | 2026-10-28 | Versioned replay payload for schedules and their audited results | initial |
| schedule-trace | 1.1.0 | 2026-10-30 | Add auditable local-search solver budgets and neighborhood proof receipts | minor |
| schedule-trace | 1.2.0 | 2026-10-30 | Add per-realisation re-planning solver receipts | minor |
| schedule-trace | 1.3.0 | 2026-11-05 | Represent unavailable solver node counts as null instead of invalid negative sentinels | minor |
| schedule-trace | 1.4.0 | 2026-11-11 | Declare full learned-report and schedule evidence shapes for generated TypeScript contract types | minor |
| schedule-trace | 1.5.0 | 2026-11-12 | Declare source-bound frontier-policy status and checkpoint provenance in replay traces | minor |
| frontier-release | 1.0.0 | 2026-11-11 | Bind the frozen ensemble, all-case statuses and replay trace hashes | initial |
| frontier-release | 2.0.0 | 2026-11-11 | Require distinct training and independent synthetic-test split digests in the frozen release receipt | major |
| frontier-release | 3.0.0 | 2026-11-12 | Require both coverage measures for every partial schedule in the receipt | major |
| frontier-summary-reconciliation | 1.0.0 | 2026-12-06 | Add read-only trace-backed reconciliation of every current product-case summary row and paired baseline outcome | initial |
| frontier-summary-reconciliation | 2.0.0 | 2026-12-06 | Name the hashed inventory file as the case index; the previous schema mislabeled it as a case manifest | major |
| expected-time-ablation | 1.0.0 | 2026-12-12 | Publish the hash-bound 432-case synthetic ablation record and validate its split, candidates and summaries | initial |
| learned-model | 1.0.0 | 2026-10-28 | Versioned learned-model interchange and provenance reports | initial |
| learned-study | 1.0.0 | 2026-10-28 | Versioned training, validation, parity, and failure-mode evidence | initial |
| learned-study | 2.0.0 | 2026-12-12 | Require typed nested fields for each committed training, guard, failure-mode, parity, and timing evidence document | major |
| learned-study | 2.0.1 | 2026-12-12 | Name each evidence-document variant so generated field references identify their source file | patch |
| readiness | 1.0.0 | 2026-10-28 | Versioned per-row readiness snapshot for static deployment | initial |
