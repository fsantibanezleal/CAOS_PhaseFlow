# Sequential residual-reserve comparator SDD amendment

**Status:** implementation authorized by Felipe's standing instruction to complete the pending PhaseFlow work. This is a published-method comparator, not a product-owned contribution and not a replacement for the own-method release criterion.

**Date:** 2026-12-15  
**Tracking:** [CAOS_PhaseFlow #76](https://github.com/fsantibanezleal/CAOS_PhaseFlow/issues/76)  
**Primary source:** Khan, Asad and Topal (2024), [A heuristic method for production scheduling of an open pit mining operation](https://doi.org/10.1080/17480930.2023.2281201), CC BY 4.0.

## 1. Problem and boundary

PhaseFlow evaluates integer, fixed-destination CPIT schedules over a common block graph, economics, horizon and per-period resource limits. This amendment adds a clean-room implementation of the paper's sequential current-period model as another published comparator. The source paper's KD/P4HD/McLaughlin cases, CPLEX runtimes, LP gaps and results are not reproduced by this adapter. Existing MineLib data remain outside the repository. No product page or method claim changes until the paired experiment produces validated results.

The method starts with the allowed ultimate-pit blocks. At each period it solves one binary, precedence-closed capacity problem over the still-unmined allowed blocks, assigns the selected blocks to that period, removes them, and repeats. An optimal empty period advances to the next period because later capacities can differ. At the horizon it reports both solver completion and schedule completion; a schedule with allowed blocks still unassigned is a feasible partial candidate, never a complete schedule.

For a PhaseFlow instance with one fixed destination, let `R_t` be the remaining blocks, `S_t` the selected current-period blocks, `v_b` each block's fixed cash value, and `d_t` its positive discount factor. The article's printed Equation (13) becomes

```math
z_t = d_t [\sum_{b\in S_t}v_b - \sum_{b\in R_t\setminus S_t}v_b]
    = d_t [2\sum_{b\in S_t}v_b - \sum_{b\in R_t}v_b].
```

The final sum is constant within the period subproblem and `2 d_t` is positive, so the exact same binary optimum maximizes `sum(v_b x_b)` subject to precedence and capacities. If the residual term instead uses `d_{t+1}`, the coefficient on the selected value becomes `d_t + d_{t+1}`, still positive; the selected set is unchanged. This equivalence is recorded because the source equation discounts both terms by `(1+i)^t`, while its adjacent prose says the remaining reserve is handled at `t+1`. The implementation uses the reduced, decision-equivalent objective and reports the source discrepancy. It does not claim an extra look-ahead signal for the single-destination CPIT adapter.

This derivation does not extend to the article's multi-destination, multi-attribute cases. Those cases require destination-specific cash flows and capacities that PhaseFlow's CPIT input does not contain; they are out of scope here.

## 2. Functional requirements

| ID | EARS requirement | Verification |
|---|---|---|
| K-01 | WHEN a valid CPIT instance is supplied, THE sequential comparator SHALL use only blocks in the declared feasible ultimate pit and SHALL create one period subproblem at a time. | `tests/test_khan_sequential.py`; fixed-case source checks |
| K-02 | WHEN a remaining block has an unmined predecessor, THE period subproblem SHALL forbid selecting that block unless its predecessor is selected in the same period. | exhaustive planted-DAG enumeration and adversarial predecessor tests |
| K-03 | WHEN a period subproblem is solved, THE selection SHALL satisfy every CPIT resource limit for that period; each block SHALL be assigned at most once and no assignment SHALL occur outside the horizon. An empty period SHALL NOT suppress later periods with different capacities. | independent schedule validation; adversarial capacity/duplicate/horizon tests |
| K-04 | WHEN the source equation and its adjacent `t+1` prose are adapted to one fixed destination, THE method SHALL preserve the decision-equivalent current-value objective and record the equation/prose discrepancy; it SHALL NOT claim a distinct anticipatory signal. | objective-equivalence tests for zero and positive discount and a hand-calculated fixture |
| K-05 | WHEN SciPy/HiGHS returns a time limit or a non-optimal termination, THE method SHALL retain any independently feasible incumbent and record solver status/bound/gap/nodes. The result SHALL distinguish `optimizationComplete` from `scheduleComplete`; solver optimality SHALL NOT label an unassigned schedule complete, and an empty optimal period SHALL advance to later periods. | timeout/no-incumbent and partial-schedule tests; receipt-schema checks |
| K-06 | WHEN a candidate schedule is emitted, THE existing independent validator SHALL recompute precedence, capacity use, uniqueness, period bounds and canonical full-horizon discounted NPV before serialization. | `tests/test_khan_sequential.py`; `tests/test_pipeline.py`; artifact verifier |
| K-07 | WHEN the method and its comparators are evaluated, THEY SHALL use one frozen fresh-seed matrix, one information contract, one one-thread CPU and memory/time envelope, and seed-clustered paired inference; every failure SHALL remain in the result set. | frozen split/evaluation manifests, digest checks, output validator and review |
| K-08 | WHEN the method result is described publicly, IT SHALL be identified as a clean-room adaptation of Khan et al.; its paper's case results and runtime SHALL not be presented as PhaseFlow measurements. | citation/claim checks and bilingual documentation review |

## 3. Data and experiment contract

Use the issue #76 plan's fresh synthetic matrix: four seeded deposit archetypes by three scales (6,912, 10,976 and 14,400 blocks), 36 development instances and 144 untouched test instances, with instance and seed-family separation from every prior split. Commit only reproducible generator revision, seed IDs, hashes and permitted derived aggregates. The test graph/value bytes and outcomes stay sealed until implementation, settings and analysis are frozen.

Run the sequential method, sliding-window, exact expected-time TopoSort and CPIT-D local search on exactly the same instance. Use SciPy's compiled HiGHS MILP backend with one effective solver thread, one process, an 8 GiB resident-memory ceiling and an aggregate 300 second end-to-end budget per method and instance. The total includes sparse model construction, solver time, residual rebuild, independent validation and trace export. Keep a timeout/incomplete result as a failed row. Verify the pinned SciPy version's pass-through of the HiGHS `threads=1` option before counting a measurement. If one-thread control or the memory monitor cannot be verified, halt the paired evaluation and revise the plan before test access.

Predeclared acceptance remains the issue plan: every emitted incumbent is independently feasible; at least 99% of the 144 test cases finish a valid trace within budget; paired median gap reduction versus sliding-window is at least one percentage point; a seed-clustered 95% interval for paired mean gap reduction has lower bound above zero; and end-to-end median runtime is no more than 1.25 times the comparator. These thresholds are falsification criteria, not expected results. Failure is retained and cannot be hidden by changing thresholds after test access.

The method is a comparator only. It cannot satisfy the separate requirement for a PhaseFlow-originated method that meets its declared improvement criterion. Its inclusion does not close release issue #55 or authorize a product release.

## 4. Implementation tradeoffs

| Component | Selected | Alternatives considered and reason |
|---|---|---|
| Period optimizer | SciPy `milp` backed by the pinned HiGHS native solver; sparse precedence and resource rows; one solve per period. | Reuse existing `oreblocks` sliding-window or local-search method: they solve different whole-horizon neighborhoods and would not implement the sequential update. CPLEX: used by the article but commercial and not the product's redistributable stack. |
| Languages/backends | Python pipeline construction plus compiled HiGHS; no custom kernel. | Rust/C++, GPU and browser/WASM MILP add data copies/build/distribution costs without evidence they accelerate this small repeated MILP; profile end-to-end first. |
| State | Original graph plus an active-block mask; no graph rewrite or per-period copy of the full instance. Build a sparse local-index map for active vertices. | Reconstructing all block/arc arrays each period adds avoidable memory traffic; test measurements still include all index/build work. |
| Correctness oracle | Existing independent CPIT validator and canonical full-horizon NPV. | Solver objective and solver feasibility alone are insufficient to prove source-array orientation, schedule accounting or exported trace correctness. |

Literature runtimes use CPLEX on an i7-4712MQ with 8 GB RAM and are not transferred to local HiGHS. No speed or superiority claim is made from the backend choice.

## 5. Review record and release gate

The primary-source transcription, case mismatch and exact experiment design are in the dated CAOS_MANAGE research dossiers linked in issue #76. The equation equivalence above is an explicit added analysis and is tested before data generation. After implementation, review the exact final code, tests, documentation and generated receipts against K-01 through K-08; adversarial validation is required before opening the frozen test outcomes. The EN/ES level-3 lesson runs a small, reproducible PhaseFlow teaching instance to explain the implementation and its contract. It makes no claim about the planned fresh-seed evaluation. The issue's paired benchmark, failure analysis and any manuscript update remain gated on protocol validation and final measured results.

This amendment changes no template or shell pins, package identity, app route or deployment target. A deployment still requires every separate PhaseFlow release gate and exact live custom-domain verification.

## 6. Implementation references

- SciPy `milp` API and option semantics: https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html
- HiGHS solver documentation: https://highs.dev/
