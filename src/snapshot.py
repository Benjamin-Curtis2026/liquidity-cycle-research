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


PLAIN = {"S&P 500": "the S&P 500", "Nasdaq-100": "the Nasdaq-100", "Semis": "semiconductor stocks", "Software": "software stocks",
         "Uranium": "uranium stocks"}


def _join(names: list[str]) -> str:
    names = [PLAIN.get(n, n) for n in names]
    text = " and ".join(names) if len(names) < 3 else ", ".join(names[:-1]) + ", and " + names[-1]
    return text[0].upper() + text[1:]


def tone(way: str, helps: int = 1) -> str:
    """Whether a move is good or bad for stocks. `helps` is 1 if a rise helps, -1 if it hurts, 0 if it is neither."""
    step = {"up": 1, "down": -1}.get(way, 0) * helps
    return "good" if step > 0 else "bad" if step < 0 else "flat"


def policy_lean(outcome) -> int:
    """Rate hikes usually hurt stocks and cuts usually help them; a hold is neither."""
    t = str(outcome).lower()
    return -1 if "hike" in t else 1 if "cut" in t else 0


def outcome_words(outcome) -> str:
    """'Hike 25 bp' as 'a quarter-point hike', for readers who don't speak in basis points."""
    t = str(outcome).lower()
    size = {"25": "a quarter-point", "50": "a half-point", "75": "a three-quarter-point"}
    for kind in ("hike", "cut"):
        if kind in t:
            return next((f"{w} {kind}{' or more' if '+' in t else ''}" for n, w in size.items() if n in t), f"a rate {kind}")
    return "no change" if "hold" in t else t


def odds_label(outcome) -> str:
    """'Hike 25 bp' as 'Odds of a quarter-point Fed hike', so the number beside it can only be read as a chance."""
    words = outcome_words(outcome)
    if words == "no change":
        return "Odds the Fed holds rates"
    return "Odds of " + (words.replace(" hike", " Fed hike").replace(" cut", " Fed cut"))


def figures(snap: dict, series_prev: dict, hist_prev: dict) -> list[dict]:
    """The front page's headline numbers. The arrow is the direction since last week; the tone is what it means for stocks."""
    prev, out = {**series_prev, **hist_prev}, []

    def add(label, value, now, before, tol, note, href, helps=1):
        d = None if now is None or before is None else now - before
        way = "" if d is None else "flat" if abs(d) < tol else "up" if d > 0 else "down"
        out.append({"label": label, "value": value, "dir": way, "tone": tone(way, helps), "href": href,
                    "note": "" if d is None else "Same as last week" if way == "flat" else note(d, before)})

    nl = _num(snap.get("net_liq"))
    if nl is not None:
        add("Net liquidity", f"${nl / 1000:,.2f}tn", nl, _num(prev.get("net_liq")), 1,
            lambda d, b: f"{'Up' if d > 0 else 'Down'} ${abs(d):,.0f}bn from last week", "research/net-liquidity.html")
    tp, top = _num(snap.get("top_p")), str(snap.get("top_outcome") or "").lower()
    if tp is not None and top:
        same = snap.get("next_meeting") == prev.get("next_meeting") and top == str(prev.get("top_outcome")).lower()
        when = f"{pd.Timestamp(snap['next_meeting']):%b %-d} meeting"
        add(odds_label(top), fmt.pct(tp, 0, False), tp, _num(prev.get("top_p")) if same else None, 0.005,
            lambda d, b: f"{when}, was {fmt.pct(b, 0, False)}", "research/rate-expectations.html", policy_lean(top))
        if out[-1]["dir"] in ("", "flat"):
            out[-1]["note"] = when + (", same as last week" if out[-1]["dir"] == "flat" else "")
    rp = _num(snap.get("recession_p"))
    if rp is not None:
        add("Recession odds, next 12 months", fmt.pct(rp, 0, False), rp, _num(prev.get("recession_p")), 0.005,
            lambda d, b: f"From {fmt.pct(b, 0, False)} last week", "research/rate-expectations.html", -1)
    cf = _num(snap.get("crypto_fng"))
    if cf is not None:
        from .sentiment import classify
        mood = classify(pd.Series([cf])).iloc[0]
        add("Mood in crypto", mood[0] + mood[1:].lower(), cf, _num(prev.get("crypto_fng")), 1,
            lambda d, b: f"{cf:.0f} out of 100, from {b:.0f} last week", "research/fear-and-greed.html")
    return out


