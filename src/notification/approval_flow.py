"""Human-in-the-loop approval flow.

Handles the approve/reject/escalate actions from both
Slack interactive messages and CLI input.
"""

import logging
from datetime import datetime
from ..incident_processor.models import Incident, IncidentStatus
from ..storage.incident_store import update_incident

logger = logging.getLogger(__name__)


async def handle_approval(incident_id: str, action: str, approver: str) -> dict:
    """Process an approval action for an incident.

    Args:
        incident_id: The incident to act on
        action: "approve", "reject", or "escalate"
        approver: Who took the action (Slack user ID or CLI user)

    Returns:
        Result dict with status and message
    """
    action_handlers = {
        "approve": _handle_approve,
        "reject": _handle_reject,
        "escalate": _handle_escalate,
    }

    handler = action_handlers.get(action)
    if not handler:
        return {"error": f"Unknown action: {action}"}

    return await handler(incident_id, approver)


async def _handle_approve(incident_id: str, approver: str) -> dict:
    """Approve the AI-suggested remediation for execution."""
    logger.info(f"Remediation approved for {incident_id} by {approver}")

    update_incident(incident_id, {
        "status": IncidentStatus.MITIGATING.value,
        "approved_by": approver,
    })

    # In production, this would trigger the actual remediation:
    # - Execute kubectl commands
    # - Run automation scripts
    # - Update PagerDuty/incident management system

    return {
        "status": "approved",
        "message": f"Remediation approved by {approver}. Executing steps.",
        "incident_id": incident_id,
    }


async def _handle_reject(incident_id: str, approver: str) -> dict:
    """Reject the AI-suggested remediation."""
    logger.info(f"Remediation rejected for {incident_id} by {approver}")

    update_incident(incident_id, {
        "status": IncidentStatus.INVESTIGATING.value,
        "approved_by": None,
    })

    return {
        "status": "rejected",
        "message": f"Remediation rejected by {approver}. Manual investigation required.",
        "incident_id": incident_id,
    }


async def _handle_escalate(incident_id: str, approver: str) -> dict:
    """Escalate the incident to a senior engineer or management."""
    logger.info(f"Incident {incident_id} escalated by {approver}")

    update_incident(incident_id, {
        "status": IncidentStatus.INVESTIGATING.value,
    })

    # In production:
    # - Page the secondary on-call
    # - Create a war room in Slack
    # - Notify engineering management

    return {
        "status": "escalated",
        "message": f"Incident escalated by {approver}. Paging senior on-call.",
        "incident_id": incident_id,
    }
