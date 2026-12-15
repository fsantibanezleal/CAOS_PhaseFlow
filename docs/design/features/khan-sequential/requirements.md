# Sequential residual-reserve comparator requirements

This unit is a clean-room adaptation of Khan, Asad and Topal (2024), DOI `10.1080/17480930.2023.2281201`, to PhaseFlow's fixed-destination CPIT contract. It is an additional published comparator. It is not the PhaseFlow-originated method required for the product release gate.

| ID | Requirement | Gate |
|---|---|---|
| KS-01 | THE period solver SHALL use the decision-equivalent objective derived from the article's current-period and residual-reserve values, and its receipt SHALL disclose the printed-equation/prose discount-index discrepancy. | `tests/test_khan_sequential.py::test_adversarial_objective_equivalence_and_discount_index_discrepancy` |
| KS-02 | THE period solver SHALL select only allowed, still-unmined blocks, satisfy every predecessor in the same or an earlier period, obey each period's resource limits, and assign each block at most once. | `tests/test_khan_sequential.py::test_adversarial_precedence_capacity_and_unique_assignment` |
| KS-03 | THE schedule SHALL be independently validated and scored by the canonical full-horizon CPIT evaluator before a result can be serialized. | `tests/test_khan_sequential.py::test_adversarial_independent_validation_and_canonical_npv` |
| KS-04 | THE method SHALL retain per-period optimizer statuses, termination reason, incumbent, bound, gap, node count and elapsed/build time, and SHALL represent missing or timed-out incumbents as incomplete. | `tests/test_khan_sequential.py::test_adversarial_no_incumbent_is_explicitly_incomplete`; `scripts/check_khan_sequential.py` |
| KS-05 | THE comparator SHALL enforce the declared aggregate per-instance time budget and one HiGHS solver thread; its evaluation receipt SHALL include end-to-end elapsed time and failures. | `tests/test_khan_sequential.py::test_adversarial_budget_is_aggregate_and_thread_option_is_forwarded`; `scripts/check_khan_sequential.py` |
| KS-06 | THE exported result SHALL contain aggregate evidence only for MineLib inputs and SHALL never serialize their per-block arrays or schedule. | `scripts/check_artifacts.py` |
