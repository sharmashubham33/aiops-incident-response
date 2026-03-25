# Sequence Diagram: Alert to Remediation

```mermaid
sequenceDiagram
    participant P as Prometheus
    participant AM as Alertmanager
    participant AH as Alert Handler
    participant C as Correlator
    participant R as RAG Retriever
    participant VDB as ChromaDB
    participant LLM as LLM Client
    participant CF as Confidence Check
    participant N as Notifier
    participant H as Human (On-Call)
    participant DB as Incident Store

    P->>AM: Alert fires (HighCPUUsage)
    AM->>AH: POST /webhook/alert

    AH->>DB: Get recent incidents (72h)
    AH->>C: Correlate with past incidents
    C-->>AH: 2 similar incidents found

    AH->>R: Retrieve relevant runbooks
    R->>VDB: Query embeddings
    VDB-->>R: Top 3 runbook chunks
    R-->>AH: Formatted context

    AH->>LLM: Generate diagnosis (alert + runbooks + history)
    LLM-->>AH: Diagnosis (87% confidence, 4 remediation steps)

    AH->>CF: Should auto-execute?
    CF-->>AH: No (87% < 90% threshold)

    AH->>DB: Save incident
    AH->>N: Send notification

    N->>H: Incident notification with approval buttons

    H->>N: Approve remediation
    N->>DB: Update status: mitigating

    Note over AH: Execute remediation steps...

    AH->>DB: Update status: resolved
    AH->>AH: Generate postmortem
```

## What This Diagram Shows Interviewers

1. **Speed:** The entire flow from alert to notification happens in under 10 seconds
2. **Context enrichment:** The LLM doesn't just see the alert — it sees relevant runbooks and past incident history
3. **Safety:** The confidence check prevents auto-execution of risky remediations
4. **Auditability:** Every step is recorded in the incident store
5. **Human control:** The on-call engineer has the final say on anything the AI isn't confident about
