"""
Portfolio upload page — handles CSV, Excel file ingestion.
"""

import tempfile
from pathlib import Path

import streamlit as st

from core.data.portfolio_store import get_mf_holdings_summary, upsert_mf_holdings
from core.ingestion.excel_csv_loader import get_portfolio_summary, load_portfolio_file


def render() -> None:
    st.title("📁 Upload Portfolio")
    st.caption("Upload your NJ India portfolio export or any mutual fund CSV/Excel file.")

    with st.expander("ℹ️ How to export from NJ India", expanded=False):
        st.markdown("""
        1. Log in to your NJ India partner account
        2. Go to **My Portfolio** → **Portfolio Summary**
        3. Click **Download** → select **CSV** or **Excel**
        4. Upload the downloaded file here

        The system automatically normalizes column names from NJ India's format.
        """)

    uploaded_file = st.file_uploader(
        "Choose your portfolio file",
        type=["csv", "xlsx", "xls"],
        help="Supported: NJ India CSV/Excel exports, CAMS statements, generic MF portfolio files",
    )

    if uploaded_file is not None:
        st.info(f"📄 File: **{uploaded_file.name}** ({uploaded_file.size / 1024:.1f} KB)")

        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=Path(uploaded_file.name).suffix,
        ) as tmp:
            tmp.write(uploaded_file.getvalue())
            tmp_path = tmp.name

        try:
            with st.spinner("Parsing portfolio file..."):
                df = load_portfolio_file(tmp_path)

            st.success(f"✅ Parsed {len(df)} fund holdings")

            # Preview
            st.subheader("Preview")
            display_cols = [
                c for c in [
                    "fund_name", "amc_name", "fund_category", "units",
                    "invested_amount", "current_value", "xirr", "plan_type",
                ]
                if c in df.columns
            ]
            st.dataframe(df[display_cols].head(20), use_container_width=True)

            # Summary
            summary = get_portfolio_summary(df)
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Total Funds", summary["total_funds"])
            col2.metric("Total Invested", f"₹{summary['total_invested_inr']:,.0f}")
            col3.metric("Current Value", f"₹{summary['total_current_value_inr']:,.0f}")
            col4.metric(
                "Total Gain",
                f"₹{summary['total_gain_inr']:,.0f}",
                delta=f"{summary['total_gain_pct']:.1f}%",
            )

            # Confirm save
            if st.button("💾 Save to Portfolio Database", type="primary"):
                with st.spinner("Saving to database..."):
                    count = upsert_mf_holdings(df)
                st.success(f"✅ Saved {count} holdings to database!")
                st.balloons()

        except Exception as exc:
            st.error(f"❌ Failed to parse file: {exc}")
            st.info("Ensure the file is a valid NJ India or mutual fund portfolio export.")
        finally:
            Path(tmp_path).unlink(missing_ok=True)

    # Show current DB state
    st.divider()
    st.subheader("Current Portfolio in Database")
    try:
        db_summary = get_mf_holdings_summary()
        if db_summary.get("total_funds", 0):
            col1, col2, col3 = st.columns(3)
            col1.metric("Funds in DB", int(db_summary.get("total_funds", 0)))
            col2.metric("Total Invested", f"₹{db_summary.get('total_invested', 0):,.0f}")
            col3.metric("Current Value", f"₹{db_summary.get('total_current_value', 0):,.0f}")
        else:
            st.info("No portfolio data in database yet. Upload a file above.")
    except Exception:
        st.info("No portfolio data in database yet.")
