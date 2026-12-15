# Current scheduling-method source screen

Screen date: 2026-12-15. This note records a focused update to the method search for the next PhaseFlow comparator and proposed method. It does not authorize implementation, training, split generation, or evaluation under a new protocol.

## PhaseFlow contract used for screening

PhaseFlow's main comparison problem is deterministic fixed-destination CPIT: a block has one predeclared resource vector and economic value, may be assigned to at most one period, must respect the precedence DAG, and consumes all required resources in that period. The objective is discounted NPV. Destination-choice PCPSP, stockpiles, blending, partial extraction, geological uncertainty, and value-of-information policies are separate or explicitly out of scope in the current SDD. A source result is not a direct comparator merely because it concerns mine planning or reports a higher NPV on another formulation.

## Pathiranage and Neumann: overlapping deterministic scheduling structure

Ishara Hewa Pathiranage and Aneta Neumann, “Bi-objective chance-constrained evolutionary optimization for large-scale open-pit mine scheduling under geological uncertainty,” *Swarm and Evolutionary Computation* 109 (2026), article 102543, https://doi.org/10.1016/j.swevo.2026.102543. The full preprint is at https://arxiv.org/abs/2511.08275.

The source represents a schedule as one integer period per block, with a special unassigned value. Its initialization ranks precedence cones, randomly attempts blocks, and inserts their unassigned predecessor closure when the full resource vector fits. Its period-swap mutation moves ore earlier and waste later and checks predecessor and successor period order. It evaluates a single-objective (1+1) evolutionary method as well as GSEMO, MOEA/D, and NSGA-II. The experiments include Newman1, Marvin, and McLaughlin Limit, up to 112,687 blocks, and use 10,000 fitness evaluations per run. The paper also compares a deterministic MILP solved with Gurobi under a separately stated hardware and time budget.

Its integer schedule, one-period assignment, precedence constraints, and per-period resource limits overlap part of the PhaseFlow structure. However, the paper's objective balances expected discounted NPV against geological schedule risk under a chance-constrained formulation and a 50-realization value model. The current PhaseFlow SDD excludes geological stochastic programming, so the paper's reported method/results do not belong in the current matched-baseline ranking and its published values cannot be attributed to PhaseFlow's deterministic contract. A deterministic clean-room adaptation of the operators would be a distinct algorithm profile, not a reproduction of the published stochastic contribution. Do not introduce such an arm into the current method plan without a separately reviewed scope and plan.

The source does not identify a public code repository in the paper record reviewed here. The exact publisher license and any supplementary implementation files were not verified in this screen; do not copy source code or claim a license. Before selecting the comparator, verify the final article's code/data disclosure, input mapping, mutation feasibility semantics, termination and tie behavior, and resource budget. In particular, the algorithm listing describes precedence-safe period changes, while a PhaseFlow implementation must independently retain resource feasibility after every accepted change. Treat infeasible offspring or any omitted repair as a design question to resolve from the full source, not as an assumed behavior.

This published method cannot itself satisfy the product-owned method requirement. It remains adjacent related work and does not alter the current Khan plan or comparator ranking. A new PhaseFlow mechanism would still require a specific limitation, a mechanism not already covered by this and prior work, and a result that can be falsified under a separately validated protocol.

## Catalán and Canut-de-Bon: distinct adaptive-information problem

Andrés H. Catalán and Darío A. Canut-de-Bon, “Scheduling with Start-Triggered Revelation: Dual Bounds, Probing Policies, and an Application to Open-Pit Mining,” arXiv:2612.18433, submitted 2026-12-11, https://arxiv.org/abs/2612.18433.

This new preprint models uncertain values revealed when work starts, information shared through spatially dependent geology, adaptive re-planning, and deliberate probing. Its mining model groups blocks into bench-phases, permits partial extraction, and studies the value of information relative to static and perfect-information plans. It develops information-relaxation bounds and a probing policy. The stated experiments use Newman1 and KD plus designed instances; Gurobi is used for integer programs and HiGHS for linear programs. The paper says that its code, notebooks, generated instances, and result files are available from the authors on request and are intended for a public repository later.

The work is relevant to a future uncertainty-aware PhaseFlow extension, but it is not a comparator for the current deterministic whole-block, fixed-destination CPIT objective. The observation model, adaptive decision sequence, partial bench-phase extraction, and information-probing action change the problem contract. It provides no evidence for PhaseFlow's current deterministic methods and should not be used to label static synthetic cases as geological-uncertainty evidence.

## Decision and open checks

1. Keep the 2026 evolutionary method in related work but outside the current matched-baseline ranking under the existing deterministic product scope. Reconsider only after an owner-reviewed scope change that adds source-backed geological ensembles and explicit risk objectives.
2. Keep the start-triggered revelation paper as adjacent future-work evidence; do not add its stochastic or partial-extraction claims to current app results.
3. Verify source code, licenses, benchmark availability, and the exact final article details before any implementation decision. No implementation or experimental run follows from this source screen.
4. A method plan must distinguish the published comparator from the required PhaseFlow-owned method, state the same-case objective and constraints, and include a falsifying criterion and independently checked resource-feasible outputs.
