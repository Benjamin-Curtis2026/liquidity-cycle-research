"""The call ledger: every forecast the site makes, locked when issued and graded when due.

history/forecasts.csv holds one row per call. Calls are written only by scheduled or manual
GitHub Actions runs, which commit the file back to the repository, so the commit history
shows when each call was made. A row's outcome columns are filled once, when the call comes
due, and never changed afterward. The schema is shared by every "book" of calls (sector model,
sector history, and future ones), so one scorecard can grade them all.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import config

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "history" / "forecasts.csv"
COLUMNS = ["book", "issued", "data_date", "target", "name", "call", "score", "horizon_weeks", "due",
           "benchmark", "detail", "graded", "ret", "bench_ret", "excess", "result"]
GRADED_CALLS = ("Overweight", "Underweight")
BOOKS = {"sector-model": "Model", "sector-history": "History", "housing-price": "Home prices", "housing-rate": "Mortgage rate"}


def lock_enabled() -> bool:
    """Calls are locked only on runs whose ledger gets committed (scheduled or manual builds)."""
    if today() < pd.Timestamp(config.CALLS_START):
        return False
    return (os.environ.get("GITHUB_EVENT_NAME") in ("schedule", "workflow_dispatch")
            or os.environ.get("LOCK_CALLS") == "1")


def today() -> pd.Timestamp:
    return pd.Timestamp(datetime.now(timezone.utc).date())


def load() -> pd.DataFrame:
    if LEDGER.exists():
        try:
            df = pd.read_csv(LEDGER, dtype=str, keep_default_na=False)
            for c in COLUMNS:
                if c not in df:
                    df[c] = ""
            return df[COLUMNS]
        except Exception:  # noqa: BLE001
            pass
    return pd.DataFrame(columns=COLUMNS)


def save(df: pd.DataFrame) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    df[COLUMNS].to_csv(LEDGER, index=False)


def issued_in_month(df: pd.DataFrame, book: str, when: pd.Timestamp) -> pd.DataFrame:
    if df.empty:
        return df
    m = when.strftime("%Y-%m")
    return df[(df["book"] == book) & (df["issued"].str[:7] == m)]


def issued_in_quarter(df: pd.DataFrame, books, when: pd.Timestamp) -> pd.DataFrame:
    if df.empty:
        return df
    q = when.to_period("Q")
    return df[df["book"].isin(list(books)) & (pd.to_datetime(df["issued"]).dt.to_period("Q") == q)]


def append(df: pd.DataFrame, rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return df
    new = pd.DataFrame(rows).reindex(columns=COLUMNS).fillna("")
    return new if df.empty else pd.concat([df, new], ignore_index=True)


def current(ctx: dict) -> pd.DataFrame:
    """The ledger as it stands in this build, shared by every page that adds or grades calls."""
    if "ledger" not in ctx:
        ctx["ledger"] = load()
    return ctx["ledger"]


def issue(df: pd.DataFrame, book: str, calls: pd.DataFrame, data_date: pd.Timestamp, when: pd.Timestamp,
          benchmark: str, horizon: int, score_col: str) -> pd.DataFrame:
    """Append this month's calls for a book. `calls` is indexed by ticker with tier and name columns."""
    due = data_date + pd.Timedelta(weeks=horizon)
    rows = []
    for tk, r in calls.iterrows():
        if pd.isna(r.get("tier")):
            continue
        sc = r.get(score_col)
        rows.append({"book": book, "issued": when.strftime("%Y-%m-%d"), "data_date": data_date.strftime("%Y-%m-%d"),
                     "target": tk, "name": r.get("name", tk), "call": r["tier"],
                     "score": "" if pd.isna(sc) else f"{float(sc):.4f}", "horizon_weeks": str(horizon),
                     "due": due.strftime("%Y-%m-%d"), "benchmark": benchmark, "detail": r.get("detail", ""),
                     "graded": "", "ret": "", "bench_ret": "", "excess": "", "result": ""})
    if not rows:
        return df
    new = pd.DataFrame(rows, columns=COLUMNS)
    return new if df.empty else pd.concat([df, new], ignore_index=True)


