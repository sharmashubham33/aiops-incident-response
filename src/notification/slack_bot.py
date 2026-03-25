"""Slack bot for incident notifications with interactive approval.

Uses Slack Bolt framework for:
- Sending rich incident notifications with Block Kit formatting
- Interactive buttons for approve/reject/escalate
- Thread-based conversation for incident updates

Requires SLACK_BOT_TOKEN and SLACK_SIGNING_SECRET environment variables.
"""

import logging
import os
from typing import Optional

from ..incident_processor.models import Incident, Severity
from ..incident_processor.confidence import calculate_effective_confidence

logger = logging.getLogger(__name__)

SLACK_CHANNEL_ONCALL = os.getenv("SLACK_CHANNEL_ONCALL", "#oncall-alerts")
SLACK_CHANNEL_TEAM = os.getenv("SLACK_CHANNEL_TEAM", "#sre-alerts")


async def send_slack_notification(incident: Incident):
    """Send an incident notification to Slack with interactive buttons."""
    try:
        from slack_bolt.async_app import AsyncApp

        app = AsyncApp(
            token=os.getenv("SLACK_BOT_TOKEN"),
            signing_secret=os.getenv("SLACK_SIGNING_SECRET"),
        )

        channel = (
            SLACK_CHANNEL_ONCALL
            if incident.alert.severity == Severity.CRITICAL
            else SLACK_CHANNEL_TEAM
        )

        blocks = _build_incident_blocks(incident)

        await app.client.chat_postMessage(
            channel=channel,
            text=f"Incident {incident.incident_id}: {incident.alert.alertname}",
            blocks=blocks,
        )

        logger.info(f"Slack notification sent to {channel}")

    except ImportError:
        logger.warning("slack_bolt not installed. Use CLI notifier instead.")
        from .cli_notifier import send_cli_notification
        send_cli_notification(incident)
    except Exception as e:
        logger.error(f"Failed to send Slack notification: {e}")
        from .cli_notifier import send_cli_notification
        send_cli_notification(incident)


def _build_incident_blocks(incident: Incident) -> list:
    """Build Slack Block Kit blocks for the incident notification."""
    severity_emoji = {
        Severity.CRITICAL: ":rotating_light:",
        Severity.WARNING: ":warning:",
        Severity.INFO: ":information_source:",
    }

    emoji = severity_emoji.get(incident.alert.severity, ":bell:")
    diag = incident.diagnosis
    conf = calculate_effective_confidence(diag) if diag else {}

    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"{emoji} Incident: {incident.incident_id}",
            },
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Alert:*\n{incident.alert.alertname}"},
                {"type": "mrkdwn", "text": f"*Severity:*\n{incident.alert.severity.value}"},
                {"type": "mrkdwn", "text": f"*Instance:*\n{incident.alert.instance}"},
                {"type": "mrkdwn", "text": f"*Service:*\n{incident.alert.job}"},
            ],
        },
    ]

    if diag:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f"*AI Diagnosis (confidence: {diag.confidence:.0%}):*\n"
                    f"{diag.root_cause}"
                ),
            },
        })

        # Remediation steps
        steps_text = "\n".join(
            f"{s.step_number}. {s.action}" + (f"\n   `{s.command}`" if s.command else "")
            for s in diag.remediation_steps
        )
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"*Remediation Steps:*\n{steps_text}"},
        })

        # Approval buttons (only if human approval needed)
        if diag.requires_human_approval:
            blocks.append({"type": "divider"})
            blocks.append({
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Approve"},
                        "style": "primary",
                        "action_id": f"approve_{incident.incident_id}",
                        "value": incident.incident_id,
                    },
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Reject"},
                        "style": "danger",
                        "action_id": f"reject_{incident.incident_id}",
                        "value": incident.incident_id,
                    },
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Escalate"},
                        "action_id": f"escalate_{incident.incident_id}",
                        "value": incident.incident_id,
                    },
                ],
            })

    return blocks
