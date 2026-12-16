# Validation: bounded contract code generation

## 2026-12-16 template 0.15.018 adoption

**PASS — full frontend unit command.** `cd frontend && npm test` passed the contract-producer compatibility tests, the normalizer's actual-producer and TypeScript compilation controls, all existing product unit tests, copier-boundary controls and owned-fixture adversaries. The focused copier/framework run reported 91 passed and one intentional skip.

**PASS — production build.** `cd frontend && npm run build` confirmed generated contract types were current, TypeScript compiled, Vite produced the production bundles, and the post-build route materializer created all declared pages.

**PASS — contract inventory and readiness.** `scripts/check_contracts.py docs/contracts/catalog.md --repo-root .`, `scripts/check_documents.py` and `scripts/check_readiness.py` accepted the nine declared product contracts and current documents.

| Requirement | Adversarial check | Gate |
|---|---|---|
| CT-043 | `A generated name that collides with an original component is refused.` | `frontend/scripts/normalize-contract-document.test.mjs::adversarial: generated names cannot collide with an original component` |
| CT-044 | `Incompatible external definitions and component collisions retain refusal.` | `frontend/scripts/normalize-contract-document.test.mjs::adversarial: incompatible external definitions and component collisions retain refusal` |
| CT-045 | `Remote or parent external documents cannot invoke the loader.` | `frontend/scripts/normalize-contract-document.test.mjs::adversarial: remote or parent external documents never invoke the loader` |
| CT-046 | `adversarial: remote or parent external documents never invoke the loader` | `frontend/scripts/normalize-contract-document.test.mjs::adversarial: remote or parent external documents never invoke the loader` |

**Boundary.** These checks validate contract normalization, code generation and the web consumer. They do not train or bake the scientific pipeline, validate a new model, clear the scientific release blockers, run the installed-shell browser release gate, or establish deployment readiness.
