# FinAdvisor India 📊

A fully local, private AI-powered financial advisor for Indian investors.
Runs entirely on your RTX 3060 Ti (8GB VRAM) — no cloud, no data leaks.

## What It Does

- Analyzes your NJ India mutual fund portfolio (CSV/Excel upload)
- Covers all Indian asset classes: MF, gold, land, FD, PPF, NPS, stocks, SGB, REIT
- Full risk assessment with per-asset scores and portfolio-level metrics
- Live Indian market data: NAV via mfapi.in, NSE/BSE via yfinance, gold via IBJA
- Conversational chat — ask questions about your portfolio in plain English
- Indian tax calculations (post Budget 2024 rules)
- Ranked mitigation actions: Critical → High → Medium → Low

## Hardware Requirements

- NVIDIA GPU with 8GB+ VRAM (RTX 3060 Ti or better)
- 16GB+ RAM (32GB recommended)
- Windows 11 / Linux
- ~15GB disk space (model + data)

## Setup

### 1. Install Ollama
Download from https://ollama.com/download/windows and install.

### 2. Pull the LLM
```bash
ollama pull deepseek-r1:7b-distill-q4_K_M
```

### 3. Create Python environment
```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux/Mac
```

### 4. Install dependencies
```bash
pip install -r requirements.txt
```

### 5. Configure environment
```bash
copy .env.example .env
# Edit .env — add FRED_API_KEY (free at https://fred.stlouisfed.org/docs/api/api_key.html)
# IBJA_API_KEY is optional (gold price fallback to yfinance if not set)
```

### 6. Run the app
```bash
streamlit run ui/app.py
```

Open http://localhost:8501 in your browser.

## First Run

1. Go to **Profile** → enter your age, income, expenses, risk appetite
2. Go to **Upload Portfolio** → upload your NJ India CSV/Excel export
3. Go to **Add Assets** → add gold, land, FD, PPF manually
4. Go to **Risk Report** → get your full risk assessment
5. Go to **Chat** → ask anything about your portfolio

## Project Structure

```
finadviser-india/
├── core/
│   ├── llm/            # Ollama client + prompt templates
│   ├── ingestion/      # CSV/Excel/PDF/OCR loaders
│   ├── data/           # DuckDB portfolio store + market data APIs
│   ├── risk/           # Risk scoring, allocation analysis, mitigation
│   └── agents/         # Sandboxed Pandas agent
├── vector_store/       # BGE-M3 embeddings + LanceDB
├── ui/                 # Streamlit pages
├── config/             # Settings + asset configuration
└── data/               # Local database files (gitignored)
```

## Data Sources (All Free)

| Data | Source |
|------|--------|
| MF NAV | api.mfapi.in |
| NSE/BSE prices | yfinance |
| Gold price (INR) | IBJA API / yfinance fallback |
| India property index | FRED API |
| Web search | DuckDuckGo |

## Privacy

All data stays on your machine. No telemetry, no cloud API calls for core reasoning.
The LLM runs locally via Ollama. Market data APIs are read-only and fetch public data only.

## Disclaimer

This is a personal analysis tool, not SEBI-registered investment advice.
Always verify tax calculations with a qualified CA before filing returns.
