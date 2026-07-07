"""
Heuristic calibration scoring.

In a real deployment these would be domain-specific rules (e.g. "does this
claims result include an adjudication date within the policy window", "does
this eligibility check reference the same member ID as the last span"). Here
they're kept generic so the demo runs standalone, but the shape is meant to
be copied and specialized, not used as-is.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .span import CalibrationScores


@dataclass
class ToolResult:
    """A mock MCP tool result, carrying enough metadata to score it."""

    tool_name: str
    data: dict
    fields_requested: list[str]
    fields_present: list[str]
    data_age_days: float
    freshness_horizon_days: float
    # Simulated server-side latency for this call. A real distributed trace
    # records this per span; here we carry it so the trace view is realistic
    # and deterministic instead of always 0.0.
    latency_ms: float = 0.0
    # Keys whose values must stay consistent across a trace. When set, the
    # contradiction check only compares these (identity/decision fields)
    # instead of every shared key, so incidental churn (timestamps, cursors)
    # doesn't trip a false block. Empty = compare all shared keys.
    contradiction_keys: list[str] = field(default_factory=list)


def score_completeness(result: ToolResult) -> float:
    """Fraction of requested fields the tool result actually returned."""
    if not result.fields_requested:
        return 1.0
    present = set(result.fields_present)
    requested = set(result.fields_requested)
    return round(len(present & requested) / len(requested), 3)


def score_currency(result: ToolResult) -> float:
    """
    1.0 = data is as fresh as it needs to be for this decision.
    Decays linearly to 0 once data age exceeds the freshness horizon.
    """
    if result.freshness_horizon_days <= 0:
        return 1.0
    ratio = 1.0 - (result.data_age_days / result.freshness_horizon_days)
    return round(max(0.0, min(1.0, ratio)), 3)


def score_contradiction(result: ToolResult, prior_results: list[ToolResult]) -> bool:
    """
    Minimal contradiction check: flags if a later result overwrites a key
    field seen in an earlier result within this trace with a materially
    different value. A real implementation would use domain-aware entailment
    rather than raw equality.

    Only `result.contradiction_keys` are compared when that list is set; this
    keeps the check focused on identity/decision fields rather than every
    incidental key the two payloads happen to share. When it's empty we fall
    back to comparing all shared keys.
    """
    for prior in prior_results:
        shared_keys = set(prior.data.keys()) & set(result.data.keys())
        if result.contradiction_keys:
            shared_keys &= set(result.contradiction_keys)
        for key in shared_keys:
            if prior.data[key] != result.data[key]:
                return True
    return False


def score_tool_result(
    result: ToolResult, prior_results: list[ToolResult]
) -> CalibrationScores:
    return CalibrationScores(
        completeness=score_completeness(result),
        currency=score_currency(result),
        contradiction=score_contradiction(result, prior_results),
    )
