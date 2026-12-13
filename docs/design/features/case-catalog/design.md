# Public case catalog: design

## Observed problem

The live root redirects to Introduction. Introduction currently leads with the executive narrative; its case evidence is
available only after a visitor opens App and discovers the case selector. The live `phaseflow.index/v1` has 13 entries,
but the default is synthetic. Three entries use real block-model data: one published MineLib case and two declared
scenarios. The other ten entries are synthetic deposits, controls and operating regimes. A visitor has no first-screen
way to see that distinction or follow a case directly into the workbench.

## Data and presentation

The catalog consumes `loadIndex()` and `loadManifest(case_id)` from the existing versioned artifact loader. The index
owns the bilingual title, role, category, lane and case identity. The manifest owns real/synthetic provenance, matching
category, block and period counts, scoreboard rows and `best`, which `best_comparable()` derives only from the declared
comparable result set. No case names, counts or result values are copied into a new hand-authored list. `lane=live` is
described as browser-ready inputs; `lane=replay` is described as committed offline results. The shared index/manifest
category distinguishes published benchmark records from declared scenarios. `scenario.declared` describes scenario
assumptions and does not determine publication status. A real-data case with a declared economic scenario is labelled
as a declared scenario, never as an as-published schedule.

The catalog appears on the Introduction page before its executive/technical tabs, with a concise evidence summary and
all case cards. Cards show a bilingual role, data class, publication/scenario status, block and period counts, result
availability and a direct route to the matching case. A small real/synthetic filter keeps the complete list discoverable
without changing the data. Published/declared and synthetic classes use text labels, not color alone. Any empty/loading/
error state remains explicit and the existing App link remains available.

## Boundaries

This is discovery and provenance UI. It does not increase the number of real cases, publish MineLib data, turn aggregate
replay into interactive geometry, or convert partial/failing scientific results into successes. The catalog uses the
current version-stamped public artifacts; the full 0.12.000 candidate remains unreleased until its separate research,
manuscript and deployment gates pass.

## Accessibility and responsive behavior

Use native links and buttons, a labelled filter group, a visible result count, heading hierarchy, live loading/error
announcements and shared shell theme tokens. Cards flow from three columns to two to one; long names and numbers may wrap
without horizontal page overflow. EN/ES content is selected by the shell's active language, independent of browser locale.

## Failure conditions

Refuse to show a synthetic case as real; a declared scenario as an as-published benchmark; a missing score as zero; a
replay-only case as browser-resolvable; or an index count that differs from the actual rendered inventory. Direct card
navigation must preserve the exact selected case.
