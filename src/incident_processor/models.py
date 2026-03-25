"""Data models for the incident processing system."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional


class Severity(Enum):
    CRITICAL = "critical"
    WARNING = "warning"
    INFO = "info"


class IncidentStatus(Enum):
    OPEN = "open"
    INVESTIGATING = "investigating"
    MITIGATING = "mitigating"
    RESOLVED = "resolved"


@dataclass
class Alert:
    """Represents a Prometheus/Alertmanager alert."""
    alertname: str
    severity: Severity
    instance: str
    job: str
    description: str
    summary: str
    labels: dict = field(default_factory=dict)
    annotations: dict = field(default_factory=dict)
    starts_at: str = ""
    fingerprint: str = ""


@dataclass
class RemediationStep:
    """A single remediation step suggested by the LLM."""
    step_number: int
    action: str
    command: Optional[str] = None
    expected_outcome: str = ""
    risk_level: str = "low"


@dataclass
class Diagnosis:
    """LLM-generated diagnosis for an incident."""
    root_cause: str
    confidence: float  # 0.0 to 1.0
    remediation_steps: List[RemediationStep]
    runbook_sources: List[str]
    reasoning: str
    requires_human_approval: bool = True


@dataclass
class Incident:
    """A full incident record."""
    incident_id: str
    alert: Alert
    diagnosis: Optional[Diagnosis] = None
    status: IncidentStatus = IncidentStatus.OPEN
    created_at: datetime = field(default_factory=datetime.utcnow)
    resolved_at: Optional[datetime] = None
    approved_by: Optional[str] = None
    past_incidents_correlated: List[str] = field(default_factory=list)
    postmortem: Optional[str] = None
