"""LLM client for generating incident diagnoses.

Supports two modes:
1. Azure OpenAI / OpenAI API (production)
2. Mock mode (demo — returns realistic pre-built responses)

The mock mode returns deterministic responses based on alert type,
allowing full pipeline demos without API keys.
"""

import json
import logging
import os
from typing import List, Optional

from .models import Alert, Diagnosis, Incident, RemediationStep

logger = logging.getLogger(__name__)

USE_MOCK = os.getenv("USE_MOCK_LLM", "true").lower() == "true"


def generate_diagnosis(
    alert: Alert,
    runbook_context: str,
    past_incidents: List[Incident],
) -> Diagnosis:
    """Generate a diagnosis for the given alert using LLM + RAG context."""
    if USE_MOCK:
        return _mock_diagnosis(alert, runbook_context, past_incidents)
    return _api_diagnosis(alert, runbook_context, past_incidents)


def _build_prompt(
    alert: Alert,
    runbook_context: str,
    past_incidents: List[Incident],
) -> str:
    """Build the LLM prompt with alert context, runbooks, and history."""
    past_context = ""
    if past_incidents:
        past_entries = []
        for inc in past_incidents[:3]:
            past_entries.append(
                f"- {inc.alert.alertname} on {inc.alert.instance} "
                f"(status: {inc.status.value})"
            )
        past_context = f"\n\nPast related incidents:\n" + "\n".join(past_entries)

    return f"""You are an SRE incident response assistant. Analyze the following alert
and provide a diagnosis with remediation steps.

ALERT:
- Name: {alert.alertname}
- Severity: {alert.severity.value}
- Instance: {alert.instance}
- Service: {alert.job}
- Description: {alert.description}
- Summary: {alert.summary}

RELEVANT RUNBOOKS:
{runbook_context}
{past_context}

Provide your analysis in the following JSON format:
{{
    "root_cause": "Brief description of the likely root cause",
    "confidence": 0.85,
    "reasoning": "Step-by-step reasoning for your diagnosis",
    "remediation_steps": [
        {{
            "step_number": 1,
            "action": "What to do",
            "command": "kubectl command or script to run (optional)",
            "expected_outcome": "What should happen after this step",
            "risk_level": "low|medium|high"
        }}
    ],
    "runbook_sources": ["source-file.md"]
}}

Be specific. If the runbooks provide exact commands, use them.
Set confidence lower if the alert description is ambiguous.
Set risk_level to "high" for any destructive actions (restart, delete, scale down)."""


def _api_diagnosis(
    alert: Alert,
    runbook_context: str,
    past_incidents: List[Incident],
) -> Diagnosis:
    """Generate diagnosis using Azure OpenAI or OpenAI API."""
    try:
        from openai import AzureOpenAI, OpenAI

        api_type = os.getenv("OPENAI_API_TYPE", "openai")
        prompt = _build_prompt(alert, runbook_context, past_incidents)

        if api_type == "azure":
            client = AzureOpenAI(
                api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview"),
                azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
            )
            model = os.getenv("AZURE_CHAT_DEPLOYMENT", "gpt-4")
        else:
            client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            model = os.getenv("OPENAI_CHAT_MODEL", "gpt-4")

        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are an expert SRE incident response assistant."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            response_format={"type": "json_object"},
        )

        result = json.loads(response.choices[0].message.content)
        return _parse_llm_response(result)

    except Exception as e:
        logger.error(f"LLM API call failed: {e}. Falling back to mock.")
        return _mock_diagnosis(alert, runbook_context, past_incidents)


def _parse_llm_response(result: dict) -> Diagnosis:
    """Parse the LLM JSON response into a Diagnosis object."""
    steps = [
        RemediationStep(
            step_number=s.get("step_number", i + 1),
            action=s["action"],
            command=s.get("command"),
            expected_outcome=s.get("expected_outcome", ""),
            risk_level=s.get("risk_level", "low"),
        )
        for i, s in enumerate(result.get("remediation_steps", []))
    ]

    confidence = float(result.get("confidence", 0.5))

    return Diagnosis(
        root_cause=result.get("root_cause", "Unable to determine"),
        confidence=confidence,
        remediation_steps=steps,
        runbook_sources=result.get("runbook_sources", []),
        reasoning=result.get("reasoning", ""),
        requires_human_approval=confidence < 0.9 or any(
            s.risk_level == "high" for s in steps
        ),
    )


# --- Mock Responses ---

