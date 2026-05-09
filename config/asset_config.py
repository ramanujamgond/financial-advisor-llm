"""
Asset class definitions, risk weights, allocation benchmarks,
and Indian tax rules (post Budget 2024).
"""

from __future__ import annotations
from typing import Final

# ── Asset Categories ──────────────────────────────────────────────────────────
ASSET_CATEGORIES: Final[dict[str, list[str]]] = {
    "equity": [
        "equity_mf", "elss", "index_fund", "etf_equity",
        "stock_nse", "stock_bse", "reit", "invit",
    ],
    "debt": [
        "debt_mf", "fd", "ppf", "nps", "rbi_bond",
        "post_office", "sgb",
    ],
    "gold": [
        "gold_physical", "gold_etf", "gold_digital", "sgb",
    ],
    "real_estate": [
        "residential_property", "land", "commercial_property",
    ],
    "cash": [
        "savings_account", "liquid_mf",
    ],
}

# ── Liquidity Scores (1 = most liquid, 10 = least liquid) ────────────────────
LIQUIDITY_SCORES: Final[dict[str, int]] = {
    "equity_mf": 2,
    "elss": 8,          # 3-year lock-in
    "index_fund": 2,
    "etf_equity": 2,
    "stock_nse": 1,
    "stock_bse": 1,
    "reit": 3,
    "invit": 3,
    "debt_mf": 2,
    "fd": 6,            # premature withdrawal penalty
    "ppf": 9,           # 15-year lock-in, partial after 7
    "nps": 9,           # locked till 60
    "rbi_bond": 7,
    "post_office": 6,
    "sgb": 5,           # tradeable on exchange, but spread is wide
    "gold_physical": 4,
    "gold_etf": 2,
    "gold_digital": 3,
    "residential_property": 9,
    "land": 10,
    "commercial_property": 9,
    "savings_account": 1,
    "liquid_mf": 1,
}

# ── Base Category Risk (1–10) ─────────────────────────────────────────────────
CATEGORY_BASE_RISK: Final[dict[str, float]] = {
    "equity_mf": 7.0,
    "elss": 7.5,
    "index_fund": 6.0,
    "etf_equity": 6.5,
    "stock_nse": 9.0,
    "stock_bse": 9.0,
    "reit": 5.5,
    "invit": 5.0,
    "debt_mf": 3.0,
    "fd": 1.5,
    "ppf": 1.0,
    "nps": 4.0,
    "rbi_bond": 1.5,
    "post_office": 1.0,
    "sgb": 4.0,
    "gold_physical": 4.5,
    "gold_etf": 4.5,
    "gold_digital": 5.0,
    "residential_property": 4.0,
    "land": 5.0,
    "commercial_property": 5.5,
    "savings_account": 1.0,
    "liquid_mf": 1.5,
}

# ── Risk Score Weights ────────────────────────────────────────────────────────
RISK_WEIGHTS: Final[dict[str, float]] = {
    "volatility": 0.30,
    "concentration": 0.25,
    "liquidity": 0.15,
    "alpha": 0.20,
    "category": 0.10,
}

# ── Age-Based Allocation Benchmarks (%) ──────────────────────────────────────
ALLOCATION_BENCHMARKS: Final[dict[str, dict[str, float]]] = {
    "aggressive": {   # age < 35
        "equity": 70.0,
        "debt": 15.0,
        "gold": 10.0,
        "real_estate": 5.0,
        "cash": 0.0,
    },
    "moderate": {     # age 35–50
        "equity": 50.0,
        "debt": 25.0,
        "gold": 15.0,
        "real_estate": 10.0,
        "cash": 0.0,
    },
    "conservative": { # age > 50
        "equity": 30.0,
        "debt": 40.0,
        "gold": 15.0,
        "real_estate": 15.0,
        "cash": 0.0,
    },
}

def get_risk_profile(age: int) -> str:
    if age < 35:
        return "aggressive"
    if age <= 50:
        return "moderate"
    return "conservative"

# ── Indian Tax Rules (Post Budget 2024) ──────────────────────────────────────
TAX_RULES: Final[dict[str, dict]] = {
    "equity_ltcg": {
        "holding_months": 12,
        "rate": 0.125,           # 12.5%
        "exemption_inr": 125000, # ₹1.25L per year
        "description": "Equity LTCG: 12.5% above ₹1.25L (Budget 2024)",
    },
    "equity_stcg": {
        "holding_months": 12,
        "rate": 0.20,            # 20%
        "description": "Equity STCG: 20% (Budget 2024)",
    },
    "debt_mf": {
        "holding_months": 0,
        "rate": "slab",          # taxed at income slab rate
        "description": "Debt MF: Slab rate, no indexation (post April 2023)",
    },
    "gold_physical_ltcg": {
        "holding_months": 24,
        "rate": 0.125,
        "description": "Physical gold LTCG: 12.5% without indexation (Budget 2024)",
    },
    "gold_physical_stcg": {
        "holding_months": 24,
        "rate": "slab",
        "description": "Physical gold STCG: Slab rate",
    },
    "sgb_maturity": {
        "holding_months": 96,    # 8 years
        "rate": 0.0,             # tax-free at maturity
        "description": "SGB: Tax-free on maturity redemption",
    },
    "sgb_premature": {
        "holding_months": 12,
        "rate": 0.125,
        "description": "SGB premature: 12.5% LTCG if held > 1 year",
    },
    "real_estate_ltcg": {
        "holding_months": 24,
        "rate": 0.125,           # indexation removed in Budget 2024
        "description": "Real estate LTCG: 12.5% without indexation (Budget 2024)",
    },
    "real_estate_stcg": {
        "holding_months": 24,
        "rate": "slab",
        "description": "Real estate STCG: Slab rate",
    },
    "ppf": {
        "rate": 0.0,
        "description": "PPF: EEE — fully tax-free (contribution, interest, maturity)",
    },
    "fd_interest": {
        "rate": "slab",
        "tds_threshold_inr": 40000,
        "description": "FD interest: Slab rate, TDS above ₹40K/year",
    },
}

# ── 80C Eligible Instruments ──────────────────────────────────────────────────
SECTION_80C_INSTRUMENTS: Final[list[str]] = [
    "elss", "ppf", "nps_tier1", "life_insurance_premium",
    "home_loan_principal", "sukanya_samriddhi", "nsc", "kvp",
    "tuition_fees", "epf",
]
SECTION_80C_LIMIT_INR: Final[int] = 150000  # ₹1.5L

# ── Risk Mitigation Thresholds ────────────────────────────────────────────────
RISK_THRESHOLDS: Final[dict[str, dict]] = {
    "critical": {
        "single_asset_concentration_pct": 40.0,
        "emergency_fund_months": 3,
        "negative_xirr_years": 3,
    },
    "high": {
        "equity_overweight_pct": 20.0,
        "min_gold_allocation_pct": 5.0,
        "min_debt_allocation_pct": 10.0,
        "debt_fund_min_credit_rating": "AA",
    },
    "medium": {
        "negative_alpha_years": 2,
        "max_expense_ratio_equity_pct": 1.0,
    },
    "low": {
        "ltcg_harvest_threshold_inr": 125000,
    },
}
