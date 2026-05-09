"""
Ollama client wrapper — manages connection, model availability checks,
and provides a unified interface for chat and structured generation.
"""

from __future__ import annotations

import logging
from typing import Any, Generator

import ollama
from langchain_ollama import ChatOllama
from langchain_core.messages import BaseMessage

from config.settings import (
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
    OLLAMA_FALLBACK_MODEL,
    LLM_TEMPERATURE_ANALYSIS,
    LLM_TEMPERATURE_CALCULATION,
    LLM_CONTEXT_WINDOW,
)

logger = logging.getLogger(__name__)


def get_available_model() -> str:
    """
    Returns the preferred model if available in Ollama, falls back to
    the fallback model, raises RuntimeError if neither is present.
    """
    try:
        client = ollama.Client(host=OLLAMA_BASE_URL)
        models_response = client.list()
        available = [m.model for m in models_response.models]

        for candidate in (OLLAMA_MODEL, OLLAMA_FALLBACK_MODEL):
            # Ollama model names may include tags — match by prefix
            if any(candidate in name for name in available):
                logger.info("Using model: %s", candidate)
                return candidate

        raise RuntimeError(
            f"Neither '{OLLAMA_MODEL}' nor '{OLLAMA_FALLBACK_MODEL}' found in Ollama. "
            f"Available models: {available}. "
            f"Run: ollama pull {OLLAMA_MODEL}"
        )
    except Exception as exc:
        raise RuntimeError(
            f"Cannot connect to Ollama at {OLLAMA_BASE_URL}. "
            "Ensure Ollama is running: https://ollama.com/download/windows"
        ) from exc


def get_llm(temperature: float = LLM_TEMPERATURE_ANALYSIS) -> ChatOllama:
    """Returns a LangChain ChatOllama instance with the best available model."""
    model = get_available_model()
    return ChatOllama(
        model=model,
        base_url=OLLAMA_BASE_URL,
        temperature=temperature,
        num_ctx=LLM_CONTEXT_WINDOW,
    )


def get_analysis_llm() -> ChatOllama:
    """LLM configured for financial analysis (temperature 0.6)."""
    return get_llm(temperature=LLM_TEMPERATURE_ANALYSIS)


def get_calculation_llm() -> ChatOllama:
    """LLM configured for deterministic calculations (temperature 0.1)."""
    return get_llm(temperature=LLM_TEMPERATURE_CALCULATION)


def stream_response(messages: list[BaseMessage], temperature: float = LLM_TEMPERATURE_ANALYSIS) -> Generator[str, None, None]:
    """
    Streams LLM response tokens for real-time Streamlit display.
    Yields text chunks as they arrive.
    """
    llm = get_llm(temperature=temperature)
    for chunk in llm.stream(messages):
        if chunk.content:
            yield chunk.content


def check_ollama_health() -> dict[str, Any]:
    """Returns health status dict for display in the UI."""
    try:
        client = ollama.Client(host=OLLAMA_BASE_URL)
        models_response = client.list()
        available = [m.model for m in models_response.models]
        active_model = get_available_model()
        return {
            "status": "ok",
            "active_model": active_model,
            "available_models": available,
            "base_url": OLLAMA_BASE_URL,
        }
    except RuntimeError as exc:
        return {"status": "error", "message": str(exc)}