def changes(snap: dict, series_prev: dict, hist_prev: dict) -> list[dict]:
    """Up to six notable changes versus last week. History wins over values recomputed from series.

    `detail` marks ones the front page leaves to the Markets page: they repeat a headline figure or are technical.
    """
    prev = {**series_prev, **hist_prev}
    out = []

    reg, preg = snap.get("liq_regime"), prev.get("liq_regime")
    nl, pnl = _num(snap.get("net_liq")), _num(prev.get("net_liq"))
    if reg and preg and reg != preg:
        out.append({"dir": "alert", "text": f"Net liquidity flipped to **{reg.lower()}**: its 13-week change is now {'positive' if reg == 'Expanding' else 'negative'}. [Study](research/net-liquidity.html)"})
    elif nl is not None and pnl is not None and abs(nl - pnl) >= 1:
        d = nl - pnl
        out.append({"dir": "up" if d > 0 else "down", "detail": True,
                    "text": f"Net liquidity {'rose' if d > 0 else 'fell'} ${abs(d):,.0f}bn to ${nl / 1000:,.2f}tn. [Study](research/net-liquidity.html)"})


    m, pm = snap.get("next_meeting"), prev.get("next_meeting")
    tp, ptp = _num(snap.get("top_p")), _num(prev.get("top_p"))
    top, ptop = snap.get("top_outcome"), prev.get("top_outcome")
    if m and pm and m != pm:
        out.append({"dir": "alert", "text": f"The Fed's {fmt.date(pm)} meeting has passed. For {fmt.date(m)}, markets see a **{fmt.pct(tp, 0, False)}** chance of {outcome_words(top)}."})
    elif m and tp is not None and ptp is not None and top == ptop and abs(tp - ptp) >= 0.03:
        way = "up" if tp > ptp else "down"
        out.append({"dir": way, "tone": tone(way, policy_lean(top)), "detail": True,
                    "text": f"The odds of {outcome_words(top)} on {fmt.date(m)} moved from {fmt.pct(ptp, 0, False)} to **{fmt.pct(tp, 0, False)}**. [Rate expectations](research/rate-expectations.html)"})
    elif m and top and ptop and top != ptop:
        out.append({"dir": "alert", "text": f"The most likely Fed decision on {fmt.date(m)} changed from {outcome_words(ptop)} to **{outcome_words(top)}** ({fmt.pct(tp, 0, False)})."})

    el, pel = _num(snap.get("expected_last")), _num(prev.get("expected_last"))
    if el is not None and pel is not None and snap.get("expected_last_meeting") == prev.get("expected_last_meeting") and abs(el - pel) >= 0.05:
        way = "up" if el > pel else "down"
        out.append({"dir": way, "tone": tone(way, -1), "detail": True,
                    "text": f"The market-implied rate for {pd.Timestamp(snap['expected_last_meeting']):%B %Y} moved {(el - pel) * 100:+.0f} bp to {el:.2f}%."})

    for key, label in (("crypto_fng", "The mood in crypto"), ("equity_fng", "The mood in the stock market")):
        v, pv = _num(snap.get(key)), _num(prev.get(key))
        if v is None or pv is None:
            continue
        from .sentiment import classify
        r, pr = classify(pd.Series([v])).iloc[0], classify(pd.Series([pv])).iloc[0]
        if r != pr:
            out.append({"dir": "up" if v > pv else "down", "text": f"{label} moved from {pr.lower()} to **{r.lower()}** ({pv:.0f} to {v:.0f}). [Buying fear](research/fear-and-greed.html)"})
        elif abs(v - pv) >= 10:
            out.append({"dir": "up" if v > pv else "down", "detail": key == "crypto_fng", "text": f"{label} moved {v - pv:+.0f} points to {v:.0f} ({r.lower()})."})

    a50, pa50 = snap.get("above50") or {}, prev.get("above50") or {}
    if isinstance(pa50, dict):
        crossed_up = [k for k, v in a50.items() if v and pa50.get(k) is False]
        crossed_dn = [k for k, v in a50.items() if not v and pa50.get(k) is True]
        if crossed_up:
            out.append({"dir": "up", "text": f"{_join(crossed_up)} closed back above {'its 50-week average' if len(crossed_up) == 1 else 'their 50-week averages'}."})
        if crossed_dn:
            out.append({"dir": "down", "text": f"{_join(crossed_dn)} closed below {'its 50-week average' if len(crossed_dn) == 1 else 'their 50-week averages'}."})
    tn, ptn = snap.get("testing_now") or [], prev.get("testing_now")
    if isinstance(ptn, list):
        new = list(dict.fromkeys(x.split(" at the ")[0] for x in tn if x not in ptn))
        if new:
            out.append({"dir": "alert", "text": f"{_join(new)} {'is' if len(new) == 1 and 'stocks' not in _join(new) else 'are'} testing a long-term average. [Asset explorer](tools.html#explorer)"})

    rp, prp = _num(snap.get("recession_p")), _num(prev.get("recession_p"))
    if rp is not None and prp is not None and abs(rp - prp) >= 0.02:
        way = "up" if rp > prp else "down"
        out.append({"dir": way, "tone": tone(way, -1), "detail": True,
                    "text": f"The yield-curve recession probability moved from {fmt.pct(prp, 0, False)} to {fmt.pct(rp, 0, False)}."})
    return out[:6]
