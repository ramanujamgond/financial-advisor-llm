"""
User profile setup page — onboarding and profile management.
"""

import streamlit as st

from core.data.portfolio_store import get_user_profile, upsert_user_profile


def render() -> None:
    st.title("👤 Your Profile")
    st.caption("This information personalizes your risk assessment and allocation benchmarks.")

    profile = get_user_profile() or {}

    with st.form("profile_form"):
        col1, col2 = st.columns(2)

        with col1:
            name = st.text_input("Your Name", value=profile.get("name", ""))
            age = st.number_input(
                "Age", min_value=18, max_value=80,
                value=int(profile.get("age", 30) or 30),
            )
            monthly_income = st.number_input(
                "Monthly Income (₹)", min_value=0,
                value=int(profile.get("monthly_income_inr", 0) or 0),
                step=5000,
            )
            monthly_expenses = st.number_input(
                "Monthly Expenses (₹)", min_value=0,
                value=int(profile.get("monthly_expenses_inr", 0) or 0),
                step=5000,
            )

        with col2:
            risk_appetite = st.slider(
                "Risk Appetite (1 = Very Conservative, 10 = Very Aggressive)",
                min_value=1, max_value=10,
                value=int(profile.get("risk_appetite", 5) or 5),
            )
            retirement_age = st.number_input(
                "Target Retirement Age", min_value=40, max_value=75,
                value=int(profile.get("retirement_age", 60) or 60),
            )
            target_corpus = st.number_input(
                "Target Retirement Corpus (₹)", min_value=0,
                value=int(profile.get("target_corpus_inr", 10000000) or 10000000),
                step=500000,
                help="How much corpus do you want at retirement?",
            )

        submitted = st.form_submit_button("💾 Save Profile", type="primary")

        if submitted:
            upsert_user_profile({
                "name": name,
                "age": age,
                "monthly_income_inr": monthly_income,
                "monthly_expenses_inr": monthly_expenses,
                "risk_appetite": risk_appetite,
                "retirement_age": retirement_age,
                "target_corpus_inr": target_corpus,
            })
            st.success("✅ Profile saved successfully!")
            st.rerun()

    # Show derived info
    if profile:
        st.divider()
        col1, col2, col3 = st.columns(3)
        with col1:
            savings = (profile.get("monthly_income_inr", 0) or 0) - (profile.get("monthly_expenses_inr", 0) or 0)
            st.metric("Monthly Savings", f"₹{savings:,.0f}")
        with col2:
            savings_rate = (savings / profile["monthly_income_inr"] * 100) if profile.get("monthly_income_inr") else 0
            st.metric("Savings Rate", f"{savings_rate:.1f}%")
        with col3:
            years_to_retire = (profile.get("retirement_age", 60) or 60) - (profile.get("age", 30) or 30)
            st.metric("Years to Retirement", f"{years_to_retire}")
