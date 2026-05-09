# Local Indian Financial Advisor — Full Implementation Plan
**Target Hardware:** NVIDIA RTX 3060 Ti (8GB VRAM) · 32GB RAM · Windows 11
**Primary User:** Personal finance evaluation — NJ India mutual funds, gold, land, and all Indian asset classes
**Core Principle:** 100% local, 100% private, zero cloud dependency for core reasoning

---

## 1. Problem Statement

You need a private, intelligent financial advisor that:
- Understands your actual financial data (NJ India MF portfolio, bank statements, expense sheets, property records)
- Covers all Indian investment types — mutual funds, gold (physical/digital/ETF/SGB), land/real estate, FD, PPF, NPS, stocks, REITs, SGBs
- Performs advanced risk assessment across your entire portfolio
- Fetches live Indian market data (NAV, gold price, NSE/BSE) to validate insights
- Evolves incrementally — starts simple, grows into a full agentic system
- Runs entirely on your RTX 3060 Ti without sending data to any cloud

---

## 2. Indian Asset Class Coverage

The system must understand and evaluate all of the following:

### 2.1 Market-Linked Investments
| Asset Class | Data Source | Risk Level | Key Metrics |
|---|---|---|---|
| Mutual Funds (Equity) | mfapi.in / mfdata.in | High | XIRR, Alpha, Beta, Sharpe Ratio, Drawdown |
| Mutual Funds (Debt) | mfapi.in | Low-Medium | YTM, Duration, Credit Rating |
| Mutual Funds (Hybrid) | mfapi.in | Medium | Asset Allocation %, Volatility |
| ELSS | mfapi.in | High | Lock-in status, Tax saved under 80C |
| Direct Stocks (NSE/BSE) | yfinance (.NS / .BO tickers) | Very High | P/E, P/B, Dividend Yield, Beta |
| Index Funds / ETFs | mfapi.in + yfinance | Medium-High | Tracking Error, Expense Ratio |
| REITs / InvITs | yfinance | Medium | Distribution Yield, NAV vs Market Price |

### 2.2 Commodity Investments
| Asset Class | Data Source | Risk Level | Key Metrics |
|---|---|---|---|
| Physical Gold | IBJA API (indiagoldratesapi.com) | Medium | Purchase price vs current, purity, storage cost |
| Gold ETF | mfapi.in + yfinance | Medium | Expense ratio, tracking error |
| Sovereign Gold Bond (SGB) | RBI data + manual entry | Low-Medium | Interest rate (2.5%), maturity date, LTCG exemption |
| Digital Gold | Manual entry | Medium | Platform premium, spread |
| Silver | yfinance (SI=F) + MCX | High | Industrial demand correlation |

### 2.3 Fixed Income / Guaranteed Returns
| Asset Class | Data Source | Risk Level | Key Metrics |
|---|---|---|---|
| Fixed Deposit | Manual entry | Very Low | Interest rate, tenure, bank rating |
| PPF | Manual entry | Very Low | Contribution history, maturity, 80C benefit |
| NPS | Manual entry + PFRDA data | Low-Medium | Tier I/II, asset allocation, annuity projection |
| RBI Bonds / Floating Rate | Manual entry | Very Low | Current rate (8.05%), lock-in |
| Post Office Schemes | Manual entry | Very Low | NSC, KVP, SCSS rates |

### 2.4 Real Estate / Land
| Asset Class | Data Source | Risk Level | Key Metrics |
|---|---|---|---|
| Residential Property | Manual entry + NHB HPI index | Low-Medium | Purchase price, current estimate, rental yield |
| Land | Manual entry + circle rate data | Low-Medium | Location, area, circle rate appreciation |
| Commercial Property | Manual entry | Medium | Rental income, cap rate |

**Note on Real Estate:** No reliable free API exists for Indian property valuation at the individual asset level. The system will use:
- NHB Residex (National Housing Bank Housing Price Index) for city-level appreciation benchmarks
- FRED API (free) for India residential property price index (quarterly)
- Manual entry for purchase price, with LLM-assisted estimation of current value based on city + locality + year

