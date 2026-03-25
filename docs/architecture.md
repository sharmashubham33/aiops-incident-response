# Architecture

## System Overview

```mermaid
graph TB
    subgraph "Alert Source"
        PM[Prometheus] -->|evaluate rules| AM[Alertmanager]
    end

    subgraph "AIOps Engine"
        AM -->|webhook POST| AH[Alert Handler]
        AH --> CORR[Correlator]
        AH --> RAG[RAG Retriever]
        RAG --> VDB[(ChromaDB<br/>Vector Store)]
        CORR --> DB[(SQLite<br/>Incident Store)]
        AH --> LLM[LLM Client]
        LLM --> CONF[Confidence<br/>Evaluator]
    end

    subgraph "Notification"
        CONF -->|auto-execute| EXEC[Execute Steps]
        CONF -->|needs approval| SLACK[Slack Bot]
        CONF -->|needs approval| CLI[CLI Notifier]
        SLACK -->|approve/reject| APPROVAL[Approval Flow]
    end

    subgraph "Post-Incident"
        APPROVAL --> PM_GEN[Postmortem Generator]
    end

    subgraph "Knowledge Base"
        RB[Runbooks<br/>Markdown Files] -->|ingest| VDB
    end
```

## Data Flow

### Alert → Diagnosis (< 10 seconds)

1. **Prometheus** evaluates alerting rules every 15 seconds
2. When a rule fires, **Alertmanager** groups alerts, applies routing rules, and sends a webhook to the AIOps app
3. **Alert Handler** parses the webhook payload into a structured Alert object
4. **Correlator** searches the incident database for past incidents with the same alert name, service, or instance
5. **RAG Retriever** generates an embedding of the alert description and queries ChromaDB for similar runbook chunks
6. **LLM Client** receives the alert, retrieved runbook context, and past incidents, then generates a diagnosis with remediation steps
7. **Confidence Evaluator** checks if auto-execution is safe based on confidence score and step risk levels

### Runbook Ingestion (one-time)

1. Markdown runbooks are loaded from the `runbooks/` directory
2. Each runbook is split into overlapping chunks at section boundaries
3. Chunks are embedded (mock or API) and stored in ChromaDB
4. At query time, the alert description is embedded and matched against stored chunks

## Port Reference

| Service | Port | Purpose |
|---|---|---|
| AIOps App | 8000 | Alert webhook + REST API |
| Prometheus | 9090 | Metrics + alert rule evaluation |
| Alertmanager | 9093 | Alert routing |
