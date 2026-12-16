# Requirements: bounded contract code generation

The composite OpenAPI document remains the canonical source. Normalization creates a separate, bounded view for code generation; it does not mutate published contract bytes or claim general JSON Schema resource resolution.

| ID | Requirement | Gate |
|---|---|---|
| CT-043 | WHEN a supported inline component contains reusable definitions, THE generator SHALL hoist them with deterministic injective owned names, preserve the actual schema types, and compile recursive and union examples with the real TypeScript compiler without changing the canonical source. | `frontend/scripts/normalize-contract-document.test.mjs` |
| CT-044 | WHEN external direct definitions are loaded, THE generator SHALL preserve their existing global names and equivalent sharing, while refusing incompatible name collisions before any generated target is changed. | `frontend/scripts/normalize-contract-document.test.mjs` |
| CT-045 | WHEN references are forward, escaped, nested or structurally recursive, THE normalizer SHALL resolve their original source scope, emit valid UTF-8 and percent-encoded URI fragments, preserve target tails and literal annotations, and retain the same targets after a second normalization. | `frontend/scripts/normalize-contract-document.test.mjs` |
| CT-046 | IF a reference, scope, alias cycle or name collision is unsupported or inconsistent, THEN generation SHALL refuse before changing its target, without network resolution or a fallback schema. | `frontend/scripts/normalize-contract-document.test.mjs` |
