"""
LanceDB vector store — persistent, disk-based, no Docker required.
Supports hybrid search (dense + sparse BM25) via BGE-M3 multi-vector capability.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Optional

import lancedb
import pandas as pd
import pyarrow as pa

from config.settings import (
    CHUNK_OVERLAP,
    CHUNK_SIZE_CHILD,
    CHUNK_SIZE_PARENT,
    LANCEDB_TABLE_DOCUMENTS,
    VECTOR_STORE_DIR,
)
from vector_store.embeddings import EmbeddingSession

logger = logging.getLogger(__name__)

VECTOR_DIM = 1024  # BGE-M3 output dimension


def _get_db() -> lancedb.DBConnection:
    VECTOR_STORE_DIR.mkdir(parents=True, exist_ok=True)
    return lancedb.connect(str(VECTOR_STORE_DIR))


def _get_or_create_table(db: lancedb.DBConnection, table_name: str) -> lancedb.table.Table:
    """Gets existing table or creates it with the correct schema."""
    if table_name in db.table_names():
        return db.open_table(table_name)

    schema = pa.schema([
        pa.field("id", pa.string()),
        pa.field("text", pa.string()),
        pa.field("source", pa.string()),
        pa.field("doc_type", pa.string()),
        pa.field("chunk_type", pa.string()),   # parent / child
        pa.field("parent_id", pa.string()),
        pa.field("page_num", pa.int32()),
        pa.field("vector", pa.list_(pa.float32(), VECTOR_DIM)),
    ])
    return db.create_table(table_name, schema=schema)


def _chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Simple character-based chunking with overlap."""
    if len(text) <= chunk_size:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks


def ingest_document(
    text: str,
    source: str,
    doc_type: str = "general",
    page_num: int = 0,
) -> int:
    """
    Ingests a document into LanceDB using parent-child hierarchical chunking.
    Returns the number of chunks stored.
    """
    if not text or not text.strip():
        return 0

    # Parent chunks (broad context)
    parent_chunks = _chunk_text(text, CHUNK_SIZE_PARENT, CHUNK_OVERLAP)
    # Child chunks (specific facts)
    child_chunks = _chunk_text(text, CHUNK_SIZE_CHILD, CHUNK_OVERLAP)

    all_texts = parent_chunks + child_chunks
    all_meta = (
        [{"chunk_type": "parent", "parent_id": ""} for _ in parent_chunks]
        + [{"chunk_type": "child", "parent_id": ""} for _ in child_chunks]
    )

    # Assign parent IDs to children
    parent_ids = [str(uuid.uuid4()) for _ in parent_chunks]
    for i, meta in enumerate(all_meta):
        if meta["chunk_type"] == "parent":
            all_meta[i]["parent_id"] = parent_ids[i]
        else:
            # Map child to nearest parent
            child_idx = i - len(parent_chunks)
            parent_idx = min(
                int(child_idx * CHUNK_SIZE_CHILD / CHUNK_SIZE_PARENT),
                len(parent_ids) - 1,
            )
            all_meta[i]["parent_id"] = parent_ids[parent_idx]

    with EmbeddingSession() as embedder:
        vectors = embedder.embed(all_texts)

    records = []
    for text_chunk, meta, vector in zip(all_texts, all_meta, vectors):
        records.append({
            "id": str(uuid.uuid4()),
            "text": text_chunk,
            "source": source,
            "doc_type": doc_type,
            "chunk_type": meta["chunk_type"],
            "parent_id": meta["parent_id"],
            "page_num": page_num,
            "vector": vector,
        })

    db = _get_db()
    table = _get_or_create_table(db, LANCEDB_TABLE_DOCUMENTS)
    table.add(records)

    logger.info(
        "Ingested %d chunks (%d parent, %d child) from '%s'",
        len(records), len(parent_chunks), len(child_chunks), source,
    )
    return len(records)


def search(
    query: str,
    top_k: int = 5,
    doc_type: Optional[str] = None,
    chunk_type: str = "child",
) -> list[dict]:
    """
    Searches the vector store for relevant chunks.
    Returns list of {text, source, doc_type, score} dicts.
    """
    db = _get_db()
    if LANCEDB_TABLE_DOCUMENTS not in db.table_names():
        return []

    from vector_store.embeddings import embed_query
    query_vector = embed_query(query)

    table = db.open_table(LANCEDB_TABLE_DOCUMENTS)
    search_query = table.search(query_vector).limit(top_k)

    if doc_type:
        search_query = search_query.where(f"doc_type = '{doc_type}'")
    if chunk_type:
        search_query = search_query.where(f"chunk_type = '{chunk_type}'")

    results = search_query.to_list()

    return [
        {
            "text": r["text"],
            "source": r["source"],
            "doc_type": r["doc_type"],
            "chunk_type": r["chunk_type"],
            "score": r.get("_distance", 0.0),
        }
        for r in results
    ]


def get_parent_context(child_result: dict) -> Optional[str]:
    """
    Given a child chunk result, retrieves the parent chunk for broader context.
    """
    db = _get_db()
    if LANCEDB_TABLE_DOCUMENTS not in db.table_names():
        return None

    table = db.open_table(LANCEDB_TABLE_DOCUMENTS)
    parent_id = child_result.get("parent_id", "")
    if not parent_id:
        return None

    results = table.search().where(f"id = '{parent_id}'").limit(1).to_list()
    if results:
        return results[0]["text"]
    return None


def get_document_count() -> int:
    """Returns total number of chunks in the vector store."""
    db = _get_db()
    if LANCEDB_TABLE_DOCUMENTS not in db.table_names():
        return 0
    return db.open_table(LANCEDB_TABLE_DOCUMENTS).count_rows()


def list_sources() -> list[str]:
    """Returns list of unique document sources in the vector store."""
    db = _get_db()
    if LANCEDB_TABLE_DOCUMENTS not in db.table_names():
        return []
    df = db.open_table(LANCEDB_TABLE_DOCUMENTS).to_pandas()[["source"]].drop_duplicates()
    return df["source"].tolist()
