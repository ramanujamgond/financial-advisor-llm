"""
Main Streamlit application entry point.
Run with: streamlit run ui/app.py
"""

import streamlit as st

from config.settings import DB_PATH
from core.data.portfolio_store import get_user_profile, initialize_schema
from core.llm.ollama_client import check_ollama_health

st.set_page_config(
    page_title="FinAdvisor India",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Initialize DB schema on first run
initialize_schema()


def _sidebar() -> None:
    with st.sidebar:
        st.title("📊 FinAdvisor India")
        st.caption("Local · Private · AI-Powered")
        st.divider()

        # Ollama health check
        health = check_ollama_health()
        if health["status"] == "ok":
            st.success(f"🟢 LLM: {health['active_model']}", icon="✅")
        else:
            st.error(f"🔴 Ollama: {health.get('message', 'Not connected')}")
            st.info("Start Ollama and run:\n`ollama pull deepseek-r1:7b-distill-q4_K_M`")

        st.divider()

        # Navigation
        st.subheader("Navigation")
        page = st.radio(
            "Go to",
            options=[
                "🏠 Dashboard",
                "💬 Chat",
                "📁 Upload Portfolio",
                "⚠️ Risk Report",
                "➕ Add Assets",
                "👤 Profile",
            ],
            label_visibility="collapsed",
        )

        st.divider()

        # Quick stats
        profile = get_user_profile()
        if profile:
            st.caption(f"👤 {profile.get('name', 'User')}")
            st.caption(f"🎯 Risk Profile: {_get_risk_label(profile.get('age', 35))}")

    return page


def _get_risk_label(age: int) -> str:
    if age < 35:
        return "Aggressive"
    if age <= 50:
        return "Moderate"
    return "Conservative"


def main() -> None:
    page = _sidebar()

    if page == "🏠 Dashboard":
        from ui.pages.dashboard import render
        render()
    elif page == "💬 Chat":
        from ui.pages.chat import render
        render()
    elif page == "📁 Upload Portfolio":
        from ui.pages.upload import render
        render()
    elif page == "⚠️ Risk Report":
        from ui.pages.risk_report import render
        render()
    elif page == "➕ Add Assets":
        from ui.pages.manual_entry import render
        render()
    elif page == "👤 Profile":
        from ui.pages.profile import render
        render()


if __name__ == "__main__":
    main()
