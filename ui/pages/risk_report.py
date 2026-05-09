"""
Risk assessment report page — full portfolio risk analysis with visualizations.
"""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core.data.portfolio_store import (
    get_manual_assets,
    get_mf_holdings,
    get_total_portfolio_value,
    get_user_profile,
)
from core.risk.allocation_analyzer import analyze_allocation
from core.risk.asset_risk_scorer import score_all_holdings
from core.risk.mitigation_engine import generate_mitigation_actions
from core.risk.portfolio_risk import get_portfolio_metrics

PRIORITY_COLORS = {
    "CRITICAL": "🔴",
    "HIGH": "🟠",
    "MEDIUM": "🟡",
    "LOW": "🟢",
}


def render() -> None:
    st.title("⚠️ Risk Assessment Report")

    profile = get_user_profile()
    mf_holdings = get_mf_holdings()
    manual_assets = get_manual_assets()
    totals = get_total_portfolio_value()

    if mf_holdings.empty and manual_assets.empty:
        st.warning("No portfolio data found. Please upload your portfolio file first.")
        return

    if not profile:
        st.warning("Please complete your profile first for an accurate risk assessment.")
        return

    age = int(profile.get("age", 35) or 35)
    total_value = totals["total_current_value_inr"]

    with st.spinner("Running risk analysis... (this may take a moment for NAV history fetching)"):
        # Score all holdings
        holdings_scores = score_all_holdings(mf_holdings, manual_assets, total_value)

        # Allocation analysis
        allocation_analysis = analyze_allocation(mf_holdings, manual_assets, total_value, age)

        # Portfolio-level metrics
        portfolio_metrics = get_portfolio_metrics(mf_holdings, total_value)

        # Mitigation actions
        actions = generate_mitigation_actions(
            holdings_scores, allocation_analysis, portfolio_metrics,
            profile, mf_holdings, manual_assets, total_value,
        )

    # ── Overall Risk Score ────────────────────────────────────────────────────
    avg_risk = sum(h["risk_score"] for h in holdings_scores) / len(holdings_scores) if holdings_scores else 5.0
    critical_count = sum(1 for a in actions if a["priority"] == "CRITICAL")
    high_count = sum(1 for a in actions if a["priority"] == "HIGH")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Overall Risk Score", f"{avg_risk:.1f}/10")
    col2.metric("Allocation Score", f"{allocation_analysis['allocation_score']}/100")
    col3.metric("🔴 Critical Issues", critical_count)
    col4.metric("🟠 High Issues", high_count)

    # Risk gauge
    fig_gauge = go.Figure(go.Indicator(
        mode="gauge+number",
        value=avg_risk,
        domain={"x": [0, 1], "y": [0, 1]},
        title={"text": "Portfolio Risk Score"},
        gauge={
            "axis": {"range": [0, 10]},
            "bar": {"color": "darkblue"},
            "steps": [
                {"range": [0, 3], "color": "lightgreen"},
                {"range": [3, 5], "color": "yellow"},
                {"range": [5, 7], "color": "orange"},
                {"range": [7, 10], "color": "red"},
            ],
            "threshold": {
                "line": {"color": "red", "width": 4},
                "thickness": 0.75,
                "value": avg_risk,
            },
        },
    ))
    fig_gauge.update_layout(height=250, margin=dict(t=30, b=10))
    st.plotly_chart(fig_gauge, use_container_width=True)

    st.divider()

    # ── Allocation vs Benchmark ───────────────────────────────────────────────
    st.subheader(f"Asset Allocation vs Benchmark ({allocation_analysis['risk_profile'].title()} Profile)")

    gaps = allocation_analysis["gaps"]
    categories = list(gaps.keys())
    actual_vals = [gaps[c]["actual_pct"] for c in categories]
    bench_vals = [gaps[c]["benchmark_pct"] for c in categories]

    fig_alloc = go.Figure(data=[
        go.Bar(name="Your Allocation", x=categories, y=actual_vals, marker_color="steelblue"),
        go.Bar(name="Benchmark", x=categories, y=bench_vals, marker_color="lightcoral"),
    ])
    fig_alloc.update_layout(
        barmode="group", height=300,
        yaxis_title="Allocation (%)",
        margin=dict(t=20, b=20),
    )
    st.plotly_chart(fig_alloc, use_container_width=True)

    # Allocation recommendations
    for rec in allocation_analysis["recommendations"]:
        st.info(rec)

    st.divider()

    # ── Portfolio Metrics ─────────────────────────────────────────────────────
    st.subheader("Portfolio Risk Metrics")
    m = portfolio_metrics
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Sharpe Ratio", f"{m['sharpe_ratio']:.2f}" if m["sharpe_ratio"] else "N/A")
    col2.metric("Max Drawdown", f"{m['max_drawdown_pct']:.1f}%" if m["max_drawdown_pct"] else "N/A")
    col3.metric("Portfolio Beta", f"{m['portfolio_beta']:.2f}" if m["portfolio_beta"] else "N/A")
    col4.metric("Annualized Vol", f"{m['annualized_volatility_pct']:.1f}%" if m["annualized_volatility_pct"] else "N/A")
    col5.metric("Weighted XIRR", f"{m['weighted_xirr']:.1f}%" if m["weighted_xirr"] else "N/A")

    st.divider()

    # ── Per-Holding Risk Scores ───────────────────────────────────────────────
    st.subheader("Individual Holding Risk Scores")
    if holdings_scores:
        risk_df_data = []
        for h in holdings_scores:
            name = h.get("fund_name") or h.get("asset_name", "Unknown")
            risk_df_data.append({
                "Asset": name[:40],
                "Type": h.get("asset_type", ""),
                "Value (₹)": h.get("current_value_inr", 0),
                "Risk Score": h.get("risk_score", 0),
                "Risk Level": h.get("risk_label", ""),
                "XIRR (%)": h.get("xirr"),
            })

        import pandas as pd
        risk_df = pd.DataFrame(risk_df_data)
        st.dataframe(
            risk_df.style.format({
                "Value (₹)": "₹{:,.0f}",
                "Risk Score": "{:.1f}",
                "XIRR (%)": lambda x: f"{x:.1f}%" if x is not None and not pd.isna(x) else "N/A",
            }).background_gradient(subset=["Risk Score"], cmap="RdYlGn_r"),
            use_container_width=True,
            hide_index=True,
        )

    st.divider()

    # ── Mitigation Actions ────────────────────────────────────────────────────
    st.subheader("Risk Mitigation Actions")
    st.caption(f"Total: {len(actions)} actions identified")

    for action in actions:
        priority = action["priority"]
        icon = PRIORITY_COLORS.get(priority, "⚪")
        with st.expander(f"{icon} [{priority}] {action['title']}", expanded=(priority == "CRITICAL")):
            st.write(action["description"])
            col1, col2 = st.columns(2)
            col1.caption(f"⏱️ Time horizon: {action['time_horizon']}")
            col2.caption(f"📈 Impact: {action['impact']}")
