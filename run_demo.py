#!/usr/bin/env python3
"""
Run all three demo scenarios and print each resulting trace.

    python run_demo.py            # human-readable summary
    python run_demo.py --json      # write full traces to examples/*.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from src.agent import run_agent
from src.gate import TIER_AUTO_PROCEED, TIER_BLOCK, TIER_REVIEW, PolicyGate

SCENARIOS = ["clean", "stale", "contradiction"]

TIER_SYMBOL = {
    TIER_AUTO_PROCEED: "PASS ",
    TIER_REVIEW: "FLAG ",
    TIER_BLOCK: "BLOCK",
}


def _trace_health(trace) -> str:
    """What a standard APM would conclude from status/latency/errors alone."""
    if any(span.status != "ok" or span.error for span in trace.spans):
        return "DEGRADED"
    return "HEALTHY"


def _calibration_verdict(trace) -> str:
    if trace.outcome == "blocked":
        return "BLOCKED"
    if any(span.tier == TIER_REVIEW for span in trace.spans):
        return "NEEDS REVIEW"
    return "CLEAR"


def print_summary(scenario: str, trace) -> None:
    print(f"\n=== scenario: {scenario}  (trace_id={trace.trace_id}) ===")

    # View 1: exactly what a standard distributed trace shows you.
    print("  distributed trace view (what your APM shows):")
    for span in trace.spans:
        print(
            f"    {span.tool_name:<18} status={span.status:<3} "
            f"duration={span.duration_ms:>5.1f}ms  error={span.error or 'none'}"
        )

    # View 2: the calibration layer this repo adds on top.
    print("  calibration view (what this layer adds):")
    for span in trace.spans:
        c = span.calibration
        print(
            f"    [{TIER_SYMBOL[span.tier]}] {span.tool_name:<18} "
            f"completeness={c.completeness:<5} currency={c.currency:<5} "
            f"contradiction={str(c.contradiction):<5} "
            f"(+{span.gate_overhead_ms:.3f}ms)"
        )

    if trace.outcome == "blocked":
        print(f"    -> trace halted at tool-authorization boundary: {trace.blocked_at}")
    else:
        print("    -> trace completed, agent proceeds to final answer")

    trace_health = _trace_health(trace)
    verdict = _calibration_verdict(trace)
    print(f"  verdict: trace says {trace_health}  |  calibration says {verdict}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true", help="write JSON traces to examples/")
    args = parser.parse_args()

    gate = PolicyGate()
    results = {}

    for scenario in SCENARIOS:
        trace = run_agent(scenario, gate)
        print_summary(scenario, trace)
        results[scenario] = {
            "trace_id": trace.trace_id,
            "outcome": trace.outcome,
            "blocked_at": trace.blocked_at,
            "trace_health": _trace_health(trace),
            "calibration_verdict": _calibration_verdict(trace),
            "spans": [s.to_dict() for s in trace.spans],
        }

    if args.json:
        out_dir = Path(__file__).parent / "examples"
        out_dir.mkdir(exist_ok=True)
        out_path = out_dir / "trace_output.json"
        out_path.write_text(json.dumps(results, indent=2))
        print(f"\nWrote {out_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
