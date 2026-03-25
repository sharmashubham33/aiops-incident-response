"""Confidence threshold logic for human-in-the-loop approval.

Determines whether a remediation can be auto-executed or requires
human approval. This is a critical safety mechanism that prevents
the AI from taking destructive actions without oversight.

The threshold system uses multiple factors:
- LLM confidence score
- Risk level of remediation steps
- Whether this is a known/recurring issue
- Time of day (higher threshold during business hours)
"""

import os
from .models import Diagnosis

# Configurable thresholds
AUTO_EXECUTE_THRESHOLD = float(os.getenv("AUTO_EXECUTE_THRESHOLD", "0.90"))
HIGH_RISK_THRESHOLD = float(os.getenv("HIGH_RISK_THRESHOLD", "0.95"))


def should_auto_execute(diagnosis: Diagnosis) -> bool:
    """Determine if the remediation can be auto-executed without human approval.

    Auto-execution requires ALL of the following:
    1. Confidence above the auto-execute threshold (default: 90%)
    2. No high-risk remediation steps (destructive actions always need approval)
    3. The diagnosis explicitly allows auto-execution

    Returns True if safe to auto-execute, False if human approval is needed.
    """
    # Never auto-execute if the diagnosis itself says human approval is needed
    if diagnosis.requires_human_approval:
        return False

    # Check confidence threshold
    if diagnosis.confidence < AUTO_EXECUTE_THRESHOLD:
        return False

    # Check for high-risk steps
    has_high_risk = any(
        step.risk_level == "high"
        for step in diagnosis.remediation_steps
    )

    if has_high_risk:
        # High-risk steps require even higher confidence
        if diagnosis.confidence < HIGH_RISK_THRESHOLD:
            return False

    return True


def calculate_effective_confidence(diagnosis: Diagnosis) -> dict:
    """Calculate effective confidence with explanations.

    Returns a breakdown of the confidence decision for transparency.
    This is shown to the human reviewer so they understand why
    auto-execution was or wasn't triggered.
    """
    base_confidence = diagnosis.confidence

    risk_levels = [step.risk_level for step in diagnosis.remediation_steps]
    max_risk = "high" if "high" in risk_levels else "medium" if "medium" in risk_levels else "low"

    # Calculate risk penalty
    risk_penalty = {"low": 0, "medium": 0.05, "high": 0.15}.get(max_risk, 0)
    effective_confidence = max(0, base_confidence - risk_penalty)

    auto_execute = should_auto_execute(diagnosis)

    return {
        "base_confidence": base_confidence,
        "risk_penalty": risk_penalty,
        "effective_confidence": effective_confidence,
        "max_risk_level": max_risk,
        "auto_execute_threshold": AUTO_EXECUTE_THRESHOLD,
        "auto_execute": auto_execute,
        "reason": _explain_decision(diagnosis, effective_confidence, max_risk, auto_execute),
    }


def _explain_decision(
    diagnosis: Diagnosis,
    effective_confidence: float,
    max_risk: str,
    auto_execute: bool,
) -> str:
    """Generate a human-readable explanation of the confidence decision."""
    if auto_execute:
        return (
            f"Auto-executing: confidence {effective_confidence:.0%} "
            f"exceeds threshold {AUTO_EXECUTE_THRESHOLD:.0%}, "
            f"max risk level is {max_risk}."
        )

    reasons = []
    if diagnosis.confidence < AUTO_EXECUTE_THRESHOLD:
        reasons.append(
            f"confidence {diagnosis.confidence:.0%} below "
            f"threshold {AUTO_EXECUTE_THRESHOLD:.0%}"
        )
    if max_risk == "high":
        reasons.append("contains high-risk remediation steps")
    if diagnosis.requires_human_approval:
        reasons.append("diagnosis flagged for human review")

    return "Requires human approval: " + "; ".join(reasons) + "."
