"""Frozen identities and intervention switches shared by training and evaluation."""
from __future__ import annotations

CONDITIONS = {
    "full-policy": {
        "policy_options": {
            "use_dynamic_state": True, "use_message_passing": True,
            "enforce_action_mask": True, "use_stop_actions": True,
        },
        "env_options": {},
    },
    "no-dynamic-state": {
        "policy_options": {
            "use_dynamic_state": False, "use_message_passing": True,
            "enforce_action_mask": True, "use_stop_actions": True,
        },
        "env_options": {},
    },
    "no-message-passing": {
        "policy_options": {
            "use_dynamic_state": True, "use_message_passing": False,
            "enforce_action_mask": True, "use_stop_actions": True,
        },
        "env_options": {},
    },
    "no-action-mask": {
        "policy_options": {
            "use_dynamic_state": True, "use_message_passing": True,
            "enforce_action_mask": False, "use_stop_actions": True,
        },
        "env_options": {"penalize_invalid_actions": True},
    },
    "no-stop-actions": {
        "policy_options": {
            "use_dynamic_state": True, "use_message_passing": True,
            "enforce_action_mask": True, "use_stop_actions": False,
        },
        "env_options": {"stop_actions": False},
    },
}

CONDITION_IDS = tuple(CONDITIONS)
ABLATION_IDS = tuple(name for name in CONDITION_IDS if name != "full-policy")
MEMBER_SEEDS = (1103, 2207, 3301, 4409, 5519)
TEST_SEED_START = 720_000
PILOT_SEED_START = 730_000
TEST_ROWS = 500
TEST_SIZE_POINTS = 20
SEEDS_PER_TEST_CELL = 25
