import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.gate import TIER_AUTO_PROCEED, TIER_BLOCK, TIER_REVIEW, PolicyGate
from src.span import CalibrationScores


def test_clean_scores_auto_proceed():
    gate = PolicyGate()
    scores = CalibrationScores(completeness=1.0, currency=1.0, contradiction=False)
    assert gate.evaluate(scores) == TIER_AUTO_PROCEED


def test_low_completeness_triggers_review():
    gate = PolicyGate()
    scores = CalibrationScores(completeness=0.6, currency=1.0, contradiction=False)
    assert gate.evaluate(scores) == TIER_REVIEW


def test_low_currency_triggers_review():
    gate = PolicyGate()
    scores = CalibrationScores(completeness=1.0, currency=0.4, contradiction=False)
    assert gate.evaluate(scores) == TIER_REVIEW


def test_contradiction_triggers_block():
    gate = PolicyGate()
    scores = CalibrationScores(completeness=1.0, currency=1.0, contradiction=True)
    assert gate.evaluate(scores) == TIER_BLOCK


def test_very_low_completeness_triggers_block_over_review():
    gate = PolicyGate()
    scores = CalibrationScores(completeness=0.2, currency=1.0, contradiction=False)
    assert gate.evaluate(scores) == TIER_BLOCK
