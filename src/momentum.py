"""Sector momentum since 1927: does buying the past year's leading sectors still work?

Each month, rank ten industries by a signal known at month-end, call the top three to beat the
market and the bottom three to trail it, and grade the calls on the following months. The industry
returns are Kenneth French's, combined into the same sectors as the forecasts page.

The signal was chosen on data through 2005 and then checked once on 2006 onward, so the later
period is a fair test rather than part of the search.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from . import config
from .sectors import BENCH, call_dates, call_stats, forward_excess

LEAD = "12-month momentum"
LOOKBACKS = (1, 3, 6, 9, 12, 18, 24)
HOLDS = (1, 3, 6, 12)
ERAS = (("1927", "1945"), ("1946", "1965"), ("1966", "1985"), ("1986", "2005"), ("2006", "2015"), ("2016", None))
FIRST = pd.Period("1927-01", "M")


def trailing(logr: pd.DataFrame, n: int, skip: int = 0) -> pd.DataFrame:
    """Compounded return from n months ago to `skip` months ago."""
    return np.expm1(logr.shift(skip).rolling(n - skip).sum())


def signals(panel: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Seven published ideas, each a score where higher means expected to do better."""
    lr = np.log1p(panel)
    return {
        LEAD: trailing(lr, 12),
        "12-month, skip last month": trailing(lr, 12, 1),
        "Blend of 1 to 12 months": sum(trailing(lr, n) for n in (1, 3, 6, 9, 12)) / 5,
        "6-month, skip last month": trailing(lr, 6, 1),
        "1-month momentum": trailing(lr, 1),
        "5-year losers rebound": -trailing(lr, 60, 12),
        "Low volatility": -panel.rolling(36).std(ddof=0),
    }


def calls(score: pd.DataFrame, fwd: pd.DataFrame, n: int = config.SECTOR_TOP_N, min_sectors: int = 7) -> pd.DataFrame:
    """One row per sector and month: the call made at month-end and how it turned out."""
    ok = score.notna() & fwd.notna()
    ok = ok[(ok.sum(axis=1) >= min_sectors) & (ok.index >= FIRST)]
    s, f = score.loc[ok.index].where(ok), fwd.loc[ok.index].where(ok)
    hi, lo = s.rank(axis=1, ascending=False, method="first"), s.rank(axis=1, method="first")
    tier = pd.DataFrame("Neutral", index=s.index, columns=s.columns).mask(hi <= n, "Overweight").mask(lo <= n, "Underweight")
    df = pd.DataFrame({"tier": tier.stack(), "score": s.stack(), "excess": f.stack()}).dropna()
    df.index.names = ["month", "ticker"]
    df = df.reset_index()
    df["date"] = df["month"].dt.to_timestamp(how="end").dt.normalize()
    return df


def between(df: pd.DataFrame, start: str | None, end: str | None, hold: int) -> pd.DataFrame:
    """Calls made from `start` whose outcomes finish by `end`, so no result crosses the boundary."""
    keep = pd.Series(True, index=df.index)
    if start:
        keep &= df["month"] >= pd.Period(start, "M")
    if end:
        keep &= df["month"] + hold <= pd.Period(end, "M")
    return df[keep]


def monthly_right(df: pd.DataFrame) -> pd.Series:
    c = df[df["tier"] != "Neutral"]
    right = np.where(c["tier"] == "Overweight", c["excess"] > 0, c["excess"] < 0)
    return pd.Series(right.astype(float), index=c["date"].to_numpy()).groupby(level=0).mean()


def monthly_edge(df: pd.DataFrame) -> pd.Series:
    c = df[df["tier"] != "Neutral"]
    signed = c["excess"].where(c["tier"] == "Overweight", -c["excess"])
    return signed.groupby(c["date"].to_numpy()).mean()


def hac_se(x: pd.Series, lag: int = 6) -> float:
    v = np.asarray(x, dtype=float)
    n, e = len(v), np.asarray(x, dtype=float) - np.mean(x)
    s2 = e @ e / n + sum(2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, lag + 1))
    return float(np.sqrt(max(s2, 1e-18) / n))


def drop_test(before: pd.Series, after: pd.Series) -> dict:
    """Is the average lower in the second period by more than chance would explain?"""
    d = before.mean() - after.mean()
    z = d / np.hypot(hac_se(before), hac_se(after))
    return {"drop": float(d), "p": float(2 * stats.norm.sf(abs(z)))}


