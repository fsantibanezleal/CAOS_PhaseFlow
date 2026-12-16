# 07 · Deploy

## Target

PhaseFlow is a static GitHub Pages product. The public address is [phaseflow.fasl-work.com](https://phaseflow.fasl-work.com/); the CAOS VPS path under `deploy/` is dormant because the product has no request-time backend. DNS and HTTPS are required parts of delivery. Nothing trains, solves new cases, or changes scientific artifacts at request time.

## Light CI, exact-artifact deploy

`.github/workflows/ci.yml` runs only on pushes to `develop` or `main`, plus manual dispatch. The `checks` and `web` jobs run in parallel. `checks` validates committed artifacts, contracts, versioning, notebooks and manuscript structure, repository/content guards, and Python lint. `web` installs the frontend once, checks the SDD and SVG constraints, builds the six routes, runs the frontend contract/parity unit tests, and checks the shared shell baseline. It does not run pipeline `pytest`, train a model, bake a case, or benchmark a method. The separate `product-plants` job runs on `develop` only when a push changes a guard or its adversarial tests; a manual run can request it explicitly. All jobs have timeouts, and superseded CI runs on a ref are cancelled.

On `main`, the web job uploads its already-built `frontend/dist`. After the required CI jobs succeed for that same commit, `.github/workflows/deploy-pages.yml` deploys that artifact and runs the standard-library `scripts/check_live.py` against both the Pages deployment origin and `https://phaseflow.fasl-work.com/`, checking the exact commit SHA at each URL. The custom-domain request uses bounded retries for Pages propagation and verifies HTTPS, routing, and that the domain serves the same build. CD does not reinstall product dependencies, rerun the build, or rerun the CI gates. The live check verifies the build identity, standard routes, that the served case index matches the committed catalog, direct routes for every indexed case, and a real 404 for a missing asset. It does not inspect rendered visual layout; the separate local browser gate covers that.

The offline scientific pipeline, trained models, benchmark matrix, full pipeline tests, and measured browser/shell gate run locally before release and are recorded with their artifacts. They never move into CI/CD. The browser gate remains a required release check because a green build cannot prove that the rendered application, themes, languages, cases, and responsive layouts work. Its capture output must be directed to the configured external temporary root, and the gate must finish with zero failures; an incomplete run is not a pass.

## Release sequence

1. Run the product's local scientific, content, contract, notebook, manuscript, and browser gates against the exact candidate commit.
2. Promote validated work to `develop` through the repository's PR flow and confirm the resulting develop checks.
3. Promote a deployment-ready release to `main`; CI builds and uploads the release artifact once.
4. Confirm the deployment job and exact-SHA live checks succeed, then inspect the public app and case routes.

The current public URL is not evidence that the newest `develop` interface is deployed. Compare `build.json` on the site with the intended `main` commit and inspect the actual Introduction and case routes after each release.

## Reproduce the checks

See [the local check guide](../guides/05_run-the-checks.md) for CI-equivalent commands and the separate local release gates. The workflow definitions are the source of truth for the exact job commands and conditions.
