"""Shared helpers for the study builders."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .. import config, data, fmt
from ..technicals import to_weekly
from ..web.model import Verdict

SHORT = {"S&P 500 (SPY)": "S&P 500", "Nasdaq-100 (QQQ)": "Nasdaq-100", "Semiconductors (SMH)": "Semis",
         "Software (IGV)": "Software", "Uranium and nuclear (URA)": "Uranium"}


def asset_name(t: str) -> str:
    return config.CORE_ASSETS.get(t) or config.EXPLORER_ASSETS.get(t) or config.RISK_ASSETS.get(t) or t


def short(name: str) -> str:
    return SHORT.get(name, name)


def weekly_close(prices: dict, ticker: str, rule: str = "W-FRI") -> pd.Series:
    return to_weekly(prices[ticker], rule)["Close"]


def sector_inputs(ctx: dict) -> dict:
    """Sector fund prices, long FRED histories, and industry returns, downloaded once per build."""
    if "sector_inputs" not in ctx:
        ctx["sector_inputs"] = data.load_sector_inputs()
    return ctx["sector_inputs"]


def save(ctx: dict, df: pd.DataFrame, name: str, index: bool = False) -> str:
    path: Path = ctx["tables"] / name
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=index)
    return name


def hypothesis_verdict(any_bonferroni: bool, any_nominal: bool, supported_text: str, mixed_text: str,
                       rejected_text: str) -> Verdict:
    if any_bonferroni:
        return Verdict("Supported", "supported", supported_text)
    if any_nominal:
        return Verdict("Mixed", "mixed", mixed_text)
    return Verdict("Not supported", "rejected", rejected_text)


def pct(v, d: int = 1, sign: bool = True) -> str:
    return fmt.pct(v, d, sign)


def date(v) -> str:
    return fmt.date(v)


def bn(v) -> str:
    if fmt._missing(v):
        return fmt.DASH
    return f"${v / 1000:,.2f}tn" if abs(v) >= 1000 else f"${v:,.0f}bn"


def signed_bn(v) -> str:
    if fmt._missing(v):
        return fmt.DASH
    sign = "+" if v >= 0 else "−"
    a = abs(v)
    return f"{sign}${a / 1000:,.2f}tn" if a >= 1000 else f"{sign}${a:,.0f}bn"