def growth(score: pd.DataFrame, panel: pd.DataFrame, hold: int = config.ANALOG_HORIZON, n: int = config.SECTOR_TOP_N) -> pd.Series:
    """Growth of 100 from the leading sectors minus the lagging ones; overlapping months weighted equally."""
    s = score[score.index >= FIRST - 1].dropna(thresh=7)
    top = (s.rank(axis=1, ascending=False, method="first") <= n).astype(float) / n
    bot = (s.rank(axis=1, method="first") <= n).astype(float) / n
    w = (top - bot).reindex(panel.index)
    ls = pd.concat([(w.shift(k) * panel).sum(axis=1, min_count=1) for k in range(1, hold + 1)], axis=1).mean(axis=1).dropna()
    ls = ls[ls.index >= FIRST]
    out = 100 * (1 + ls).cumprod()
    out.index = out.index.to_timestamp(how="end").normalize()
    return out


def grid(panel: pd.DataFrame, mkt: pd.Series, split: str) -> dict[str, pd.DataFrame]:
    """Share of calls that were right for every look-back and holding period, before and after the split."""
    lr = np.log1p(panel)
    out = {k: pd.DataFrame(index=LOOKBACKS, columns=HOLDS, dtype=float) for k in ("before", "after")}
    last_before = pd.Period(split, "M") - 1
    for h in HOLDS:
        fwd, _ = forward_excess(panel, mkt, h)
        for lb in LOOKBACKS:
            df = calls(trailing(lr, lb), fwd)
            out["before"].loc[lb, h] = monthly_right(between(df, None, str(last_before), h)).mean()
            out["after"].loc[lb, h] = monthly_right(between(df, split, None, h)).mean()
    return out


def fund_calls(W: pd.DataFrame, start: str, h: int = config.SECTOR_HORIZON) -> pd.DataFrame:
    """The same rule on the actual sector funds: rank by 52-week return, grade against SPY after 13 weeks."""
    S = W[[c for c in W.columns if c != BENCH]]
    score = S / S.shift(52) - 1
    ex = (S.shift(-h) / S).sub(W[BENCH].shift(-h) / W[BENCH], axis=0)
    rows = []
    for d in call_dates(W, start, h):
        s, x = score.loc[d], ex.loc[d]
        ok = s.notna() & x.notna()
        if ok.sum() < 7:
            continue
        r = s[ok].sort_values(ascending=False)
        for i, t in enumerate(r.index):
            tier = "Overweight" if i < config.SECTOR_TOP_N else "Underweight" if i >= len(r) - config.SECTOR_TOP_N else "Neutral"
            rows.append({"date": d, "ticker": t, "tier": tier, "score": r[t], "excess": x[t]})
    return pd.DataFrame(rows)


def run(panel: pd.DataFrame, mkt: pd.Series, W: pd.DataFrame, split: str = "2006-01") -> dict:
    hold = config.ANALOG_HORIZON
    fwd, _ = forward_excess(panel, mkt, hold)
    last_before = str(pd.Period(split, "M") - 1)
    sig = signals(panel)
    all_calls = {k: calls(v, fwd) for k, v in sig.items()}
    lead = all_calls[LEAD]
    before, after = between(lead, None, last_before, hold), between(lead, split, None, hold)
    eras = []
    for a, b in ERAS:
        part = between(lead, f"{a}-01", f"{b}-12" if b else None, hold)
        if len(part):
            eras.append((f"{a}–{b or part['date'].max().year}", call_stats(part)))
    table = {k: (call_stats(between(d, None, last_before, hold)), call_stats(between(d, split, None, hold))) for k, d in all_calls.items()}
    funds = fund_calls(W, f"{split}-01")
    right = monthly_right(lead)
    rolling = right.rolling(120).mean().dropna()
    now = (W[[c for c in W.columns if c != BENCH]].iloc[-1] / W[[c for c in W.columns if c != BENCH]].iloc[-53] - 1).dropna()
    return {"before": table[LEAD][0], "after": table[LEAD][1], "table": table, "eras": eras,
            "funds": call_stats(funds) if len(funds) else {},
            "drop_right": drop_test(monthly_right(before), monthly_right(after)),
            "drop_edge": drop_test(monthly_edge(before), monthly_edge(after)),
            "rolling": rolling, "growth": growth(sig[LEAD], panel), "grid": grid(panel, mkt, split),
            "now": now.sort_values(ascending=False), "now_spy": float(W[BENCH].iloc[-1] / W[BENCH].iloc[-53] - 1),
            "last": lead["month"].max(), "split": split}
