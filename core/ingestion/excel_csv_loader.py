"""
Loads and normalizes CSV/Excel portfolio exports from NJ India and other
Indian platforms into a standard schema for DuckDB storage.

Supported formats:
- NJ India portfolio export (CSV)
- Generic mutual fund CSV with common column names
- Excel workbooks (single or multi-sheet)
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

# Standard internal schema columns
STANDARD_COLUMNS = [
    "fund_name",
    "scheme_code",
    "folio_number",
    "units",
    "purchase_nav",
    "current_nav",
    "invested_amount",
    "current_value",
    "xirr",
    "fund_category",
    "amc_name",
    "sip_amount",
    "sip_date",
    "start_date",
    "asset_type",
    "plan_type",       # direct / regular
    "option_type",     # growth / dividend
]

# NJ India CSV column name mappings → standard schema
NJ_INDIA_COLUMN_MAP: dict[str, str] = {
    "Scheme Name": "fund_name",
    "Fund Name": "fund_name",
    "Scheme": "fund_name",
    "Scheme Code": "scheme_code",
    "AMFI Code": "scheme_code",
    "Folio No": "folio_number",
    "Folio Number": "folio_number",
    "Units": "units",
    "Balance Units": "units",
    "Purchase NAV": "purchase_nav",
    "Avg. Cost NAV": "purchase_nav",
    "Average Cost": "purchase_nav",
    "Current NAV": "current_nav",
    "NAV": "current_nav",
    "Invested Amount": "invested_amount",
    "Cost Value": "invested_amount",
    "Purchase Value": "invested_amount",
    "Current Value": "current_value",
    "Market Value": "current_value",
    "XIRR": "xirr",
    "XIRR (%)": "xirr",
    "Category": "fund_category",
    "Scheme Category": "fund_category",
    "AMC": "amc_name",
    "AMC Name": "amc_name",
    "Fund House": "amc_name",
    "SIP Amount": "sip_amount",
    "Monthly SIP": "sip_amount",
    "SIP Date": "sip_date",
    "Start Date": "start_date",
    "Investment Date": "start_date",
    "Plan": "plan_type",
    "Option": "option_type",
}


def _detect_asset_type(fund_name: str, category: str) -> str:
    """Infer asset type from fund name and category string."""
    name_lower = str(fund_name).lower()
    cat_lower = str(category).lower()

    if "elss" in name_lower or "tax saver" in name_lower or "elss" in cat_lower:
        return "elss"
    if "liquid" in name_lower or "liquid" in cat_lower:
        return "liquid_mf"
    if "debt" in cat_lower or "bond" in cat_lower or "income" in cat_lower:
        return "debt_mf"
    if "gold" in name_lower:
        return "gold_etf"
    if "index" in name_lower or "nifty" in name_lower or "sensex" in name_lower:
        return "index_fund"
    return "equity_mf"


def _detect_plan_type(fund_name: str, plan_col: Optional[str]) -> str:
    """Detect direct vs regular plan."""
    if plan_col and str(plan_col).lower() in ("direct", "dir"):
        return "direct"
    if plan_col and str(plan_col).lower() in ("regular", "reg"):
        return "regular"
    name_lower = str(fund_name).lower()
    if "direct" in name_lower or " - d" in name_lower:
        return "direct"
    return "regular"


def _clean_numeric(series: pd.Series) -> pd.Series:
    """Strip currency symbols, commas, and convert to float."""
    return (
        series.astype(str)
        .str.replace(r"[₹,\s%]", "", regex=True)
        .str.replace(r"[()]", "", regex=True)
        .replace("nan", np.nan)
        .replace("", np.nan)
        .astype(float)
    )


def _normalize_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Renames columns using NJ_INDIA_COLUMN_MAP, adds missing standard columns
    as NaN, and cleans numeric fields.
    """
    # Strip whitespace from column names
    df.columns = df.columns.str.strip()

    # Rename known columns
    df = df.rename(columns=NJ_INDIA_COLUMN_MAP)

    # Add missing standard columns
    for col in STANDARD_COLUMNS:
        if col not in df.columns:
            df[col] = np.nan

    # Keep only standard columns
    df = df[STANDARD_COLUMNS].copy()

    # Clean numeric columns
    numeric_cols = [
        "units", "purchase_nav", "current_nav",
        "invested_amount", "current_value", "xirr", "sip_amount",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = _clean_numeric(df[col])

    # Parse dates
    for date_col in ("sip_date", "start_date"):
        if date_col in df.columns:
            df[date_col] = pd.to_datetime(df[date_col], errors="coerce", dayfirst=True)

    # Infer asset_type where missing
    if "asset_type" in df.columns:
        mask = df["asset_type"].isna() | (df["asset_type"] == "")
        df.loc[mask, "asset_type"] = df.loc[mask].apply(
            lambda r: _detect_asset_type(r.get("fund_name", ""), r.get("fund_category", "")),
            axis=1,
        )

    # Infer plan_type where missing
    if "plan_type" in df.columns:
        mask = df["plan_type"].isna() | (df["plan_type"] == "")
        df.loc[mask, "plan_type"] = df.loc[mask].apply(
            lambda r: _detect_plan_type(r.get("fund_name", ""), None),
            axis=1,
        )

    # Drop rows with no fund name
    df = df.dropna(subset=["fund_name"])
    df = df[df["fund_name"].astype(str).str.strip() != ""]

    return df.reset_index(drop=True)


def load_csv(file_path: str | Path) -> pd.DataFrame:
    """
    Loads a CSV portfolio export and returns a normalized DataFrame.
    Tries multiple encodings to handle Indian platform exports.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    for encoding in ("utf-8", "utf-8-sig", "latin-1", "cp1252"):
        try:
            df = pd.read_csv(path, encoding=encoding, skip_blank_lines=True)
            # Skip header rows that are not actual data (NJ India has summary rows)
            df = df.dropna(how="all")
            logger.info("Loaded CSV: %s (%d rows, encoding=%s)", path.name, len(df), encoding)
            return _normalize_dataframe(df)
        except UnicodeDecodeError:
            continue
        except Exception as exc:
            logger.warning("Failed to read %s with encoding %s: %s", path.name, encoding, exc)

    raise ValueError(f"Could not read CSV file: {path}")


def load_excel(file_path: str | Path, sheet_name: Optional[str | int] = 0) -> pd.DataFrame:
    """
    Loads an Excel portfolio export. If sheet_name is None, loads all sheets
    and concatenates them.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    if sheet_name is None:
        xl = pd.ExcelFile(path)
        frames = []
        for sheet in xl.sheet_names:
            try:
                df = pd.read_excel(path, sheet_name=sheet, skip_blank_lines=True)
                df = df.dropna(how="all")
                if len(df) > 0:
                    frames.append(_normalize_dataframe(df))
            except Exception as exc:
                logger.warning("Skipping sheet '%s': %s", sheet, exc)
        if not frames:
            raise ValueError(f"No valid data found in any sheet of {path}")
        combined = pd.concat(frames, ignore_index=True)
        combined = combined.drop_duplicates(subset=["fund_name", "folio_number"])
        return combined

    df = pd.read_excel(path, sheet_name=sheet_name, skip_blank_lines=True)
    df = df.dropna(how="all")
    logger.info("Loaded Excel: %s, sheet=%s (%d rows)", path.name, sheet_name, len(df))
    return _normalize_dataframe(df)


def load_portfolio_file(file_path: str | Path) -> pd.DataFrame:
    """
    Auto-detects file type and loads accordingly.
    Returns a normalized DataFrame ready for DuckDB ingestion.
    """
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".csv":
        return load_csv(path)
    if suffix in (".xlsx", ".xls", ".xlsm"):
        return load_excel(path)

    raise ValueError(f"Unsupported file type: {suffix}. Supported: .csv, .xlsx, .xls")


def get_portfolio_summary(df: pd.DataFrame) -> dict:
    """Returns a quick summary dict from a normalized portfolio DataFrame."""
    total_invested = df["invested_amount"].sum()
    total_current = df["current_value"].sum()
    total_gain = total_current - total_invested
    gain_pct = (total_gain / total_invested * 100) if total_invested > 0 else 0.0

    return {
        "total_funds": len(df),
        "total_invested_inr": round(total_invested, 2),
        "total_current_value_inr": round(total_current, 2),
        "total_gain_inr": round(total_gain, 2),
        "total_gain_pct": round(gain_pct, 2),
        "avg_xirr": round(df["xirr"].mean(), 2) if df["xirr"].notna().any() else None,
        "total_monthly_sip_inr": round(df["sip_amount"].sum(), 2),
        "asset_types": df["asset_type"].value_counts().to_dict(),
        "plan_types": df["plan_type"].value_counts().to_dict(),
    }
