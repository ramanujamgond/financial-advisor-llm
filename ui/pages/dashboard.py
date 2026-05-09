"""
Portfolio dashboard — overview, allocation chart, holdings table, and key metrics.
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
from core.risk.allocation_analyzer import analyze_allocation, compute_allocation


def render() -> None:
    st.title("🏠 Portfolio Dashboard")

    profile = get_user_profile()
    mf_holdings = get_mf_holdings()
    manual_assets = get_manual_assets()
    totals = get_total_portfolio_value()

    if mf_holdings.empty and manual_assets.empty:
        st.warning("No portfolio data found. Please upload your portfolio file first.")
        st.markdown("👈 Use the **Upload Portfolio** option in the sidebar to get started.")
        return

    # ── Top Metrics ───────────────────────────────────────────────────────────
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Total Invested", f"₹{totals['total_invested_inr']:,.0f}")
    col2.metric("Current Value", f"₹{totals['total_current_value_inr']:,.0f}")
    col3.metric(
        "Total Gain",
        f"₹{totals['total_gain_inr']:,.0f}",
        delta=f"{totals['total_gain_pct']:.1f}%",
        delta_color="normal",
    )
    col4.metric("MF Holdings", len(mf_holdings))
    col5.metric("Other Assets", len(manual_assets))

    st.divider()

    # ── Allocation Charts ─────────────────────────────────────────────────────
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Asset Allocation")
        age = int(profile.get("age", 35) or 35) if profile else 35
        allocation = compute_allocation(mf_holdings, manual_assets, totals["total_current_value_inr"])
        alloc_df = {k: v for k, v in allocation.items() if v > 0}

        if alloc_df:
            fig = px.pie(
                values=list(alloc_df.values()),
                names=list(alloc_df.keys()),
                color_discrete_sequence=px.colors.qualitative.Set2,
                hole=0.4,
            )
            fig.update_traces(textposition="inside", textinfo="percent+label")
            fig.update_layout(showlegend=True, height=350, margin=dict(t=20, b=20))
            st.plotly_chart(fig, use_container_width=True)

    with col_right:
        st.subheader("Fund Category Breakdown")
        if not mf_holdings.empty and "fund_category" in mf_holdings.columns:
            cat_data = (
                mf_holdings.groupby("fund_category")["current_value"]
                .sum()
                .sort_values(ascending=False)
                .reset_index()
            )
            cat_data.columns = ["Category", "Value"]
            cat_data = cat_data[cat_data["Value"] > 0]

            if not cat_data.empty:
                fig2 = px.bar(
                    cat_data,
                    x="Value",
                    y="Category",
                    orientation="h",
                    color="Value",
                    color_continuous_scale="Blues",
                    text_auto=".2s",
                )
                fig2.update_layout(
                    showlegend=False, height=350,
                    margin=dict(t=20, b=20),
                    coloraxis_showscale=False,
                )
                st.plotly_chart(fig2, use_container_width=True)

    st.divider()

    # ── Holdings Table ────────────────────────────────────────────────────────
    st.subheader("Mutual Fund Holdings")
    if not mf_holdings.empty:
        display = mf_holdings[[
            "fund_name", "amc_name", "fund_category",
            "invested_amount", "current_value", "xirr",
            "plan_type", "asset_type",
        ]].copy()

        display["gain"] = display["current_value"] - display["invested_amount"]
        display["gain_pct"] = (display["gain"] / display["invested_amount"] * 100).round(2)

        display = display.rename(columns={
            "fund_name": "Fund",
            "amc_name": "AMC",
            "fund_category": "Category",
            "invested_amount": "Invested (₹)",
            "current_value": "Current (₹)",
            "xirr": "XIRR (%)",
            "plan_type": "Plan",
            "gain": "Gain (₹)",
            "gain_pct": "Gain %",
        })

        st.dataframe(
            display.style.format({
                "Invested (₹)": "₹{:,.0f}",
                "Current (₹)": "₹{:,.0f}",
                "Gain (₹)": "₹{:,.0f}",
                "XIRR (%)": "{:.2f}%",
                "Gain %": "{:.2f}%",
            }).background_gradient(subset=["XIRR (%)"], cmap="RdYlGn"),
            use_container_width=True,
            hide_index=True,
        )

    # ── Manual Assets ─────────────────────────────────────────────────────────
    if not manual_assets.empty:
        st.divider()
        st.subheader("Other Assets (Gold, Land, FD, etc.)")
        display_manual = manual_assets[[
            "asset_name", "asset_type", "purchase_price_inr",
            "current_value_inr", "interest_rate",
        ]].copy()
        display_manual["gain_inr"] = display_manual["current_value_inr"] - display_manual["purchase_price_inr"]
        st.dataframe(display_manual, use_container_width=True, hide_index=True)
