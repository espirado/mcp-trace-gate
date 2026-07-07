"""
Mock MCP tools. These stand in for real MCP server calls (e.g. a claims
search server, an eligibility server) so the demo runs with no network
access and no API keys. Swap these for real MCP client calls and the rest
of the pipeline (scoring, gating, tracing) is unchanged.
"""

from __future__ import annotations

from .calibration import ToolResult

# Identity/decision fields that must stay consistent across a trace. These are
# what the contradiction check compares -- not incidental keys.
_CLAIM_IDENTITY_KEYS = ["member_id", "claim_status"]

# Simulated tool latencies. Deliberately all in a normal, healthy range: the
# whole point is that a standard trace looks fine across every scenario.
_SEARCH_LATENCY_MS = 42.0
_ELIGIBILITY_LATENCY_MS = 58.0


def search_claims(scenario: str) -> ToolResult:
    if scenario == "clean":
        return ToolResult(
            tool_name="search_claims",
            data={"member_id": "M-1029", "claim_status": "approved"},
            fields_requested=["member_id", "claim_status", "adjudication_date"],
            fields_present=["member_id", "claim_status", "adjudication_date"],
            data_age_days=1,
            freshness_horizon_days=30,
            latency_ms=_SEARCH_LATENCY_MS,
            contradiction_keys=_CLAIM_IDENTITY_KEYS,
        )
    if scenario == "stale":
        return ToolResult(
            tool_name="search_claims",
            data={"member_id": "M-1029", "claim_status": "approved"},
            fields_requested=["member_id", "claim_status", "adjudication_date"],
            fields_present=["member_id", "claim_status"],  # missing adjudication_date
            data_age_days=95,
            freshness_horizon_days=30,
            latency_ms=_SEARCH_LATENCY_MS,
            contradiction_keys=_CLAIM_IDENTITY_KEYS,
        )
    if scenario == "contradiction":
        return ToolResult(
            tool_name="search_claims",
            data={"member_id": "M-1029", "claim_status": "approved"},
            fields_requested=["member_id", "claim_status", "adjudication_date"],
            fields_present=["member_id", "claim_status", "adjudication_date"],
            data_age_days=2,
            freshness_horizon_days=30,
            latency_ms=_SEARCH_LATENCY_MS,
            contradiction_keys=_CLAIM_IDENTITY_KEYS,
        )
    raise ValueError(f"unknown scenario: {scenario}")


def check_eligibility(scenario: str) -> ToolResult:
    if scenario == "clean":
        return ToolResult(
            tool_name="check_eligibility",
            data={"member_id": "M-1029", "claim_status": "approved"},
            fields_requested=["member_id", "claim_status", "plan_tier"],
            fields_present=["member_id", "claim_status", "plan_tier"],
            data_age_days=1,
            freshness_horizon_days=14,
            latency_ms=_ELIGIBILITY_LATENCY_MS,
            contradiction_keys=_CLAIM_IDENTITY_KEYS,
        )
    if scenario == "stale":
        return ToolResult(
            tool_name="check_eligibility",
            data={"member_id": "M-1029", "claim_status": "approved"},
            fields_requested=["member_id", "claim_status", "plan_tier"],
            fields_present=["member_id", "claim_status", "plan_tier"],
            data_age_days=1,
            freshness_horizon_days=14,
            latency_ms=_ELIGIBILITY_LATENCY_MS,
            contradiction_keys=_CLAIM_IDENTITY_KEYS,
        )
    if scenario == "contradiction":
        # Same member/claim as search_claims, but this span disagrees on status --
        # simulates a downstream system that hasn't caught up with a reversal.
        return ToolResult(
            tool_name="check_eligibility",
            data={"member_id": "M-1029", "claim_status": "denied"},
            fields_requested=["member_id", "claim_status", "plan_tier"],
            fields_present=["member_id", "claim_status", "plan_tier"],
            data_age_days=1,
            freshness_horizon_days=14,
            latency_ms=_ELIGIBILITY_LATENCY_MS,
            contradiction_keys=_CLAIM_IDENTITY_KEYS,
        )
    raise ValueError(f"unknown scenario: {scenario}")
