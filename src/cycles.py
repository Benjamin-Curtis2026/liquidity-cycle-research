"""Bitcoin's market cycles, measured from its own tops and lows, and tested against luck.

A top is a record high that stood for at least a year. The low is the lowest close between that top and the next
record high. The rule uses only time and rank, never the size of a move, so it treats a 500x climb and an 8x climb alike.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import config

EARLY_FILE = Path(__file__).resolve().parents[1] / "reference" / "btc_early_prices.csv"
HOLD = 365                      # days a record high must stand to count as a top
START = pd.Timestamp("2013-03-30")  # the first day all bitcoin together closed above $1 billion (Coin Metrics); any cutoff from $200m to $13bn gives the same tops
GENESIS = pd.Timestamp("2009-01-03")
SIMS, BLOCK, MIN_GAPS = 20_000, 90, 3


def full_history(close: pd.Series) -> pd.Series:
    """Daily closes from the first quoted price (July 2010), with the live price source taking over when it begins."""
    close = close.dropna()
    early = pd.read_csv(EARLY_FILE, parse_dates=["date"], index_col="date")["close"]
    return pd.concat([early[early.index < close.index[0]], close]).asfreq("D").ffill()


def top_positions(x: np.ndarray, hold: int = HOLD) -> np.ndarray:
    prior = np.maximum.accumulate(x)
    records = np.flatnonzero(np.r_[True, x[1:] > prior[:-1]])
    stood = np.diff(np.r_[records, len(x) - 1])
    return records[stood >= hold]


def cycle_table(close: pd.Series, hold: int = HOLD) -> pd.DataFrame:
    """One row per top: when it came, the low that followed, and the days between."""
    x, d = close.to_numpy(float), close.index
    tops = top_positions(x, hold)
    rows = []
    for i, t in enumerate(tops):
        broken = np.flatnonzero(x[t + 1:] > x[t])
        end = t + 1 + broken[0] if len(broken) else len(x)
        low = t + int(np.argmin(x[t:end]))
        prev = rows[-1] if rows else None
        rows.append({"Top": d[t], "Top price": x[t], "Low": d[low], "Low price": x[low], "Low final": bool(len(broken)),
                     "Days up": (d[t] - prev["Low"]).days if prev else np.nan, "Days down": low - t,
                     "Days since last top": (d[t] - prev["Top"]).days if prev else np.nan,
                     "Gain": x[t] / prev["Low price"] if prev else np.nan, "Fall": x[low] / x[t] - 1})
    return pd.DataFrame(rows)


def halving_days(tbl: pd.DataFrame) -> pd.Series:
    """Days from the latest halving before each top."""
    hs = [pd.Timestamp(h) for h in config.HALVINGS]
    return pd.Series([next(((t - h).days for h in reversed(hs) if h <= t), np.nan) for t in tbl["Top"]], index=tbl.index)


def green_red(close: pd.Series, tbl: pd.DataFrame) -> pd.DataFrame:
    """Weeks that closed higher on the way up to each top, and weeks that closed lower on the way down."""
    move = close.resample("W-SUN").last().diff().dropna()
    week = pd.Timedelta(days=6)
    rows = []
    for i, r in tbl.iterrows():
        up = move[(move.index > tbl["Low"][i - 1]) & (move.index <= r["Top"] + week)] if i else move.iloc[:0]
        down = move[(move.index > r["Top"] + week) & (move.index <= r["Low"] + week)]
        rows.append({"Top": r["Top"], "Weeks up": len(up), "Green": int((up > 0).sum()), "Weeks down": len(down), "Red": int((down < 0).sum())})
    return pd.DataFrame(rows)


def replay(tbl: pd.DataFrame) -> pd.DataFrame:
    """At each turn, the guess you would get by copying the previous cycle, and how far off it was."""
    rows = []
    for i in range(1, len(tbl)):
        prev, cur = tbl.iloc[i - 1], tbl.iloc[i]
        if not np.isnan(prev["Days up"]):
            guess = prev["Low"] + pd.Timedelta(days=int(prev["Days up"]))
            rows.append({"Turn": "Top", "Guess": guess, "Actual": cur["Top"], "Miss": (cur["Top"] - guess).days, "Final": True})
        guess = cur["Top"] + pd.Timedelta(days=int(prev["Days down"]))
        rows.append({"Turn": "Low", "Guess": guess, "Actual": cur["Low"], "Miss": (cur["Low"] - guess).days, "Final": cur["Low final"]})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Could luck do this?
# ---------------------------------------------------------------------------
def unevenness(gaps: np.ndarray) -> float:
    """Spread of the gaps between tops relative to their average; 0 means perfectly regular."""
    return float(np.std(gaps, ddof=1) / np.mean(gaps))


def tightest_three(gaps: np.ndarray) -> float:
    """The most even run of three gaps in a row: longest minus shortest, relative to their average."""
    return min(float(np.ptp(gaps[i:i + 3]) / np.mean(gaps[i:i + 3])) for i in range(len(gaps) - 2))


def luck_test(close: pd.Series, shrinking: bool = True, sims: int = SIMS, block: int = BLOCK, seed: int = 7) -> dict:
    """How often random price histories, built from Bitcoin's own daily moves, have tops at least this evenly spaced.

    With shrinking=True, simulated histories follow Bitcoin's long-run path of slowing growth and calming swings.
    """
    x = close.to_numpy(float)
    gaps = np.diff(top_positions(x))
    if len(gaps) < MIN_GAPS:
        return {}
    move = np.diff(np.log(x))
    drift, scale, pool = 0.0, 1.0, move
    if shrinking:
        age = np.log((close.index - GENESIS).days.to_numpy(float))
        slope, start = np.polyfit(age, np.log(x), 1)
        drift = np.diff(start + slope * age)
        rest = pd.Series(move - drift)
        scale = rest.rolling(365, center=True, min_periods=180).std().to_numpy()
        pool = (rest / scale).to_numpy()
        pool = pool - pool.mean()
    n, rng = len(move), np.random.default_rng(seed)
    even, three = [], []
    for _ in range(sims):
        at = (rng.integers(0, n, -(-n // block))[:, None] + np.arange(block)).ravel()[:n] % n
        g = np.diff(top_positions(np.cumsum(np.r_[0.0, drift + scale * pool[at]])))
        if len(g) >= MIN_GAPS:
            even.append(unevenness(g))
            three.append(tightest_three(g))
    if len(even) < 100:
        return {}
    return {"gaps": gaps, "compared": len(even), "p_all": float(np.mean(np.array(even) <= unevenness(gaps))),
            "p_three": float(np.mean(np.array(three) <= tightest_three(gaps)))}
