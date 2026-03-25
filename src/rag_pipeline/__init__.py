"""RAG pipeline for runbook retrieval."""

from .retriever import retrieve, retrieve_for_alert, format_context
from .ingest import ingest_runbooks
from .embeddings import get_embedding
