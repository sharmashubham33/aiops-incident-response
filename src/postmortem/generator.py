"""Auto-generate post-incident reviews.

Creates a structured postmortem document from incident data,
including timeline, root cause, remediation steps taken,
and follow-up action items.

In production, this would be sent to the LLM for polishing.
In demo mode, it uses a template-based approach.
"""

from datetime import datetime
from ..incident_processor.models import Incident


def generate_postmortem(incident: Incident) -> str:
    """Generate a postmortem document for a resolved incident."""
    diag = incident.diagnosis
    duration = ""
    if incident.resolved_at and incident.created_at:
        delta = incident.resolved_at - incident.created_at
        minutes = int(delta.total_seconds() / 60)
        duration = f"{minutes} minutes"

    steps_text = ""
    if diag and diag.remediation_steps:
        for step in diag.remediation_steps:
            cmd = f"\n   Command: `{step.command}`" if step.command else ""
            steps_text += f"  {step.step_number}. {step.action}{cmd}\n"

    correlated_text = ""
    if incident.past_incidents_correlated:
        correlated_text = "\n".join(
            f"  - {inc_id}" for inc_id in incident.past_incidents_correlated
        )

    return f"""# Post-Incident Review: {incident.incident_id}

## Summary

| Field | Value |
|---|---|
| **Incident ID** | {incident.incident_id} |
| **Alert** | {incident.alert.alertname} |
| **Severity** | {incident.alert.severity.value} |
| **Service** | {incident.alert.job} |
| **Instance** | {incident.alert.instance} |
| **Started** | {incident.created_at.isoformat()} |
| **Resolved** | {incident.resolved_at.isoformat() if incident.resolved_at else "Not yet resolved"} |
| **Duration** | {duration or "Ongoing"} |
| **Approved By** | {incident.approved_by or "Auto-executed / Not yet approved"} |

## Root Cause

{diag.root_cause if diag else "Not yet determined."}

## AI Diagnosis Confidence

{f"{diag.confidence:.0%}" if diag else "N/A"} — {"Above auto-execute threshold" if diag and not diag.requires_human_approval else "Required human approval"}

## Reasoning

{diag.reasoning if diag else "N/A"}

## Remediation Steps Taken

{steps_text or "  No remediation steps recorded."}

## Correlated Incidents

{correlated_text or "  No correlated incidents found."}

## Runbook Sources Used

{", ".join(diag.runbook_sources) if diag and diag.runbook_sources else "None"}

## Follow-Up Action Items

- [ ] Verify the root cause has been fully addressed
- [ ] Update runbook if remediation steps were modified
- [ ] Review monitoring thresholds if alert was too sensitive or too slow
- [ ] Schedule reliability improvement if this is a recurring issue
- [ ] Update SLO error budget impact tracking

## Lessons Learned

- What went well: {"AI-assisted diagnosis accelerated triage" if diag and diag.confidence > 0.7 else "Manual investigation required"}
- What could improve: {"Runbook coverage for this alert type" if not diag or not diag.runbook_sources else "Continue refining runbooks"}
- Action items for next time: Review and update this postmortem after team discussion

---
*Generated automatically by AIOps Incident Response System*
*Review and edit before publishing to the team.*
"""


def save_postmortem(incident: Incident) -> str:
    """Generate and return the postmortem content."""
    return generate_postmortem(incident)
