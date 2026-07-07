"""
Minimal agent loop: call tools in sequence, score each result, gate each
span, and stop (rather than reason forward) the moment a span is blocked.

This is the piece that matters: a standard agent loop keeps going once a
tool call "succeeds" (no exception, valid response). This loop treats the
gate's tier as part of whether the call succeeded, not something checked
after the fact.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from .calibration import ToolResult, score_tool_result
from .gate import TIER_BLOCK, PolicyGate
from .mock_tools import check_eligibility, search_claims
from .span import ToolCallSpan, truncate

TOOL_SEQUENCE = [search_claims, check_eligibility]


@dataclass
class TraceResult:
    trace_id: str
    scenario: str
    spans: list[ToolCallSpan]
    outcome: str  # "completed" | "blocked"
    blocked_at: str | None = None


def run_agent(scenario: str, gate: PolicyGate) -> TraceResult:
    trace_id = f"trace-{scenario}"
    spans: list[ToolCallSpan] = []
    prior_results: list[ToolResult] = []

    for index, tool_fn in enumerate(TOOL_SEQUENCE, start=1):
        result = tool_fn(scenario)

        # Time only the calibration + gate work, so we can show the added
        # signal is cheap relative to the tool call it's watching.
        gate_start = time.perf_counter()
        scores = score_tool_result(result, prior_results)
        tier = gate.evaluate(scores)
        gate_overhead_ms = round((time.perf_counter() - gate_start) * 1000, 4)

        span = ToolCallSpan(
            tool_name=result.tool_name,
            input_summary=f"scenario={scenario}",
            output_summary=truncate(str(result.data)),
            calibration=scores,
            trace_id=trace_id,
            span_id=f"{trace_id}-{index}-{result.tool_name}",
            duration_ms=result.latency_ms,
            gate_overhead_ms=gate_overhead_ms,
        )
        span.tier = tier
        spans.append(span)
        prior_results.append(result)

        if tier == TIER_BLOCK:
            return TraceResult(
                trace_id=trace_id,
                scenario=scenario,
                spans=spans,
                outcome="blocked",
                blocked_at=result.tool_name,
            )

    return TraceResult(
        trace_id=trace_id, scenario=scenario, spans=spans, outcome="completed"
    )
