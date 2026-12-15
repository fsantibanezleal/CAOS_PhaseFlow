# Sequential comparator: adversarial validation

| requirement | adversarial check | gate |
|---|---|---|
| KS-01 | Plant positive/negative block values, nonzero discount and both source discount readings; compare the selected-set argmax with direct enumeration and verify the receipt preserves the paper's equation/prose discrepancy. | `tests/test_khan_sequential.py::test_adversarial_objective_equivalence_and_discount_index_discrepancy` |
| KS-02 | Plant a successor whose predecessor is absent, a capacity overrun, a forbidden block, and a duplicate assignment; each invalid schedule must be rejected. | `tests/test_khan_sequential.py::test_adversarial_precedence_capacity_and_unique_assignment` |
| KS-03 | Supply an optimizer incumbent whose objective disagrees with canonical discount scoring, then one whose assignment violates a predecessor; no invalid score may enter the result. | `tests/test_khan_sequential.py::test_adversarial_independent_validation_and_canonical_npv` |
| KS-04 | Force a no-incumbent termination and a time-limited termination; retain statuses and report the method incomplete instead of manufacturing a zero-valued success. | `tests/test_khan_sequential.py::test_adversarial_no_incumbent_is_explicitly_incomplete` |
| KS-05 | Plant a sequence of periods that would each fit a per-period timeout but exceed the aggregate budget; assert remaining time is passed to the next solve and `threads=1` is forwarded. | `tests/test_khan_sequential.py::test_adversarial_budget_is_aggregate_and_thread_option_is_forwarded` |
| KS-06 | Plant a MineLib trace carrying `periodOfBlock` or raw block arrays; the artifact guard must reject the proprietary per-block payload. | `tests/test_khan_sequential.py::test_adversarial_mine_trace_rejects_per_block_data` |

The evaluation acceptance gate is the frozen experiment receipt in the issue plan, not CI. CI runs only static contracts and bounded tests; it does not create the experiment split, train, or run the 48-hour evaluation.
