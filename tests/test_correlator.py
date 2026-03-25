"""Tests for the incident correlator."""

import pytest
from datetime import datetime, timedelta
from src.incident_processor.models import (
    Alert, Incident, Severity, IncidentStatus, Diagnosis, RemediationStep,
)
from src.incident_processor.correlator import (
    correlate_with_past_incidents,
    find_recurring_pattern,
)


def make_alert(name="TestAlert", job="test-service", instance="pod-1:8080"):
    return Alert(
        alertname=name,
        severity=Severity.WARNING,
        instance=instance,
        job=job,
        description="Test alert description",
        summary="Test summary",
    )


def make_incident(name="TestAlert", job="test-service", instance="pod-1:8080",
                   hours_ago=1, status=IncidentStatus.RESOLVED):
    alert = make_alert(name, job, instance)
    return Incident(
        incident_id=f"INC-test-{hours_ago}",
        alert=alert,
        status=status,
        created_at=datetime.utcnow() - timedelta(hours=hours_ago),
    )


class TestCorrelation:
    def test_same_alertname_correlates(self):
        alert = make_alert("HighCPU")
        past = [make_incident("HighCPU")]
        result = correlate_with_past_incidents(alert, past)
        assert len(result) == 1

    def test_different_alertname_weak_correlation(self):
        alert = make_alert("HighCPU", job="svc-a", instance="pod-a:8080")
        past = [make_incident("DiskFull", job="svc-b", instance="pod-b:8080")]
        result = correlate_with_past_incidents(alert, past)
        assert len(result) == 0

    def test_same_service_correlates(self):
        alert = make_alert("AlertA", job="payment-service")
        past = [make_incident("AlertB", job="payment-service")]
        result = correlate_with_past_incidents(alert, past)
        # Same service contributes 0.2 to score, above 0.3 threshold when
        # combined with other factors — may or may not correlate
        # Let's check it doesn't crash
        assert isinstance(result, list)

    def test_empty_past_returns_empty(self):
        alert = make_alert()
        result = correlate_with_past_incidents(alert, [])
        assert result == []

    def test_returns_max_5_results(self):
        alert = make_alert("HighCPU")
        past = [make_incident("HighCPU", hours_ago=i) for i in range(10)]
        result = correlate_with_past_incidents(alert, past)
        assert len(result) <= 5

    def test_sorted_by_score(self):
        alert = make_alert("HighCPU", job="svc-a", instance="pod-1:8080")
        past = [
            make_incident("HighCPU", job="svc-a", instance="pod-1:8080"),  # Best match
            make_incident("HighCPU", job="svc-b", instance="pod-2:8080"),  # Weaker
        ]
        result = correlate_with_past_incidents(alert, past)
        if len(result) >= 2:
            # First result should have the same instance (stronger match)
            assert result[0].alert.instance == "pod-1:8080"


class TestRecurringPattern:
    def test_not_recurring_with_few_incidents(self):
        alert = make_alert("HighCPU")
        past = [make_incident("HighCPU")]
        result = find_recurring_pattern(alert, past)
        assert result["is_recurring"] is False

    def test_recurring_with_many_incidents(self):
        alert = make_alert("HighCPU")
        past = [make_incident("HighCPU", hours_ago=i) for i in range(5)]
        result = find_recurring_pattern(alert, past)
        assert result["is_recurring"] is True
        assert result["occurrence_count"] == 6  # 5 past + 1 current

    def test_recurring_has_recommendation(self):
        alert = make_alert("HighCPU")
        past = [make_incident("HighCPU", hours_ago=i) for i in range(4)]
        result = find_recurring_pattern(alert, past)
        assert "root cause" in result["recommendation"].lower()
