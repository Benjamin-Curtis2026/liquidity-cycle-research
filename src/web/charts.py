"""Chart specifications.

Python describes each chart as a small JSON spec; web/site.js turns the spec into an
interactive ECharts chart in the browser (hover values, time ranges, rebasing, CSV export).

Colors are role keys resolved by the page theme, so charts follow light and dark mode:
  s1..s8      categorical slots, assigned in fixed order
  expand      liquidity expanding / positive
  contract    liquidity contracting / negative
  ink, muted  neutral text tones
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

# Fixed colors for entities that recur across pages, so an asset keeps its color everywhere.
ENTITY_COLORS = {
    "Bitcoin": "s2", "Ether": "s7", "S&P 500": "s1", "Nasdaq-100": "s3", "Semis": "s6",
    "Software": "s5", "Uranium": "s4", "Long Treasuries": "s8", "Gold": "s4",
    "Net liquidity": "s1", "Global liquidity": "s1",
}


def color_for(name: str, default: str | None = None) -> str | None:
    for key, col in ENTITY_COLORS.items():
        if name.startswith(key):
            return col
    return default


def _r(v, sig: int = 5):
    if v is None:
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(v) or math.isinf(v):
        return None
    if v == 0:
        return 0
    return float(f"{v:.{sig}g}")


def _d(x) -> str:
    return pd.Timestamp(x).strftime("%Y-%m-%d")


def thin(s: pd.Series, limit: int = 1600) -> pd.Series:
    """Weekly last values for long daily series, which keeps pages light without visible loss."""
    s = s.dropna()
    if len(s) > limit and isinstance(s.index, pd.DatetimeIndex):
        s = s.resample("W-FRI").last().dropna()
    return s


def pts(s: pd.Series) -> list:
    s = thin(s)
    return [[_d(d), _r(v)] for d, v in s.items()]


def xy(s: pd.Series) -> list:
    s = s.dropna()
    return [[_r(i), _r(v)] for i, v in s.items()]


# ---------------------------------------------------------------------------
# Series
# ---------------------------------------------------------------------------
def line(name: str, s: pd.Series, color: str | None = None, dash: bool = False, area: bool = False,
         step: bool = False, width: float | None = None, numeric_x: bool = False, symbols: bool = False) -> dict:
    return {"type": "line", "name": name, "data": xy(s) if numeric_x else pts(s),
            "color": color or color_for(name), "dash": dash, "area": area, "step": step, "width": width,
            "symbols": symbols}


def band(name: str, lo: pd.Series, hi: pd.Series, color: str = "s1") -> dict:
    df = pd.concat([lo, hi], axis=1).dropna()
    return {"type": "band", "name": name, "color": color,
            "data": [[_d(d), _r(a), _r(b)] for d, (a, b) in df.iterrows()]}


def markers(name: str, s: pd.Series, color: str | None = None, labels: list[str] | None = None,
            size: int = 9) -> dict:
    s = s.dropna()
    data = [[_d(d), _r(v)] + ([labels[i]] if labels else []) for i, (d, v) in enumerate(s.items())]
    return {"type": "scatter", "name": name, "data": data, "color": color, "size": size}


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
def panel(series: list[dict], fmt: str = "num", log: bool = False, hlines: list | None = None,
          bands: list | None = None, title: str | None = None, weight: float = 1.0,
          ymin=None, ymax=None, vlines: list | None = None, y_label: str | None = None) -> dict:
    return {"series": [s for s in series if s and s.get("data")], "fmt": fmt, "log": log,
            "hlines": hlines or [], "bands": bands or [], "title": title, "weight": weight,
            "min": ymin, "max": ymax, "vlines": vlines or [], "yLabel": y_label}


def timeseries(title: str, panels: list[dict] | None = None, series: list[dict] | None = None,
               fmt: str = "num", log: bool = False, bands: list | None = None, hlines: list | None = None,
               ranges=("1Y", "3Y", "5Y", "10Y", "All"), default: str = "All", rebase: bool = False,
               height: int = 340, numeric_x: bool = False, x_fmt: str | None = None,
               subtitle: str | None = None, band_label: str | None = None, vlines: list | None = None,
               x_label: str = "Date", y_label: str | None = None, x_axis: dict | None = None) -> dict:
    if panels is None:
        panels = [panel(series or [], fmt=fmt, log=log, hlines=hlines, bands=bands, vlines=vlines, y_label=y_label)]
    return {"kind": "timeseries", "title": title, "subtitle": subtitle, "panels": panels,
            "ranges": [] if numeric_x else list(ranges or []), "range": default, "rebase": rebase,
            "height": height, "numericX": numeric_x, "xFmt": x_fmt, "bandLabel": band_label, "xLabel": x_label, "xAxis": x_axis}


def bars(title: str, categories: list, series: dict[str, list], fmt: str = "pct",
         horizontal: bool = False, sign_colors: bool = False, stacked: bool = False,
         height: int = 300, colors: dict | None = None, subtitle: str | None = None,
         hlines: list | None = None, labels: bool = False, xmin=None, xmax=None,
         x_label: str | None = None, y_label: str | None = None) -> dict:
    out = []
    for i, (name, vals) in enumerate(series.items()):
        out.append({"name": name, "data": [_r(v) for v in vals],
                    "color": (colors or {}).get(name) or color_for(name) or f"s{i % 8 + 1}"})
    return {"kind": "bars", "title": title, "subtitle": subtitle, "categories": [str(c) for c in categories],
            "series": out, "fmt": fmt, "horizontal": horizontal, "signColors": sign_colors,
            "stacked": stacked, "height": height, "hlines": hlines or [], "labels": labels,
            "min": xmin, "max": xmax, "xLabel": x_label, "yLabel": y_label}


def heatmap(title: str, x: list, y: list, matrix, fmt: str = "num2", vmin=None, vmax=None,
            diverging: bool = True, height: int | None = None, subtitle: str | None = None,
            x_label: str | None = None, y_label: str | None = None) -> dict:
    m = np.asarray(matrix, dtype=float)
    data = [[j, i, _r(m[i, j], 4)] for i in range(m.shape[0]) for j in range(m.shape[1])
            if not np.isnan(m[i, j])]
    finite = m[~np.isnan(m)]
    if vmax is None:
        vmax = float(np.nanmax(np.abs(finite))) if diverging and finite.size else float(np.nanmax(finite))
    if vmin is None:
        vmin = -vmax if diverging else float(np.nanmin(finite))
    return {"kind": "heatmap", "title": title, "subtitle": subtitle, "x": [str(v) for v in x],
            "y": [str(v) for v in y], "data": data, "fmt": fmt, "min": vmin, "max": vmax,
            "diverging": diverging, "height": height or max(260, (28 if len(y) <= 16 else 20) * len(y) + 128),
            "xLabel": x_label, "yLabel": y_label}


def scatter(title: str, series: list[dict], x_fmt: str, y_fmt: str, x_name: str, y_name: str,
            height: int = 340, subtitle: str | None = None, fit: bool = False) -> dict:
    return {"kind": "scatter", "title": title, "subtitle": subtitle, "series": series, "xFmt": x_fmt,
            "yFmt": y_fmt, "xName": x_name, "yName": y_name, "height": height, "fit": fit}


def variants(options: dict[str, dict], label: str = "Show", default: str | None = None) -> dict:
    options = {k: v for k, v in options.items() if v}
    return {"kind": "variants", "label": label, "options": options,
            "default": default if default in options else next(iter(options), None)}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def spans(mask: pd.Series) -> list[list[str]]:
    """[start, end] date pairs where a boolean series is True."""
    mask = mask.fillna(False).astype(bool)
    out, start, prev = [], None, None
    for d, flag in mask.items():
        if flag and start is None:
            start = d
        if not flag and start is not None:
            out.append([_d(start), _d(prev)])
            start = None
        prev = d
    if start is not None:
        out.append([_d(start), _d(prev)])
    return out


def rebase100(s: pd.Series) -> pd.Series:
    s = s.dropna()
    return 100 * s / s.iloc[0] if len(s) else s
