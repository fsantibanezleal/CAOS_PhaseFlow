from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline.model.frontier_ablation_conditions import (  # noqa: E402
    ABLATION_IDS,
    CONDITIONS,
    CONDITION_IDS,
    MEMBER_SEEDS,
)


def test_conditions_are_shared_and_have_one_reference_and_four_orthogonal_arms() -> None:
    assert CONDITION_IDS == (
        "full-policy", "no-dynamic-state", "no-message-passing", "no-action-mask", "no-stop-actions",
    )
    assert ABLATION_IDS == CONDITION_IDS[1:]
    assert MEMBER_SEEDS == (1103, 2207, 3301, 4409, 5519)

    reference = CONDITIONS["full-policy"]["policy_options"]
    assert all(reference.values())
    for condition_id, changed_field in (
        ("no-dynamic-state", "use_dynamic_state"),
        ("no-message-passing", "use_message_passing"),
        ("no-action-mask", "enforce_action_mask"),
        ("no-stop-actions", "use_stop_actions"),
    ):
        options = CONDITIONS[condition_id]["policy_options"]
        assert [field for field in reference if reference[field] != options[field]] == [changed_field]


def test_failure_semantics_are_declared_only_for_unmasked_arm() -> None:
    assert CONDITIONS["no-action-mask"]["env_options"] == {"penalize_invalid_actions": True}
    assert CONDITIONS["no-stop-actions"]["env_options"] == {"stop_actions": False}
    assert all(
        not condition["env_options"]
        for key, condition in CONDITIONS.items()
        if key not in {"no-action-mask", "no-stop-actions"}
    )
