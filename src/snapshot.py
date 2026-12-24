"""Weekly snapshot history and the "What changed this week" summary.

Each build writes one row per ISO week to history/weekly.csv. Scheduled runs commit that
file back to the repository, which builds a running record of readings that no free
source keeps (prediction-market odds, sentiment) and counts as repository activity so
GitHub keeps the weekly schedule enabled.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import config, fmt

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "history" / "weekly.csv"


def week_key(now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    monday = pd.Timestamp(now.date()) - pd.Timedelta(days=now.weekday())
    return monday.strftime("%Y-%m-%d")


def load_history() -> pd.DataFrame:
    if HISTORY.exists():
        try:
            return pd.read_csv(HISTORY, dtype={"week": str})
        except Exception:  # noqa: BLE001
            return pd.DataFrame()
    return pd.DataFrame()


def _flat(snap: dict) -> dict:
    out = {}
    for k, v in snap.items():
        if isinstance(v, (list, dict)):
            out[k] = json.dumps(v)
        else:
            out[k] = v
    return out


def save_history(snap: dict) -> pd.DataFrame:
    hist = load_history()
    row = {"week": week_key(), "built": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), **_flat(snap)}
    if len(hist) and "week" in hist:
        hist = hist[hist["week"] != row["week"]]
    hist = pd.concat([hist, pd.DataFrame([row])], ignore_index=True).sort_values("week")
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    hist.to_csv(HISTORY, index=False)
    return hist


def previous_row(hist: pd.DataFrame) -> dict:
    if hist is None or hist.empty or "week" not in hist:
        return {}
    prev = hist[hist["week"] < week_key()]
    if prev.empty:
        return {}
    row = prev.iloc[-1].to_dict()
    for k in ("testing_now", "above50"):
        if isinstance(row.get(k), str):
            try:
                row[k] = json.loads(row[k])
            except json.JSONDecodeError:
                pass
    return {k: v for k, v in row.items() if not (isinstance(v, float) and np.isnan(v))}


def _num(x):
    try:
        x = float(x)
        return None if np.isnan(x) else x
    except (TypeError, ValueError):
        return None


def changes(snap: dict, series_prev: dict, hist_prev: dict) -> list[dict]:
    """Up to six notable changes versus last week. History wins over values recomputed from series."""
    prev = {**series_prev, **hist_prev}
    out = []

    reg, preg = snap.get("liq_regime"), prev.get("liq_regime")
    nl, pnl = _num(snap.get("net_liq")), _num(prev.get("net_liq"))
    if reg and preg and reg != preg:
        out.append({"dir": "alert", "text": f"Net liquidity flipped to **{reg.lower()}**: its 13-week change is now {'positive' if reg == 'Expanding' else 'negative'}. [Study](research/net-liquidity.html)"})
    elif nl is not None and pnl is not None and abs(nl - pnl) >= 1:
        d = nl - pnl
        out.append({"dir": "up" if d > 0 else "down",
                    "text": f"Net liquidity {'rose' if d > 0 else 'fell'} ${abs(d):,.0f}bn on the week to ${nl / 1000:,.2f}tn; the regime is still {str(reg).lower()}."})

    ow, pow_ = snap.get("sector_model_ow"), prev.get("sector_model_ow")
    if isinstance(ow, str) and isinstance(pow_, str) and ow and pow_:
        added = [config.SECTORS.get(t, t) for t in ow.split("|") if t not in pow_.split("|")]
        dropped = [config.SECTORS.get(t, t) for t in pow_.split("|") if t not in ow.split("|")]
        if added:
            out.append({"dir": "alert", "text": f"The sector model's top three now include **{', '.join(added)}**, replacing {', '.join(dropped)}. [Sector calls](forecasts.html)"})

    m, pm = snap.get("next_meeting"), prev.get("next_meeting")
    tp, ptp = _num(snap.get("top_p")), _num(prev.get("top_p"))
    top, ptop = snap.get("top_outcome"), prev.get("top_outcome")
    if m and pm and m != pm:
        out.append({"dir": "alert", "text": f"The Fed's {fmt.date(pm)} meeting has passed. For {fmt.date(m)}, Kalshi prices **{fmt.pct(tp, 0, False)}** for {str(top).lower()}."})
    elif m and tp is not None and ptp is not None and top == ptop and abs(tp - ptp) >= 0.03:
        out.append({"dir": "up" if tp > ptp else "down",
                    "text": f"Odds of {str(top).lower()} at the {fmt.date(m)} FOMC meeting moved from {fmt.pct(ptp, 0, False)} to **{fmt.pct(tp, 0, False)}**. [Rate expectations](research/rate-expectations.html)"})
    elif m and top and ptop and top != ptop:
        out.append({"dir": "alert", "text": f"The most likely {fmt.date(m)} outcome changed from {str(ptop).lower()} to **{str(top).lower()}** ({fmt.pct(tp, 0, False)})."})

    el, pel = _num(snap.get("expected_last")), _num(prev.get("expected_last"))
    if el is not None and pel is not None and snap.get("expected_last_meeting") == prev.get("expected_last_meeting") and abs(el - pel) >= 0.05:
        out.append({"dir": "up" if el > pel else "down",
                    "text": f"The market-implied rate for {pd.Timestamp(snap['expected_last_meeting']):%B %Y} moved {(el - pel) * 100:+.0f} bp to {el:.2f}%."})

    for key, label in (("crypto_fng", "Crypto Fear & Greed"), ("equity_fng", "The equity fear-and-greed composite")):
        v, pv = _num(snap.get(key)), _num(prev.get(key))
        if v is None or pv is None:
            continue
        from .sentiment import classify
        r, pr = classify(pd.Series([v])).iloc[0], classify(pd.Series([pv])).iloc[0]
        if r != pr:
            out.append({"dir": "up" if v > pv else "down", "text": f"{label} moved from {pr.lower()} to **{r.lower()}** ({pv:.0f} to {v:.0f}). [Buying fear](research/fear-and-greed.html)"})
        elif abs(v - pv) >= 10:
            out.append({"dir": "up" if v > pv else "down", "text": f"{label} moved {v - pv:+.0f} points to {v:.0f} ({r.lower()})."})

    a50, pa50 = snap.get("above50") or {}, prev.get("above50") or {}
    if isinstance(pa50, dict):
        crossed_up = [k for k, v in a50.items() if v and pa50.get(k) is False]
        crossed_dn = [k for k, v in a50.items() if not v and pa50.get(k) is True]
        if crossed_up:
            out.append({"dir": "up", "text": f"{', '.join(crossed_up)} closed back above the 50-week average."})
        if crossed_dn:
            out.append({"dir": "down", "text": f"{', '.join(crossed_dn)} closed below the 50-week average."})
    tn, ptn = snap.get("testing_now") or [], prev.get("testing_now")
    if isinstance(ptn, list):
        new = [x for x in tn if x not in ptn]
        if new:
            out.append({"dir": "alert", "text": f"New test of a major average: {'; '.join(new)}. [Asset explorer](tools.html#explorer)"})

    rp, prp = _num(snap.get("recession_p")), _num(prev.get("recession_p"))
    if rp is not None and prp is not None and abs(rp - prp) >= 0.02:
        out.append({"dir": "down" if rp > prp else "up",
                    "text": f"The yield-curve recession probability moved from {fmt.pct(prp, 0, False)} to {fmt.pct(rp, 0, False)}."})
    return out[:6]
