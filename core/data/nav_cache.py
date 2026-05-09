"""
NAV cache management utilities — bulk refresh, cache stats, and cleanup.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

import duckdb
import pandas as pd

from config.settings import DB_PATH, NAV_CACHE_TTL_HOURS

logger = logging.getLogger(__name__)


def _get_con() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(DB_PATH))


def get_cache_stats() -> dict:
    """Returns stats about the current NAV cache."""
    con = _get_con()
    try:
        row = con.execute("""
            SELECT
                COUNT(DISTINCT scheme_code) AS schemes_cached,
                COUNT(*)                    AS total_entries,
                MIN(fetched_at)             AS oldest_fetch,
                MAX(fetched_at)             AS latest_fetch
            FROM nav_cache
        """).fetchdf().iloc[0].to_dict()
        return row
    finally:
        con.close()


def is_nav_stale(scheme_code: str) -> bool:
    """Returns True if the cached NAV for a scheme is older than TTL."""
    con = _get_con()
    try:
        cutoff = datetime.now() - timedelta(hours=NAV_CACHE_TTL_HOURS)
        result = con.execute("""
            SELECT COUNT(*) FROM nav_cache
            WHERE scheme_code = ? AND fetched_at > ?
        """, [scheme_code, cutoff]).fetchone()
        return result[0] == 0
    finally:
        con.close()


def clear_stale_cache() -> int:
    """Removes cache entries older than TTL. Returns number of rows deleted."""
    con = _get_con()
    try:
        cutoff = datetime.now() - timedelta(hours=NAV_CACHE_TTL_HOURS * 2)
        result = con.execute(
            "DELETE FROM nav_cache WHERE fetched_at < ? RETURNING COUNT(*)",
            [cutoff],
        ).fetchone()
        deleted = result[0] if result else 0
        logger.info("Cleared %d stale NAV cache entries", deleted)
        return deleted
    finally:
        con.close()


def get_cached_navs() -> pd.DataFrame:
    """Returns all cached NAVs as a DataFrame."""
    con = _get_con()
    try:
        return con.execute("""
            SELECT scheme_code, nav_date, nav, fetched_at
            FROM nav_cache
            ORDER BY fetched_at DESC
        """).fetchdf()
    finally:
        con.close()
