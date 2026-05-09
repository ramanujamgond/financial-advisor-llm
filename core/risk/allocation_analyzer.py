"""
Analyzes actual portfolio allocation vs age-adjusted benchmarks.
Identifies over/under-allocation gaps and generates allocation scores.
"""

from __future__ import annotations

import logging
from typing import Optional

import pandas as pd

from config.asset_config import (
    ALLOCATION_BENCHMARKS,
    ASSET_CATEGORIES,
    RISK_THRESHOLDS,
    get_risk_profile,
)

logger = logging.getLogger(__name__)


def _classify_asset(asset_type: str) -> str:
    """Maps an asset_type to its top-level category (equity/debt/gold/real_estate/cash)."""
    for category, types in ASSET_CATEGORIES.items():
        if asset_type in types:
            return category
    return "equity"  # default


def compute_allocation(
    mf_holdings: pd.DataFrame,
    manual_assets: pd.DataFrame,
    total_value: float,
) -> dict[str, float]:
    """
    Returns actual allocation percentages by category.
    {equity: 65.2, debt: 20.1, gold: 8.3, real_estate: 6.4, cash: 0.0}
    """
    if total_value <= 0:
        return {cat: 0.0 for cat in ALLOCATION_BENCHMARKS["moderate"]}

    allocation: dict[str, float] = {cat: 0.0 for cat in ALLOCATION_BENCHMARKS["moderate"]}

    for _, row in mf_holdings.iterrows():
        asset_type = str(row.get("asset_type", "equity_mf"))
        value = float(row.get("current_value", 0) or 0)
        category = _classify_asset(asset_type)
        allocation[category] = allocation.get(category, 0.0) + value

    for _, row in manual_assets.iterrows():
        asset_type = str(row.get("asset_type", "gold_physical"))
        value = float(row.get("current_value_inr", 0) or 0)
        category = _classify_asset(asset_type)
        allocation[category] = allocation.get(category, 0.0) + value

    return {cat: round(val / total_value * 100, 2) for cat, val in allocation.items()}


def analyze_allocation(
    mf_holdings: pd.DataFrame,
    manual_assets: pd.DataFrame,
    total_value: float,
    age: int,
) -> dict:
    """
    Full allocation analysis: actual vs benchmark, gaps, and score.

    Returns:
        actual_allocation: {category: pct}
        benchmark_allocation: {category: pct}
        gaps: {category: {actual, benchmark, gap, status}}
        allocation_score: 0–100 (100 = perfectly aligned)
        risk_profile: aggressive / moderate / conservative
        recommendations: list of strings
    """
    risk_profile = get_risk_profile(age)
    benchmark = ALLOCATION_BENCHMARKS[risk_profile]
    actual = compute_allocation(mf_holdings, manual_assets, total_value)

    gaps: dict[str, dict] = {}
    total_deviation = 0.0

    for category, bench_pct in benchmark.items():
        actual_pct = actual.get(category, 0.0)
        gap = actual_pct - bench_pct
        total_deviation += abs(gap)

        if gap > 5:
            status = "overweight"
        elif gap < -5:
            status = "underweight"
        else:
            status = "aligned"

        gaps[category] = {
            "actual_pct": actual_pct,
            "benchmark_pct": bench_pct,
            "gap_pct": round(gap, 2),
            "status": status,
        }

    # Score: 100 - total deviation (capped at 0)
    allocation_score = max(0, round(100 - total_deviation, 1))

    recommendations = _generate_allocation_recommendations(gaps, actual, age)

    return {
        "actual_allocation": actual,
        "benchmark_allocation": benchmark,
        "gaps": gaps,
        "allocation_score": allocation_score,
        "risk_profile": risk_profile,
        "recommendations": recommendations,
    }


def _generate_allocation_recommendations(
    gaps: dict,
    actual: dict,
    age: int,
) -> list[str]:
    recommendations = []
    thresholds = RISK_THRESHOLDS

    equity_gap = gaps.get("equity", {})
    gold_gap = gaps.get("gold", {})
    debt_gap = gaps.get("debt", {})

    # Critical: equity overweight
    if equity_gap.get("gap_pct", 0) > thresholds["high"]["equity_overweight_pct"]:
        recommendations.append(
            f"⚠️ HIGH: Equity is {equity_gap['actual_pct']:.1f}% of portfolio "
            f"(benchmark: {equity_gap['benchmark_pct']:.1f}%). "
            "Consider moving excess to debt or gold to reduce volatility risk."
        )

    # No gold allocation
    if actual.get("gold", 0) < thresholds["high"]["min_gold_allocation_pct"]:
        recommendations.append(
            "⚠️ HIGH: No meaningful gold allocation (<5%). "
            "Gold provides inflation hedge and negative correlation to equity. "
            "Consider Sovereign Gold Bonds (SGB) for tax-efficient gold exposure."
        )

    # No debt allocation
    if actual.get("debt", 0) < thresholds["high"]["min_debt_allocation_pct"]:
        recommendations.append(
            "⚠️ HIGH: Debt allocation is very low (<10%). "
            "Add liquid funds or short-duration debt funds for stability and emergency access."
        )

    # Underweight equity for young investors
    if age < 35 and equity_gap.get("gap_pct", 0) < -15:
        recommendations.append(
            "📈 MEDIUM: At your age, you can afford higher equity exposure. "
            "Consider increasing equity allocation through index funds or diversified equity MFs."
        )

    # Real estate overweight
    re_gap = gaps.get("real_estate", {})
    if re_gap.get("actual_pct", 0) > 40:
        recommendations.append(
            "🏠 MEDIUM: Real estate is >40% of net worth. "
            "This creates illiquidity risk. Ensure you have sufficient liquid assets."
        )

    if not recommendations:
        recommendations.append("✅ Portfolio allocation is well-balanced relative to your age profile.")

    return recommendations
