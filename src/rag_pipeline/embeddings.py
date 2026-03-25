"""Embedding generation for the RAG pipeline.

Supports two modes:
1. Azure OpenAI / OpenAI API (production)
2. Local mock embeddings (demo — no API key needed)

The mock mode generates deterministic embeddings based on text hashing,
which produces consistent retrieval results without any API calls.
"""

import hashlib
import os
from typing import List

EMBEDDING_DIM = 384  # Matches sentence-transformers/all-MiniLM-L6-v2
USE_MOCK = os.getenv("USE_MOCK_EMBEDDINGS", "true").lower() == "true"


def get_embedding(text: str) -> List[float]:
    """Generate an embedding vector for the given text."""
    if USE_MOCK:
        return _mock_embedding(text)
    return _api_embedding(text)


def get_embeddings_batch(texts: List[str]) -> List[List[float]]:
    """Generate embeddings for a batch of texts."""
    return [get_embedding(t) for t in texts]


def _mock_embedding(text: str) -> List[float]:
    """Generate a deterministic mock embedding from text content.

    Uses SHA-256 hash to create a reproducible vector. This means
    similar queries won't return similar results (unlike real embeddings),
    but it's sufficient for demoing the pipeline architecture.

    For the demo, we also inject keyword-based signal so that
    queries containing specific terms match the right runbooks.
    """
    text_lower = text.lower()
    base_hash = hashlib.sha256(text_lower.encode()).hexdigest()

    # Convert hex to float values between -1 and 1
    vector = []
    for i in range(0, min(len(base_hash) * 2, EMBEDDING_DIM), 1):
        hex_idx = i % len(base_hash)
        val = (int(base_hash[hex_idx], 16) - 8) / 8.0
        vector.append(val)

    # Pad to full dimension if needed
    while len(vector) < EMBEDDING_DIM:
        vector.append(0.0)

    # Inject keyword signal for demo retrieval quality
    keyword_signals = {
        "cpu": (0, 0.9),
        "memory": (1, 0.9),
        "oom": (1, 0.95),
        "crash": (2, 0.9),
        "crashloop": (2, 0.95),
        "restart": (2, 0.85),
        "database": (3, 0.9),
        "connection": (3, 0.85),
        "db": (3, 0.8),
        "timeout": (4, 0.9),
        "latency": (4, 0.85),
        "slow": (4, 0.8),
        "disk": (5, 0.9),
        "storage": (5, 0.85),
    }
    for keyword, (dim, signal) in keyword_signals.items():
        if keyword in text_lower:
            vector[dim] = signal

    return vector[:EMBEDDING_DIM]


def _api_embedding(text: str) -> List[float]:
    """Generate embedding using Azure OpenAI or OpenAI API."""
    try:
        from openai import AzureOpenAI, OpenAI

        api_type = os.getenv("OPENAI_API_TYPE", "openai")

        if api_type == "azure":
            client = AzureOpenAI(
                api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview"),
                azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
            )
            model = os.getenv("AZURE_EMBEDDING_DEPLOYMENT", "text-embedding-ada-002")
        else:
            client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

        response = client.embeddings.create(input=[text], model=model)
        return response.data[0].embedding

    except ImportError:
        print("openai package not installed. Falling back to mock embeddings.")
        return _mock_embedding(text)
    except Exception as e:
        print(f"API embedding failed: {e}. Falling back to mock.")
        return _mock_embedding(text)
