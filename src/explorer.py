"""Data files for the browser tools: one JSON file per asset, plus the portfolio builder's returns."""
from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from . import config
from . import technicals as tech
from .web.charts import _r

log = logging.getLogger(__name__)


def _list(s: pd.Series, sig: int = 6) -> list:
    return [_r(v, sig) for v in s.to_numpy()]


def asset_payload(t: str, daily: pd.DataFrame, sentiment: dict, rf: pd.Series | None) -> dict:
    w = tech.weekly_with_mas(daily, t)
    w = w.dropna(subset=["Close"])
    for c in ("Open", "High", "Low"):
        if c not in w:
            w[c] = w["Close"]
    payload = {
        "ticker": t, "name": config.EXPLORER_ASSETS.get(t, t),
        "weekly": {"t": [d.strftime("%Y-%m-%d") for d in w.index], "o": _list(w["Open"]), "h": _list(w["High"]),
                   "l": _list(w["Low"]), "c": _list(w["Close"])},
        "sma": {str(n): _list(w[f"SMA{n}"]) for n in config.MA_WINDOWS},
    }
    levels = tech.level_map(daily, w)
    near = pd.concat([tech.nearest_levels(levels, "resistance", 1), tech.nearest_levels(levels, "support", 2)])
    payload["levels"] = [{"level": r["level"], "price": _r(r["price"]), "distance": _r(r["distance"])} for _, r in near.iterrows()]
    events = []
    for n in config.MA_WINDOWS:
        col = f"SMA{n}"
        if w[col].notna().sum() < 10:
            continue
        idxs = tech.retracement_events(w, col)
        et = tech.event_table(w, col, idxs)
        for _, r in et.iterrows():
            events.append({"week": r["date"].strftime("%Y-%m-%d"), "ma": str(n), "f13": _r(r["fwd_13w"], 4),
                           "f26": _r(r["fwd_26w"], 4), "f52": _r(r["fwd_52w"], 4)})
    payload["events"] = sorted(events, key=lambda e: e["week"])
    last = w.iloc[-1]
    payload["stats"] = {
        "last": _r(last["Close"]), "last_date": w.index[-1].strftime("%Y-%m-%d"),
        **{f"vs{n}": _r(last["Close"] / last[f"SMA{n}"] - 1, 4) if pd.notna(last[f"SMA{n}"]) else None for n in config.MA_WINDOWS},
        "high": _r(w["Close"].max()), "from_high": _r(last["Close"] / w["Close"].max() - 1, 4),
    }
    if t in config.DCA_ASSETS:
        s = sentiment.get("crypto" if t in config.CRYPTO else "equity")
        if s is not None and len(s):
            # Reading known before each weekly close: lag one day, then take the week's last value
            sig = s.shift(1, freq="D").resample(tech.week_rule(t)).last().reindex(w.index)
            payload["signal"] = [None if pd.isna(v) else round(float(v), 1) for v in sig]
        if rf is not None:
            rfw = rf.reindex(rf.index.union(w.index)).ffill().reindex(w.index).fillna(0)
            payload["rf"] = [round(float(v), 7) for v in rfw]
    return payload


def export(ctx: dict, data_dir: Path) -> None:
    out = data_dir / "assets"
    out.mkdir(parents=True, exist_ok=True)
    sentiment = ctx.get("sentiment", {}) or {}
    for t in config.EXPLORER_ASSETS:
        if t not in ctx["prices"]:
            continue
        try:
            payload = asset_payload(t, ctx["prices"][t], sentiment, ctx.get("rf"))
            (out / f"{t}.json").write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False))
        except Exception as err:  # noqa: BLE001
            log.warning("Explorer export failed for %s: %s", t, err)
    if ctx.get("portfolio_json"):
        (data_dir / "portfolio.json").write_text(json.dumps(ctx["portfolio_json"], separators=(",", ":"), allow_nan=False))


def dca_years(ctx: dict) -> list[int]:
    firsts = [int(s.dropna().index[0].year) for s in (ctx.get("sentiment") or {}).values() if s is not None and len(s.dropna())]
    first = min(firsts) if firsts else 2018
    last = pd.Timestamp.now().year
    return list(range(first, last))
