"""Number formatting and Markdown table output."""
from __future__ import annotations

import math

import pandas as pd

DASH = "–"


def _missing(x) -> bool:
    try:
        return x is None or pd.isna(x) or (isinstance(x, float) and math.isinf(x))
    except (TypeError, ValueError):
        return False


def pct(x, digits: int = 1, sign: bool = True) -> str:
    if _missing(x):
        return DASH
    v = round(x * 100, digits)
    if v == 0:                      # no "-0.00%"
        return f"{0:.{digits}f}%"
    return f"{v:+.{digits}f}%" if sign else f"{v:.{digits}f}%"


def num(x, digits: int = 2, sign: bool = False) -> str:
    if _missing(x):
        return DASH
    v = round(float(x), digits)
    if v == 0:                      # no "-0.00"
        return f"{0:.{digits}f}"
    return f"{v:+,.{digits}f}" if sign else f"{v:,.{digits}f}"


def price(x) -> str:
    if _missing(x):
        return DASH
    return f"{x:,.0f}" if abs(x) >= 1000 else f"{x:,.2f}"


def pval(x) -> str:
    if _missing(x):
        return DASH
    return "<0.001" if x < 0.001 else f"{x:.3f}"


def date(x) -> str:
    if _missing(x):
        return DASH
    ts = pd.Timestamp(x)
    return f"{ts:%b} {ts.day}, {ts:%Y}"


def article(text: str) -> str:
    """'a' or 'an' for a phrase that starts with a number, e.g. an 82% probability."""
    t = text.lstrip()
    return "an" if t[:1] == "8" or t[:2] in ("11", "18") else "a"


def ordinal(p: float) -> str:
    """0.75 -> '75th'."""
    if _missing(p):
        return DASH
    n = int(round(p * 100))
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def md_table(df: pd.DataFrame) -> str:
    """Render a DataFrame of preformatted strings as a Markdown table."""
    if df is None or df.empty:
        return "_No observations met the criteria in this build._\n"
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |",
             "|" + "|".join(":---" if i == 0 else "---:" for i in range(len(cols))) + "|"]
    for row in df.astype(object).itertuples(index=False):
        cells = [DASH if _missing(v) else str(v).replace("|", "\\|") for v in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"
