"""Alert handler — receives webhooks from Prometheus Alertmanager.

This is the entry point of the incident response pipeline:
1. Receive alert webhook from Alertmanager
2. Parse and normalize the alert
3. Check for duplicate/correlated incidents
4. Retrieve relevant runbooks via RAG
5. Generate diagnosis via LLM
6. Route to notification system for human-in-the-loop approval
"""

import json
import logging
import uuid
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .models import Alert, Severity, Incident, IncidentStatus
from .correlator import correlate_with_past_incidents
from .llm_client import generate_diagnosis
from .confidence import should_auto_execute
from ..rag_pipeline.retriever import retrieve_for_alert, format_context
from ..notification.router import route_notification
from ..storage.incident_store import save_incident, get_recent_incidents

logger = logging.getLogger(__name__)

app = FastAPI(title="AIOps Incident Response", version="1.0.0")


@app.post("/webhook/alert")
async def handle_alert(request: Request):
    """Receive and process Alertmanager webhook."""
    payload = await request.json()
    results = []

    for alert_data in payload.get("alerts", []):
        try:
            incident = await process_alert(alert_data)
            results.append({
                "incident_id": incident.incident_id,
                "status": incident.status.value,
                "confidence": incident.diagnosis.confidence if incident.diagnosis else 0,
            })
        except Exception as e:
            logger.error(f"Failed to process alert: {e}", exc_info=True)
            results.append({"error": str(e)})

    return JSONResponse(content={"processed": len(results), "results": results})


async def process_alert(alert_data: dict) -> Incident:
    """Full processing pipeline for a single alert."""
    # Step 1: Parse alert
    alert = parse_alert(alert_data)
    logger.info(f"Processing alert: {alert.alertname} ({alert.severity.value})")

    # Step 2: Create incident
    incident = Incident(
        incident_id=f"INC-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}",
        alert=alert,
        status=IncidentStatus.INVESTIGATING,
    )

    # Step 3: Correlate with past incidents
    past_incidents = get_recent_incidents(hours=72)
    correlated = correlate_with_past_incidents(alert, past_incidents)
    incident.past_incidents_correlated = [inc.incident_id for inc in correlated]

    if correlated:
        logger.info(f"Correlated with {len(correlated)} past incidents")

    # Step 4: Retrieve relevant runbooks
    retrieval_results = retrieve_for_alert(alert_data)
    context = format_context(retrieval_results)

    # Step 5: Generate diagnosis via LLM
    diagnosis = generate_diagnosis(
        alert=alert,
        runbook_context=context,
        past_incidents=correlated,
    )
    incident.diagnosis = diagnosis

    # Step 6: Determine if auto-execution is safe
    if should_auto_execute(diagnosis):
        incident.status = IncidentStatus.MITIGATING
        logger.info(f"Auto-executing remediation (confidence: {diagnosis.confidence:.2f})")
    else:
        incident.status = IncidentStatus.INVESTIGATING
        logger.info(f"Requesting human approval (confidence: {diagnosis.confidence:.2f})")

    # Step 7: Save and notify
    save_incident(incident)
    await route_notification(incident)

    return incident


def parse_alert(alert_data: dict) -> Alert:
    """Parse an Alertmanager alert payload into our Alert model."""
    labels = alert_data.get("labels", {})
    annotations = alert_data.get("annotations", {})

    severity_str = labels.get("severity", "warning").lower()
    severity_map = {
        "critical": Severity.CRITICAL,
        "warning": Severity.WARNING,
        "info": Severity.INFO,
    }

    return Alert(
        alertname=labels.get("alertname", "Unknown"),
        severity=severity_map.get(severity_str, Severity.WARNING),
        instance=labels.get("instance", "unknown"),
        job=labels.get("job", "unknown"),
        description=annotations.get("description", ""),
        summary=annotations.get("summary", ""),
        labels=labels,
        annotations=annotations,
        starts_at=alert_data.get("startsAt", ""),
        fingerprint=alert_data.get("fingerprint", ""),
    )


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "aiops-incident-response"}


@app.get("/incidents")
async def list_incidents():
    """List recent incidents."""
    incidents = get_recent_incidents(hours=24)
    return {
        "count": len(incidents),
        "incidents": [
            {
                "incident_id": inc.incident_id,
                "alertname": inc.alert.alertname,
                "severity": inc.alert.severity.value,
                "status": inc.status.value,
                "created_at": inc.created_at.isoformat(),
                "confidence": inc.diagnosis.confidence if inc.diagnosis else 0,
            }
            for inc in incidents
        ],
    }
