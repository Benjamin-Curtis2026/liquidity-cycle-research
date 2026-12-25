"""The forecast ledger: every forecast the site makes, locked when issued and graded when due.

history/forecasts.csv holds one row per forecast. Rows are written only by scheduled or manual
GitHub Actions runs, which commit the file back to the repository, so the commit history shows
when each forecast was made. A row's outcome is filled once, when it comes due, and never changed.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import config

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "history" / "forecasts.csv"
COLUMNS = ["book", "issued", "data_date", "target", "name", "call", "score", "horizon_weeks", "due",
           "benchmark", "detail", "graded", "ret", "bench_ret", "excess", "result"]


def lock_enabled() -> bool:
    """Forecasts are locked only on runs whose ledger gets committed (scheduled or manual builds)."""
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
