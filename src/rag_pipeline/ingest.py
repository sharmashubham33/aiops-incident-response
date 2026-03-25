"""Runbook ingestion into the vector database.

Reads markdown runbook files, chunks them, generates embeddings,
and stores them in ChromaDB for semantic retrieval.

Usage:
    python -m src.rag_pipeline.ingest
    python -m src.rag_pipeline.ingest --runbooks-dir ./runbooks
"""

import argparse
import os
import re
from typing import List, Dict

import chromadb

from .embeddings import get_embedding

CHROMADB_DIR = os.getenv("CHROMADB_DIR", "./data/chromadb")
COLLECTION_NAME = "runbooks"


def load_runbook(filepath: str) -> Dict:
    """Load a runbook markdown file and extract metadata."""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    filename = os.path.basename(filepath)
    title = filename.replace(".md", "").replace("-", " ").title()

    # Extract title from first heading if present
    title_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
    if title_match:
        title = title_match.group(1)

    return {
        "filename": filename,
        "title": title,
        "content": content,
        "filepath": filepath,
    }


def chunk_runbook(runbook: Dict, chunk_size: int = 500, overlap: int = 100) -> List[Dict]:
    """Split a runbook into overlapping chunks for embedding.

    Chunks at section boundaries (## headings) when possible,
    falling back to character-level chunking for long sections.
    """
    content = runbook["content"]
    sections = re.split(r"(?=^##\s)", content, flags=re.MULTILINE)
    chunks = []

    for section in sections:
        section = section.strip()
        if not section:
            continue

        if len(section) <= chunk_size:
            chunks.append({
                "text": section,
                "source": runbook["filename"],
                "title": runbook["title"],
            })
        else:
            # Split long sections into overlapping chunks
            words = section.split()
            current_chunk = []
            current_len = 0

            for word in words:
                current_chunk.append(word)
                current_len += len(word) + 1

                if current_len >= chunk_size:
                    chunk_text = " ".join(current_chunk)
                    chunks.append({
                        "text": chunk_text,
                        "source": runbook["filename"],
                        "title": runbook["title"],
                    })
                    # Keep overlap words for context continuity
                    overlap_words = max(1, overlap // 5)
                    current_chunk = current_chunk[-overlap_words:]
                    current_len = sum(len(w) + 1 for w in current_chunk)

            if current_chunk:
                chunks.append({
                    "text": " ".join(current_chunk),
                    "source": runbook["filename"],
                    "title": runbook["title"],
                })

    return chunks


def ingest_runbooks(runbooks_dir: str = "./runbooks") -> int:
    """Ingest all runbook files into ChromaDB.

    Returns the number of chunks indexed.
    """
    client = chromadb.PersistentClient(path=CHROMADB_DIR)

    # Delete existing collection to re-index cleanly
    try:
        client.delete_collection(COLLECTION_NAME)
    except ValueError:
        pass

    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"description": "Indexed runbooks for incident response RAG"},
    )

    all_chunks = []
    runbook_files = [
        f for f in os.listdir(runbooks_dir) if f.endswith(".md")
    ]

    print(f"Found {len(runbook_files)} runbook files")

    for filename in runbook_files:
        filepath = os.path.join(runbooks_dir, filename)
        runbook = load_runbook(filepath)
        chunks = chunk_runbook(runbook)
        all_chunks.extend(chunks)
        print(f"  {filename}: {len(chunks)} chunks")

    if not all_chunks:
        print("No chunks to index.")
        return 0

    # Generate embeddings and add to ChromaDB
    ids = [f"chunk-{i}" for i in range(len(all_chunks))]
    documents = [c["text"] for c in all_chunks]
    metadatas = [{"source": c["source"], "title": c["title"]} for c in all_chunks]
    embeddings = [get_embedding(doc) for doc in documents]

    collection.add(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings,
    )

    print(f"\nIndexed {len(all_chunks)} chunks from {len(runbook_files)} runbooks")
    return len(all_chunks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest runbooks into vector DB")
    parser.add_argument("--runbooks-dir", default="./runbooks")
    args = parser.parse_args()
    ingest_runbooks(args.runbooks_dir)