def grade(df: pd.DataFrame, W: pd.DataFrame, when: pd.Timestamp) -> pd.DataFrame:
    """Fill outcomes for calls whose due date is now in the price data. Graded rows never change."""
    if df.empty:
        return df
    df = df.copy()
    for i, r in df.iterrows():
        if r["graded"] or not r["due"]:
            continue
        start, due = pd.Timestamp(r["data_date"]), pd.Timestamp(r["due"])
        tk, bm = r["target"], r["benchmark"]
        if tk not in W or bm not in W or due not in W.index or start not in W.index:
            continue
        p0, p1, b0, b1 = W.at[start, tk], W.at[due, tk], W.at[start, bm], W.at[due, bm]
        if any(pd.isna(x) for x in (p0, p1, b0, b1)):
            continue
        ret, bret = p1 / p0 - 1, b1 / b0 - 1
        ex = ret - bret
        result = ""
        if r["call"] == "Overweight":
            result = "Win" if ex > 0 else "Loss"
        elif r["call"] == "Underweight":
            result = "Win" if ex < 0 else "Loss"
        df.loc[i, ["graded", "ret", "bench_ret", "excess", "result"]] = [
            when.strftime("%Y-%m-%d"), f"{ret:.6f}", f"{bret:.6f}", f"{ex:.6f}", result]
    return df


def progress(df: pd.DataFrame, W: pd.DataFrame) -> pd.DataFrame:
    """Open calls with their return relative to the benchmark so far (not counted in the record)."""
    if df.empty:
        return df
    open_ = df[(df["graded"] == "") & df["call"].isin(GRADED_CALLS)].copy()
    if open_.empty or W.empty:
        return open_
    last = W.index[-1]
    vals = []
    for _, r in open_.iterrows():
        start = pd.Timestamp(r["data_date"])
        tk, bm = r["target"], r["benchmark"]
        if tk in W and bm in W and start in W.index:
            vals.append((W.at[last, tk] / W.at[start, tk]) - (W.at[last, bm] / W.at[start, bm]))
        else:
            vals.append(np.nan)
    open_["so_far"] = vals
    open_["asof"] = last
    return open_


def record(df: pd.DataFrame, book: str | None = None) -> dict:
    """Wins and losses on graded Overweight and Underweight calls."""
    g = df[(df["result"].isin(["Win", "Loss"]))]
    if book:
        g = g[g["book"] == book]
    if g.empty:
        return {"calls": 0, "wins": 0, "losses": 0, "hit": np.nan, "ow_excess": np.nan, "uw_excess": np.nan}
    ex = g["excess"].astype(float)
    return {"calls": len(g), "wins": int((g["result"] == "Win").sum()), "losses": int((g["result"] == "Loss").sum()),
            "hit": float((g["result"] == "Win").mean()),
            "ow_excess": float(ex[g["call"] == "Overweight"].mean()) if (g["call"] == "Overweight").any() else np.nan,
            "uw_excess": float(ex[g["call"] == "Underweight"].mean()) if (g["call"] == "Underweight").any() else np.nan}


def agreement(df: pd.DataFrame, a: str = "sector-model", b: str = "sector-history") -> pd.DataFrame:
    """Calls where both books gave the same Overweight or Underweight call in the same month."""
    if df.empty:
        return df
    x = df[df["book"] == a].set_index(["issued", "target"])
    y = df[df["book"] == b].set_index(["issued", "target"])
    both = x.join(y[["call"]], rsuffix="_b", how="inner")
    both = both[(both["call"] == both["call_b"]) & both["call"].isin(GRADED_CALLS)]
    return both.reset_index().assign(book="both")[COLUMNS]
