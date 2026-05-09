"""
DuckDB-backed portfolio store.
Handles all read/write operations for holdings, transactions,
manual assets (gold, land, FD), and user profile.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from pathlib import Path
from typing import Optional

import duckdb
import pandas as pd

from config.settings import DB_PATH

logger = logging.getLogger(__name__)


def _get_connection() -> duckdb.DuckDBPyConnection:
    """Returns a DuckDB connection to the portfolio database."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(DB_PATH))


def initialize_schema() -> None:
    """Creates all tables if they do not exist."""
    con = _get_connection()
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS user_profile (
                id          INTEGER PRIMARY KEY DEFAULT 1,
                name        VARCHAR,
                age         INTEGER,
                monthly_income_inr   DOUBLE,
                monthly_expenses_inr DOUBLE,
                risk_appetite        INTEGER,  -- 1-10 self-assessment
                retirement_age       INTEGER,
                target_corpus_inr    DOUBLE,
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS mf_holdings (
                id              INTEGER PRIMARY KEY,
                fund_name       VARCHAR NOT NULL,
                scheme_code     VARCHAR,
                folio_number    VARCHAR,
                units           DOUBLE,
                purchase_nav    DOUBLE,
                current_nav     DOUBLE,
                invested_amount DOUBLE,
                current_value   DOUBLE,
                xirr            DOUBLE,
                fund_category   VARCHAR,
                amc_name        VARCHAR,
                sip_amount      DOUBLE,
                sip_date        INTEGER,   -- day of month
                start_date      DATE,
                asset_type      VARCHAR,
                plan_type       VARCHAR,
                option_type     VARCHAR,
                last_updated    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS manual_assets (
                id              INTEGER PRIMARY KEY,
                asset_name      VARCHAR NOT NULL,
                asset_type      VARCHAR NOT NULL,
                sub_type        VARCHAR,
                quantity        DOUBLE,
                unit            VARCHAR,       -- grams, sq_ft, units, etc.
                purchase_price_inr  DOUBLE,
                purchase_date   DATE,
                current_value_inr   DOUBLE,
                last_valued_date    DATE,
                interest_rate   DOUBLE,        -- for FD, PPF, SGB
                maturity_date   DATE,
                location        VARCHAR,       -- for land/property
                notes           VARCHAR,
                created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS nav_cache (
                scheme_code     VARCHAR NOT NULL,
                nav_date        DATE NOT NULL,
                nav             DOUBLE NOT NULL,
                fetched_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (scheme_code, nav_date)
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS market_price_cache (
                ticker          VARCHAR NOT NULL,
                price_date      DATE NOT NULL,
                price_inr       DOUBLE NOT NULL,
                asset_type      VARCHAR,
                fetched_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (ticker, price_date)
            )
        """)

        logger.info("Database schema initialized at %s", DB_PATH)
    finally:
        con.close()


# ── User Profile ──────────────────────────────────────────────────────────────

def upsert_user_profile(profile: dict) -> None:
    con = _get_connection()
    try:
        existing = con.execute("SELECT id FROM user_profile WHERE id = 1").fetchone()
        if existing:
            con.execute("""
                UPDATE user_profile SET
                    name = ?, age = ?, monthly_income_inr = ?,
                    monthly_expenses_inr = ?, risk_appetite = ?,
                    retirement_age = ?, target_corpus_inr = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = 1
            """, [
                profile.get("name"), profile.get("age"),
                profile.get("monthly_income_inr"), profile.get("monthly_expenses_inr"),
                profile.get("risk_appetite"), profile.get("retirement_age"),
                profile.get("target_corpus_inr"),
            ])
        else:
            con.execute("""
                INSERT INTO user_profile
                    (id, name, age, monthly_income_inr, monthly_expenses_inr,
                     risk_appetite, retirement_age, target_corpus_inr)
                VALUES (1, ?, ?, ?, ?, ?, ?, ?)
            """, [
                profile.get("name"), profile.get("age"),
                profile.get("monthly_income_inr"), profile.get("monthly_expenses_inr"),
                profile.get("risk_appetite"), profile.get("retirement_age"),
                profile.get("target_corpus_inr"),
            ])
    finally:
        con.close()


def get_user_profile() -> Optional[dict]:
    con = _get_connection()
    try:
        row = con.execute("SELECT * FROM user_profile WHERE id = 1").fetchdf()
        if row.empty:
            return None
        return row.iloc[0].to_dict()
    finally:
        con.close()


# ── MF Holdings ───────────────────────────────────────────────────────────────

def upsert_mf_holdings(df: pd.DataFrame) -> int:
    """
    Replaces all MF holdings with the provided DataFrame.
    Returns the number of rows inserted.
    """
    con = _get_connection()
    try:
        con.execute("DELETE FROM mf_holdings")
        df = df.copy()
        df["id"] = range(1, len(df) + 1)
        df["last_updated"] = datetime.now()
        # Convert date columns to string for DuckDB compatibility
        for col in ("start_date", "sip_date"):
            if col in df.columns and pd.api.types.is_datetime64_any_dtype(df[col]):
                df[col] = df[col].dt.date
        con.execute("INSERT INTO mf_holdings SELECT * FROM df")
        logger.info("Upserted %d MF holdings", len(df))
        return len(df)
    finally:
        con.close()


def get_mf_holdings() -> pd.DataFrame:
    con = _get_connection()
    try:
        return con.execute("SELECT * FROM mf_holdings ORDER BY current_value DESC").fetchdf()
    finally:
        con.close()


def get_mf_holdings_summary() -> dict:
    con = _get_connection()
    try:
        row = con.execute("""
            SELECT
                COUNT(*)                        AS total_funds,
                SUM(invested_amount)            AS total_invested,
                SUM(current_value)              AS total_current_value,
                SUM(current_value - invested_amount) AS total_gain,
                AVG(xirr)                       AS avg_xirr,
                SUM(sip_amount)                 AS total_monthly_sip
            FROM mf_holdings
        """).fetchdf().iloc[0].to_dict()
        return row
    finally:
        con.close()


# ── Manual Assets ─────────────────────────────────────────────────────────────

def add_manual_asset(asset: dict) -> int:
    con = _get_connection()
    try:
        result = con.execute("""
            INSERT INTO manual_assets
                (asset_name, asset_type, sub_type, quantity, unit,
                 purchase_price_inr, purchase_date, current_value_inr,
                 last_valued_date, interest_rate, maturity_date, location, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            RETURNING id
        """, [
            asset.get("asset_name"), asset.get("asset_type"), asset.get("sub_type"),
            asset.get("quantity"), asset.get("unit"),
            asset.get("purchase_price_inr"), asset.get("purchase_date"),
            asset.get("current_value_inr"), asset.get("last_valued_date"),
            asset.get("interest_rate"), asset.get("maturity_date"),
            asset.get("location"), asset.get("notes"),
        ]).fetchone()
        return result[0]
    finally:
        con.close()


def get_manual_assets(asset_type: Optional[str] = None) -> pd.DataFrame:
    con = _get_connection()
    try:
        if asset_type:
            return con.execute(
                "SELECT * FROM manual_assets WHERE asset_type = ? ORDER BY current_value_inr DESC",
                [asset_type],
            ).fetchdf()
        return con.execute(
            "SELECT * FROM manual_assets ORDER BY asset_type, current_value_inr DESC"
        ).fetchdf()
    finally:
        con.close()


def update_manual_asset_value(asset_id: int, current_value_inr: float) -> None:
    con = _get_connection()
    try:
        con.execute("""
            UPDATE manual_assets
            SET current_value_inr = ?, last_valued_date = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, [current_value_inr, date.today(), asset_id])
    finally:
        con.close()


def delete_manual_asset(asset_id: int) -> None:
    con = _get_connection()
    try:
        con.execute("DELETE FROM manual_assets WHERE id = ?", [asset_id])
    finally:
        con.close()


# ── Portfolio Totals ──────────────────────────────────────────────────────────

def get_total_portfolio_value() -> dict:
    """Returns total portfolio value across MF holdings and manual assets."""
    con = _get_connection()
    try:
        mf = con.execute("""
            SELECT
                COALESCE(SUM(invested_amount), 0) AS mf_invested,
                COALESCE(SUM(current_value), 0)   AS mf_current
            FROM mf_holdings
        """).fetchdf().iloc[0]

        manual = con.execute("""
            SELECT
                COALESCE(SUM(purchase_price_inr), 0) AS manual_invested,
                COALESCE(SUM(current_value_inr), 0)  AS manual_current
            FROM manual_assets
        """).fetchdf().iloc[0]

        total_invested = mf["mf_invested"] + manual["manual_invested"]
        total_current = mf["mf_current"] + manual["manual_current"]
        total_gain = total_current - total_invested
        gain_pct = (total_gain / total_invested * 100) if total_invested > 0 else 0.0

        return {
            "mf_invested_inr": round(float(mf["mf_invested"]), 2),
            "mf_current_inr": round(float(mf["mf_current"]), 2),
            "manual_invested_inr": round(float(manual["manual_invested"]), 2),
            "manual_current_inr": round(float(manual["manual_current"]), 2),
            "total_invested_inr": round(float(total_invested), 2),
            "total_current_value_inr": round(float(total_current), 2),
            "total_gain_inr": round(float(total_gain), 2),
            "total_gain_pct": round(float(gain_pct), 2),
        }
    finally:
        con.close()
