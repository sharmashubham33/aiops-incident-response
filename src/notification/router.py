"""Notification router — sends incident notifications to the right channel.

Routes based on severity and auto-execute status:
- Critical + not auto-executed → Slack on-call channel + CLI
- Warning → Slack team channel + CLI
- Auto-executed → Slack info message + CLI confirmation
"""

import logging
import os
from ..incident_processor.models import Incident, Severity
from ..incident_processor.confidence import should_auto_execute

logger = logging.getLogger(__name__)

NOTIFICATION_MODE = os.getenv("NOTIFICATION_MODE", "cli")  # "cli" or "slack"


async def route_notification(incident: Incident):
    """Route incident notification to the appropriate channel."""
    if NOTIFICATION_MODE == "slack":
        from .slack_bot import send_slack_notification
        await send_slack_notification(incident)
    else:
        from .cli_notifier import send_cli_notification
        send_cli_notification(incident)
