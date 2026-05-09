"""
Per-asset risk scoring (1–10 scale).
Applies the weighted formula from the implementation plan:
  risk_score = volatility*0.30 + concentration*0.25 + liquidity*0.15 + alpha*0.20 + category*0.10
"""

from __future__ import annotations

import logging
from typing import Optional

import numpy as np
import pandas as pd

from config.asset_config import (
    CATEGORY_BASE_RISK,
    LIQUIDITY_SCORES,
    RISK_WEIGHTS,
)
from core.data.market_data import get_nav_history

logger = logging.getLogger(__name__)


def _compute_volatility_score(scheme_code: Optional[str], asset_type: str) -> float:
    """
    Computes annualized volatility from 3Y NAV history.
    Returns a normalized score 1–10.
    If NAV history is unavailable, returns the category base risk as proxy.
    """
    if not scheme_code or str(scheme_code) == "nan":
        return CATEGORY_BASE_RISK.get(asset_type, 5.0)

    df = get_nav_history(scheme_code, days=1095)  # 3 years
    if df.empty or len(df) < 30:
        return CATEGORY_BASE_RISK.get(asset_type, 5.0)

    df = df.sort_values("date")
    df["daily_return"] = df["nav"].pct_change()
    daily_std = df["daily_return"].std()
    annualized_std = daily_std * np.sqrt(252)

    # Map annualized std to 1–10 scale
    # <5% → 1, 5-10% → 3, 10-20% → 5, 20-30% → 7, >30% → 9
    if annualized_std < 0.05:
        return 1.5
    if annualized_std < 0.10:
        return 3.0
    if annualized_std < 0.20:
        return 5.0
    if annualized_std < 0.30:
        return 7.0
    return 9.0


def _compute_concentration_score(holding_value: float, total_portfolio_value: float) -> float:
    """
    Returns a concentration risk score 1–10 based on % of total portfolio.
    <5% → 1, 5-10% → 3, 10-20% → 5, 20-30% → 7, >30% → 9
    """
    if total_portfolio_value <= 0:
        return 5.0
    pct = (holding_value / total_portfolio_value) * 100
    if pct < 5:
        return 1.0
    if pct < 10:
        return 3.0
    if pct < 20:
        return 5.0
    if pct < 30:
        return 7.0
    return 9.0


def _compute_liquidity_score(asset_type: str) -> float:
    """Returns liquidity risk score from config (1 = most liquid, 10 = least)."""
    return float(LIQUIDITY_SCORES.get(asset_type, 5))


def _compute_alpha_score(xirr: Optional[float], benchmark_return: float = 12.0) -> float:
    """
    Computes alpha-based risk score.
    Positive alpha (outperforming benchmark) → lower risk score.
    Negative alpha → higher risk score.
    """
    if xirr is None or np.isnan(xirr):
        return 5.0  # neutral when unknown
    alpha = xirr - benchmark_return
    if alpha > 5:
        return 1.0
    if alpha > 2:
        return 2.5
    if alpha > 0:
        return 4.0
    if alpha > -3:
        return 6.0
    if alpha > -6:
        return 8.0
    return 9.5


def score_mf_holding(
    row: pd.Series,
    total_portfolio_value: float,
    benchmark_return: float = 12.0,
) -> dict:
    """
    Scores a single MF holding row and returns a dict with component scores
    and the final weighted risk score.
    """
    asset_type = str(row.get("asset_type", "equity_mf"))
    scheme_code = row.get("scheme_code")
    current_value = float(row.get("current_value", 0) or 0)
    xirr = row.get("xirr")

    volatility = _compute_volatility_score(scheme_code, asset_type)
    concentration = _compute_concentration_score(current_value, total_portfolio_value)
    liquidity = _compute_liquidity_score(asset_type)
    alpha = _compute_alpha_score(xirr, benchmark_return)
    category = CATEGORY_BASE_RISK.get(asset_type, 5.0)

    final_score = (
        volatility * RISK_WEIGHTS["volatility"]
        + concentration * RISK_WEIGHTS["concentration"]
        + liquidity * RISK_WEIGHTS["liquidity"]
        + alpha * RISK_WEIGHTS["alpha"]
        + category * RISK_WEIGHTS["category"]
    )

    return {
        "fund_name": row.get("fund_name", "Unknown"),
        "asset_type": asset_type,
        "current_value_inr": current_value,
        "xirr": xirr,
        "volatility_score": round(volatility, 2),
        "concentration_score": round(concentration, 2),
        "liquidity_score": round(liquidity, 2),
        "alpha_score": round(alpha, 2),
        "category_score": round(category, 2),
        "risk_score": round(min(final_score, 10.0), 2),
        "risk_label": _risk_label(final_score),
    }


def score_manual_asset(
    row: pd.Series,
    total_portfolio_value: float,
) -> dict:
    """Scores a manual asset (gold, land, FD, etc.)."""
    asset_type = str(row.get("asset_type", "gold_physical"))
    current_value = float(row.get("current_value_inr", 0) or 0)
    purchase_price = float(row.get("purchase_price_inr", 0) or 0)

    # Approximate XIRR from purchase price and current value
    xirr = None
    if purchase_price > 0 and current_value > 0:
        gain_pct = (current_value - purchase_price) / purchase_price * 100
        xirr = gain_pct  # simplified — not time-adjusted

    volatility = CATEGORY_BASE_RISK.get(asset_type, 5.0)  # use base risk as proxy
    concentration = _compute_concentration_score(current_value, total_portfolio_value)
    liquidity = _compute_liquidity_score(asset_type)
    alpha = _compute_alpha_score(xirr, benchmark_return=8.0)  # lower benchmark for non-equity
    category = CATEGORY_BASE_RISK.get(asset_type, 5.0)

    final_score = (
        volatility * RISK_WEIGHTS["volatility"]
        + concentration * RISK_WEIGHTS["concentration"]
        + liquidity * RISK_WEIGHTS["liquidity"]
        + alpha * RISK_WEIGHTS["alpha"]
        + category * RISK_WEIGHTS["category"]
    )

    return {
        "asset_name": row.get("asset_name", "Unknown"),
        "asset_type": asset_type,
        "current_value_inr": current_value,
        "xirr": xirr,
        "volatility_score": round(volatility, 2),
        "concentration_score": round(concentration, 2),
        "liquidity_score": round(liquidity, 2),
        "alpha_score": round(alpha, 2),
        "category_score": round(category, 2),
        "risk_score": round(min(final_score, 10.0), 2),
        "risk_label": _risk_label(final_score),
    }


def _risk_label(score: float) -> str:
    if score <= 2.5:
        return "Very Low"
    if score <= 4.0:
        return "Low"
    if score <= 5.5:
        return "Medium"
    if score <= 7.5:
        return "High"
    return "Very High"


def score_all_holdings(
    mf_df: pd.DataFrame,
    manual_df: pd.DataFrame,
    total_portfolio_value: float,
    benchmark_return: float = 12.0,
) -> list[dict]:
    """
    Scores all holdings (MF + manual assets) and returns a list of score dicts
    sorted by risk_score descending.
    """
    scores = []

    for _, row in mf_df.iterrows():
        scores.append(score_mf_holding(row, total_portfolio_value, benchmark_return))

    for _, row in manual_df.iterrows():
        scores.append(score_manual_asset(row, total_portfolio_value))

    return sorted(scores, key=lambda x: x["risk_score"], reverse=True)
