# Published comparison metadata

| ID | EARS requirement | Verification gate |
|---|---|---|
| MT-005 | Every current published method in the SDD ladder SHALL be named by a level 3 notebook in both languages. Each level 3 notebook SHALL name at least one known published `classical` or `sota` method that it actually runs; unknown and proposed methods, metadata on another level, a non-list value, or language drift SHALL fail. | `tests/test_check_notebooks.py::test_adversarial_current_methods_are_named_in_both_level_three_notebooks`; `tests/test_check_notebooks.py::test_adversarial_published_classical_comparison_metadata_is_allowed`; `tests/test_check_notebooks.py::test_adversarial_unknown_and_proposed_comparison_methods_are_rejected`; `tests/test_check_notebooks.py::test_adversarial_method_metadata_is_level_three_list_and_mirrored` |
