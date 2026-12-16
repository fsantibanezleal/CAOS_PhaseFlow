# Published scheduling methods: source review and compatibility

**Status:** research only. No GGHA implementation, training, new split, or evaluation is authorized by this note. The existing PhaseFlow schedules, method results, and release state are unchanged.

**Tracking:** [CAOS_PhaseFlow #76](https://github.com/fsantibanezleal/CAOS_PhaseFlow/issues/76)

**Review date:** 2026-12-16

## Question

Which recently published mine-scheduling methods plausibly affect PhaseFlow's method search or implementation choices, and what contract or data gaps prevent direct comparison? The screen began with the 2026 Greedy Genetic Hybrid Heuristic (GGHA) and large-neighborhood methods; this revision adds recent uncertainty-aware and open-implementation evidence.

The primary GGHA source is Sholqamy and Elwageeh (2026), [“A Greedy Genetic Hybrid Heuristic for Solving the Open-pit Production Scheduling Problem”](https://doi.org/10.1007/s42461-025-01445-4). The source article is CC BY 4.0. Its supporting MATLAB deposit, [Zenodo 17153215](https://doi.org/10.5281/zenodo.17153215), is CC BY-NC-ND 4.0 and explicitly prohibits commercial use and redistribution of modified versions. PhaseFlow is MIT-licensed. Therefore the deposited MATLAB files must not be copied, ported, or modified into this repository. A clean-room implementation may be considered from the paper's published description only, subject to review of applicable licensing and the required plan validation.

## Published GGHA method

The source fixes an ultimate pit and represents each whole block by one integer extraction period. The objective maximizes the discounted block value. Constraints enforce predecessor timing and per-period mining and processing tonnage. The compact period-index representation uses one decision per block, instead of a binary block-by-period array, and makes each block occur once by construction. This is a complete-extraction formulation; it does not model partial extraction of blocks.

The method's implementation described in the article consists of:

1. Build an initial population using a value-ranked greedy procedure. It selects high-economic-value blocks, adds their predecessors, attempts to assign them to the first period, and applies feasibility repairs.
2. Select parents in proportion to normalized solution fitness.
3. Apply multi-point crossover, using approximately one crossover point per ten block decisions, and mutation with probability 0.05 per block.
4. Repair precedence first, then processing-capacity violations, then mining-capacity violations. Capacity repairs move excess blocks between periods while checking precedence.
5. Retain improved offspring through elitism and terminate after 1,000 stalled iterations.

The article reports eight MineLib instances with about 1,000–110,000 pit blocks, dataset economics, a common 5% discount rate, and a 1–5 predecessor pattern. Heuristic outcomes use 10–30 repeated runs per instance. For the six long-life instances, it reports a statistically significant NPV improvement against its earlier GA comparator (paired Wilcoxon `V=21`, `p=0.03125`) and no statistically significant runtime reduction (`V=15`, `p=0.4375`). It reports little difference on the short-life Newman1 and P4HD cases. It also reports GGHA about 13.1% slower than the GA on Zuck-large, where its greedy population construction struggles with scattered high-value units. The article says GGHA was slower than MiningMath; those MiningMath results are not an accessible, reproducible open-source comparator here.

These are source-reported results under the article's model, parameterization, software and hardware. They are not PhaseFlow measurements and do not establish that GGHA beats PhaseFlow's current methods.

## Compatibility with PhaseFlow

| Dimension | GGHA source contract | PhaseFlow contract | Consequence |
|---|---|---|---|
| Pit | A fixed ultimate pit is supplied | Fixed admissible-pit set is part of each CPIT instance | Potentially compatible after exact set and predecessor checks |
| Block decision | Each block receives exactly one period | A schedule can be incomplete when capacity and horizon prevent full extraction | GGHA's complete-by-construction search is not directly comparable if it silently forces blocks that PhaseFlow leaves unscheduled; preserve incomplete outcomes explicitly |
| Precedence | Paper uses a 1–5 predecessor pattern | Cases use their recorded precedence graphs and geometric controls | The paper's pattern cannot be substituted for the PhaseFlow graph; compare on identical edge sets or report a separate source-protocol reproduction |
| Economics | MineLib block values, 5% discount | Per-case manifest defines cash values, horizon and discount rate; Newman1 uses its published 8% scenario | Discount rate and all cash-flow inputs must be held identical within a paired PhaseFlow comparison |
| Capacity | Mining and processing limits per period | Per-period mining and processing limits | Semantically aligned if units, ore eligibility and inequality conventions match exactly |
| Scale | Source cases span roughly 1k–110k blocks | Current 13-case catalog contains published, declared-real and synthetic cases; synthetic deposits provide controllable scale | Published instances can anchor reproduction where source-compatible; generated large cases are needed to assess scaling beyond current small fixtures |
| Objective | Discounted NPV of whole-block extraction | Discounted NPV independently recomputed from product contracts | Use the product's independent validator and NPV calculation for all emitted candidates |
| Geometry | Simplified one-dimensional coordinate arrays and fixed 1–5 pattern | Full case graph, with no redistribution of licensed MineLib block geometry | Do not claim geometric equivalence where only aggregate licensed results are available |

An exact source-protocol reproduction and a product-contract comparison answer different questions. In the former, retain the paper's 5% discount, its 1–5 pattern, the source case economics and its declared algorithm settings. In the latter, every method must receive the same PhaseFlow graph, economic values, horizon, capacities, time budget and seed. Do not blend the two protocols or tune one method against the test results.

### PhaseFlow case map at 0.12.000

The committed manifests and case dossiers give this concrete mapping. Counts are from the product's UPIT and precedence records, not counts inferred from the source paper.

| PhaseFlow case | Product contract | Relationship to GGHA evidence |
|---|---|---|
| `newman1-published` | 1,059 UPIT blocks, 3,922 arcs, 6 periods, 8% discount, mining and processing limits of 2,000,000 and 1,100,000 | Same named MineLib deposit, but the product preserves the published CPIT scenario. The article's shared 5% discount and 1–5 graph do not match it. Source-paper NPV and runtime are not a direct comparator result for this product scenario. |
| `kd-declared` | 12,154 UPIT blocks, 219,778 arcs, 10 periods, 10% discount, two resources | MineLib block/precedence data are available; the published scheduling file is not. Its 10-period, 10% and capacity assumptions are declared by PhaseFlow, so no article case result can be attributed to this scenario. |
| `zuck-small-declared` | 9,399 UPIT blocks, 145,640 arcs, 8 periods, 10% discount, two resources | The published scheduling file is not reachable and the input lacks a source-backed grade vector. PhaseFlow's scenario is declared. Its product schedule is currently fail-closed for the learned policy; that input limitation must not be hidden by a new method adapter. |
| Product-owned synthetic cases | 4,621–14,400 UPIT blocks; 1–12 periods; discount rates 0–20%; one- or two-resource controls | Useful for controlled matched experiments on the exact PhaseFlow graph and economics, but they are not the article's MineLib cases and cannot reproduce its reported results. |

Accordingly, the available evidence supports (a) a source-protocol reproduction only for MineLib inputs and assumptions that are actually available, and (b) a separate product comparison on the existing synthetic cases with every method receiving the same product contract. It does not support relabeling the declared KD or Zuck Small scenarios as the published paper's cases. For MineLib inputs, keep only aggregate output in the repository and browser; retain raw files and per-block schedules outside the repository under their license boundary.

## Recent large-neighborhood evidence

Blom, Pearce and Côté's 2026 [Long-Term Open-Pit Mine Planning with Large Neighborhood Search](https://doi.org/10.1287/inte.2024.0152) is a primary, peer-reviewed industrial paper with a public [arXiv preprint](https://arxiv.org/abs/2403.18213). It seeds search with a sliding-window solution, then repeatedly solves restricted MIPs over path-shaped neighborhoods selected around blocks; it parallelizes neighborhood solves. Its two Rio Tinto cases contain 3.4 million and 6.6 million variables respectively.

This is relevant to scheduling at scale, but its model includes multiple destinations, material parcels, blending, stockpiles, fractional block progress, pit-opening capital decisions, and, in one case, minimum production constraints. Its company instances and implementation are not available as a directly reproducible PhaseFlow benchmark in the source reviewed here. The paper therefore informs neighborhood-design alternatives; it is not an interchangeable baseline for PhaseFlow's fixed-destination, whole-block CPIT formulation. The earlier product method screen must include this paper when assessing current methods, while labeling it as a richer-contract method.

Prior-art implications for a PhaseFlow-owned method are strict: a path-based restricted-MIP neighborhood by itself is already published, as are adaptive destroy/repair and time-aggregation methods. A product method cannot claim novelty for renaming or combining those pieces. Any proposed mechanism must specify a concrete difference, cite the closest prior mechanisms, and define a falsifying matched experiment before implementation.

## Direct rolling-horizon comparator evidence

Jélvez, Morales, Nancel-Penard and Cornillier (2020), [“A new hybrid heuristic algorithm for the Precedence Constrained Production Scheduling Problem: A mining application”](https://doi.org/10.1016/j.omega.2019.03.004), propose a rolling time-window method with LP-based block preselection. It solves a full LP relaxation to obtain expected extraction times, selects not-yet-scheduled blocks whose expected times fall within the active window plus tolerance, solves an integer subproblem, fixes the first \(\Delta\) periods, and advances the window. The paper adapts window width and shift when feasibility or the 1% gap criterion is not achieved. The reported implementation is C++ with Gurobi 6.5.2 on a 10-processor Xeon E5-2660 v3 workstation with 120 GB RAM; the per-subproblem solver settings include a 20,000-second limit and 1% MIP gap, with a 36,000-second overall cap. The study reports improved results on seven of ten MineLib PCPSP instances. These are results under the paper's solver, hardware, model and PCPSP inputs, not PhaseFlow measurements.

The source's multi-destination PCPSP includes block destination decisions, resource minima and general side constraints such as blending. Its one-destination, no-blending specialization is structurally relevant to PhaseFlow's fixed-destination CPIT lane: with one destination, the block-extraction equality reduces to a binary period assignment; precedence and multiple upper resource limits remain. The published multi-destination outcomes cannot be transferred to that specialization or to PhaseFlow's declared case economics. The paper's MineLib horizons and resource contracts also need exact mapping against each committed manifest before a paired score is interpreted. The article describes an implementation but this screen did not identify a public source-code repository or a reusable software license; do not copy or port an implementation.

PhaseFlow's existing `sliding-window` comparator overlaps in its rolling horizon, LP expected-time candidate ordering and per-window integer solves, but it is not assumed to reproduce this algorithm. PhaseFlow uses a product-specific candidate cap/tonnage rule, fixes a prefix, aggregates the remaining horizon into an optimistic tail, and solves with SciPy/HiGHS. The Jélvez method instead uses an adaptive tolerance to preselect a reduced PCPSP subproblem and adapts its window and shift against feasibility and a global bound gap. A plan that ranks the strongest applicable published arm must compare these mechanisms and their exact contract adaptations against `sliding-window`, exact Expected-time TopoSort and the proposed Khan arm; the source-reported PCPSP scores alone do not settle that ranking.

This finding refines the comparator search only. It does not select a method, establish superiority, authorize a fresh split or evaluation, or change the status of the consumed 500-case test. Any implementation or new comparison remains subject to the exact owner-reviewed protocol and its resource, data, and falsification criteria.

## Cut-enhanced LP guidance for fixed-destination scheduling

Samavati, Essam, Nehring and Sarker (2018), [“A new methodology for the open-pit mine production scheduling problem”](https://doi.org/10.1016/j.omega.2017.10.008), address the fixed-destination C-PIT formulation with period capacities and precedence. The publisher's article page exposes the C-PIT formulation and describes the method's sequence: add constraints intended to improve LP-derived expected extraction times, transform LP values into feasible integer schedules with TopoSort, exploit the observed near-integrality of late-period decisions, and use a separate heuristic to obtain feasible LP solutions at large scale because the added cuts defeat existing large-LP techniques. The abstract reports improvements to best-known values on most tested academic and real-deposit instances. These are paper-reported results, not PhaseFlow results.

This is a close contract match and a potentially stronger published comparator than the current expected-time arm. PhaseFlow's `toposort-expected` uses expected times from the pinned OreBlocks 0.6.6 Chicoisne critical-multiplier relaxation; the installed implementation exposes no Samavati-specific adding-cut construction or late-period fixing. The shared topological-sort rounding concept does not make the algorithms equivalent. The publisher page provides the formulation, method outline and abstract, but not the full derivation or computational tables. Before comparator ranking, obtain and transcribe the full cut equations and separation, large-LP heuristic, late-period rule, exact cases, solver settings and resource limits; map the method to PhaseFlow manifests and independently validate any implementation. Public code availability and software-license terms also remain unverified. No code is copied or ported.

Implementation selection is also open. The paper states that its added cuts make existing large-LP techniques inapplicable and introduces a heuristic LP solver; using the current critical-multiplier routine or substituting a generic LP backend would not reproduce it. A reviewed design must compare the exact published route with credible sparse-LP, decomposition and solver alternatives under representative block counts, horizons, resources, numerical tolerances, end-to-end time and memory budgets. No backend or performance claim is selected here.

This source changes the comparator search, not the contribution claim. It does not qualify as a PhaseFlow-originated method, establish superiority on the product's contract, authorize new data, or release the consumed 500-case test.

## Literature update: uncertainty-aware scheduling and open implementations

Two additional primary sources were checked on 2026-12-16. They narrow the next-method search but do not provide a ready-made PhaseFlow comparator.

### Start-triggered information and deliberate probing

Catalán and Canut-de-Bon (2026), [arXiv:2612.18433v1](https://arxiv.org/abs/2612.18433v1), formulate precedence-constrained scheduling where uncertain item values are revealed when work starts. The 72-page preprint develops information-relaxation dual bounds and a commitment-based probing rolling horizon. Its experiments report that passive re-planning is already close to optimal for the studied spatially continuous fields; deliberate probing adds little there. Larger gains arise in designed cases and in MineLib geometries only after adding a pushback-specific grade effect. Those are source results, not PhaseFlow results, and the paper describes its code and per-path data as not yet publicly deposited (available from the authors on request).

The MineLib experiments are not CPIT-equivalent. The paper groups blocks into bench-phases and up to five composites, models log-grade uncertainty and destination choice after grade revelation, and replaces the library's Newman1 mining/processing capacities with a single 0.84-million-tonne period limit and no processing constraint. Its Newman1 and KD cases have 1,060 and 14,153 blocks, respectively; the PhaseFlow records contain 1,059 and 12,154 blocks under different contracts. A replication would require a reviewed uncertainty, observation and probing data contract, source-compatible inputs, a matched baseline and an owner-validated plan. This is relevant to a possible uncertainty study only; it is not a direct result comparator, a method already implemented by PhaseFlow, or a PhaseFlow-originated contribution.

### Cumulative formulation with environmental penalties

Lotsu, Bimpong and Boakye (2026), [Frontiers in Artificial Intelligence 9:1759758](https://doi.org/10.3389/frai.2026.1759758), publish a reproducible Python implementation of a cumulative “by” MIP with 3-D cone precedence and environmental penalties in block values. The paper reports a 602-block synthetic example, 12 periods, PuLP with CBC, a 300-second cap and a 2% gap tolerance; its reported baseline solve is about 120 seconds on an Intel Core i7/16-GB workstation. Its contribution is an open implementation and sustainability extension, not a new scheduling algorithm. The environmental objective and input columns are absent from PhaseFlow's present fixed-destination contract, and the 602-block run does not establish comparable performance at PhaseFlow's case scales. The authors identify Zenodo record [19869809](https://doi.org/10.5281/zenodo.19869809) for code, data and outputs; the record-level license and files were not independently verified in this review, so none are reused.

These sources should appear in future method teaching and source screens when the corresponding uncertainty or sustainability scope is considered. They do not authorize adding either scope to the current app, selecting a new algorithm, opening a consumed split, or weakening the existing method acceptance criteria.

## Implementation alternatives and measured requirements

No backend choice is made in this research note. If a clean-room GGHA comparator is approved, assess these options against the implementation's actual workload:

| Component | Candidate | Alternatives and evidence required |
|---|---|---|
| Period assignment representation | Compact integer period vector; population stored in a numeric array | Binary block-by-period encoding grows with horizon. Measure memory and operator costs at representative 1k, 10k, 100k-block scales rather than infer speed from array shape alone. |
| Genetic population operations | Python/NumPy vectorized selection, crossover and mutation, with deterministic per-run RNG | Pure Python loops, Numba and native bindings remain alternatives. Profile end-to-end costs first; constraint repair and graph traversals may dominate vectorized genome operations. |
| Constraint repair | Explicit precedence-safe and resource-safe product implementation, with independent validator | Existing OreBlocks operations may be reusable only where their exact semantics match the source repair. Reusing a different heuristic under the GGHA name would invalidate the comparator. |
| Restricted exact repair, if explored for an own method | Existing sparse MILP stack and pinned HiGHS/CBC interfaces | A solver's compiled core does not remove Python model-construction and transfer costs. Record solver threads, timeouts, model-build time, memory and complete end-to-end budgets. |
| Deployment | Offline pipeline and deterministic static replay | The GA belongs in the precompute lane; no browser model download or request-time optimization is implied. |
| Hardware | CPU baseline first | GPU, Rust, C++ and browser/WASM are not selected without representative measurements showing a total-cost benefit after transfers, build/distribution constraints, and repair work are included. |

For any later acceptance study, report genome population size and memory, generations and stall count, repair passes, edge traversals, complete/partial/invalid schedules, validation and export time, wall-clock time, peak resident memory and hardware. These are requirements for a plan, not measurements or authorization to run experiments.

## Decision and next evidence

1. GGHA is a plausible published comparator, not a PhaseFlow-owned method. Its source code is not reusable in this product; only a reviewed clean-room implementation from the article may be considered.
2. The 2026 path-based LNS paper is a key related method, but its richer model and inaccessible industrial data prevent direct result comparison. It narrows the novelty space for any PhaseFlow LNS proposal.
3. Before implementation, the owner-reviewed plan must resolve exact data mapping, complete-versus-partial schedule semantics, whether the Samavati et al. cut-enhanced LP method and the Jélvez et al. rolling-horizon hybrid are stronger applicable arms than the current `toposort-expected`, `sliding-window` and proposed Khan arm, fresh disjoint evaluation data, a single matched resource envelope, and predeclared success/falsification criteria. The consumed 500-case frontier test and prior product-case results remain closed to new selection or confirmatory analysis.
4. This note does not select a new method, claim superiority or novelty, change the SDD, authorize a split, open test outcomes, train a model, run a benchmark, or change release readiness.

## References

- Sholqamy, M., and Elwageeh, M. (2026). “A Greedy Genetic Hybrid Heuristic for Solving the Open-pit Production Scheduling Problem.” *Mining, Metallurgy & Exploration*, 43, 829–845. [Article](https://doi.org/10.1007/s42461-025-01445-4). [Restricted code deposit](https://doi.org/10.5281/zenodo.17153215).
- Blom, M., Pearce, A. R., and Côté, P. (2026). “Long-Term Open-Pit Mine Planning with Large Neighborhood Search.” *INFORMS Journal on Applied Analytics*, 56(2), 115–132. [Published article](https://doi.org/10.1287/inte.2024.0152). [Public preprint, version 3](https://arxiv.org/abs/2403.18213).
- Nancel-Penard, P., Morales, N., and Cornillier, F. (2022). “A recursive time aggregation-disaggregation heuristic for the multidimensional and multiperiod precedence-constrained knapsack problem: An application to the open-pit mine block sequencing problem.” *European Journal of Operational Research*, 303(3), 1088–1099. [Article](https://doi.org/10.1016/j.ejor.2022.04.005).
- Catalán, A. H., and Canut-de-Bon, D. A. (2026). “Scheduling with Start-Triggered Revelation: Dual Bounds, Probing Policies, and an Application to Open-Pit Mining.” [arXiv:2612.18433v1](https://arxiv.org/abs/2612.18433v1) (preprint; submitted 2026-12-11).
- Lotsu, J. S., Bimpong, G. Y., and Boakye, K. (2026). “An open-source optimization model for sustainable open-pit mine production scheduling.” *Frontiers in Artificial Intelligence*, 9:1759758. [Article](https://doi.org/10.3389/frai.2026.1759758). [Code/data record](https://doi.org/10.5281/zenodo.19869809) (record license not verified here).
- Jélvez, E., Morales, N., Nancel-Penard, P., and Cornillier, F. (2020). “A new hybrid heuristic algorithm for the Precedence Constrained Production Scheduling Problem: A mining application.” *Omega*, 94, 102046. [Article](https://doi.org/10.1016/j.omega.2019.03.004). [Author-hosted full text](https://delphoslab.cl/Publicaciones/2019/Jelvez_et_al_PCPSP_Omega.pdf).
- Samavati, M., Essam, D., Nehring, M., and Sarker, R. (2018). “A new methodology for the open-pit mine production scheduling problem.” *Omega*, 81(C), 169–182. [Article](https://doi.org/10.1016/j.omega.2017.10.008). Full algorithm and implementation details were not accessible in this review.