---

## 3. Risk Assessment Framework

This is the core intelligence of the system. Risk is evaluated at three levels:

### 3.1 Individual Asset Risk Score (per holding)
Each asset gets a risk score from 1–10 based on:
- **Volatility Risk** — Standard deviation of returns (3Y rolling)
- **Liquidity Risk** — How quickly can you exit? (FD = low, land = very low, MF = high)
- **Concentration Risk** — What % of your total portfolio is this single asset?
- **Credit Risk** — Applicable to debt funds, FDs (bank rating), bonds
- **Inflation Risk** — Does this asset beat inflation? (PPF at 7.1% vs CPI at ~5%)
- **Regulatory/Tax Risk** — LTCG/STCG exposure, lock-in periods, 80C dependency

### 3.2 Portfolio-Level Risk Metrics
- **Asset Allocation Score** — Actual vs recommended allocation (equity/debt/gold/real estate)
- **Correlation Matrix** — How correlated are your holdings? (gold vs equity is typically negative)
- **Portfolio Beta** — Overall market sensitivity
- **Maximum Drawdown** — Worst historical loss scenario
- **Sharpe Ratio** — Risk-adjusted return across the full portfolio
- **Concentration Risk** — Top 3 holdings as % of total portfolio

### 3.3 Goal-Based Risk Assessment
- Emergency fund adequacy (6 months of expenses in liquid assets?)
- Retirement corpus projection (NPS + PPF + MF SIP trajectory)
- Tax efficiency score (80C utilization, LTCG harvesting opportunities)
- Debt-to-asset ratio
- Insurance coverage gap (not investment, but risk mitigation)

### 3.4 Risk Mitigation Recommendations
The LLM generates actionable mitigation steps ranked by urgency:
- **Critical** — Concentration >40% in single asset, no liquid emergency fund
- **High** — Portfolio beta >1.5, no debt allocation, ELSS lock-in expiring
- **Medium** — Underperforming funds (alpha < 0 for 2+ years), gold allocation <5%
- **Low** — Expense ratio optimization, direct vs regular fund switch opportunity

---

## 4. System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    USER INTERFACE (Streamlit)                │
│         Chat + Dashboard + File Upload + Risk Alerts         │
└─────────────────────┬───────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│              LANGGRAPH ORCHESTRATION LAYER                   │
│   Query Router → Tool Selector → Self-Correction Loop        │
│   Persistent Memory (SqliteSaver) across sessions            │
└──┬──────────────┬──────────────┬──────────────┬─────────────┘
   │              │              │              │
┌──▼──┐      ┌───▼───┐     ┌────▼────┐    ┌────▼────┐
│ RAG │      │Pandas │     │  Live   │    │  Risk   │
│Node │      │ Agent │     │  Data   │    │ Engine  │
│     │      │  Node │     │  Node   │    │  Node   │
└──┬──┘      └───┬───┘     └────┬────┘    └────┬────┘
   │              │              │              │
┌──▼──────────────▼──────────────▼──────────────▼─────────────┐
│              DeepSeek-R1-Distill-Qwen-7B (Q4_K_M)           │
│              via Ollama · 4.7GB VRAM · 8192 ctx              │
└─────────────────────────────────────────────────────────────┘
   │              │              │
┌──▼──┐      ┌───▼───┐     ┌────▼────┐
│Lance│      │DuckDB │     │  APIs   │
│ DB  │      │SQLite │     │mfapi.in │
│(RAG)│      │(data) │     │yfinance │
└─────┘      └───────┘     │IBJA gold│
                            └─────────┘
