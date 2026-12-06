# Published comparison metadata validation

| requirement | adversarial check | gate |
|---|---|---|
| MT-005 | A known classical comparator alongside a current published method passes in the paired level 3 notebooks. Removing current-method coverage, using no method list, naming an unknown or proposed ID, placing metadata at level 2, using a non-list, or changing the Spanish mirror produces a named failure. | `tests/test_check_notebooks.py::test_adversarial_current_methods_are_named_in_both_level_three_notebooks`; `tests/test_check_notebooks.py::test_adversarial_published_classical_comparison_metadata_is_allowed`; `tests/test_check_notebooks.py::test_adversarial_unknown_and_proposed_comparison_methods_are_rejected`; `tests/test_check_notebooks.py::test_adversarial_method_metadata_is_level_three_list_and_mirrored` |
