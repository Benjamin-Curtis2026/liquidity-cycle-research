"""Calendar seasonality: month-of-year returns, "Sell in May," and Bitcoin's "Uptober."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as st

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def monthly_returns(close: pd.Series) -> pd.Series:
    m = close.dropna().resample("ME").last()
    this_month = pd.Timestamp.now(tz="UTC").tz_localize(None).to_period("M").to_timestamp("M")
    m = m[m.index < this_month]
    first_full = close.dropna().index[0] + pd.offsets.MonthEnd(0)
    r = (m / m.shift(1) - 1).dropna()
    return r[r.index > first_full]


def month_table(r: pd.Series) -> pd.DataFrame:
    rows = []
    for m in range(1, 13):
        a = r[r.index.month == m]
        b = r[r.index.month != m]
        t, p = st.ttest_ind(a, b, equal_var=False) if len(a) > 2 else (np.nan, np.nan)
        rows.append({"Month": MONTHS[m - 1], "Years": len(a), "Average": a.mean(), "Median": a.median(),
                     "Positive": (a > 0).mean(), "Best": a.max(), "Worst": a.min(), "t": t, "p": p})
    df = pd.DataFrame(rows)
    df["Significant after Bonferroni"] = df["p"] < 0.05 / 12
    return df


def heatmap(r: pd.Series) -> pd.DataFrame:
    df = pd.DataFrame({"year": r.index.year, "month": r.index.month, "r": r.to_numpy()})
    return df.pivot(index="year", columns="month", values="r").reindex(columns=range(1, 13))


def halloween(r: pd.Series) -> tuple[pd.DataFrame, dict]:
    """November-to-April versus May-to-October, paired by the year the summer half falls in."""
    rows = []
    for y in sorted(set(r.index.year)):
        winter = r[((r.index.year == y - 1) & (r.index.month >= 11)) | ((r.index.year == y) & (r.index.month <= 4))]
        summer = r[(r.index.year == y) & (r.index.month >= 5) & (r.index.month <= 10)]
        if len(winter) == 6 and len(summer) == 6:
            rows.append({"Year": y, "Nov–Apr": (1 + winter).prod() - 1, "May–Oct": (1 + summer).prod() - 1})
    df = pd.DataFrame(rows)
    if len(df) < 3:
        return df, {}
    diff = df["Nov–Apr"] - df["May–Oct"]
    t, p = st.ttest_rel(df["Nov–Apr"], df["May–Oct"])
    return df, {"n": len(df), "winter": df["Nov–Apr"].mean(), "summer": df["May–Oct"].mean(),
                "diff": diff.mean(), "share": (diff > 0).mean(), "t": t, "p": p}


def month_permutation(r: pd.Series, month: int, draws: int = 5000, seed: int = 11) -> float:
    """One-sided p-value: share of random month labelings whose mean beats the actual month's mean."""
    a = r[r.index.month == month]
    if len(a) < 3:
        return float("nan")
    rng = np.random.default_rng(seed)
    vals = r.to_numpy()
    sims = np.array([rng.choice(vals, size=len(a), replace=False).mean() for _ in range(draws)])
    return float((np.sum(sims >= a.mean()) + 1) / (draws + 1))