```

### 4.1 Data Ingestion Layer
Handles all input formats:
- **CSV/Excel** → pandas directly
- **PDF (CAS statements)** → `casparser` library (MIT license, handles CAMS/KFintech/CDSL/NSDL)
- **PDF (AMC factsheets, general)** → Docling (simpler than MinerU, better maintained)
- **Screenshots** → PaddleOCR (runs locally on Windows, GPU-accelerated)
- **Manual entry** → Structured JSON forms in Streamlit UI

### 4.2 Core LLM
- **Model:** DeepSeek-R1-Distill-Qwen-7B (Q4_K_M via Ollama)
- **VRAM:** ~4.7GB
- **Temperature:** 0.6 for analysis, 0.1 for calculations
- **Context:** 16K tokens (safe for 8GB)
- **Fallback:** Qwen3-8B (Q4_K_M) if DeepSeek is unavailable

### 4.3 Embedding + Vector Store
- **Embedding Model:** BGE-M3 (GPU, 568M params, ~1.1GB VRAM when active)
- **Execution Strategy:** GPU on-demand — loaded into VRAM only during ingestion or retrieval, then released before the LLM loads. Since embedding and LLM inference never run concurrently, there is no VRAM conflict.
- **Vector DB:** LanceDB (disk-based, persistent, no Docker needed)
- **Chunking:** Parent-child hierarchical (512 token child, 2048 token parent)

### 4.4 Structured Data Store
- **DuckDB** — portfolio holdings, transaction history, NAV cache
- **SQLite** — LangGraph session memory (SqliteSaver)

---

## 5. Indian Data Sources (All Free, No Auth Unless Noted)

| Data Type | Source | Library/Method | Rate Limit |
|---|---|---|---|
| MF NAV (current + history) | api.mfapi.in | `requests` / `mftool` | None |
| MF Holdings + Ratios | mfdata.in | `requests` | None |
| NSE/BSE Stock Prices | Yahoo Finance | `yfinance` (.NS / .BO) | Soft limit, personal use OK |
| Nifty 50 / Sensex | yfinance (^NSEI / ^BSESN) | `yfinance` | None |
| Gold Price (India, INR) | indiagoldratesapi.com (IBJA) | `requests` | Free tier available |
| Gold Price (fallback) | gold-api.com | `requests` | 100 req/month free |
| India Property Price Index | FRED API (QINN628BIS) | `fredapi` | 120 req/min free |
| CAS PDF Parsing | Local | `casparser` (PyPI) | N/A — local |
| Screenshot OCR | Local | `paddleocr` | N/A — local |
| Web Search (news/context) | DuckDuckGo | `duckduckgo-search` | No limit, personal use |
| RBI Policy Rates | RBI website scrape | `requests` + `BeautifulSoup` | None |

---

## 6. Project Structure

```
finadviser-india/
│
├── core/
│   ├── llm/
│   │   ├── ollama_client.py          # Ollama connection + model management
│   │   └── prompts/
│   │       ├── risk_assessment.py    # Risk analysis prompt templates
│   │       ├── portfolio_analysis.py # Portfolio evaluation prompts
│   │       └── financial_qa.py       # General Q&A prompts
│   │
│   ├── ingestion/
│   │   ├── cas_parser.py             # CAS PDF → structured JSON via casparser
│   │   ├── excel_csv_loader.py       # CSV/Excel → pandas DataFrame
│   │   ├── pdf_parser.py             # General PDF → Markdown via Docling
│   │   ├── ocr_processor.py          # Screenshot → text via PaddleOCR
│   │   └── manual_entry.py           # Structured forms for gold/land/FD
│   │
│   ├── data/
│   │   ├── market_data.py            # mfapi.in, yfinance, IBJA gold
│   │   ├── portfolio_store.py        # DuckDB read/write for holdings
│   │   └── nav_cache.py              # Daily NAV caching to avoid repeat API calls
│   │
│   ├── risk/
│   │   ├── asset_risk_scorer.py      # Per-asset risk score (1-10)
│   │   ├── portfolio_risk.py         # Portfolio-level metrics (beta, sharpe, drawdown)
│   │   ├── allocation_analyzer.py    # Actual vs recommended allocation
│   │   └── mitigation_engine.py      # Ranked mitigation recommendations
│   │
│   ├── agents/
│   │   ├── pandas_agent.py           # LLM-driven pandas execution (sandboxed)
│   │   ├── sql_agent.py              # Text-to-SQL for DuckDB
│   │   ├── rag_agent.py              # Vector retrieval from LanceDB
│   │   └── market_data_agent.py      # Live data fetching tools
│   │
│   └── orchestration/
│       ├── graph.py                  # LangGraph state machine definition
│       ├── router.py                 # Query intent classification
│       ├── memory.py                 # SqliteSaver persistent memory
│       └── nodes/
│           ├── retrieval_node.py
│           ├── execution_node.py
│           ├── risk_node.py
│           └── generation_node.py
│
├── vector_store/
│   ├── embeddings.py                 # BGE-M3 on GPU (on-demand, released after each job)
│   └── lancedb_store.py              # LanceDB read/write/search
│
├── ui/
│   ├── app.py                        # Main Streamlit app
│   ├── pages/
│   │   ├── dashboard.py              # Portfolio overview + risk heatmap
│   │   ├── chat.py                   # Conversational interface
│   │   ├── upload.py                 # File upload + ingestion
│   │   ├── risk_report.py            # Full risk assessment report
│   │   └── manual_entry.py           # Add gold/land/FD manually
│   └── components/
│       ├── portfolio_chart.py        # Plotly charts
│       └── risk_gauge.py             # Risk score visualizations
│
├── data/
│   ├── portfolio.duckdb              # Main portfolio database
│   ├── memory.sqlite                 # LangGraph session memory
│   └── vector_store/                 # LanceDB files
│
├── config/
│   ├── settings.py                   # Model names, API endpoints, thresholds
│   └── asset_config.py               # Risk weights, allocation benchmarks
│
├── requirements.txt
├── .env.example
└── README.md
```

---

## 7. Build Phases

### Phase 1 — Foundation (Week 1–2) · Get Real Value Immediately

**Goal:** Chat with your NJ India portfolio data today.

**Tasks:**
1. Install Ollama on Windows 11, pull `deepseek-r1:7b-distill-q4_K_M`
2. Export your NJ India portfolio as CSV (Account → Portfolio → Download)
3. Build `excel_csv_loader.py` — normalize NJ India CSV columns to standard schema
4. Build `pandas_agent.py` — sandboxed Python REPL with RestrictedPython
5. Build basic Streamlit chat UI (`ui/app.py` + `ui/pages/chat.py`)
6. Build `portfolio_store.py` — load CSV into DuckDB for persistent storage

**Deliverable:** Ask "What is my total invested amount?", "Which fund has the highest XIRR?", "What is my SIP total per month?" and get accurate answers.

**NJ India CSV Schema (standard columns after normalization):**
```
fund_name, scheme_code, folio_number, units, purchase_nav, 
current_nav, invested_amount, current_value, xirr, 
fund_category, amc_name, sip_amount, sip_date, start_date
```

---

### Phase 2 — Risk Engine (Week 3–4) · Core Intelligence

**Goal:** Full risk assessment across your portfolio.

**Tasks:**
1. Build `asset_risk_scorer.py` — score each fund on volatility, liquidity, concentration
2. Build `portfolio_risk.py` — calculate Sharpe ratio, beta, max drawdown using mfapi.in NAV history
3. Build `allocation_analyzer.py` — compare your equity/debt/gold/cash split vs recommended
4. Build `mitigation_engine.py` — generate ranked, actionable risk mitigation steps
5. Build `ui/pages/risk_report.py` — visual risk dashboard with Plotly
6. Build `market_data.py` — integrate mfapi.in for live NAV + historical data

**Deliverable:** Full risk report showing: overall portfolio risk score, per-fund risk breakdown, allocation gaps, and top 5 mitigation actions ranked by urgency.

---

### Phase 3 — Multi-Asset Support (Week 5–6) · Gold, Land, FD, Stocks

**Goal:** Evaluate your complete financial picture, not just mutual funds.

**Tasks:**
1. Build `manual_entry.py` — Streamlit forms for gold (physical/SGB/ETF), land, FD, PPF, NPS
2. Integrate IBJA gold API (`indiagoldratesapi.com`) for live INR gold price
3. Integrate `yfinance` for NSE/BSE stocks and gold ETF prices
4. Integrate FRED API for India property price index (city-level benchmarks)
5. Extend `asset_risk_scorer.py` to handle all asset classes
6. Build `allocation_analyzer.py` to include real estate and gold in allocation model
7. Add Indian tax logic:
   - LTCG: Equity MF/stocks >1 year → 12.5% above ₹1.25L (post Budget 2024)
   - STCG: Equity MF/stocks <1 year → 20%
   - Debt MF: Taxed as per income slab (post April 2023 rule change)
   - Gold: Physical/ETF >2 years → 12.5% LTCG; SGB redemption at maturity → tax-free
   - Real estate: >2 years → 12.5% LTCG (indexation removed post Budget 2024)

**Deliverable:** Complete net worth dashboard — all assets in one view, with tax liability estimate and risk score per asset class.

---

### Phase 4 — Document Intelligence (Week 7–8) · PDF + Screenshot Ingestion

**Goal:** Ingest AMC factsheets, CAS statements, bank statements, screenshots.

**Tasks:**
1. Integrate `casparser` library for CAS PDF parsing (CAMS/KFintech/CDSL/NSDL)
2. Integrate Docling for general PDF parsing (AMC factsheets, annual reports)
3. Integrate PaddleOCR for screenshot processing (Windows GPU-accelerated)
4. Build `embeddings.py` — BGE-M3 on CPU (offload from VRAM)
5. Build `lancedb_store.py` — persistent vector store with hybrid search
6. Build `rag_agent.py` — retrieval with self-correction grader node
7. Extend Streamlit UI with file upload page

**Deliverable:** Upload your CAS PDF → system automatically parses all holdings. Upload a screenshot of your bank statement → system extracts transactions. Ask "What does my ELSS fund's factsheet say about its top 5 holdings?"

---

### Phase 5 — Agentic Orchestration (Week 9–10) · Full LangGraph System

**Goal:** Intelligent query routing, persistent memory, self-correction.

**Tasks:**
1. Build `graph.py` — full LangGraph state machine
2. Build `router.py` — classify query intent (RAG / Pandas / SQL / Live Data / Risk)
3. Build `memory.py` — SqliteSaver for cross-session memory
4. Build self-correction loop — Grader node + Query Rewriter node
5. Build `market_data_agent.py` — tool-calling for live NSE/BSE/gold data
6. Integrate DuckDuckGo search for financial news context
7. Add debate mode — "I disagree, show me counter-evidence"

**Deliverable:** Full conversational advisor with memory. "Last month you said my portfolio was overweight in mid-cap. Has that changed?" works correctly.

---

### Phase 6 — YouTube + Web Intelligence (Future / Incremental)

**Goal:** Extract insights from financial YouTube videos and web articles.

**Tasks:**
1. Integrate `youtube-transcript-api` for subtitle extraction
2. Integrate `faster-whisper` (medium model, float16) for audio fallback
3. Build insight synthesis pipeline — transcript → structured Markdown → LanceDB
4. Add web article ingestion via DuckDuckGo + Docling

---

## 8. Key Technical Decisions

### 8.1 Why casparser over MinerU for CAS PDFs
`casparser` is a purpose-built Python library (MIT license, actively maintained as of Feb 2025) specifically for Indian CAS PDFs from CAMS, KFintech, CDSL, and NSDL. It outputs structured JSON with all transaction history, current holdings, XIRR, and capital gains — exactly what NJ India statements are based on. MinerU is overkill for this specific format.

### 8.2 Why DuckDB over SQLite for Portfolio Data
DuckDB handles analytical queries (aggregations, window functions for XIRR calculation, time-series NAV analysis) significantly faster than SQLite. It runs in-process with Python, requires no server, and stores data in a single file. For a personal finance system with potentially years of transaction history, this matters.

### 8.3 Why BGE-M3 on GPU (On-Demand)
BGE-M3 (568M params) uses ~1.1GB VRAM when loaded. Since embedding only runs during two scenarios — document ingestion and RAG retrieval — and never concurrently with the LLM, the GPU is always free at those moments. Running on GPU brings embedding time down from ~200ms/batch (CPU) to ~15ms/batch, which matters when ingesting large CAS PDFs or AMC factsheets with hundreds of chunks. The model is explicitly unloaded from VRAM after each embedding job completes, freeing the full 8GB for DeepSeek-R1-Distill during inference.

### 8.4 Why RestrictedPython for Pandas Agent
LangChain's default `PythonREPLTool` runs with full filesystem access. Since the Pandas Agent generates and executes code autonomously against your personal financial data, sandboxing is non-negotiable. RestrictedPython blocks `os`, `subprocess`, `open()` for write, and network calls from generated code.

### 8.5 Why DuckDuckGo over SearxNG
SearxNG requires Docker + ongoing maintenance. `duckduckgo-search` is a pip package, zero infrastructure, works on Windows 11, and is sufficient for fetching financial news context for a personal system.

### 8.6 India-Specific Tax Rules Hardcoded (Post Budget 2024)
The system embeds current Indian tax rules as a knowledge layer, not retrieved from the web:
- Equity LTCG: 12.5% above ₹1.25L (changed from 10% above ₹1L in Budget 2024)
- Equity STCG: 20% (changed from 15% in Budget 2024)
- Debt MF: Slab rate (no indexation benefit since April 2023)
- SGB maturity: Tax-free
- Real estate LTCG: 12.5% without indexation (Budget 2024 change)
- PPF/EPF: EEE status maintained

---

## 9. Risk Assessment Logic (Detailed)

### 9.1 Mutual Fund Risk Score Algorithm
```
risk_score = (
    volatility_score * 0.30 +      # 3Y std dev vs category average
    concentration_score * 0.25 +   # % of total portfolio
    liquidity_score * 0.15 +       # exit load + lock-in
    alpha_score * 0.20 +           # negative alpha = higher risk
    category_risk * 0.10           # equity > hybrid > debt
)
```

### 9.2 Portfolio Allocation Benchmark (Indian Context, 2026)
Based on age-adjusted allocation model:
```
Aggressive (age < 35):   Equity 70% | Debt 15% | Gold 10% | Real Estate 5%
Moderate  (age 35-50):   Equity 50% | Debt 25% | Gold 15% | Real Estate 10%
Conservative (age > 50): Equity 30% | Debt 40% | Gold 15% | Real Estate 15%
```
The system asks for age during onboarding and adjusts benchmarks accordingly.

### 9.3 Risk Mitigation Priority Matrix
```
CRITICAL (act within 30 days):
  - Single asset > 40% of portfolio
  - No liquid assets (< 3 months expenses)
  - Negative XIRR fund held > 3 years

