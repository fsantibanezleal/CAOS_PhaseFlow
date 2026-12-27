# Frontier ablation protocol amendment 07: evaluation source lineage

**Status:** pre-evaluation provenance correction. It changes neither the frozen split nor the training method, outcomes, metrics, resource limits, pilot thresholds, or sealed-test acceptance criteria. The test partition remains unopened.

**Owner validation:** Felipe approved the pending PhaseFlow work on 2026-12-27. This amendment applies that approval to the active frozen v2 run and records the exact code-drift boundary before the pilot or test is read.

## 1. Why the source commits differ

The five-condition v2 training run is bound to source commit `f7454f6bb39ca1da078ded516f8032cec353be47`, protocol SHA-256 `7444447a419f7f820b3feb47e8a7ff200a40064e1f8d03d5c27d1692dc7f5aab`, and split SHA-256 `6911d361be9bde3088798e09dbbfae3ac95ec5313997517bac5f1679e9ebbd03`.

Before this amendment, current `develop` was `fa55ad703d1f1e15ef9da2e074a17d54a2104969`. The intervening commits changed only the changelog, SDD technology metadata, the method source review, and the frontend package files. A Git tree comparison confirmed that each frozen scientific input below is byte-identical between the training commit and that evaluation head. The original pilot runner incorrectly required the entire product repository commit to match the training commit, so these unrelated release and documentation updates would have rejected a valid run.

## 2. Fail-closed source reconciliation

The evaluation runner now records separate immutable training and evaluation commits. Before loading checkpoints, it requires the training commit to be an ancestor of the clean merged `develop` evaluation commit and verifies that every frozen scientific path below has identical Git content at both commits:

- the ablation conditions, protocol validator, paired statistics, graph generator, feature contract, policy, PPO trainer, runtime monitor, and split validator under `data-pipeline/pipeline/model/`;
- `data/derived/manifests/index.json` and `docs/design/features/learned-frontier/ablation-protocol-proposal-01.md`;
- `requirements-frontier-training.txt`;
- `scripts/build_frontier_ablation_manifest.py`, `scripts/evaluate_frontier_policy.py`, `scripts/train_frontier_ablations.py`, and `scripts/train_frontier_policy.py`.

Any changed protected path, missing ancestry, malformed training SHA, incomplete receipt, mismatched protocol or split, or changed checkpoint receipt fails before any pilot row is processed. The runner, pilot, and one-shot test summary retain both source commits. The pilot and sealed-test identity bind the evaluator, source-guard, statistics, and policy-engine file digests; resuming under different evaluation bytes is refused.

The evaluation runner's source change is limited to source-lineage validation and the explicit two-commit receipt fields. It does not change graph generation, model inference, action selection, comparator implementation, row order, seed allocation, resource ceilings, runtime projection, inferential procedure, or outcome fields. The quality-blind pilot remains outcome-free. The test opens only after the existing pilot wall-clock and RSS projection gates pass.

## 3. Validation and limits

The exact scientific-path comparison was run from training commit `f7454f6bb39ca1da078ded516f8032cec353be47` to the merged evaluation base `fa55ad703d1f1e15ef9da2e074a17d54a2104969` and reported no changed protected files. Adversarial tests require acceptance of unrelated release changes and rejection of a modified frozen policy file. A direct local check exercises the real training-to-current-commit comparison.

This amendment authenticates source continuity for the currently observed run; it does not establish policy quality or authorize describing the method as competitive. The pilot and sealed test are still pending. Failed, partial, invalid, unavailable, and negative outcomes remain in the predeclared results.
