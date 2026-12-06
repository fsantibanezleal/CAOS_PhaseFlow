# Frontier release-provenance audit 06

**Status:** read-only reconciliation of committed 0.12.000 records. This audit does not open the consumed synthetic test, regenerate product cases, replay a checkpoint, or rerun a solver.

## Historical receipt boundary

The 2026-11-12 outcome note declared an amended product-case receipt digest of `d023db6d67823ee189e944b16d0b9ed0e0aaba302d6754a127beb3ac91916bb2`. An independent audit recovered the exact 0.11 baseline index blob (`65ce7c32df68a31e4dd0236c9bec2555379aa90d`) and confirmed that its CRLF bytes match the baseline SHA recorded by the study. The amended receipt itself was not recovered; neither its exact creation timestamp nor two historical per-case trace digests were found. The declared amended-receipt hash is therefore unauthenticated. No part of this audit treats the missing file as restored.

## Current 0.12 record reconciliation

The repository contains a separate frozen 0.12.000 release receipt and all thirteen version-consistent case traces. `scripts/reconcile_frontier_summary_with_traces.py` checks their hashes against the receipt and checks the saved notebook summary against those traces. It requires matching case identities across the summary, receipt, and case index; it separately compares status and failure reason between summary and receipt, verifies scored trace hashes and identities, and compares the saved assignment counts and objective/bound/gap/runtime values. The current result covers eleven scored partial schedules, two failed inputs, and 110 paired method rows. Numeric comparisons allow only the precision already rounded into the traces. The check reads committed records only; it does not reevaluate any outcome.

The generated audit is `data/derived/frontier-summary-reconciliation.json`. It records the input hashes, each case trace hash, the count of reconciled rows, and the explicit `authenticated: false` historical-receipt status. CI regenerates the expected report in memory and fails if the committed report drifts. This record establishes consistency of the current 0.12.000 summary with the current traces, not the provenance or timestamp of the missing historical amendment.

## Release boundary

The current trace-backed results can be reported with this limitation stated plainly. Do not claim that the `d023...` file or its earlier external candidate was independently verified. The method's low coverage, two unsupported product cases, and four unmeasured component ablations remain part of the result. DOI-bearing manuscripts, final publication review, and deployment verification are separate remaining gates.
