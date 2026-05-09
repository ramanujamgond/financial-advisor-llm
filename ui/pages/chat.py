"""
Conversational chat interface — routes questions to Pandas Agent or LLM.
Maintains session-level chat history.
"""

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage

from core.agents.pandas_agent import run_pandas_query
from core.data.portfolio_store import get_mf_holdings, get_total_portfolio_value, get_user_profile
from core.llm.ollama_client import get_analysis_llm, stream_response
from core.llm.prompts.financial_qa import financial_qa_prompt, portfolio_context_prompt

SAMPLE_QUESTIONS = [
    "What is my total portfolio XIRR?",
    "Which fund has the highest current value?",
    "What is my total monthly SIP amount?",
    "How much have I invested in ELSS funds?",
    "Which funds are in regular plan?",
    "What is my total gain across all funds?",
    "Show me funds with XIRR below 10%",
    "What is my equity vs debt allocation?",
]


def _build_portfolio_context(mf_holdings, totals) -> str:
    if mf_holdings.empty:
        return "No portfolio data available."
    summary_lines = [
        f"Total invested: ₹{totals['total_invested_inr']:,.0f}",
        f"Current value: ₹{totals['total_current_value_inr']:,.0f}",
        f"Total gain: ₹{totals['total_gain_inr']:,.0f} ({totals['total_gain_pct']:.1f}%)",
        f"Number of funds: {len(mf_holdings)}",
    ]
    if "xirr" in mf_holdings.columns:
        avg_xirr = mf_holdings["xirr"].mean()
        if not __import__("math").isnan(avg_xirr):
            summary_lines.append(f"Average XIRR: {avg_xirr:.2f}%")
    return "\n".join(summary_lines)


def _is_data_query(question: str) -> bool:
    """Heuristic: if question involves numbers/calculations, use Pandas Agent."""
    data_keywords = [
        "total", "sum", "how much", "how many", "which fund", "highest",
        "lowest", "average", "xirr", "invested", "current value", "gain",
        "loss", "sip", "monthly", "calculate", "show me", "list", "compare",
        "percentage", "percent", "%", "₹", "rupee",
    ]
    q_lower = question.lower()
    return any(kw in q_lower for kw in data_keywords)


def render() -> None:
    st.title("💬 Chat with Your Portfolio")

    # Initialize chat history
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    mf_holdings = get_mf_holdings()
    totals = get_total_portfolio_value()
    profile = get_user_profile()

    # Sample questions
    with st.expander("💡 Sample questions", expanded=False):
        cols = st.columns(2)
        for i, q in enumerate(SAMPLE_QUESTIONS):
            if cols[i % 2].button(q, key=f"sample_{i}", use_container_width=True):
                st.session_state.pending_question = q

    # Display chat history
    for msg in st.session_state.chat_history:
        if isinstance(msg, HumanMessage):
            with st.chat_message("user"):
                st.write(msg.content)
        elif isinstance(msg, AIMessage):
            with st.chat_message("assistant"):
                st.write(msg.content)

    # Chat input
    pending = st.session_state.pop("pending_question", None)
    user_input = st.chat_input("Ask anything about your portfolio...") or pending

    if user_input:
        # Display user message
        with st.chat_message("user"):
            st.write(user_input)
        st.session_state.chat_history.append(HumanMessage(content=user_input))

        with st.chat_message("assistant"):
            if mf_holdings.empty:
                response = "No portfolio data found. Please upload your portfolio file first."
                st.write(response)
            elif _is_data_query(user_input):
                # Use Pandas Agent for data queries
                with st.spinner("Analyzing your portfolio data..."):
                    response = run_pandas_query(user_input, mf_holdings)
                st.write(response)
            else:
                # Use LLM with portfolio context for advisory questions
                portfolio_context = _build_portfolio_context(mf_holdings, totals)
                messages = portfolio_context_prompt.format_messages(
                    portfolio_context=portfolio_context,
                    chat_history=st.session_state.chat_history[:-1],
                    input=user_input,
                )
                response_chunks = []
                placeholder = st.empty()
                for chunk in stream_response(messages):
                    response_chunks.append(chunk)
                    placeholder.markdown("".join(response_chunks))
                response = "".join(response_chunks)

        st.session_state.chat_history.append(AIMessage(content=response))

    # Clear chat button
    if st.session_state.chat_history:
        if st.button("🗑️ Clear Chat", type="secondary"):
            st.session_state.chat_history = []
            st.rerun()
