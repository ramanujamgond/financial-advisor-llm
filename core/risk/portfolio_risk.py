"""
Portfolio-level risk metrics: Sharpe ratio, beta, max drawdown,
correlation matrix, and overall portfolio risk score.
"""

from __future__ import annotations

import logging
from typing import Optional

import numpy as np
import pandas as pd

from core.data.market_data import get_nav_history, get_price_history

logger = logging.getLogger(__name__)

RISK_FREE_RATE_ANNUAL = 0.068  # ~6.8% (India 10Y G-Sec yield, 2026)
TRADING_DAYS = 252


def compute_sharpe_ratio(
    returns: pd.Series,
    risk_free_rate: float = RISK_FREE_RATE_ANNUAL,
) -> Optional[float]:
    """Computes annualized Sharpe ratio from a daily returns series."""
    if returns.empty or returns.std() == 0:
        return None
    daily_rf = risk_free_rate / TRADING_DAYS
    excess = returns - daily_rf
    sharpe = (excess.mean() / excess.std()) * np.sqrt(TRADING_DAYS)
    return round(float(sharpe), 3)


def compute_max_drawdown(nav_series: pd.Series) -> float:
    """
    Computes maximum drawdown as a percentage.
    Returns a negative value (e.g., -0.35 means 35% drawdown).
    """
    if nav_series.empty:
        return 0.0
    rolling_max = nav_series.cummax()
    drawdown = (nav_series - rolling_max) / rolling_max
    return round(float(drawdown.min()), 4)


def compute_beta(
    fund_returns: pd.Series,
    benchmark_returns: pd.Series,
) -> Optional[float]:
    """Computes beta of a fund relative to a benchmark."""
    aligned = pd.concat([fund_returns, benchmark_returns], axis=1).dropna()
    if len(aligned) < 30:
        return None
    cov = aligned.cov().iloc[0, 1]
    var = aligned.iloc[:, 1].var()
    if var == 0:
        return None
    return round(float(cov / var), 3)


def compute_cagr(start_value: float, end_value: float, years: float) -> Optional[float]:
    """Computes CAGR given start/end values and number of years."""
    if start_value <= 0 or years <= 0:
        return None
    return round(float((end_value / start_value) ** (1 / years) - 1) * 100, 2)


def get_portfolio_metrics(
    mf_holdings: pd.DataFrame,
    total_portfolio_value: float,
) -> dict:
    """
    Computes portfolio-level risk metrics by aggregating NAV histories
    of all MF holdings weighted by their portfolio allocation.

    Returns a dict with: sharpe_ratio, max_drawdown, portfolio_beta,
    weighted_xirr, volatility_annualized.
    """
    if mf_holdings.empty or total_portfolio_value <= 0:
        return _empty_metrics()

    # Build weighted daily return series
    weighted_returns: Optional[pd.Series] = None
    nifty_df = get_price_history("^NSEI", period="3y")

    for _, row in mf_holdings.iterrows():
        scheme_code = row.get("scheme_code")
        current_value = float(row.get("current_value", 0) or 0)
        weight = current_value / total_portfolio_value

        if not scheme_code or str(scheme_code) == "nan" or weight <= 0:
            continue

        nav_df = get_nav_history(str(scheme_code), days=1095)
        if nav_df.empty or len(nav_df) < 30:
            continue

        nav_df = nav_df.set_index("date")["nav"]
        daily_ret = nav_df.pct_change().dropna() * weight

        if weighted_returns is None:
            weighted_returns = daily_ret
        else:
            weighted_returns = weighted_returns.add(daily_ret, fill_value=0)

    if weighted_returns is None or weighted_returns.empty:
        return _empty_metrics()

    # Sharpe ratio
    sharpe = compute_sharpe_ratio(weighted_returns)

    # Max drawdown — reconstruct cumulative NAV
    cumulative = (1 + weighted_returns).cumprod()
    max_dd = compute_max_drawdown(cumulative)

    # Annualized volatility
    vol = float(weighted_returns.std() * np.sqrt(TRADING_DAYS))

    # Beta vs Nifty 50
    beta = None
    if not nifty_df.empty:
        nifty_df = nifty_df.set_index("date")["close"]
        nifty_returns = nifty_df.pct_change().dropna()
        beta = compute_beta(weighted_returns, nifty_returns)

    # Weighted XIRR
    xirr_values = mf_holdings["xirr"].dropna()
    weights = mf_holdings.loc[xirr_values.index, "current_value"].fillna(0)
    weighted_xirr = None
    if len(xirr_values) > 0 and weights.sum() > 0:
        weighted_xirr = round(float(np.average(xirr_values, weights=weights)), 2)

    return {
        "sharpe_ratio": sharpe,
        "max_drawdown_pct": round(max_dd * 100, 2),
        "portfolio_beta": beta,
        "annualized_volatility_pct": round(vol * 100, 2),
        "weighted_xirr": weighted_xirr,
    }


def compute_correlation_matrix(
    mf_holdings: pd.DataFrame,
    max_funds: int = 10,
) -> Optional[pd.DataFrame]:
    """
    Computes correlation matrix of daily returns for top holdings by value.
    Returns a DataFrame or None if insufficient data.
    """
    top = mf_holdings.nlargest(max_funds, "current_value")
    return_series: dict[str, pd.Series] = {}

    for _, row in top.iterrows():
        scheme_code = row.get("scheme_code")
        fund_name = str(row.get("fund_name", scheme_code))[:25]
        if not scheme_code or str(scheme_code) == "nan":
            continue
        nav_df = get_nav_history(str(scheme_code), days=730)
        if nav_df.empty or len(nav_df) < 30:
            continue
        nav_df = nav_df.set_index("date")["nav"]
        return_series[fund_name] = nav_df.pct_change().dropna()

    if len(return_series) < 2:
        return None

    combined = pd.DataFrame(return_series).dropna()
    return combined.corr().round(3)


def _empty_metrics() -> dict:
    return {
        "sharpe_ratio": None,
        "max_drawdown_pct": None,
        "portfolio_beta": None,
        "annualized_volatility_pct": None,
        "weighted_xirr": None,
    }
