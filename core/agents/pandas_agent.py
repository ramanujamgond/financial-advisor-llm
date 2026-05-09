"""
Sandboxed Pandas Agent — the LLM generates Python/pandas code,
which is executed in a RestrictedPython sandbox against the portfolio DataFrame.

Security: RestrictedPython blocks os, subprocess, open() for write,
network calls, and arbitrary imports from generated code.
"""

from __future__ import annotations

import io
import logging
import traceback
from typing import Any, Optional

import pandas as pd
from RestrictedPython import compile_restricted, safe_globals
from RestrictedPython.Guards import (
    guarded_iter_unpack_sequence,
    safe_builtins,
    guarded_unpack_sequence,
)
from langchain_core.messages import HumanMessage, SystemMessage

from core.llm.ollama_client import get_calculation_llm

logger = logging.getLogger(__name__)

# ── Sandbox Configuration ─────────────────────────────────────────────────────

ALLOWED_IMPORTS = {"pandas", "numpy", "math", "statistics", "datetime", "re"}

SANDBOX_GLOBALS = {
    **safe_globals,
    "__builtins__": {
        **safe_builtins,
        "print": print,
        "len": len,
        "range": range,
        "enumerate": enumerate,
        "zip": zip,
        "map": map,
        "filter": filter,
        "sorted": sorted,
        "sum": sum,
        "min": min,
        "max": max,
        "abs": abs,
        "round": round,
        "int": int,
        "float": float,
        "str": str,
        "bool": bool,
        "list": list,
        "dict": dict,
        "tuple": tuple,
        "set": set,
        "isinstance": isinstance,
        "type": type,
        "hasattr": hasattr,
        "getattr": getattr,
    },
    "_getiter_": iter,
    "_getattr_": getattr,
    "_iter_unpack_sequence_": guarded_iter_unpack_sequence,
    "_unpack_sequence_": guarded_unpack_sequence,
    "pd": pd,
}


CODE_GENERATION_SYSTEM = """You are a Python/pandas code generator for financial data analysis.
You will be given a portfolio DataFrame called `df` and a user question.
Generate ONLY executable Python code that answers the question.

Rules:
- Use only pandas and standard Python math operations
- The DataFrame `df` is already loaded — do not read any files
- Store the final answer in a variable called `result`
- `result` must be a string, number, or pandas DataFrame/Series
- Do NOT use: os, sys, subprocess, open(), requests, or any network calls
- Do NOT use: import statements (pandas is already available as `pd`)
- Keep code concise — maximum 20 lines
- For monetary values, format as Indian currency (₹ with commas)
- For percentages, round to 2 decimal places

Available DataFrame columns:
{columns}

Example output format:
```python
total = df['current_value'].sum()
result = f"Total portfolio value: ₹{{total:,.2f}}"
```

Return ONLY the Python code block, nothing else."""


def _extract_code(llm_response: str) -> str:
    """Extracts Python code from LLM response, stripping markdown fences."""
    response = llm_response.strip()
    if "```python" in response:
        start = response.index("```python") + 9
        end = response.index("```", start)
        return response[start:end].strip()
    if "```" in response:
        start = response.index("```") + 3
        end = response.index("```", start)
        return response[start:end].strip()
    return response


def _execute_sandboxed(code: str, df: pd.DataFrame) -> tuple[Any, Optional[str]]:
    """
    Executes code in RestrictedPython sandbox with the DataFrame available.
    Returns (result, error_message). error_message is None on success.
    """
    try:
        compiled = compile_restricted(code, "<pandas_agent>", "exec")
    except SyntaxError as exc:
        return None, f"Syntax error in generated code: {exc}"

    local_vars: dict[str, Any] = {"df": df.copy()}
    exec_globals = {**SANDBOX_GLOBALS}

    try:
        exec(compiled, exec_globals, local_vars)  # noqa: S102
        result = local_vars.get("result", "No result variable set in generated code.")
        return result, None
    except Exception:
        error = traceback.format_exc(limit=3)
        return None, f"Execution error:\n{error}"


def run_pandas_query(question: str, df: pd.DataFrame) -> str:
    """
    Main entry point: takes a natural language question and a portfolio DataFrame,
    generates pandas code via LLM, executes it in sandbox, returns the answer.
    """
    if df.empty:
        return "No portfolio data available. Please upload your portfolio file first."

    columns_info = "\n".join(
        f"  - {col} ({df[col].dtype}): sample={df[col].dropna().iloc[0] if not df[col].dropna().empty else 'N/A'}"
        for col in df.columns
    )

    llm = get_calculation_llm()
    messages = [
        SystemMessage(content=CODE_GENERATION_SYSTEM.format(columns=columns_info)),
        HumanMessage(content=f"Question: {question}"),
    ]

    try:
        response = llm.invoke(messages)
        code = _extract_code(response.content)
        logger.debug("Generated code:\n%s", code)
    except Exception as exc:
        logger.error("LLM code generation failed: %s", exc)
        return f"Failed to generate analysis code: {exc}"

    result, error = _execute_sandboxed(code, df)

    if error:
        logger.warning("Sandbox execution failed: %s", error)
        # Retry once with error context
        retry_messages = messages + [
            SystemMessage(content=f"The previous code had an error: {error}\nFix and regenerate."),
        ]
        try:
            retry_response = llm.invoke(retry_messages)
            retry_code = _extract_code(retry_response.content)
            result, retry_error = _execute_sandboxed(retry_code, df)
            if retry_error:
                return f"Could not compute the answer. Error: {retry_error}"
        except Exception as exc:
            return f"Analysis failed: {exc}"

    if result is None:
        return "The analysis returned no result."

    # Format result for display
    if isinstance(result, pd.DataFrame):
        return result.to_string(index=False)
    if isinstance(result, pd.Series):
        return result.to_string()
    return str(result)
