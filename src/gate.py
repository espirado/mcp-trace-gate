"""
Policy gate: evaluates calibration scores against CEL rules to assign one of
three tiers. This mirrors the pattern of writing agentgateway policies in
CEL -- the same rule language you'd use to gate the tool call is used here to
tag the span, so scoring and enforcement don't drift apart into two systems.

Real deployments would load rules from the gateway config. Here they're
loaded from policies/*.cel so the demo is self-contained.
"""

from __future__ import annotations

from pathlib import Path

import celpy
from celpy import celtypes

from .span import CalibrationScores

POLICIES_DIR = Path(__file__).parent.parent / "policies"

TIER_AUTO_PROCEED = "auto_proceed"
TIER_REVIEW = "review"
TIER_BLOCK = "block"


class PolicyGate:
    """Loads CEL block/review rules once, evaluates them per span."""

    def __init__(self, policies_dir: Path = POLICIES_DIR):
        self.env = celpy.Environment()
        self.block_rule = self._compile(policies_dir / "block.cel")
        self.review_rule = self._compile(policies_dir / "review.cel")

    def _compile(self, path: Path):
        try:
            expr = path.read_text().strip()
        except OSError as exc:
            raise FileNotFoundError(f"policy file missing or unreadable: {path}") from exc
        if not expr:
            raise ValueError(f"policy file is empty: {path.name}")
        try:
            ast = self.env.compile(expr)
            return self.env.program(ast)
        except Exception as exc:
            raise ValueError(
                f"failed to compile CEL policy {path.name!r}: {exc}"
            ) from exc

    @staticmethod
    def _to_cel_activation(scores: CalibrationScores) -> dict:
        raw = scores.as_cel_input()
        return {
            "completeness": celtypes.DoubleType(raw["completeness"]),
            "currency": celtypes.DoubleType(raw["currency"]),
            "contradiction": celtypes.BoolType(raw["contradiction"]),
        }

    def evaluate(self, scores: CalibrationScores) -> str:
        activation = self._to_cel_activation(scores)
        if bool(self.block_rule.evaluate(activation)):
            return TIER_BLOCK
        if bool(self.review_rule.evaluate(activation)):
            return TIER_REVIEW
        return TIER_AUTO_PROCEED
