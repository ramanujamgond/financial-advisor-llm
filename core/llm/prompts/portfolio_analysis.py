"""
Prompt templates for portfolio analysis, XIRR interpretation,
fund comparison, and tax calculations.
"""

from langchain_core.prompts import ChatPromptTemplate

SYSTEM_PORTFOLIO_ANALYST = """You are a portfolio analyst for Indian mutual fund and multi-asset investments.
You have access to real portfolio data. Be precise, show calculations, and use Indian financial terminology.

Important context:
- NJ India is a mutual fund distribution platform (not an AMC)
- XIRR is the standard return metric for SIP investments in India
- Nifty 50 CAGR benchmark: ~12-13% over 10 years
- Expense ratio matters: direct plans save 0.5-1% annually vs regular plans
- SEBI fund categories: Large Cap, Mid Cap, Small Cap, Flexi Cap, ELSS, Debt, Hybrid"""

xirr_analysis_prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PORTFOLIO_ANALYST),
    ("human", """Analyze the XIRR performance of this portfolio:

Holdings with XIRR:
{holdings_xirr}

Benchmark XIRR (Nifty 50): {nifty_xirr}%
Investment Period: {investment_period}

For each fund:
1. Compare XIRR vs benchmark
2. Classify as outperformer / in-line / underperformer
3. Identify funds that should be reviewed for exit

Then provide an overall portfolio XIRR assessment."""),
])

tax_calculation_prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PORTFOLIO_ANALYST),
    ("human", """Calculate the tax liability for this redemption scenario:

Holdings to redeem:
{holdings_to_redeem}

User's income tax slab: {tax_slab}%
Current financial year: {financial_year}
LTCG already booked this year: ₹{ltcg_already_booked}

Apply post-Budget 2024 Indian tax rules:
- Equity LTCG: 12.5% above ₹1.25L (holding > 12 months)
- Equity STCG: 20% (holding < 12 months)
- Debt MF: Slab rate regardless of holding period
- SGB maturity: Tax-free
- Physical gold LTCG: 12.5% (holding > 24 months)

Show:
1. Per-holding tax calculation
2. Total tax liability
3. Net proceeds after tax
4. LTCG harvesting opportunity (if applicable)"""),
])

fund_comparison_prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PORTFOLIO_ANALYST),
    ("human", """Compare these mutual funds and recommend the best option:

Funds to compare:
{funds_data}

Comparison criteria:
1. 1Y / 3Y / 5Y returns vs category average
2. Expense ratio (direct vs regular)
3. Sharpe ratio and Sortino ratio
4. Maximum drawdown
5. Fund manager tenure and consistency
6. AUM size and liquidity

User's investment goal: {investment_goal}
Investment horizon: {investment_horizon}
Risk tolerance: {risk_tolerance}

Give a clear recommendation with reasoning."""),
])

sip_projection_prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PORTFOLIO_ANALYST),
    ("human", """Project the future value of this SIP portfolio:

Current SIP details:
{sip_details}

Assumptions:
- Expected annual return: {expected_return}%
- Inflation rate: {inflation_rate}%
- Investment horizon: {horizon_years} years

Calculate:
1. Future corpus at end of horizon
2. Real value (inflation-adjusted)
3. Monthly SIP needed to reach target corpus of ₹{target_corpus}
4. Year-by-year projection table (show every 5 years)
5. Impact of increasing SIP by 10% annually (step-up SIP)"""),
])
