"""Bitcoin's four-year halving cycle: price paths indexed to each halving."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config

BEFORE, AFTER = 365, 1460


def halving_dates() -> list[pd.Timestamp]:
    return [pd.Timestamp(d) for d in config.HALVINGS]


def paths(close: pd.Series) -> dict[str, pd.Series]:
    """Price indexed to 100 on each halving day, by days since the halving."""
    close = close.dropna()
    out = {}
    hs = halving_dates()
    for i, h in enumerate(hs):
        if close.index[0] > h or close.index[-1] < h:
            continue
        base = close[close.index <= h].iloc[-1]
        end = min(h + pd.Timedelta(days=AFTER), hs[i + 1] if i + 1 < len(hs) else h + pd.Timedelta(days=AFTER))
        w = close[(close.index >= h - pd.Timedelta(days=BEFORE)) & (close.index <= end)]
        days = (w.index - h).days
        out[f"{h:%Y} halving"] = pd.Series(100 * w.to_numpy() / base, index=days)
    return out


def cycle_table(close: pd.Series) -> pd.DataFrame:
    close = close.dropna()
    hs = halving_dates()
    rows = []
    for i, h in enumerate(hs):
        if close.index[0] > h or close.index[-1] < h:
            continue
        nxt = hs[i + 1] if i + 1 < len(hs) else None
        complete = nxt is not None and close.index[-1] >= nxt
        end = nxt if complete else close.index[-1]
        w = close[(close.index >= h) & (close.index <= end)]
        base = close[close.index <= h].iloc[-1]
        peak_date = w.idxmax()
        after_peak = w[w.index >= peak_date]
        trough_date = after_peak.idxmin()

        def at(days):
            d = h + pd.Timedelta(days=days)
            s = close[close.index <= d]
            return s.iloc[-1] / base - 1 if d <= close.index[-1] and len(s) else np.nan

        rows.append({
            "Cycle": f"{h:%Y}", "Halving": h, "Price at halving": base, "Status": "Complete" if complete else "In progress",
            "Days elapsed": (end - h).days, "Peak": w.max(), "Peak date": peak_date,
            "Days to peak": (peak_date - h).days, "Halving to peak": w.max() / base - 1,
            "Peak to trough": after_peak.min() / w.max() - 1, "Trough date": trough_date,
            "+1 year": at(365), "+18 months": at(548), "+2 years": at(730),
        })
    return pd.DataFrame(rows)


def path_correlation(p: dict[str, pd.Series], current: str) -> pd.DataFrame:
    """Correlation of daily log changes between the current cycle and each earlier one, days 0 to now."""
    cur = p.get(current)
    if cur is None:
        return pd.DataFrame()
    cur = cur[cur.index >= 0]
    rows = []
    for name, s in p.items():
        if name == current:
            continue
        s = s[s.index >= 0]
        common = cur.index.intersection(s.index)
        if len(common) < 60:
            continue
        a, b = np.log(cur.loc[common]), np.log(s.loc[common])
        weekly = common[::7]
        r_level = float(np.corrcoef(a, b)[0, 1])
        r_change = float(np.corrcoef(a.loc[weekly].diff().dropna(), b.loc[weekly].diff().dropna())[0, 1])
        rows.append({"Compared with": name, "Days compared": int(common.max()), "Path correlation": r_level,
                     "Weekly-change correlation": r_change})
    return pd.DataFrame(rows)
