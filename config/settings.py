"""
Central configuration — reads from .env, provides typed settings to all modules.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("APP_DATA_DIR", BASE_DIR / "data"))
VECTOR_STORE_DIR = Path(os.getenv("APP_VECTOR_STORE_DIR", DATA_DIR / "vector_store"))
DB_PATH = Path(os.getenv("APP_DB_PATH", DATA_DIR / "portfolio.duckdb"))
MEMORY_PATH = Path(os.getenv("APP_MEMORY_PATH", DATA_DIR / "memory.sqlite"))

# Ensure directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
VECTOR_STORE_DIR.mkdir(parents=True, exist_ok=True)

# ── LLM ───────────────────────────────────────────────────────────────────────
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "deepseek-r1:7b-distill-q4_K_M")
OLLAMA_FALLBACK_MODEL: str = os.getenv("OLLAMA_FALLBACK_MODEL", "qwen3:8b-q4_K_M")

LLM_TEMPERATURE_ANALYSIS: float = 0.6
LLM_TEMPERATURE_CALCULATION: float = 0.1
LLM_CONTEXT_WINDOW: int = 16384

# ── Embedding ─────────────────────────────────────────────────────────────────
EMBEDDING_MODEL: str = "BAAI/bge-m3"
EMBEDDING_DEVICE: str = "cuda"  # GPU on-demand; released after each job
EMBEDDING_BATCH_SIZE: int = 32

# ── Vector Store ──────────────────────────────────────────────────────────────
LANCEDB_TABLE_DOCUMENTS: str = "financial_documents"
LANCEDB_TABLE_TRANSACTIONS: str = "transactions"
CHUNK_SIZE_CHILD: int = 512
CHUNK_SIZE_PARENT: int = 2048
CHUNK_OVERLAP: int = 64

# ── External APIs ─────────────────────────────────────────────────────────────
MFAPI_BASE_URL: str = "https://api.mfapi.in/mf"
MFDATA_BASE_URL: str = "https://api.mfdata.in"
IBJA_API_KEY: str = os.getenv("IBJA_API_KEY", "")
FRED_API_KEY: str = os.getenv("FRED_API_KEY", "")
FRED_INDIA_HPI_SERIES: str = "QINN628BIS"

# ── NAV Cache ─────────────────────────────────────────────────────────────────
NAV_CACHE_TTL_HOURS: int = 6  # refresh NAV cache every 6 hours

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_LEVEL: str = os.getenv("APP_LOG_LEVEL", "INFO")
