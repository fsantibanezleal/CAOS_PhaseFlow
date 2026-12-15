# Published-method comparator research requirements

Status: planned

This folder records due diligence only. No algorithm implementation, training, test split, or evaluation is authorized by these requirements.

| ID | Requirement | Gate |
|---|---|---|
| GGH-001 | WHEN a published scheduling method is considered for PhaseFlow, THE source review SHALL transcribe its decision variables, objective, precedence, capacity limits, extraction semantics, benchmark design, and reported limitations against the product contract. | `docs/design/features/ggha-comparator/source-review.md` |
| GGH-002 | WHEN a comparator has a restrictive code license, THE product SHALL NOT copy, port, modify, or redistribute that source code without rights that permit the intended use. | `docs/design/features/ggha-comparator/source-review.md` |
| GGH-003 | WHEN source-protocol and product-contract comparisons are reported, THE analysis SHALL keep their instance data, precedence, economics, horizon, resource limits, budgets, and claims separate and explicit. | `docs/design/features/ggha-comparator/source-review.md` |
| GGH-004 | WHEN a new method or evaluation protocol is proposed, THE implementation SHALL remain gated until the owner-reviewed plan fixes the data split, strongest comparator, resource envelope, and falsification criteria. | `docs/design/features/ggha-comparator/source-review.md` |
