import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.calibration import (
    ToolResult,
    score_completeness,
    score_contradiction,
    score_currency,
)


def make_result(**overrides) -> ToolResult:
    defaults = dict(
        tool_name="t",
        data={"a": 1},
        fields_requested=["a", "b"],
        fields_present=["a"],
        data_age_days=1,
        freshness_horizon_days=10,
    )
    defaults.update(overrides)
    return ToolResult(**defaults)


def test_completeness_partial():
    r = make_result()
    assert score_completeness(r) == 0.5


def test_completeness_full():
    r = make_result(fields_present=["a", "b"])
    assert score_completeness(r) == 1.0


def test_completeness_no_fields_requested_is_full():
    r = make_result(fields_requested=[], fields_present=[])
    assert score_completeness(r) == 1.0


def test_currency_fresh():
    r = make_result(data_age_days=1, freshness_horizon_days=10)
    assert score_currency(r) == 0.9


def test_currency_expired_floors_at_zero():
    r = make_result(data_age_days=50, freshness_horizon_days=10)
    assert score_currency(r) == 0.0


def test_currency_no_horizon_is_full():
    r = make_result(freshness_horizon_days=0)
    assert score_currency(r) == 1.0


def test_contradiction_detects_conflicting_shared_key():
    prior = make_result(data={"status": "approved"})
    current = make_result(data={"status": "denied"})
    assert score_contradiction(current, [prior]) is True


def test_contradiction_false_when_values_agree():
    prior = make_result(data={"status": "approved"})
    current = make_result(data={"status": "approved"})
    assert score_contradiction(current, [prior]) is False


def test_contradiction_false_with_no_shared_keys():
    prior = make_result(data={"status": "approved"})
    current = make_result(data={"plan_tier": "gold"})
    assert score_contradiction(current, [prior]) is False


def test_contradiction_keys_ignore_incidental_churn():
    # updated_at differs but isn't a declared identity key -> no contradiction.
    prior = make_result(data={"status": "approved", "updated_at": "t1"})
    current = make_result(
        data={"status": "approved", "updated_at": "t2"},
        contradiction_keys=["status"],
    )
    assert score_contradiction(current, [prior]) is False


def test_contradiction_keys_still_catch_declared_field_conflict():
    prior = make_result(data={"status": "approved", "updated_at": "t1"})
    current = make_result(
        data={"status": "denied", "updated_at": "t2"},
        contradiction_keys=["status"],
    )
    assert score_contradiction(current, [prior]) is True
