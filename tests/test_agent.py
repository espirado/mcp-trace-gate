import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.agent import run_agent
from src.gate import TIER_AUTO_PROCEED, TIER_BLOCK, TIER_REVIEW, PolicyGate
from src.mock_tools import search_claims


def test_clean_scenario_completes_with_both_spans_passing():
    trace = run_agent("clean", PolicyGate())
    assert trace.outcome == "completed"
    assert trace.blocked_at is None
    assert len(trace.spans) == 2
    assert all(s.tier == TIER_AUTO_PROCEED for s in trace.spans)


def test_stale_scenario_completes_but_flags_first_span_for_review():
    trace = run_agent("stale", PolicyGate())
    assert trace.outcome == "completed"
    assert trace.blocked_at is None
    assert len(trace.spans) == 2
    assert trace.spans[0].tier == TIER_REVIEW
    assert trace.spans[1].tier == TIER_AUTO_PROCEED


def test_contradiction_scenario_blocks_at_second_tool():
    trace = run_agent("contradiction", PolicyGate())
    assert trace.outcome == "blocked"
    assert trace.blocked_at == "check_eligibility"
    # The loop must short-circuit: the blocking span is recorded, nothing after.
    assert len(trace.spans) == 2
    assert trace.spans[0].tier == TIER_AUTO_PROCEED
    assert trace.spans[1].tier == TIER_BLOCK
    assert trace.spans[1].calibration.contradiction is True


def test_spans_record_real_tool_latency_even_when_healthy():
    # The whole point: a blocked trace still looks fast/green in the trace view.
    trace = run_agent("contradiction", PolicyGate())
    assert all(s.duration_ms > 0 for s in trace.spans)
    assert all(s.status == "ok" and s.error is None for s in trace.spans)


def test_gate_overhead_is_cheap_relative_to_tool_latency():
    trace = run_agent("clean", PolicyGate())
    for span in trace.spans:
        assert span.gate_overhead_ms < span.duration_ms


def test_span_ids_are_deterministic():
    trace = run_agent("clean", PolicyGate())
    assert trace.trace_id == "trace-clean"
    assert [s.span_id for s in trace.spans] == [
        "trace-clean-1-search_claims",
        "trace-clean-2-check_eligibility",
    ]


def test_unknown_scenario_raises():
    with pytest.raises(ValueError):
        run_agent("does-not-exist", PolicyGate())


def test_mock_tool_rejects_unknown_scenario_directly():
    with pytest.raises(ValueError):
        search_claims("nope")
