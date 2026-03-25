# Demo Walkthrough

## Prerequisites

- Docker and Docker Compose installed
- Port 8000, 9090, 9093 available

## Step 1: Start the Stack

```bash
make up
```

Wait ~15 seconds for services to initialize.

```bash
make health
```

## Step 2: Index Runbooks

```bash
make ingest
```

This indexes the 4 runbooks into ChromaDB. You should see output like:
```
Found 4 runbook files
  high-cpu.md: 3 chunks
  pod-crashloop.md: 4 chunks
  db-connection-exhausted.md: 3 chunks
  oom-killed.md: 2 chunks
Indexed 12 chunks from 4 runbooks
```

## Step 3: Fire a HighCPUUsage Alert

```bash
make fire-cpu
```

Watch the AIOps app terminal (`make logs`). You'll see a formatted incident notification with:
- Alert details (name, severity, instance)
- AI diagnosis with root cause analysis
- 4 specific remediation steps with kubectl commands
- Confidence score (87%)
- "Requires human approval" because confidence is below 90%

## Step 4: Fire a CrashLoop Alert

```bash
make fire-crash
```

This alert gets a 92% confidence diagnosis. Because confidence is above 90% AND no steps are high-risk, it would auto-execute in production. The CLI shows "Auto-executing remediation."

## Step 5: Fire a Database Connection Alert

```bash
make fire-db
```

This one has a high-risk step (killing database connections). Even though confidence might be high, the high-risk step forces human approval. Explain to the interviewer: "The AI is confident about the diagnosis, but one remediation step involves terminating active database connections, which could cause user-facing errors. So it asks for human approval regardless of confidence."

## Step 6: List Incidents

```bash
make incidents
```

Shows all three incidents with their statuses and confidence scores.

## Step 7: Clean Up

```bash
make clean
```
