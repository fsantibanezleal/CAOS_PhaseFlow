# 05 · Run the checks

PhaseFlow keeps expensive scientific and browser validation local. GitHub Actions runs bounded checks on `develop` and `main`; it never trains a model, bakes a case, benchmarks methods, or runs the full pipeline test suite. The deployment job publishes the artifact built by CI and checks the deployed files for the exact commit.

## What CI runs

The Python `checks` job runs `ruff`, verifies committed artifacts and their frontier summaries, checks version and contract history, validates notebook/manuscript structure and content, and runs repository, documentation, and CI-budget guards. The parallel `web` job performs one `npm ci`, validates the web SDD and SVG constraints, builds the routes, runs frontend contract/parity unit tests, and checks the shared-shell baseline. The planted-defect suite runs only on `develop` when a push changes guard code or adversarial tests; a manual run can request it. See [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) for the exact command list and conditions.

For a release on `main`, CI uploads the built `frontend/dist` artifact. The reusable deploy workflow deploys that artifact and runs `scripts/check_live.py` against the GitHub Pages deployment URL and source SHA, then repeats the same lightweight check against [the custom domain](https://phaseflow.fasl-work.com/) over HTTPS. The custom-domain check retries for up to three minutes while Pages propagates and requires that URL to serve the exact release SHA. CD does not repeat dependency installation, the web build, or the CI checks. The live check verifies the build identity, standard and focus routes, the served case-index identity, and missing-file behavior; it does not inspect rendered visual layout.

## Run the local release checks

Run the complete scientific and browser checks from the product checkout before release:

```bash
python -m pytest -q --basetemp "<external-temp-root>/phaseflow-pytest"
cd frontend
npm ci
npm test
npm run gate -- --out "<external-temp-root>/phaseflow-shell-gate"
```

Use the device's configured external temporary root rather than the repository or operating-system temp folder. The full measured gate writes a substantial capture set. If it stops for lack of space, it is an incomplete run: free or configure adequate external space, then rerun the full gate. A subset of captures is not release evidence.

The gate includes the browser catalog matrix, Story responsiveness, and the measured shared-shell run across routes, tabs, cases, languages, themes, and supported viewport sizes. Smaller targeted checks are useful while editing; they do not replace the full release gate. For example:

```bash
npm run verify:case-catalog
npm run verify:profile
npm run verify:theme
npm run verify:stage
```

To run a browser verifier against a built preview or the live product, set `PHASEFLOW_BASE` to its base URL and run the corresponding verifier. After deployment, inspect the actual custom-domain site, confirm HTTPS and the deployed `build.json` SHA, and exercise the Introduction catalog and case routes. The Pages-origin check alone does not establish that the custom-domain app is current.

Pipeline tests use isolated temporary directories and assert that canonical artifacts are unchanged. They may bake a small case locally; that work is deliberately absent from CI and CD. Do not run any pipeline command that overwrites committed evidence as part of a web-only change.

## When a check fails

Fix the cause, never the check. A failed run is not converted into a pass by dropping scenarios, themes, languages, viewports, or cases. If a verifier is wrong, correct it in its own scoped change and record the evidence.