MOCK_DIAGNOSES = {
    "HighCPUUsage": Diagnosis(
        root_cause="Application thread pool exhaustion causing CPU saturation. "
                   "The order-processing worker is stuck in a retry loop against "
                   "an unresponsive downstream service.",
        confidence=0.87,
        remediation_steps=[
            RemediationStep(1, "Identify the pod with highest CPU usage",
                          "kubectl top pods -n production --sort-by=cpu | head -5",
                          "See which pods are consuming the most CPU", "low"),
            RemediationStep(2, "Check the application logs for retry loops",
                          "kubectl logs <pod-name> -n production --tail=100 | grep -i retry",
                          "Find evidence of retry storms", "low"),
            RemediationStep(3, "Restart the affected pod to clear the stuck thread pool",
                          "kubectl delete pod <pod-name> -n production",
                          "Pod restarts with fresh thread pool, CPU drops", "medium"),
            RemediationStep(4, "If CPU remains high after restart, scale horizontally",
                          "kubectl scale deployment order-processor -n production --replicas=5",
                          "Load distributed across more pods", "low"),
        ],
        runbook_sources=["high-cpu.md"],
        reasoning="The alert indicates sustained CPU above 90%. Combined with the runbook "
                  "guidance on thread pool exhaustion, the most likely cause is a retry loop. "
                  "Past incidents with this alert were resolved by pod restart 3 out of 4 times.",
        requires_human_approval=True,
    ),
    "PodCrashLooping": Diagnosis(
        root_cause="OOM kill due to memory leak in the application. The pod is being "
                   "killed by the kernel OOM killer and restarted by Kubernetes, "
                   "creating a crash loop.",
        confidence=0.92,
        remediation_steps=[
            RemediationStep(1, "Check pod status and restart count",
                          "kubectl describe pod <pod-name> -n production | grep -A5 'State:'",
                          "See OOMKilled in the last state reason", "low"),
            RemediationStep(2, "Check memory usage trend before the crash",
                          "kubectl top pod <pod-name> -n production",
                          "Memory usage near the limit", "low"),
            RemediationStep(3, "Temporarily increase memory limit to stabilize",
                          "kubectl patch deployment <deploy> -n production -p "
                          "'{\"spec\":{\"template\":{\"spec\":{\"containers\":[{\"name\":\"app\","
                          "\"resources\":{\"limits\":{\"memory\":\"1Gi\"}}}]}}}}'",
                          "Pod runs with higher memory limit, stops OOM-killing", "medium"),
            RemediationStep(4, "File a bug to investigate the memory leak",
                          None, "Engineering team investigates root cause", "low"),
        ],
        runbook_sources=["pod-crashloop.md"],
        reasoning="CrashLoopBackOff with OOMKilled reason is a textbook memory leak pattern. "
                  "The runbook recommends increasing memory limits as an immediate mitigation "
                  "while the underlying leak is investigated.",
        requires_human_approval=False,
    ),
    "DatabaseConnectionExhausted": Diagnosis(
        root_cause="Database connection pool exhausted. The application has leaked "
                   "connections by not closing them after use, or a sudden traffic "
                   "spike exceeded the pool size.",
        confidence=0.83,
        remediation_steps=[
            RemediationStep(1, "Check current connection count on the database",
                          "psql -h $DB_HOST -c \"SELECT count(*) FROM pg_stat_activity WHERE state='active';\"",
                          "See current active connections vs max_connections", "low"),
            RemediationStep(2, "Identify which application pods hold the most connections",
                          "psql -h $DB_HOST -c \"SELECT application_name, count(*) FROM pg_stat_activity GROUP BY 1 ORDER BY 2 DESC;\"",
                          "Find the service holding leaked connections", "low"),
            RemediationStep(3, "Kill idle connections older than 10 minutes",
                          "psql -h $DB_HOST -c \"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE state='idle' AND query_start < now() - interval '10 minutes';\"",
                          "Free up connection slots", "high"),
            RemediationStep(4, "Rolling restart of the application to reset all connection pools",
                          "kubectl rollout restart deployment/app -n production",
                          "Fresh connection pools established", "medium"),
        ],
        runbook_sources=["db-connection-exhausted.md"],
        reasoning="Alert indicates connection pool at 100% utilization. The runbook identifies "
                  "two common causes: connection leak (check idle connections) and traffic spike "
                  "(check connection count timeline). Step 3 has high risk because terminating "
                  "active queries could cause user-facing errors.",
        requires_human_approval=True,
    ),
}

DEFAULT_DIAGNOSIS = Diagnosis(
    root_cause="Unable to determine root cause from available data. "
               "Manual investigation required.",
    confidence=0.35,
    remediation_steps=[
        RemediationStep(1, "Check service health and recent deployments",
                       "kubectl get pods -n production && kubectl rollout history deployment/app -n production",
                       "Identify any recent changes or unhealthy pods", "low"),
        RemediationStep(2, "Review application logs for errors",
                       "kubectl logs -l app=<service> -n production --tail=200 | grep -i error",
                       "Find error patterns", "low"),
        RemediationStep(3, "Check monitoring dashboards for anomalies",
                       None, "Visual inspection of Grafana dashboards", "low"),
    ],
    runbook_sources=[],
    reasoning="No matching runbook found for this alert type. Providing generic "
              "investigation steps. Manual triage recommended.",
    requires_human_approval=True,
)


def _mock_diagnosis(
    alert: Alert,
    runbook_context: str,
    past_incidents: List[Incident],
) -> Diagnosis:
    """Return a pre-built diagnosis based on alert type."""
    diagnosis = MOCK_DIAGNOSES.get(alert.alertname, DEFAULT_DIAGNOSIS)

    # Boost confidence if we've seen this before
    if past_incidents:
        resolved_matches = [
            inc for inc in past_incidents
            if inc.alert.alertname == alert.alertname
            and inc.status.value == "resolved"
        ]
        if resolved_matches:
            boosted_confidence = min(0.95, diagnosis.confidence + 0.05 * len(resolved_matches))
            diagnosis = Diagnosis(
                root_cause=diagnosis.root_cause,
                confidence=boosted_confidence,
                remediation_steps=diagnosis.remediation_steps,
                runbook_sources=diagnosis.runbook_sources,
                reasoning=diagnosis.reasoning + f" (confidence boosted by {len(resolved_matches)} similar resolved incidents)",
                requires_human_approval=boosted_confidence < 0.9,
            )

    return diagnosis
