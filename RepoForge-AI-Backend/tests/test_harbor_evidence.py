"""Unit tests for Harbor evidence parsing and verdict classification."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_harbor_evidence.py"
SPEC = importlib.util.spec_from_file_location("run_harbor_evidence", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_find_rewards_supports_nested_harbor_result_shapes():
    result = {"jobs": [{"reward": 0.0}, {"metrics": {"mean_reward": 1.0}}]}
    assert MODULE.find_rewards(result) == [0.0, 1.0]


def test_judge_requires_nop_failure_and_oracle_success():
    assert MODULE.judge({"passed": False}, {"passed": True}) == "GOOD"
    assert MODULE.judge({"passed": True}, {"passed": True}) == "BAD"
    assert MODULE.judge({"passed": False}, {"passed": False}) == "BAD"


def test_judge_does_not_treat_missing_reward_as_success():
    assert MODULE.judge({"passed": None}, {"passed": True}) == (
        "UNKNOWN (reward not found; read the logs)"
    )
    assert MODULE.judge({"verdict": "ERROR"}, {"passed": True}) == "ERROR"
