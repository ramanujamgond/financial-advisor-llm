"""
Live Indian market data fetcher.
Sources: mfapi.in (MF NAV), yfinance (NSE/BSE/indices), IBJA (gold price INR).
All results are cached in DuckDB to avoid redundant API calls.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Optional

import duckdb
import pandas as pd
import requests
import yfinance as yf

from config.settings import (
    DB_PATH,
    MFAPI_BASE_URL,
    IBJA_API_KEY,
    NAV_CACHE_TTL_HOURS,
)

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT = 10  # seconds


def _get_con() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(DB_PATH))


# ── Mutual Fund NAV ───────────────────────────────────────────────────────────

def get_current_nav(scheme_code: str) -> Optional[float]:
    """
    Returns the latest NAV for a scheme code from mfapi.in.
    Uses DuckDB cache; refreshes if older than NAV_CACHE_TTL_HOURS.
    """
    con = _get_con()
    try:
        cutoff = datetime.now() - timedelta(hours=NAV_CACHE_TTL_HOURS)
        cached = con.execute("""
            SELECT nav FROM nav_cache
            WHERE scheme_code = ?
              AND nav_date = (SELECT MAX(nav_date) FROM nav_cache WHERE scheme_code = ?)
              AND fetched_at > ?
            LIMIT 1
        """, [scheme_code, scheme_code, cutoff]).fetchone()

        if cached:
            return float(cached[0])

        # Fetch from mfapi.in
        url = f"{MFAPI_BASE_URL}/{scheme_code}"
        resp = requests.get(url, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()

        if data.get("status") != "SUCCESS" or not data.get("data"):
            logger.warning("mfapi.in returned no data for scheme %s", scheme_code)
            return None

        latest = data["data"][0]
        nav_value = float(latest["nav"])
        nav_date = datetime.strptime(latest["date"], "%d-%m-%Y").date()

        con.execute("""
            INSERT OR REPLACE INTO nav_cache (scheme_code, nav_date, nav, fetched_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        """, [scheme_code, nav_date, nav_value])

        return nav_value

    except Exception as exc:
        logger.error("Failed to fetch NAV for scheme %s: %s", scheme_code, exc)
        return None
    finally:
        con.close()


def get_nav_history(scheme_code: str, days: int = 365) -> pd.DataFrame:
    """
    Returns historical NAV data for a scheme as a DataFrame with columns:
    [date, nav]. Fetches from mfapi.in.
    """
    try:
        url = f"{MFAPI_BASE_URL}/{scheme_code}"
        resp = requests.get(url, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()

        if data.get("status") != "SUCCESS" or not data.get("data"):
            return pd.DataFrame(columns=["date", "nav"])

        df = pd.DataFrame(data["data"])
        df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y")
        df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
        df = df.dropna(subset=["nav"]).sort_values("date")

        cutoff = datetime.now() - timedelta(days=days)
        df = df[df["date"] >= cutoff]

        return df[["date", "nav"]].reset_index(drop=True)

    except Exception as exc:
        logger.error("Failed to fetch NAV history for scheme %s: %s", scheme_code, exc)
        return pd.DataFrame(columns=["date", "nav"])


def search_mf_scheme(query: str) -> list[dict]:
    """
    Searches for mutual fund schemes by name using mfapi.in search endpoint.
    Returns list of {schemeCode, schemeName} dicts.
    """
    try:
        url = f"{MFAPI_BASE_URL}/search?q={requests.utils.quote(query)}"
        resp = requests.get(url, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        return resp.json() or []
    except Exception as exc:
        logger.error("MF scheme search failed for '%s': %s", query, exc)
        return []


# ── NSE / BSE Stock & Index Prices ────────────────────────────────────────────

def get_stock_price(ticker: str) -> Optional[float]:
    """
    Returns the latest closing price for an NSE/BSE ticker via yfinance.
    Append .NS for NSE, .BO for BSE (e.g., 'HDFCBANK.NS', 'RELIANCE.BO').
    For indices: '^NSEI' (Nifty 50), '^BSESN' (Sensex).
    """
    try:
        t = yf.Ticker(ticker)
        hist = t.history(period="2d")
        if hist.empty:
            return None
        return float(hist["Close"].iloc[-1])
    except Exception as exc:
        logger.error("Failed to fetch price for %s: %s", ticker, exc)
        return None


def get_price_history(ticker: str, period: str = "1y") -> pd.DataFrame:
    """
    Returns price history for a ticker as DataFrame with columns [date, close].
    period: '1mo', '3mo', '6mo', '1y', '3y', '5y', '10y'
    """
    try:
        t = yf.Ticker(ticker)
        hist = t.history(period=period)
        if hist.empty:
            return pd.DataFrame(columns=["date", "close"])
        hist = hist.reset_index()[["Date", "Close"]].rename(
            columns={"Date": "date", "Close": "close"}
        )
        hist["date"] = pd.to_datetime(hist["date"]).dt.tz_localize(None)
        return hist
    except Exception as exc:
        logger.error("Failed to fetch price history for %s: %s", ticker, exc)
        return pd.DataFrame(columns=["date", "close"])


def get_nifty50_return(period_days: int = 365) -> Optional[float]:
    """Returns Nifty 50 return % over the given period."""
    try:
        df = get_price_history("^NSEI", period="3y")
        if df.empty or len(df) < 2:
            return None
        cutoff = pd.Timestamp.now() - pd.Timedelta(days=period_days)
        df_filtered = df[df["date"] >= cutoff]
        if len(df_filtered) < 2:
            return None
        start_price = df_filtered["close"].iloc[0]
        end_price = df_filtered["close"].iloc[-1]
        return round((end_price - start_price) / start_price * 100, 2)
    except Exception as exc:
        logger.error("Failed to compute Nifty 50 return: %s", exc)
        return None


# ── Gold Price (INR) ──────────────────────────────────────────────────────────

def get_gold_price_inr(purity: str = "24k") -> Optional[float]:
    """
    Returns current gold price in INR per gram.
    Tries IBJA API first, falls back to yfinance GC=F + USD/INR conversion.
    purity: '24k' or '22k'
    """
    # Try IBJA API if key is configured
    if IBJA_API_KEY:
        try:
            url = "https://indiagoldratesapi.com/api/gold-rates"
            resp = requests.get(
                url,
                headers={"Authorization": f"Bearer {IBJA_API_KEY}"},
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            data = resp.json()
            key = "24k" if purity == "24k" else "22k"
            rate = data.get(key) or data.get("rates", {}).get(key)
            if rate:
                return float(rate)
        except Exception as exc:
            logger.warning("IBJA API failed, falling back to yfinance: %s", exc)

    # Fallback: yfinance GC=F (USD/troy oz) + USD/INR
    try:
        gold_usd_oz = get_stock_price("GC=F")
        usdinr = get_stock_price("USDINR=X")
        if gold_usd_oz and usdinr:
            # 1 troy oz = 31.1035 grams
            price_per_gram_inr = (gold_usd_oz * usdinr) / 31.1035
            if purity == "22k":
                price_per_gram_inr = price_per_gram_inr * (22 / 24)
            return round(price_per_gram_inr, 2)
    except Exception as exc:
        logger.error("Gold price fallback failed: %s", exc)

    return None


def get_gold_price_history_inr(days: int = 365) -> pd.DataFrame:
    """Returns gold price history in INR per gram using yfinance."""
    try:
        period = "1y" if days <= 365 else "3y"
        gold_df = get_price_history("GC=F", period=period)
        fx_df = get_price_history("USDINR=X", period=period)

        if gold_df.empty or fx_df.empty:
            return pd.DataFrame(columns=["date", "gold_inr_per_gram"])

        merged = pd.merge(gold_df, fx_df, on="date", suffixes=("_gold", "_fx"))
        merged["gold_inr_per_gram"] = (merged["close_gold"] * merged["close_fx"]) / 31.1035
        merged = merged[["date", "gold_inr_per_gram"]].dropna()

        cutoff = pd.Timestamp.now() - pd.Timedelta(days=days)
        return merged[merged["date"] >= cutoff].reset_index(drop=True)

    except Exception as exc:
        logger.error("Gold price history failed: %s", exc)
        return pd.DataFrame(columns=["date", "gold_inr_per_gram"])


# ── Convenience: Refresh All Current NAVs ────────────────────────────────────

def refresh_portfolio_navs(scheme_codes: list[str]) -> dict[str, Optional[float]]:
    """
    Fetches current NAV for all scheme codes in the portfolio.
    Returns dict of {scheme_code: nav}.
    """
    results: dict[str, Optional[float]] = {}
    for code in scheme_codes:
        if code and str(code) != "nan":
            results[str(code)] = get_current_nav(str(code))
    return results
