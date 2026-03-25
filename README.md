# GenAI-Powered Incident Response & Runbook Automation

An AI-enhanced incident management system that uses RAG (Retrieval-Augmented Generation) to auto-diagnose Prometheus alerts, correlate with past incidents, suggest remediation steps from indexed runbooks, and generate post-incident reviews. Includes human-in-the-loop approval with configurable confidence thresholds.

## What This Is

When a Prometheus alert fires, this system:

1. Retrieves relevant runbooks from a vector database (ChromaDB)
2. Correlates with past incidents from the last 72 hours
3. Generates a diagnosis with specific remediation commands via LLM
4. Evaluates confidence and routes for auto-execution or human approval
5. Sends notifications via Slack or CLI with interactive approval buttons
6. Auto-generates a post-incident review after resolution

The entire flow from alert to diagnosis takes under 10 seconds.

## Quick Start

```bash
# Start the stack
make up

# Index runbooks into the vector database
make ingest

# Fire a test alert and watch the AI diagnose it
make fire-cpu
```

Runs fully offline with mock LLM and embeddings. No API keys needed.

## Architecture

```mermaid
graph TB
    PM[Prometheus] -->|alert rules| AM[Alertmanager]
    AM -->|webhook| AH[Alert Handler]
    AH --> CORR[Correlator]
    AH --> RAG[RAG Retriever]
    AH --> LLM[LLM Client]
    RAG --> VDB[(ChromaDB\nVector Store)]
    CORR --> DB[(SQLite\nIncident Store)]
    LLM --> CONF[Confidence Evaluator]
    CONF -->|above threshold| EXEC[Auto-Execute]
    CONF -->|below threshold| NOTIFY[Slack / CLI\nHuman Approval]
    NOTIFY -->|approved| EXEC
    EXEC --> POST[Postmortem Generator]
    RB[Runbooks] -->|ingest + embed| VDB
```

See [docs/architecture.md](docs/architecture.md) for detailed diagrams and data flow.

## Demo Scenarios

```bash
make fire-cpu      # HighCPUUsage — 87% confidence, needs approval
make fire-crash    # PodCrashLooping — 92% confidence, auto-executes
make fire-db       # DatabaseConnectionExhausted — high-risk step, forces approval
```

Each scenario demonstrates a different aspect of the confidence and approval system. See [docs/demo-walkthrough.md](docs/demo-walkthrough.md).

## Key Design Decisions

| Decision | Rationale |
|---|---|
| RAG over fine-tuning | Runbooks update weekly; re-indexing takes seconds vs hours for fine-tuning |
| ChromaDB over Pinecone | Scale-appropriate; runs locally, no cloud dependency for demo |
| Confidence thresholds | Prevents AI from executing risky actions without human oversight |
| Mock mode | Full pipeline runs without API keys for demos and interviews |
| Dual notification (Slack + CLI) | CLI fallback allows demos without Slack workspace setup |

## Project Structure

```
├── src/
│   ├── rag_pipeline/
│   │   ├── embeddings.py          # Mock + API embedding generation
│   │   ├── ingest.py              # Runbook chunking and indexing
│   │   └── retriever.py           # Semantic search against ChromaDB
│   ├── incident_processor/
│   │   ├── alert_handler.py       # FastAPI webhook + orchestration
│   │   ├── correlator.py          # Past incident matching
│   │   ├── llm_client.py          # LLM diagnosis (mock + API)
│   │   ├── confidence.py          # Auto-execute threshold logic
│   │   └── models.py              # Data models
│   ├── notification/
│   │   ├── slack_bot.py           # Slack Block Kit notifications
│   │   ├── cli_notifier.py        # Terminal-based notifications
│   │   ├── approval_flow.py       # Approve/reject/escalate handlers
│   │   └── router.py              # Routes to Slack or CLI
│   ├── postmortem/
│   │   └── generator.py           # Auto post-incident review
│   └── storage/
│       ├── incident_store.py      # SQLite incident database
│       └── schema.sql             # Database schema
├── runbooks/                      # Markdown runbooks (indexed by RAG)
├── mock_alerts/                   # Realistic Alertmanager payloads
├── prometheus/                    # Prometheus + Alertmanager config
├── scripts/
│   └── fire_alert.sh              # Trigger alerts for demo
├── docs/                          # Design doc, architecture, sequence diagram
├── tests/                         # Unit tests
├── docker-compose.yml
└── Makefile
```

## Technologies

- **Language:** Python (FastAPI)
- **Vector Database:** ChromaDB
- **LLM:** Azure OpenAI / OpenAI (with mock fallback)
- **Alert Source:** Prometheus + Alertmanager
- **Notification:** Slack Bolt + CLI fallback
- **Storage:** SQLite (demo), PostgreSQL (production)
- **Orchestration:** Docker Compose

## Documentation

- [Design Document](docs/design-doc.md) -- RAG vs fine-tuning, confidence thresholds, trade-offs
- [Architecture](docs/architecture.md) -- system diagram with Mermaid
- [Sequence Diagram](docs/sequence-diagram.md) -- alert to remediation flow
- [Demo Walkthrough](docs/demo-walkthrough.md) -- step-by-step demo script
