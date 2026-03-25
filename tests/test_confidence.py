"""Tests for the confidence threshold system."""

import pytest
from src.incident_processor.models import Diagnosis, RemediationStep
from src.incident_processor.confidence import (
    should_auto_execute,
    calculate_effective_confidence,
)


def make_diagnosis(confidence, risk_levels=None, requires_approval=None):
    """Helper to create a Diagnosis with given parameters."""
    if risk_levels is None:
        risk_levels = ["low"]
    steps = [
        RemediationStep(i + 1, f"Step {i + 1}", risk_level=r)
        for i, r in enumerate(risk_levels)
    ]
    if requires_approval is None:
        requires_approval = confidence < 0.9 or any(r == "high" for r in risk_levels)
    return Diagnosis(
        root_cause="Test root cause",
        confidence=confidence,
        remediation_steps=steps,
        runbook_sources=["test.md"],
        reasoning="Test reasoning",
        requires_human_approval=requires_approval,
    )


class TestShouldAutoExecute:
    def test_high_confidence_low_risk_auto_executes(self):
        diag = make_diagnosis(0.95, ["low"], requires_approval=False)
        assert should_auto_execute(diag) is True

    def test_low_confidence_requires_approval(self):
        diag = make_diagnosis(0.60, ["low"])
        assert should_auto_execute(diag) is False

    def test_high_risk_step_requires_approval(self):
        diag = make_diagnosis(0.92, ["low", "high"])
        assert should_auto_execute(diag) is False

    def test_high_confidence_high_risk_still_requires_approval(self):
        diag = make_diagnosis(0.93, ["high"])
        assert should_auto_execute(diag) is False

    def test_very_high_confidence_high_risk_may_auto_execute(self):
        diag = make_diagnosis(0.96, ["high"], requires_approval=False)
        assert should_auto_execute(diag) is True

    def test_exactly_at_threshold(self):
        diag = make_diagnosis(0.90, ["low"], requires_approval=False)
        assert should_auto_execute(diag) is True

    def test_just_below_threshold(self):
        diag = make_diagnosis(0.89, ["low"])
        assert should_auto_execute(diag) is False

    def test_requires_human_approval_flag_overrides(self):
        diag = make_diagnosis(0.99, ["low"], requires_approval=True)
        assert should_auto_execute(diag) is False


class TestCalculateEffectiveConfidence:
    def test_returns_all_fields(self):
        diag = make_diagnosis(0.85, ["low", "medium"])
        result = calculate_effective_confidence(diag)
        assert "base_confidence" in result
        assert "risk_penalty" in result
        assert "effective_confidence" in result
        assert "auto_execute" in result
        assert "reason" in result

    def test_medium_risk_has_penalty(self):
        diag = make_diagnosis(0.85, ["medium"])
        result = calculate_effective_confidence(diag)
        assert result["risk_penalty"] == 0.05

    def test_high_risk_has_larger_penalty(self):
        diag = make_diagnosis(0.85, ["high"])
        result = calculate_effective_confidence(diag)
        assert result["risk_penalty"] == 0.15

    def test_low_risk_no_penalty(self):
        diag = make_diagnosis(0.85, ["low"])
        result = calculate_effective_confidence(diag)
        assert result["risk_penalty"] == 0

    def test_reason_explains_decision(self):
        diag = make_diagnosis(0.70, ["low"])
        result = calculate_effective_confidence(diag)
        assert "below" in result["reason"] or "approval" in result["reason"]
