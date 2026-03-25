"""Incident storage using SQLite.

Stores incidents, diagnoses, and remediation history.
SQLite is used for the demo; production would use PostgreSQL or DynamoDB.
"""

import json
import os
import sqlite3
from datetime import datetime, timedelta
from typing import List, Optional

from ..incident_processor.models import (
    Alert, Diagnosis, Incident, IncidentStatus,
    RemediationStep, Severity,
)

DB_PATH = os.getenv("INCIDENT_DB_PATH", "./data/incidents.db")


def _get_conn() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    _init_db(conn)
    return conn


def _init_db(conn: sqlite3.Connection):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS incidents (
            incident_id TEXT PRIMARY KEY,
            alertname TEXT NOT NULL,
            severity TEXT NOT NULL,
            instance TEXT,
            job TEXT,
            description TEXT,
            summary TEXT,
            labels TEXT,
            annotations TEXT,
            status TEXT NOT NULL DEFAULT 'open',
            root_cause TEXT,
            confidence REAL,
            remediation_steps TEXT,
            runbook_sources TEXT,
            reasoning TEXT,
            approved_by TEXT,
            correlated_incidents TEXT,
            postmortem TEXT,
            created_at TEXT NOT NULL,
            resolved_at TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_incidents_alertname ON incidents(alertname);
        CREATE INDEX IF NOT EXISTS idx_incidents_created_at ON incidents(created_at);
        CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);
    """)
    conn.commit()


def save_incident(incident: Incident):
    """Save an incident to the database."""
    conn = _get_conn()
    try:
        diag = incident.diagnosis
        conn.execute("""
            INSERT OR REPLACE INTO incidents (
                incident_id, alertname, severity, instance, job,
                description, summary, labels, annotations,
                status, root_cause, confidence, remediation_steps,
                runbook_sources, reasoning, approved_by,
                correlated_incidents, postmortem, created_at, resolved_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            incident.incident_id,
            incident.alert.alertname,
            incident.alert.severity.value,
            incident.alert.instance,
            incident.alert.job,
            incident.alert.description,
            incident.alert.summary,
            json.dumps(incident.alert.labels),
            json.dumps(incident.alert.annotations),
            incident.status.value,
            diag.root_cause if diag else None,
            diag.confidence if diag else None,
            json.dumps([{
                "step_number": s.step_number,
                "action": s.action,
                "command": s.command,
                "expected_outcome": s.expected_outcome,
                "risk_level": s.risk_level,
            } for s in diag.remediation_steps]) if diag else None,
            json.dumps(diag.runbook_sources) if diag else None,
            diag.reasoning if diag else None,
            incident.approved_by,
            json.dumps(incident.past_incidents_correlated),
            incident.postmortem,
            incident.created_at.isoformat(),
            incident.resolved_at.isoformat() if incident.resolved_at else None,
        ))
        conn.commit()
    finally:
        conn.close()


def get_recent_incidents(hours: int = 24) -> List[Incident]:
    """Retrieve incidents from the past N hours."""
    conn = _get_conn()
    try:
        cutoff = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
        rows = conn.execute(
            "SELECT * FROM incidents WHERE created_at > ? ORDER BY created_at DESC",
            (cutoff,),
        ).fetchall()
        return [_row_to_incident(row) for row in rows]
    finally:
        conn.close()


def update_incident(incident_id: str, updates: dict):
    """Update specific fields on an incident."""
    conn = _get_conn()
    try:
        allowed_fields = {"status", "approved_by", "resolved_at", "postmortem"}
        filtered = {k: v for k, v in updates.items() if k in allowed_fields}
        if not filtered:
            return

        set_clause = ", ".join(f"{k} = ?" for k in filtered)
        values = list(filtered.values()) + [incident_id]
        conn.execute(
            f"UPDATE incidents SET {set_clause} WHERE incident_id = ?",
            values,
        )
        conn.commit()
    finally:
        conn.close()


def _row_to_incident(row: sqlite3.Row) -> Incident:
    """Convert a database row to an Incident object."""
    severity_map = {
        "critical": Severity.CRITICAL,
        "warning": Severity.WARNING,
        "info": Severity.INFO,
    }

    alert = Alert(
        alertname=row["alertname"],
        severity=severity_map.get(row["severity"], Severity.WARNING),
        instance=row["instance"] or "",
        job=row["job"] or "",
        description=row["description"] or "",
        summary=row["summary"] or "",
        labels=json.loads(row["labels"]) if row["labels"] else {},
        annotations=json.loads(row["annotations"]) if row["annotations"] else {},
    )

    diagnosis = None
    if row["root_cause"]:
        steps_data = json.loads(row["remediation_steps"]) if row["remediation_steps"] else []
        diagnosis = Diagnosis(
            root_cause=row["root_cause"],
            confidence=row["confidence"] or 0.0,
            remediation_steps=[
                RemediationStep(**s) for s in steps_data
            ],
            runbook_sources=json.loads(row["runbook_sources"]) if row["runbook_sources"] else [],
            reasoning=row["reasoning"] or "",
        )

    status_map = {s.value: s for s in IncidentStatus}

    return Incident(
        incident_id=row["incident_id"],
        alert=alert,
        diagnosis=diagnosis,
        status=status_map.get(row["status"], IncidentStatus.OPEN),
        created_at=datetime.fromisoformat(row["created_at"]),
        resolved_at=datetime.fromisoformat(row["resolved_at"]) if row["resolved_at"] else None,
        approved_by=row["approved_by"],
        past_incidents_correlated=json.loads(row["correlated_incidents"]) if row["correlated_incidents"] else [],
        postmortem=row["postmortem"],
    )
