"""Semantic retrieval from the runbook vector database.

Given an alert or query, retrieves the most relevant runbook chunks
using embedding similarity search in ChromaDB.
"""

import os
from dataclasses import dataclass
from typing import List, Optional

import chromadb

from .embeddings import get_embedding

CHROMADB_DIR = os.getenv("CHROMADB_DIR", "./data/chromadb")
COLLECTION_NAME = "runbooks"


@dataclass
class RetrievalResult:
    """A single retrieval result from the vector database."""
    text: str
    source: str
    title: str
    score: float


def retrieve(query: str, top_k: int = 3) -> List[RetrievalResult]:
    """Retrieve the most relevant runbook chunks for a query.

    Args:
        query: The search query (alert description, symptoms, etc.)
        top_k: Number of results to return

    Returns:
        List of RetrievalResult ordered by relevance (highest first)
    """
    client = chromadb.PersistentClient(path=CHROMADB_DIR)

    try:
        collection = client.get_collection(COLLECTION_NAME)
    except ValueError:
        print("Runbook collection not found. Run ingestion first.")
        return []

    query_embedding = get_embedding(query)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"],
    )

    if not results["documents"] or not results["documents"][0]:
        return []

    retrieval_results = []
    for doc, meta, distance in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        # ChromaDB returns L2 distance; convert to similarity score
        # Lower distance = more similar, so we invert
        similarity = 1.0 / (1.0 + distance)

        retrieval_results.append(RetrievalResult(
            text=doc,
            source=meta.get("source", "unknown"),
            title=meta.get("title", "unknown"),
            score=similarity,
        ))

    return retrieval_results


def retrieve_for_alert(alert: dict, top_k: int = 3) -> List[RetrievalResult]:
    """Retrieve relevant runbooks for a Prometheus alert.

    Constructs a search query from the alert's labels and annotations,
    then performs semantic retrieval.
    """
    # Build a rich query from alert metadata
    parts = []

    alert_name = alert.get("labels", {}).get("alertname", "")
    if alert_name:
        parts.append(f"Alert: {alert_name}")

    description = alert.get("annotations", {}).get("description", "")
    if description:
        parts.append(description)

    summary = alert.get("annotations", {}).get("summary", "")
    if summary:
        parts.append(summary)

    # Include relevant labels for context
    for label_key in ["service", "instance", "job", "severity"]:
        value = alert.get("labels", {}).get(label_key, "")
        if value:
            parts.append(f"{label_key}: {value}")

    query = " ".join(parts)
    return retrieve(query, top_k=top_k)


def format_context(results: List[RetrievalResult]) -> str:
    """Format retrieval results into a context string for the LLM."""
    if not results:
        return "No relevant runbooks found."

    sections = []
    for i, r in enumerate(results, 1):
        sections.append(
            f"--- Runbook {i}: {r.title} (source: {r.source}, relevance: {r.score:.2f}) ---\n"
            f"{r.text}\n"
        )

    return "\n".join(sections)
