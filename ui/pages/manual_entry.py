"""
Manual asset entry page — add gold, land, FD, PPF, NPS, stocks, etc.
"""

from datetime import date

import streamlit as st

from core.data.market_data import get_gold_price_inr, get_stock_price
from core.data.portfolio_store import (
    add_manual_asset,
    delete_manual_asset,
    get_manual_assets,
    update_manual_asset_value,
)

ASSET_TYPE_OPTIONS = {
    "Gold (Physical)": "gold_physical",
    "Gold ETF": "gold_etf",
    "Sovereign Gold Bond (SGB)": "sgb",
    "Digital Gold": "gold_digital",
    "Silver (Physical)": "silver_physical",
    "Fixed Deposit (FD)": "fd",
    "PPF": "ppf",
    "NPS": "nps",
    "RBI Floating Rate Bond": "rbi_bond",
    "Post Office Scheme": "post_office",
    "Residential Property": "residential_property",
    "Land": "land",
    "Commercial Property": "commercial_property",
    "NSE Stock": "stock_nse",
    "BSE Stock": "stock_bse",
    "REIT / InvIT": "reit",
    "Savings Account": "savings_account",
}


def render() -> None:
    st.title("➕ Add Assets")
    st.caption("Add gold, land, FD, PPF, NPS, stocks, and other assets to your portfolio.")

    tab_add, tab_view = st.tabs(["Add New Asset", "View & Manage Assets"])

    with tab_add:
        _render_add_form()

    with tab_view:
        _render_asset_list()


def _render_add_form() -> None:
    asset_display = st.selectbox("Asset Type", list(ASSET_TYPE_OPTIONS.keys()))
    asset_type = ASSET_TYPE_OPTIONS[asset_display]

    with st.form("add_asset_form"):
        col1, col2 = st.columns(2)

        with col1:
            asset_name = st.text_input(
                "Asset Name / Description",
                placeholder="e.g., SBI Gold ETF, HDFC FD, Plot in Pune",
            )
            purchase_price = st.number_input("Purchase Price (₹)", min_value=0.0, step=1000.0)
            purchase_date = st.date_input("Purchase Date", value=date.today())

        with col2:
            # Dynamic fields based on asset type
            quantity = 1.0
            unit = "units"
            interest_rate = None
            maturity_date = None
            location = None

            if asset_type in ("gold_physical", "silver_physical"):
                quantity = st.number_input("Quantity (grams)", min_value=0.0, step=1.0)
                unit = "grams"
                sub_type = st.selectbox("Purity", ["24k", "22k", "18k"])
            elif asset_type == "sgb":
                quantity = st.number_input("Units (bonds)", min_value=0.0, step=1.0)
                unit = "bonds"
                interest_rate = 2.5
                maturity_date = st.date_input("Maturity Date")
                sub_type = "sgb"
            elif asset_type in ("fd", "rbi_bond", "post_office"):
                quantity = 1.0
                unit = "INR"
                interest_rate = st.number_input("Interest Rate (%)", min_value=0.0, max_value=20.0, step=0.1)
                maturity_date = st.date_input("Maturity Date")
                sub_type = asset_type
            elif asset_type in ("residential_property", "land", "commercial_property"):
                quantity = st.number_input("Area (sq ft)", min_value=0.0, step=100.0)
                unit = "sq_ft"
                location = st.text_input("Location (City / Area)")
                sub_type = asset_type
            elif asset_type in ("stock_nse", "stock_bse"):
                quantity = st.number_input("Shares", min_value=0.0, step=1.0)
                unit = "shares"
                sub_type = st.text_input("Ticker Symbol (e.g., HDFCBANK.NS)")
            else:
                quantity = st.number_input("Quantity / Units", min_value=0.0, step=1.0)
                unit = "units"
                sub_type = asset_type

            current_value = st.number_input(
                "Current Value (₹)",
                min_value=0.0,
                value=float(purchase_price),
                step=1000.0,
                help="Enter current market value. You can update this later.",
            )

        notes = st.text_area("Notes (optional)", placeholder="Any additional details...")

        submitted = st.form_submit_button("💾 Add Asset", type="primary")

        if submitted:
            if not asset_name:
                st.error("Please enter an asset name.")
            elif purchase_price <= 0:
                st.error("Please enter a valid purchase price.")
            else:
                asset_id = add_manual_asset({
                    "asset_name": asset_name,
                    "asset_type": asset_type,
                    "sub_type": sub_type if "sub_type" in dir() else asset_type,
                    "quantity": quantity,
                    "unit": unit,
                    "purchase_price_inr": purchase_price,
                    "purchase_date": purchase_date,
                    "current_value_inr": current_value,
                    "last_valued_date": date.today(),
                    "interest_rate": interest_rate,
                    "maturity_date": maturity_date,
                    "location": location,
                    "notes": notes,
                })
                st.success(f"✅ Asset added successfully! (ID: {asset_id})")

    # Quick gold price helper
    if "gold" in asset_type:
        st.divider()
        if st.button("🔄 Fetch Current Gold Price"):
            with st.spinner("Fetching gold price..."):
                price = get_gold_price_inr("24k")
            if price:
                st.info(f"Current 24k gold price: ₹{price:,.2f} per gram")
            else:
                st.warning("Could not fetch gold price. Check your internet connection.")


def _render_asset_list() -> None:
    assets = get_manual_assets()

    if assets.empty:
        st.info("No manual assets added yet.")
        return

    st.dataframe(
        assets[[
            "id", "asset_name", "asset_type", "quantity", "unit",
            "purchase_price_inr", "current_value_inr", "interest_rate",
            "maturity_date", "location",
        ]],
        use_container_width=True,
        hide_index=True,
    )

    st.divider()
    st.subheader("Update Asset Value")
    col1, col2, col3 = st.columns(3)
    with col1:
        asset_id = st.number_input("Asset ID", min_value=1, step=1)
    with col2:
        new_value = st.number_input("New Current Value (₹)", min_value=0.0, step=1000.0)
    with col3:
        st.write("")
        st.write("")
        if st.button("Update Value"):
            update_manual_asset_value(int(asset_id), new_value)
            st.success("✅ Value updated!")
            st.rerun()

    st.divider()
    st.subheader("Delete Asset")
    del_id = st.number_input("Asset ID to Delete", min_value=1, step=1, key="del_id")
    if st.button("🗑️ Delete Asset", type="secondary"):
        delete_manual_asset(int(del_id))
        st.success("Asset deleted.")
        st.rerun()
