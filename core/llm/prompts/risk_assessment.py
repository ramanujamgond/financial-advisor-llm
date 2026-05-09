"""
Prompt templates for risk assessment and mitigation analysis.
"""

from langchain_core.prompts import ChatPromptTemplate

SYSTEM_RISK_ANALYST = """You are a quantitative risk analyst specializing in Indian retail investor portfolios.
Analyze the provided portfolio data and generate a structured risk assessment.

Output format — always use this exact structure:
1. OVERALL RISK SCORE: X/10 (with brief justification)
2. CRITICAL RISKS: (list, or "None")
3. HIGH RISKS: (list, or "None")
4. MEDIUM RISKS: (list, or "None")
5. LOW RISKS: (list, or "None")
6. TOP 5 MITIGATION ACTIONS: (numbered, ranked by urgency, each with a time horizon)
7. PORTFOLIO STRENGTHS: (what is working well)

Use Indian financial context:
- Benchmark against Nifty 50 for equity performance
- Apply SEBI mutual fund categorization
- Reference Indian inflation (CPI ~5%) for real return calculations
- Apply post-Budget 2024 tax rules"""

risk_assessment_prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_RISK_ANALYST),
    ("human", """Analyze this portfolio and generate a complete risk assessment:

Portfolio Summary:
{portfolio_summary}

Asset Allocation:
{asset_allocation}

Individual Holdings Risk Scores:
{holdings_risk_scores}

User Profile:
- Age: {age}
- Risk Profile: {risk_profile}
- Monthly Income: ₹{monthly_income}
- Monthly Expenses: ₹{monthly_expenses}
- Emergency Fund (months): {emergency_fund_months}

Generate the full risk assessment now."""),
])

mitigation_prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_RISK_ANALYST),
    ("human", """Based on this risk assessment, generate detailed, actionable mitigation steps:

Risk Assessment:
{risk_assessment}

For each mitigation action provide:
- Specific action to take
- Why it reduces risk
- Estimated impact on portfolio risk score
- Time horizon (immediate / 30 days / 90 days / annual)
- Approximate cost or effort involved

Focus on practical steps an Indian retail investor can take without a financial advisor."""),
])

stress_test_prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_RISK_ANALYST),
    ("human", """Perform a stress test on this portfolio for the following scenario:

Scenario: {scenario}

Portfolio Holdings:
{holdings}

Calculate:
1. Estimated portfolio value change (₹ and %)
2. Which holdings are most affected and why
3. Which holdings provide protection (negative correlation)
4. Recovery time estimate based on historical precedent
5. Recommended defensive actions before this scenario materializes

Use historical Indian market data where relevant (2008 crash, 2020 COVID crash, 2022 rate hike cycle)."""),
])
