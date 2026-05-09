"""
Generates ranked, actionable risk mitigation recommendations
based on portfolio risk scores, allocation gaps, and user profile.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Optional

import pandas as pd

from config.asset_config import RISK_THRESHOLDS, SECTION_80C_LIMIT_INR

logger = logging.getLogger(__name__)

PRIORITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}


def _make_action(
    priority: str,
    title: str,
    description: str,
    time_horizon: str,
    impact: str,
) -> dict:
    return {
        "priority": priority,
        "title": title,
        "description": description,
        "time_horizon": time_horizon,
        "impact": impact,
        "priority_order": PRIORITY_ORDER[priority],
    }


def generate_mitigation_actions(
    holdings_scores: list[dict],
    allocation_analysis: dict,
    portfolio_metrics: dict,
    user_profile: dict,
    mf_holdings: pd.DataFrame,
    manual_assets: pd.DataFrame,
    total_portfolio_value: float,
) -> list[dict]:
    """
    Generates a ranked list of mitigation actions.
    Returns list sorted by priority (CRITICAL first).
    """
    actions: list[dict] = []
    thresholds = RISK_THRESHOLDS

    monthly_expenses = float(user_profile.get("monthly_expenses_inr", 0) or 0)
    age = int(user_profile.get("age", 35) or 35)

    # ── CRITICAL checks ───────────────────────────────────────────────────────

    # Single asset concentration > 40%
    for score in holdings_scores:
        conc = score.get("concentration_score", 0)
        if conc >= 8.0:  # maps to >30% concentration
            name = score.get("fund_name") or score.get("asset_name", "Unknown")
            actions.append(_make_action(
                "CRITICAL",
                f"High concentration in {name}",
                f"{name} represents a disproportionately large share of your portfolio. "
                "A single adverse event could significantly impact your net worth. "
                "Consider partial redemption and redeployment into other asset classes.",
                "Within 30 days",
                "Reduces concentration risk score by 2–3 points",
            ))

    # Emergency fund check
    liquid_value = _compute_liquid_value(mf_holdings, manual_assets)
    if monthly_expenses > 0:
        emergency_months = liquid_value / monthly_expenses
        if emergency_months < thresholds["critical"]["emergency_fund_months"]:
            actions.append(_make_action(
                "CRITICAL",
                "Insufficient emergency fund",
                f"Your liquid assets cover only {emergency_months:.1f} months of expenses "
                f"(minimum recommended: {thresholds['critical']['emergency_fund_months']} months). "
                "Build an emergency fund in a liquid mutual fund or savings account before investing further.",
                "Immediate",
                "Eliminates forced redemption risk during market downturns",
            ))

    # Negative XIRR funds held > 3 years
    if not mf_holdings.empty:
        for _, row in mf_holdings.iterrows():
            xirr = row.get("xirr")
            start_date = row.get("start_date")
            if xirr is not None and not pd.isna(xirr) and float(xirr) < 0:
                years_held = _years_since(start_date)
                if years_held and years_held >= thresholds["critical"]["negative_xirr_years"]:
                    actions.append(_make_action(
                        "CRITICAL",
                        f"Negative XIRR: {row.get('fund_name', 'Unknown')}",
                        f"This fund has delivered negative returns (XIRR: {xirr:.1f}%) "
                        f"over {years_held:.1f} years. Exit and redeploy into a better-performing fund.",
                        "Within 30 days",
                        "Stops compounding losses; redirects capital to productive assets",
                    ))

    # ── HIGH checks ───────────────────────────────────────────────────────────

    # Equity overweight
    equity_gap = allocation_analysis.get("gaps", {}).get("equity", {})
    if equity_gap.get("gap_pct", 0) > thresholds["high"]["equity_overweight_pct"]:
        actions.append(_make_action(
            "HIGH",
            "Portfolio overweight in equity",
            f"Equity is {equity_gap['actual_pct']:.1f}% of your portfolio vs "
            f"benchmark {equity_gap['benchmark_pct']:.1f}% for your age. "
            "Rebalance by adding debt funds or gold to reduce drawdown risk.",
            "Within 90 days",
            "Reduces portfolio beta and max drawdown exposure",
        ))

    # No gold allocation
    actual_alloc = allocation_analysis.get("actual_allocation", {})
    if actual_alloc.get("gold", 0) < thresholds["high"]["min_gold_allocation_pct"]:
        actions.append(_make_action(
            "HIGH",
            "No gold allocation",
            "Gold has historically provided negative correlation to equity during market stress. "
            "Allocate 5–15% to gold via Sovereign Gold Bonds (SGB) for tax efficiency "
            "(2.5% annual interest + tax-free maturity) or Gold ETFs for liquidity.",
            "Within 90 days",
            "Improves portfolio diversification and inflation protection",
        ))

    # High portfolio beta
    beta = portfolio_metrics.get("portfolio_beta")
    if beta and beta > 1.3:
        actions.append(_make_action(
            "HIGH",
            f"High portfolio beta ({beta:.2f})",
            f"Your portfolio moves {beta:.2f}x the market. In a 20% market correction, "
            f"your portfolio could fall ~{beta * 20:.0f}%. "
            "Add low-beta assets: debt funds, gold, or large-cap index funds.",
            "Within 90 days",
            "Reduces downside exposure in market corrections",
        ))

    # ── MEDIUM checks ─────────────────────────────────────────────────────────

    # Underperforming funds (alpha < 0)
    if not mf_holdings.empty:
        for _, row in mf_holdings.iterrows():
            xirr = row.get("xirr")
            start_date = row.get("start_date")
            asset_type = str(row.get("asset_type", ""))
            if "equity" in asset_type and xirr is not None and not pd.isna(xirr):
                years_held = _years_since(start_date)
                if float(xirr) < 10.0 and years_held and years_held >= 2:
                    actions.append(_make_action(
                        "MEDIUM",
                        f"Underperforming fund: {row.get('fund_name', 'Unknown')}",
                        f"XIRR of {xirr:.1f}% is below Nifty 50 benchmark (~12%). "
                        "Review if this fund consistently underperforms its category. "
                        "Consider switching to a direct plan index fund.",
                        "Review quarterly",
                        "Improves portfolio alpha over time",
                    ))

    # High expense ratio (regular plan)
    if not mf_holdings.empty:
        regular_funds = mf_holdings[
            mf_holdings["plan_type"].str.lower().str.contains("regular", na=False)
        ]
        if len(regular_funds) > 0:
            total_regular_value = regular_funds["current_value"].sum()
            actions.append(_make_action(
                "MEDIUM",
                f"{len(regular_funds)} regular plan fund(s) detected",
                f"₹{total_regular_value:,.0f} is in regular plans. "
                "Switching to direct plans saves 0.5–1% annually in expense ratio. "
                f"On ₹{total_regular_value:,.0f}, this is ₹{total_regular_value * 0.007:,.0f}/year in savings.",
                "Review quarterly",
                f"Saves ~₹{total_regular_value * 0.007:,.0f}/year in fees",
            ))

    # ── LOW checks ────────────────────────────────────────────────────────────

    # 80C optimization
    elss_invested = 0.0
    if not mf_holdings.empty:
        elss_funds = mf_holdings[mf_holdings["asset_type"] == "elss"]
        elss_invested = float(elss_funds["invested_amount"].sum() or 0)

    if elss_invested < SECTION_80C_LIMIT_INR:
        remaining_80c = SECTION_80C_LIMIT_INR - elss_invested
        actions.append(_make_action(
            "LOW",
            "80C limit not fully utilized",
            f"You have ₹{remaining_80c:,.0f} of unused 80C deduction limit. "
            "Maximize with ELSS (3-year lock-in, equity returns) or PPF contributions. "
            f"Tax saving at 30% slab: ₹{remaining_80c * 0.30:,.0f}.",
            "Annual review",
            f"Tax saving of up to ₹{SECTION_80C_LIMIT_INR * 0.30:,.0f}/year",
        ))

    # LTCG harvesting
    ltcg_opportunity = _check_ltcg_harvest(mf_holdings)
    if ltcg_opportunity:
        actions.append(_make_action(
            "LOW",
            "LTCG harvesting opportunity",
            ltcg_opportunity,
            "Annual review (before March 31)",
            "Reduces future tax liability by booking gains within ₹1.25L exemption",
        ))

    # Sort by priority
    actions.sort(key=lambda x: x["priority_order"])
    return actions


def _compute_liquid_value(mf_holdings: pd.DataFrame, manual_assets: pd.DataFrame) -> float:
    """Estimates liquid portfolio value (liquid MF + savings account)."""
    liquid = 0.0
    liquid_types = {"liquid_mf", "savings_account", "equity_mf", "index_fund", "etf_equity"}

    if not mf_holdings.empty:
        mask = mf_holdings["asset_type"].isin(liquid_types)
        liquid += float(mf_holdings.loc[mask, "current_value"].sum() or 0)

    if not manual_assets.empty:
        mask = manual_assets["asset_type"].isin({"savings_account", "liquid_mf"})
        liquid += float(manual_assets.loc[mask, "current_value_inr"].sum() or 0)

    return liquid


def _years_since(start_date) -> Optional[float]:
    """Returns years since start_date, or None if unavailable."""
    if start_date is None or pd.isna(start_date):
        return None
    try:
        if isinstance(start_date, str):
            start_date = pd.to_datetime(start_date)
        delta = date.today() - pd.Timestamp(start_date).date()
        return delta.days / 365.25
    except Exception:
        return None


def _check_ltcg_harvest(mf_holdings: pd.DataFrame) -> Optional[str]:
    """Checks if LTCG harvesting is beneficial this financial year."""
    if mf_holdings.empty:
        return None

    equity_funds = mf_holdings[
        mf_holdings["asset_type"].isin({"equity_mf", "elss", "index_fund", "etf_equity"})
    ].copy()

    if equity_funds.empty:
        return None

    equity_funds["gain"] = equity_funds["current_value"] - equity_funds["invested_amount"]
    total_unrealized_gain = float(equity_funds["gain"].sum() or 0)

    if total_unrealized_gain > 0 and total_unrealized_gain < 200000:
        return (
            f"You have ₹{total_unrealized_gain:,.0f} in unrealized equity gains. "
            "Consider redeeming and reinvesting before March 31 to book gains within "
            "the ₹1.25L LTCG exemption limit, resetting your cost basis tax-free."
        )
    return None
