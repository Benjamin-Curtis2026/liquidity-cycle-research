"""Sector data and grading: weekly fund closes, long-run industry returns, and how calls are scored.

Kenneth French's industry returns stand in for the Select Sector SPDR funds before they existed. A call says
a sector will beat (Overweight) or trail (Underweight) the market, and is graded on what happened next.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from . import config

BENCH = config.SECTOR_BENCH


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
def weekly_closes(prices: dict[str, pd.DataFrame], today: pd.Timestamp | None = None) -> pd.DataFrame:
    """Friday closes (adjusted, so returns include dividends) for complete weeks only.

    A week counts once its Friday has passed and prices run through that Friday, or through
    Thursday when Friday was a market holiday.
    """
    today = today or pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    cols = {}
    for t in list(config.SECTORS) + [BENCH]:
        df = prices.get(t)
        if df is None or df.empty:
            continue
        close = df["Close"].dropna()
        w = close.resample("W-FRI").last()
        cols[t] = w[(w.index < today) & (w.index <= close.index.max() + pd.Timedelta(days=1))]
    if BENCH not in cols:
        raise ValueError("benchmark prices unavailable")
    W = pd.DataFrame(cols).sort_index()
    return W[W[BENCH].notna()]


def monthly_returns(W: pd.DataFrame) -> pd.DataFrame:
    """Calendar-month returns of the funds from weekly closes (complete months only)."""
    m = W.groupby(W.index.to_period("M")).last()
    last = W.index[-1]
    if last.to_period("M") == m.index[-1] and (last + pd.offsets.Week(1)).month == last.month:
        m = m.iloc[:-1]
    return m.pct_change(fill_method=None)


def history_panel(french: dict[str, pd.DataFrame], W: pd.DataFrame):
    """Monthly sector returns, the market return they are compared with, and the source used ("french" or "etf")."""
    ind, fac = french.get(config.FRENCH_INDUSTRIES), french.get(config.FRENCH_FACTORS)
    etf = monthly_returns(W)
    if ind is not None and fac is not None and len(ind) > 600:
        panel = pd.DataFrame({s: ind[c].mean(axis=1) for s, c in config.FRENCH_MAP.items()
                              if all(x in ind.columns for x in c)})
        mkt = (fac["Mkt-RF"] + fac["RF"]).rename("market")
        source = "french"
    else:
        panel = etf[[s for s in config.SECTORS if s in etf.columns]]
        mkt = etf[BENCH].rename("market")
        source = "etf"
    return panel, mkt, source


def forward_excess(panel: pd.DataFrame, mkt: pd.Series, months: int = config.HOLD_MONTHS):
    """Sector return minus market return over the `months` after each month (both compounded)."""
    def fwd(r):
        return np.exp(np.log1p(r).rolling(months).sum().shift(-months)) - 1
    m_fwd = fwd(mkt.reindex(panel.index))
    return panel.apply(fwd).sub(m_fwd, axis=0), m_fwd


# ---------------------------------------------------------------------------
# Grading
# ---------------------------------------------------------------------------
def call_dates(W: pd.DataFrame, start: str, h: int = config.SECTOR_HORIZON) -> list[pd.Timestamp]:
    """First Friday close of each month with a full horizon of outcomes after it."""
    idx = W.index[W.index >= pd.Timestamp(start)]
    if len(W.index) <= h:
        return []
    last_ok = W.index[-h - 1]
    firsts = idx.to_series().groupby(idx.to_period("M")).first()
    return [d for d in firsts if d <= last_ok]


def hac_pvalue(x: pd.Series, lag: int = 3) -> float:
    """Two-sided p-value that the mean is zero, with Newey-West errors for overlapping outcomes.

    Calls are monthly but each is held 13 weeks, so neighboring months share returns.
    """
    v = np.asarray(x, dtype=float)
    v = v[~np.isnan(v)]
    n = len(v)
    if n < 24:
        return np.nan
    e = v - v.mean()
    s2 = e @ e / n
    for k in range(1, lag + 1):
        s2 += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    if s2 <= 0:
        return np.nan
    return float(2 * stats.t.sf(abs(v.mean() / np.sqrt(s2 / n)), n - 1))


def random_hit_range(g: pd.DataFrame, draws: int = 2000, seed: int = 0) -> tuple[float, float]:
    """The range that holds 95% of hit rates when the same number of calls is dealt to random sectors each month."""
    rng = np.random.default_rng(seed)
    wins, total = np.zeros(draws), 0
    for _, x in g.groupby("date"):
        k1, k2 = int((x["tier"] == "Overweight").sum()), int((x["tier"] == "Underweight").sum())
        if not k1 + k2:
            continue
        ex = x["excess"].to_numpy()
        order = np.argsort(rng.random((draws, len(ex))), axis=1)
        wins += (ex[order[:, :k1]] > 0).sum(axis=1) + (ex[order[:, k1:k1 + k2]] < 0).sum(axis=1)
        total += k1 + k2
    if not total:
        return np.nan, np.nan
    lo, hi = np.quantile(wins / total, [0.025, 0.975])
    return float(lo), float(hi)


def rank_score(g: pd.DataFrame) -> float:
    """Average monthly rank correlation between the scores and what the sectors then did.

    0 is no skill and 1 is a perfect ranking. It uses every sector, not just the six called, and does
    not depend on the benchmark, so it is a stricter check than the share of calls that were right.
    """
    x = g.dropna(subset=["score", "excess"]) if "score" in g else g.iloc[0:0]
    ics = [d["score"].rank().corr(d["excess"].rank()) for _, d in x.groupby("date") if len(d) >= 7]
    return float(np.nanmean(ics)) if ics else np.nan


def call_stats(calls: pd.DataFrame) -> dict:
    """Hit rate, what random picks would score, and the average edge per call.

    The edge is the sector's return minus the S&P 500's on Overweight calls and the reverse on
    Underweight calls, averaged within each month and then across months.
    """
    g = calls.dropna(subset=["excess", "tier"])
    c = g[g["tier"].isin(["Overweight", "Underweight"])]
    if c.empty:
        return {}
    signed = c["excess"].where(c["tier"] == "Overweight", -c["excess"])
    monthly = signed.groupby(c["date"]).mean().sort_index()
    wins = int((signed > 0).sum())
    lo, hi = random_hit_range(g)
    return {"dates": int(monthly.size), "calls": len(c), "wins": wins, "losses": len(c) - wins, "hit": wins / len(c),
            "rand_lo": lo, "rand_hi": hi, "edge": float(monthly.mean()), "p": hac_pvalue(monthly),
            "rank": rank_score(g),
            "first": c["date"].min(), "last": c["date"].max()}


def backtest_result(st: dict) -> str:
    """Plain-language result: an edge has to be statistically distinguishable from zero to count."""
    if not st or np.isnan(st["p"]):
        return "Not enough data"
    if st["p"] < 0.05:
        return "Beats random picks" if st["edge"] > 0 else "Worse than random picks"
    return "No clear edge"
