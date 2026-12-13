# Public case catalog: requirements

The public Introduction exposes the evidence corpus before a visitor enters the interactive workbench. The catalog is
derived from the committed case index and manifests; it does not create data or recast synthetic examples as mine cases.

| ID | EARS requirement | Named verification gate |
|---|---|---|
| CC-001 | WHEN a reader opens the Introduction, THE page SHALL show the full committed case inventory and let the reader distinguish real from synthetic data without opening the App selector. | `frontend/scripts/verify-case-catalog.mjs`; EN/ES browser gate |
| CC-002 | WHEN a case uses real data, THE card SHALL distinguish a published benchmark from a declared scenario using the matching index/manifest category and data class; `scenario.declared` SHALL describe declared assumptions only, never override the evidence category. | `frontend/scripts/verify-case-catalog.mjs`; manifest-derived component tests |
| CC-003 | WHEN a case card is shown, THE card SHALL derive its title, role, category, data class, block count, period count, App lane and result summary from the case index and manifest. | `frontend/test/case-catalog.test.ts`; `frontend/scripts/verify-case-catalog.mjs` |
| CC-004 | WHEN a reader opens a card, THE App SHALL load that exact case ID through `/app?case=<id>` and preserve the matching case in the URL and selector. | `frontend/scripts/verify-case-catalog.mjs`; direct-route smoke check |
| CC-005 | WHEN any index or manifest is unavailable or invalid, THE catalog SHALL show a localized recoverable error and retain a working App link; it SHALL NOT report an empty inventory as zero cases. | `frontend/test/case-catalog.test.ts`; adversarial browser check |
| CC-006 | WHEN the catalog is filtered, THE visible count and cards SHALL match the selected real/synthetic class, with all cases reachable by keyboard. | `frontend/scripts/verify-case-catalog.mjs`; keyboard browser check |
| CC-007 | THE catalog SHALL preserve responsive layout, shared light/dark tokens, and accurate EN/ES copy at the supported phone and desktop sizes. | `frontend/scripts/verify-case-catalog.mjs`; `npm run gate` |
