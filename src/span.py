"""
Trace span model for MCP tool calls, extended with calibration attributes.

A standard distributed trace span answers: what happened, how long did it take,
did it error. This model adds a second layer: given what the tool returned,
how much should downstream reasoning trust it?

These scores are intentionally cheap heuristics, not model calls. The point of
the pattern is that a calibration signal that costs as much as the agent it's
watching won't survive contact with a production budget.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class CalibrationScores:
    """
    Cheap, rule-based signals attached to a span, alongside the usual
    latency/status attributes. Each is in [0, 1] except contradiction,
    which is a boolean flag.
    """

    completeness: float  # did the tool result contain what the next step needs?
    currency: float      # how fresh is the underlying data (1.0 = current)?
    contradiction: bool  # does this conflict with an earlier span in the trace?

    def as_cel_input(self) -> dict[str, Any]:
        """Shape these scores for evaluation by a CEL policy."""
        return {
            "completeness": self.completeness,
            "currency": self.currency,
            "contradiction": self.contradiction,
        }


@dataclass
class ToolCallSpan:
    """
    One MCP tool-call span: standard trace fields plus a CalibrationScores
    attachment. `tier` is filled in after policy evaluation, not at creation.

    `duration_ms` is the tool-call latency a normal distributed trace records.
    `gate_overhead_ms` is what the calibration layer itself cost -- kept
    separate so the demo can show the added signal is cheap relative to the
    call it's watching.
    """

    tool_name: str
    input_summary: str
    output_summary: str
    calibration: CalibrationScores
    trace_id: str = "trace"
    span_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    start_ts: float = field(default_factory=time.time)
    duration_ms: float = 0.0
    gate_overhead_ms: float = 0.0
    status: str = "ok"
    error: str | None = None
    tier: str | None = None  # set by the policy gate: auto_proceed | review | block

    def to_dict(self) -> dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "tool_name": self.tool_name,
            "input_summary": self.input_summary,
            "output_summary": self.output_summary,
            "status": self.status,
            "error": self.error,
            "duration_ms": self.duration_ms,
            "gate_overhead_ms": self.gate_overhead_ms,
            "calibration": {
                "completeness": self.calibration.completeness,
                "currency": self.calibration.currency,
                "contradiction": self.calibration.contradiction,
            },
            "tier": self.tier,
        }


def truncate(text: str, limit: int = 200) -> str:
    """Cap an output summary so real tool payloads don't bloat the span."""
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "\u2026"
