# Expected-time ablation supplement

`expected-time-ablations.json` is the hash-identified case-level output of the synthetic, deposit-disjoint expected-time ablation study reported in the manuscript.

- SHA-256: `cf125ca31269ba950e4bd19a373b3c889f5e7c4c2b6ac0f5bc8086690090bf19`
- Scope: 432 paired cases, six held-out synthetic deposit seeds, four generator archetypes, nine scenarios, and two grid sizes.
- Each case records the learned-to-exact-ExTS NPV ratio for the nine candidates in the manuscript table. The aggregate seed summaries and provenance hashes are included for independent validation.
- The record contains no MineLib observations, source block data, training rows, or model weights. Its `claim_boundary` field makes this scope explicit.
- The JSON is licensed CC BY 4.0 as a research-data supplement. The source code remains under the repository's MIT license.

The complete record validates against `docs/contracts/schemas/expected-time-ablation.schema.json`. To regenerate the LaTeX table without rerunning model fitting, use the pinned PhaseFlow interpreter:

```powershell
.\.venv-pipeline\Scripts\python.exe scripts\render_expected_time_ablations.py `
  --record manuscripts\bs1-expected-time-policy\supplement\expected-time-ablations.json `
  --output D:\phaseflow-output\expected-time-ablations.tex
```

This validates the fixed case and candidate inventories, recomputes the published summaries from the included case ratios, and writes the table to the requested output path. Recreating predictions from training caches and weights is a separate computation; those large inputs remain external and are not required to verify the committed table.
