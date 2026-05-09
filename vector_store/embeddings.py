"""
BGE-M3 embedding model — GPU on-demand.

The model is loaded onto GPU only when needed (ingestion or RAG retrieval),
then explicitly unloaded to free VRAM for the LLM.

Usage:
    with EmbeddingSession() as embedder:
        vectors = embedder.embed(texts)
    # VRAM is freed after the `with` block exits
"""

from __future__ import annotations

import gc
import logging
from typing import Optional

import torch
from sentence_transformers import SentenceTransformer

from config.settings import EMBEDDING_BATCH_SIZE, EMBEDDING_DEVICE, EMBEDDING_MODEL

logger = logging.getLogger(__name__)

_model: Optional[SentenceTransformer] = None


def _load_model() -> SentenceTransformer:
    """Loads BGE-M3 onto GPU."""
    global _model
    if _model is not None:
        return _model

    device = EMBEDDING_DEVICE
    if device == "cuda" and not torch.cuda.is_available():
        logger.warning("CUDA not available, falling back to CPU for embeddings.")
        device = "cpu"

    logger.info("Loading embedding model %s on %s...", EMBEDDING_MODEL, device)
    _model = SentenceTransformer(EMBEDDING_MODEL, device=device)
    logger.info("Embedding model loaded. VRAM used: %.1f MB", _vram_used_mb())
    return _model


def _unload_model() -> None:
    """Explicitly unloads the model from VRAM."""
    global _model
    if _model is not None:
        del _model
        _model = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        logger.info("Embedding model unloaded from VRAM.")


def _vram_used_mb() -> float:
    if torch.cuda.is_available():
        return torch.cuda.memory_allocated() / 1024 / 1024
    return 0.0


class EmbeddingSession:
    """
    Context manager that loads BGE-M3 on entry and unloads on exit.

    Example:
        with EmbeddingSession() as embedder:
            vectors = embedder.embed(["text1", "text2"])
    """

    def __enter__(self) -> "EmbeddingSession":
        self._model = _load_model()
        return self

    def __exit__(self, *_) -> None:
        _unload_model()

    def embed(self, texts: list[str]) -> list[list[float]]:
        """
        Embeds a list of texts using BGE-M3.
        Returns a list of float vectors.
        BGE-M3 uses a special query prefix for retrieval tasks.
        """
        if not texts:
            return []

        # BGE-M3 uses instruction prefix for retrieval
        processed = [f"Represent this financial document: {t}" for t in texts]

        vectors = self._model.encode(
            processed,
            batch_size=EMBEDDING_BATCH_SIZE,
            show_progress_bar=len(texts) > 50,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        return vectors.tolist()

    def embed_query(self, query: str) -> list[float]:
        """Embeds a single query string for retrieval."""
        vector = self._model.encode(
            [f"Represent this financial query for retrieval: {query}"],
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        return vector[0].tolist()


def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Convenience function: loads model, embeds, unloads.
    Use EmbeddingSession for batch operations to avoid repeated load/unload.
    """
    with EmbeddingSession() as session:
        return session.embed(texts)


def embed_query(query: str) -> list[float]:
    """Convenience function for single query embedding."""
    with EmbeddingSession() as session:
        return session.embed_query(query)
