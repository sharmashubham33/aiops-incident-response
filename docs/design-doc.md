# Design Document: GenAI-Powered Incident Response

## Problem Statement

When an alert fires at 3 AM, the on-call engineer has to: read the alert, find the relevant runbook, correlate with past incidents, figure out what changed, decide on a fix, and execute it. This takes 15-30 minutes for a senior engineer and longer for someone less experienced. During that time, customers are affected.

We built a system that does the first four steps automatically in under 10 seconds.

## Goals

1. Auto-diagnose alerts by retrieving relevant runbooks via RAG and generating a diagnosis with an LLM
2. Correlate new alerts with past incidents to detect patterns and boost confidence
3. Suggest specific remediation steps with risk levels
4. Human-in-the-loop approval for anything above low risk
5. Auto-generate post-incident reviews from incident data

## Architecture Decisions

### Why RAG over Fine-Tuning

Fine-tuning an LLM on our runbooks would embed the knowledge into the model weights. Problems:
- Runbooks change weekly. Fine-tuning takes hours and costs money each time.
- No attribution. The model can't tell you which runbook it used.
- Hallucination risk. The model might generate plausible-sounding but wrong remediation steps.

RAG solves all three. Runbooks are indexed in a vector database. When an alert fires, we retrieve the most relevant chunks and include them in the LLM prompt. The model sees the actual runbook text, can cite it, and updates happen by re-indexing (seconds, not hours).

### Why ChromaDB over Pinecone/Weaviate

ChromaDB runs locally with zero configuration. For a production deployment with thousands of runbooks, we'd use Pinecone (managed, scales automatically) or Weaviate (self-hosted, more features). For our scale (dozens of runbooks), ChromaDB is the right choice: no cloud dependency, no cost, and the same retrieval API.

### Why Confidence Thresholds

The LLM will always give you an answer. The question is whether that answer is trustworthy enough to act on without a human checking it. Our confidence system considers:
- LLM self-reported confidence (how certain the model is)
- Risk level of remediation steps (restarting a pod vs dropping a database table)
- Historical accuracy (has this diagnosis been correct before?)

Default threshold: 90% confidence required for auto-execution. Any remediation step marked "high risk" bumps the threshold to 95%.

### Why Mock Mode

The system runs fully without any API keys. Mock embeddings use keyword matching for retrieval quality. Mock LLM responses are pre-built diagnoses for common alert types. This means interviewers can clone and run the entire pipeline without signing up for anything.

## Trade-offs

| Decision | Trade-off |
|---|---|
| RAG over fine-tuning | Retrieval quality depends on chunking strategy; may miss context that spans multiple chunks |
| Mock mode | Demo retrieval doesn't show true semantic similarity; keyword matching is a workaround |
| SQLite for storage | Not suitable for multi-instance deployments; production needs PostgreSQL |
| Slack + CLI dual mode | CLI mode can't demonstrate interactive approval buttons |
