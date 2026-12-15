"""Global central-bank liquidity: Fed, ECB, and Bank of Japan balance sheets in U.S. dollars."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .liquidity import _to_billions
from .stats import pearson


def _month_end(s: pd.Series) -> pd.Series:
    m = s.resample("ME").last()
    this_month = pd.Timestamp.now(tz="UTC").tz_localize(None).to_period("M").to_timestamp("M")
    return m[m.index < this_month]


def global_balance_sheets(fred: dict) -> pd.DataFrame | None:
    need = ("WALCL", "ECBASSETSW", "JPNASSETS", "DEXUSEU", "DEXJPUS")
    if any(k not in fred or fred[k].dropna().empty for k in need):
        return None
    fed = _month_end(_to_billions(fred["WALCL"]))
    eur = _month_end(fred["ECBASSETSW"]) / 1000            # millions of euros -> billions
    jpy = _month_end(fred["JPNASSETS"]) / 10               # 100 millions of yen -> billions
    eurusd = _month_end(fred["DEXUSEU"])
    usdjpy = _month_end(fred["DEXJPUS"])
    df = pd.DataFrame({"fed": fed, "ecb_eur": eur, "boj_jpy": jpy.ffill(limit=1),
                       "eurusd": eurusd, "usdjpy": usdjpy}).dropna()
    if df.empty:
        return None
    df["ecb"] = df["ecb_eur"] * df["eurusd"]
    df["boj"] = df["boj_jpy"] / df["usdjpy"]
    df["total"] = df["fed"] + df["ecb"] + df["boj"]
    # Constant exchange rates (latest month) isolate balance-sheet changes from currency moves
    df["total_const_fx"] = df["fed"] + df["ecb_eur"] * df["eurusd"].iloc[-1] + df["boj_jpy"] / df["usdjpy"].iloc[-1]
    return df


def monthly_close(daily_close: pd.Series) -> pd.Series:
    return _month_end(daily_close.dropna())


def lead_lag_monthly(liq: pd.Series, close_m: pd.Series, max_lead: int = 6) -> pd.DataFrame:
    df = pd.concat({"liq": liq, "px": close_m}, axis=1, join="inner").dropna()
    d_liq = np.log(df["liq"]).diff()
    d_px = np.log(df["px"]).diff()
    rows = []
    for lead in range(0, max_lead + 1):
        r, p, n = pearson(d_liq, d_px.shift(-lead))
        rows.append({"lead_months": lead, "corr": r, "p_value": p, "n": n})
    return pd.DataFrame(rows)


def yoy(s: pd.Series) -> pd.Series:
    return s / s.shift(12) - 1


def decomposition(df: pd.DataFrame, months: int = 12) -> dict:
    """Change in global liquidity over N months split into balance-sheet and currency effects ($bn)."""
    if len(df) <= months:
        return {}
    a, b = df.iloc[-1 - months], df.iloc[-1]
    total = b["total"] - a["total"]
    const_a = a["fed"] + a["ecb_eur"] * b["eurusd"] + a["boj_jpy"] / b["usdjpy"]
    balance = b["total"] - const_a
    return {"total": total, "balance_sheet": balance, "currency": total - balance,
            "fed": b["fed"] - a["fed"], "ecb": b["ecb"] - a["ecb"], "boj": b["boj"] - a["boj"]}
