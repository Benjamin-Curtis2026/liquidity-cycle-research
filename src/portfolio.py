"""Bitcoin in a 60/40 portfolio: weekly simulation with drifting weights and periodic rebalancing."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .stats import max_drawdown, perf_stats
from .technicals import to_weekly


def weekly_returns(prices: dict) -> pd.DataFrame:
    """Aligned Friday-to-Friday returns for stocks, bonds, and bitcoin."""
    cols = {}
    for role, t in config.PORTFOLIO_ASSETS.items():
        if t not in prices:
            return pd.DataFrame()
        c = to_weekly(prices[t], "W-FRI")["Close"]
        cols[role] = c / c.shift(1) - 1
    return pd.DataFrame(cols).dropna()


def mix(btc: float, stock_share: float = 0.6) -> dict:
    return {"stocks": (1 - btc) * stock_share, "bonds": (1 - btc) * (1 - stock_share), "bitcoin": btc}


def simulate(rets: pd.DataFrame, weights: dict, rebalance_weeks: int) -> pd.Series:
    """Weekly portfolio returns. Holdings drift with prices and reset to target every N weeks (0 = never)."""
    w0 = np.array([weights[c] for c in rets.columns], dtype=float)
    h = w0.copy()
    R = rets.to_numpy()
    out = np.empty(len(R))
    for i in range(len(R)):
        before = h.sum()
        h = h * (1 + R[i])
        after = h.sum()
        out[i] = after / before - 1
        if rebalance_weeks and (i + 1) % rebalance_weeks == 0:
            h = w0 * after
    return pd.Series(out, index=rets.index)


def calmar(r: pd.Series) -> float:
    eq = (1 + r).cumprod()
    years = len(r) / 52
    cagr = eq.iloc[-1] ** (1 / years) - 1
    mdd = max_drawdown(eq)
    return cagr / abs(mdd) if mdd < 0 else float("nan")


def worst_year(r: pd.Series) -> float:
    yearly = (1 + r).groupby(r.index.year).prod() - 1
    full = yearly[(1 + r).groupby(r.index.year).size() >= 50]
    return float(full.min()) if len(full) else float("nan")


def grid(rets: pd.DataFrame, rf: pd.Series) -> pd.DataFrame:
    rows = []
    for b in config.BTC_WEIGHTS:
        for name, n in config.REBALANCE.items():
            r = simulate(rets, mix(b), n)
            s = perf_stats(r, rf)
            rows.append({"btc": b, "rebalance": name, **s, "Calmar": calmar(r), "Worst year": worst_year(r)})
    return pd.DataFrame(rows)


def risk_contribution(rets: pd.DataFrame, weights: dict) -> pd.Series:
    w = np.array([weights[c] for c in rets.columns])
    cov = rets.cov().to_numpy() * 52
    total = w @ cov @ w
    rc = w * (cov @ w) / total
    return pd.Series(rc, index=rets.columns)


def halves_sharpe(rets: pd.DataFrame, rf: pd.Series, btc: float, rebalance_weeks: int) -> list[tuple[str, float, float]]:
    mid = len(rets) // 2
    out = []
    for label, sl in [(f"{rets.index[0]:%Y}–{rets.index[mid - 1]:%Y}", slice(0, mid)),
                      (f"{rets.index[mid]:%Y}–{rets.index[-1]:%Y}", slice(mid, None))]:
        sub = rets.iloc[sl]
        a = perf_stats(simulate(sub, mix(btc), rebalance_weeks), rf).get("Sharpe", np.nan)
        b = perf_stats(simulate(sub, mix(0.0), rebalance_weeks), rf).get("Sharpe", np.nan)
        out.append((label, a, b))
    return out


def rolling_sharpe(r: pd.Series, rf: pd.Series, window: int = 156) -> pd.Series:
    ex = r - rf.reindex(r.index).ffill().fillna(0)
    return ex.rolling(window).mean() / ex.rolling(window).std() * np.sqrt(52)