HIGH (act within 90 days):
  - Equity allocation > 20% above benchmark
  - No gold allocation (gold is inflation hedge)
  - ELSS lock-in expiring — review continuation
  - Debt fund with credit rating < AA

MEDIUM (review quarterly):
  - Fund alpha < 0 for 2 consecutive years → consider switching
  - Expense ratio > 1% on equity funds (direct plan available)
  - SGB interest not being reinvested

LOW (annual review):
  - Regular vs direct plan gap analysis
  - 80C optimization (PPF + ELSS + NPS Tier II)
  - LTCG harvesting before ₹1.25L threshold
```

---

## 10. Dependencies (requirements.txt)

```
# Core LLM
ollama>=0.3.0
langchain>=0.3.0
langchain-community>=0.3.0
langgraph>=0.2.0

# Data Processing
pandas>=2.2.0
openpyxl>=3.1.0
duckdb>=1.1.0

# Indian Financial Data
mftool>=2.6.0
yfinance>=0.2.40
requests>=2.32.0
fredapi>=0.5.0

# CAS PDF Parsing
casparser[fast]>=0.18.0

# General PDF Parsing
docling>=2.0.0

# OCR for Screenshots
paddleocr>=2.8.0
paddlepaddle-gpu>=2.6.0

# Vector Store + Embeddings
lancedb>=0.13.0
sentence-transformers>=3.0.0  # BGE-M3

