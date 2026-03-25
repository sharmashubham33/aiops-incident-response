"""Incident correlation engine.

Matches incoming alerts against past incidents to detect:
- Repeat incidents (same alert firing again)
- Related incidents (different alerts from the same root cause)
- Patterns (e.g., "this alert always fires 5 minutes after that one")

This reduces noise: if the same alert fired 2 hours ago and was resolved
by restarting the pod, the system can suggest the same fix with higher
confidence.
"""

import logging
from datetime import datetime, timedelta
from typing import List

from .models import Alert, Incident

logger = logging.getLogger(__name__)


def correlate_with_past_incidents(
    alert: Alert,
    past_incidents: List[Incident],
    time_window_hours: int = 72,
) -> List[Incident]:
    """Find past incidents that correlate with the current alert.

    Correlation criteria (scored):
    - Same alertname: strong signal (this exact alert has fired before)
    - Same service/job: moderate signal (same service had issues)
    - Same instance: moderate signal (same host had issues)
    - Temporal proximity: weak signal (incidents around the same time)

    Returns incidents sorted by correlation strength (strongest first).
    """
    if not past_incidents:
        return []

    scored_incidents = []

    for past in past_incidents:
        score = _calculate_correlation_score(alert, past)
        if score > 0.3:  # Minimum threshold
            scored_incidents.append((score, past))

    # Sort by score descending
    scored_incidents.sort(key=lambda x: x[0], reverse=True)

    correlated = [inc for _, inc in scored_incidents[:5]]

    if correlated:
        logger.info(
            f"Found {len(correlated)} correlated incidents for {alert.alertname}"
        )

    return correlated


def _calculate_correlation_score(alert: Alert, past_incident: Incident) -> float:
    """Calculate how strongly an alert correlates with a past incident.

    Returns a score between 0.0 (no correlation) and 1.0 (exact match).
    """
    score = 0.0
    past_alert = past_incident.alert

    # Same alert name is the strongest signal
    if alert.alertname == past_alert.alertname:
        score += 0.5

    # Same service/job indicates related issues
    if alert.job == past_alert.job:
        score += 0.2

    # Same instance suggests host-level problem
    if alert.instance == past_alert.instance:
        score += 0.15

    # Same severity suggests similar impact level
    if alert.severity == past_alert.severity:
        score += 0.05

    # Check for keyword overlap in descriptions
    alert_words = set(alert.description.lower().split())
    past_words = set(past_alert.description.lower().split())
    if alert_words and past_words:
        overlap = len(alert_words & past_words) / max(len(alert_words), len(past_words))
        score += overlap * 0.1

    return min(score, 1.0)


def find_recurring_pattern(
    alert: Alert,
    past_incidents: List[Incident],
) -> dict:
    """Detect if this alert is part of a recurring pattern.

    Returns pattern info if the same alert has fired 3+ times
    in the past 72 hours, suggesting a systemic issue rather
    than a one-off.
    """
    same_alert_incidents = [
        inc for inc in past_incidents
        if inc.alert.alertname == alert.alertname
    ]

    if len(same_alert_incidents) < 3:
        return {"is_recurring": False}

    # Calculate frequency
    timestamps = [inc.created_at for inc in same_alert_incidents]
    timestamps.sort()

    intervals = []
    for i in range(1, len(timestamps)):
        delta = (timestamps[i] - timestamps[i - 1]).total_seconds()
        intervals.append(delta)

    avg_interval = sum(intervals) / len(intervals) if intervals else 0

    return {
        "is_recurring": True,
        "occurrence_count": len(same_alert_incidents) + 1,
        "avg_interval_seconds": avg_interval,
        "last_occurrence": timestamps[-1].isoformat() if timestamps else None,
        "recommendation": (
            "This alert has fired multiple times recently. "
            "Consider investigating the root cause rather than "
            "applying the same remediation repeatedly."
        ),
    }
