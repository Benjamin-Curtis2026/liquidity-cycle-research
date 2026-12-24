"""Hyperscaler capital spending from SEC XBRL company facts.

Cash-flow statements in 10-Q filings report year-to-date totals, so quarterly values are
derived by differencing consecutive year-to-date facts that share a fiscal-year start.
Quarters are mapped to the calendar quarter in which they end.
"""
from __future__ import annotations

import json
import logging
import os
import time

import numpy as np
import pandas as pd
import requests

from . import config
from .data import _cache_path

log = logging.getLogger(__name__)
URL = "https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/{concept}.json"


def _fetch(cik: str, concept: str) -> list[dict] | None:
    cache = _cache_path("sec", f"{cik}_{concept}").with_suffix(".json")
    ua = os.environ.get("SEC_USER_AGENT") or config.SEC_USER_AGENT  # an unset Actions secret arrives as ""
    try:
        resp = requests.get(URL.format(cik=cik, concept=concept), headers={"User-Agent": ua}, timeout=30)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        facts = resp.json().get("units", {}).get("USD", [])
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(facts))
        time.sleep(0.15)  # SEC fair-access limit is 10 requests per second
        return facts
    except Exception as err:  # noqa: BLE001
        log.warning("SEC %s %s failed (%s)", cik, concept, err)
        if cache.exists():
            return json.loads(cache.read_text())
        return None


def quarterly(facts: list[dict]) -> pd.Series:
    """Quarterly values indexed by fiscal-quarter end date."""
    if not facts:
        return pd.Series(dtype=float)
    df = pd.DataFrame(facts)
    if not {"start", "end", "val", "form"} <= set(df.columns):
        return pd.Series(dtype=float)
    df = df[df["form"].astype(str).str.match(r"^10-[QK]")].copy()
    df["start"] = pd.to_datetime(df["start"])
    df["end"] = pd.to_datetime(df["end"])
    df["filed"] = pd.to_datetime(df.get("filed", df["end"]))
    df = df.sort_values("filed").drop_duplicates(["start", "end"], keep="last")
    df["days"] = (df["end"] - df["start"]).dt.days
    direct, derived = {}, {}
    for _, r in df[(df["days"] >= 80) & (df["days"] <= 100)].iterrows():
        direct[r["end"]] = float(r["val"])
    for _, g in df.groupby("start"):
        g = g.sort_values("end")
        prev = None
        for _, r in g.iterrows():
            if prev is not None:
                gap = (r["end"] - prev["end"]).days
                if 80 <= gap <= 100:
                    derived[r["end"]] = float(r["val"]) - float(prev["val"])
            prev = r
    out = {**derived, **direct}
    s = pd.Series(out).sort_index()
    return s[~s.index.duplicated(keep="last")]


def by_calendar_quarter(s: pd.Series) -> pd.Series:
    if s.empty:
        return s
    q = s.copy()
    q.index = pd.PeriodIndex(q.index, freq="Q")
    return q.groupby(level=0).last()


def company_capex() -> tuple[pd.DataFrame, pd.DataFrame] | None:
    """(capex, operating cash flow), quarterly in $bn, columns = companies, index = calendar quarter."""
    capex, ocf = {}, {}
    for name, cik in config.SEC_COMPANIES.items():
        best = pd.Series(dtype=float)
        for concept in config.SEC_CAPEX_CONCEPTS:
            q = quarterly(_fetch(cik, concept) or [])
            if len(q) and (best.empty or q.index.max() > best.index.max()):
                best = q
        if best.empty:
            continue
        capex[name] = by_calendar_quarter(best) / 1e9
        o = quarterly(_fetch(cik, config.SEC_OCF_CONCEPT) or [])
        if len(o):
            ocf[name] = by_calendar_quarter(o) / 1e9
    if not capex:
        return None
    cap = pd.DataFrame(capex).sort_index()
    cap = cap[cap.index >= pd.Period("2015Q1", "Q")]
    return cap, pd.DataFrame(ocf).reindex(cap.index)


def ttm(df: pd.DataFrame) -> pd.DataFrame:
    """Trailing four-quarter sums, only where all four quarters are present."""
    return df.rolling(4, min_periods=4).sum()


def latest_complete_quarter(cap: pd.DataFrame, min_companies: int) -> pd.Period | None:
    ok = cap.notna().sum(axis=1) >= min_companies
    return ok[ok].index.max() if ok.any() else None


def quarterly_returns(level: pd.Series) -> pd.Series:
    q = level.resample("QE").last()
    r = q / q.shift(1) - 1
    r.index = pd.PeriodIndex(r.index, freq="Q")
    return r


def capex_vs_baskets(cap_total_ttm: pd.Series, baskets: dict[str, pd.Series]) -> pd.DataFrame:
    """Correlation of year-over-year growth in trailing capex with same-quarter and next-quarter basket returns."""
    from .stats import pearson

    growth = cap_total_ttm / cap_total_ttm.shift(4) - 1
    rows = []
    for name, level in baskets.items():
        qr = quarterly_returns(level)
        r0, p0, n0 = pearson(growth, qr.reindex(growth.index))
        r1, p1, n1 = pearson(growth, qr.shift(-1).reindex(growth.index))
        rows.append({"Basket": name, "Same quarter r": r0, "Same quarter p": p0,
                     "Next quarter r": r1, "Next quarter p": p1, "Quarters": max(n0, n1)})
    return pd.DataFrame(rows)


def capex_share_of_ocf(cap: pd.DataFrame, ocf: pd.DataFrame) -> pd.DataFrame:
    return (ttm(cap) / ttm(ocf)).replace([np.inf, -np.inf], np.nan)