# Sandboxed Code Execution
RestrictedPython>=7.0.0

# Web Search
duckduckgo-search>=6.0.0

# UI
streamlit>=1.40.0
plotly>=5.24.0

# Utilities
python-dotenv>=1.0.0
pydantic>=2.8.0
```

---

## 11. Environment Setup (Windows 11)

```bash
# 1. Install Ollama for Windows
# Download from https://ollama.com/download/windows

# 2. Pull the model
ollama pull deepseek-r1:7b-distill-q4_K_M

# 3. Create Python virtual environment
python -m venv .venv
.venv\Scripts\activate

# 4. Install dependencies
pip install -r requirements.txt

# 5. Install PaddleOCR GPU support (Windows specific)
pip install paddlepaddle-gpu==2.6.2.post120 -f https://www.paddlepaddle.org.cn/whl/windows/mkl/avx/stable.html

# 6. Run the app
streamlit run ui/app.py
```

---

## 12. Onboarding Flow (First Run)

When the user runs the app for the first time:

1. **Profile Setup** — Name, age, monthly income, monthly expenses, risk appetite (1–10 self-assessment)
2. **Portfolio Import** — Upload NJ India CSV / CAS PDF / manual entry
3. **Asset Declaration** — Add gold (grams + purchase price), land (area + location + purchase price), FD details, PPF balance
4. **Goal Setting** — Retirement age, target corpus, major upcoming expenses (home purchase, child education)
5. **Baseline Risk Report** — System generates first risk assessment immediately after onboarding

---

## 13. Sample Queries the System Will Handle

**Portfolio Analysis:**
- "What is my total portfolio XIRR since inception?"
- "Which of my funds has the worst risk-adjusted return?"
- "How much have I invested in ELSS and what is my 80C utilization?"
- "What is my SIP total per month across all funds?"

**Risk Assessment:**
- "What is my overall portfolio risk score and what are the top 3 risks?"
- "Am I overexposed to mid-cap funds?"
- "What happens to my portfolio if Nifty drops 30%?"
- "Which of my holdings should I exit first in a liquidity emergency?"

**Multi-Asset:**
- "What percentage of my net worth is in gold vs equity?"
- "Is my land appreciating faster than inflation?"
- "Should I redeem my SGB now or wait for maturity?"
- "What is my total tax liability if I redeem all equity funds today?"

**Live Market:**
- "What is the current NAV of my HDFC Mid-Cap Opportunities fund?"
- "How has gold performed vs my equity portfolio in the last 1 year?"
- "Which of my funds is beating its benchmark index right now?"

**Debate / Counter-argument:**
- "I think I should put everything in gold. Argue against this."
- "My friend says FD is better than debt mutual funds. Is he right?"
- "Show me evidence that my current allocation is suboptimal."

---

## 14. What This System Does NOT Do

To set clear expectations:
- It does **not** give SEBI-registered investment advice — it is a personal analysis tool
- It does **not** execute trades or place orders on any platform
- It does **not** access your NJ India account directly (you export data manually)
- It does **not** guarantee accuracy of tax calculations — verify with a CA before filing
- It does **not** predict future returns — it analyzes historical data and current allocation

---

## 15. Incremental Delivery Summary

| Phase | Duration | What You Get |
|---|---|---|
| 1 — Foundation | Week 1–2 | Chat with NJ India MF data, basic portfolio Q&A |
| 2 — Risk Engine | Week 3–4 | Full risk assessment, allocation analysis, mitigation plan |
| 3 — Multi-Asset | Week 5–6 | Gold, land, FD, stocks — complete net worth view + tax estimate |
| 4 — Documents | Week 7–8 | CAS PDF auto-parse, screenshot OCR, AMC factsheet RAG |
| 5 — Agentic | Week 9–10 | LangGraph routing, persistent memory, live market data |
| 6 — YouTube | Future | Video/podcast intelligence pipeline |
