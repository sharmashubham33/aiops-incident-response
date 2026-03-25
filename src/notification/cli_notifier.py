"""CLI notification for demos without Slack.

Prints a formatted incident notification to the terminal,
including the diagnosis, remediation steps, and approval prompt.
This is the fallback when no Slack workspace is available.
"""

import sys
from ..incident_processor.models import Incident, Severity
from ..incident_processor.confidence import calculate_effective_confidence


def send_cli_notification(incident: Incident):
    """Print a formatted incident notification to the terminal."""
    severity_colors = {
        Severity.CRITICAL: "\033[91m",  # Red
        Severity.WARNING: "\033[93m",   # Yellow
        Severity.INFO: "\033[94m",      # Blue
    }
    reset = "\033[0m"
    bold = "\033[1m"

    color = severity_colors.get(incident.alert.severity, "")

    print(f"\n{'='*70}")
    print(f"{color}{bold}INCIDENT: {incident.incident_id}{reset}")
    print(f"{'='*70}")
    print(f"  Alert:    {incident.alert.alertname}")
    print(f"  Severity: {color}{incident.alert.severity.value}{reset}")
    print(f"  Instance: {incident.alert.instance}")
    print(f"  Service:  {incident.alert.job}")
    print(f"  Status:   {incident.status.value}")
    print(f"  Time:     {incident.created_at.isoformat()}")

    if incident.past_incidents_correlated:
        print(f"\n  Correlated with {len(incident.past_incidents_correlated)} past incidents:")
        for inc_id in incident.past_incidents_correlated:
            print(f"    - {inc_id}")

    if incident.diagnosis:
        diag = incident.diagnosis
        conf = calculate_effective_confidence(diag)

        print(f"\n{bold}--- AI Diagnosis ---{reset}")
        print(f"  Root Cause: {diag.root_cause}")
        print(f"  Confidence: {diag.confidence:.0%}")
        print(f"  Decision:   {conf['reason']}")

        if diag.reasoning:
            print(f"\n  Reasoning: {diag.reasoning}")

        print(f"\n{bold}--- Remediation Steps ---{reset}")
        for step in diag.remediation_steps:
            risk_color = {
                "low": "\033[92m",
                "medium": "\033[93m",
                "high": "\033[91m",
            }.get(step.risk_level, "")

            print(f"\n  Step {step.step_number}: {step.action}")
            if step.command:
                print(f"    Command:  {step.command}")
            if step.expected_outcome:
                print(f"    Expected: {step.expected_outcome}")
            print(f"    Risk:     {risk_color}{step.risk_level}{reset}")

        if diag.runbook_sources:
            print(f"\n  Sources: {', '.join(diag.runbook_sources)}")

        # Approval prompt
        if diag.requires_human_approval:
            print(f"\n{bold}--- Approval Required ---{reset}")
            print("  This remediation requires human approval.")
            print("  In production, this would be a Slack interactive message.")
            print(f"  [APPROVE] [REJECT] [ESCALATE]")
        else:
            print(f"\n  {bold}Auto-executing remediation{reset} (confidence above threshold)")

    print(f"{'='*70}\n")
