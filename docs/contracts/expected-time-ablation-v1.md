# Expected-time ablation contract v1

The contract covers `manuscripts/bs1-expected-time-policy/supplement/expected-time-ablations.json`, a frozen outcome record for the manuscript's synthetic deposit-disjoint ablation study.

## Scope

The record contains exactly 432 cases from six holdout deposit seeds, four synthetic archetypes, nine scenario configurations, and two grid sizes. Each case stores the learned-to-exact-ExTS discounted NPV ratio for the five-member ensemble, each of its five members, two feature-removal variants, and the half-training-seed variant. The `results` object contains the corresponding case and deposit-seed summaries and their bootstrap intervals.

The record does not contain block features, block values, MineLib rows, training caches, or fitted model weights. It allows readers to validate every published ablation row and reproduce the manuscript's summary table without replaying the model. It does not permit them to retrain the candidate or regenerate its predictions from inputs.

## Validation

`docs/contracts/schemas/expected-time-ablation.schema.json` constrains the split identities, candidate names, case count, per-case fields, hashes, summary shapes, and synthetic-only claim boundary. `scripts/render_expected_time_ablations.py` independently recomputes the displayed statistics from the 432 paired ratios and rejects missing or failed rows.

The record's producer was `scripts/run_expected_time_ablations.py`. Its training/selection caches and candidate checkpoints remain external. The renderer consumes the committed supplement directly and writes the LaTeX summary to a caller-selected output path.

## Redistribution

All rows in this supplement are generated synthetic results. No source mine block data or licensed MineLib data is included. The supplement is released under CC BY 4.0; product software remains under the repository's MIT license.
