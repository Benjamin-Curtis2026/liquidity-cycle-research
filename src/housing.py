"""Texas home prices and the 30-year mortgage rate, about a quarter ahead.

The home-price forecast is deliberately simple: the past year's growth continues. It was chosen because
nothing more complicated beat it on data through 2005, and it is tested here every week against the
alternatives. The mortgage rate gets a likely range and no direction, because no direction rule tested
beat assuming the rate stays where it is.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .sectors import hac_pvalue

H = config.HOUSING_HORIZON
SIMPLE = {"same": "Past year's pace continues", "flat": "Prices stay flat from here", "average": "Long-run average growth"}
SPECS = {"fade": ["y"], "turn": ["y", "y2"], "rates": ["y", "y2", "dm"]}
FITTED = {f"{k}_{scope}": (cols, scope) for k, cols in SPECS.items() for scope in ("city", "pool")}
MIN_FIT = 32            # quarters of history before a single-city model is used
MIN_RANGE = 40          # past misses before a range is tested
RATE_RULES = {"none": "No change", "trend": "The last 3 months' move repeats", "fit_trend": "Fitted to the recent trend",
              "fit_spread": "Fitted to the gap over Treasury yields", "fit_catch": "Fitted to the latest Treasury move",
              "fit_all": "All three combined"}


def yearly(p: pd.Series) -> pd.Series:
    return p / p.shift(4) - 1


def label(growth: float) -> str:
    if growth >= config.HOUSING_FLAT:
        return "Rising"
    return "Falling" if growth <= -config.HOUSING_FLAT else "Flat"


def _ols(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.linalg.lstsq(np.column_stack([np.ones(len(X)), X]), y, rcond=None)[0]


def features(p: pd.Series, mort_q: pd.Series) -> pd.DataFrame:
    """What is known when quarter t's index is the latest: growth, growth six months earlier, mortgage rates."""
    y = yearly(p)
    # the quarter after t has already ended when the forecast is made, so its mortgage rate is known
    dm = (mort_q.shift(-1) - mort_q.shift(3)).reindex(p.index)
    return pd.DataFrame({"y": y, "y2": y.shift(2), "dm": dm, "g2": p / p.shift(H) - 1, "actual": y.shift(-H)})


def walk(prices: dict, mortgage: pd.Series) -> pd.DataFrame:
    """Every guess for yearly growth two quarters ahead, using only outcomes already published at the time."""
    mort_q = mortgage.groupby(mortgage.index.to_period("Q")).mean()
    F = {k: features(p.dropna(), mort_q) for k, p in prices.items()}
    fits = {}
    for cols in SPECS.values():
        for k, f in F.items():
            d = f[cols + ["actual"]].dropna()
            fits[(tuple(cols), k)] = (d.index.asi8, d[cols].to_numpy(), d["actual"].to_numpy())
        parts = [fits[(tuple(cols), k)] for k in F]
        fits[(tuple(cols), "pool")] = tuple(np.concatenate([p[i] for p in parts]) for i in range(3))
    start, rows = pd.Period(config.HOUSING_TEST_START, "Q"), []
    for k, f in F.items():
        for t in f.index[f.index >= start]:
            r = f.loc[t]
            if pd.isna(r["y"]):
                continue
            row = {"city": k, "t": t, "due": t + H, "actual": r["actual"], "same": r["y"], "flat": r["g2"],
                   "average": f["y"][:t].mean()}
            for name, (cols, scope) in FITTED.items():
                tt, X, y = fits[(tuple(cols), "pool" if scope == "pool" else k)]
                use, x = tt <= t.ordinal - H, r[cols].to_numpy(dtype=float)
                row[name] = np.nan if use.sum() < MIN_FIT or np.isnan(x).any() else float(np.r_[1, x] @ _ols(X[use], y[use]))
            rows.append(row)
    return pd.DataFrame(rows)


def misses(W: pd.DataFrame, lo: str | None = None, hi: str | None = None) -> pd.DataFrame:
    """Average size of the miss for each guess: by city, then averaged across cities."""
    cols = list(SIMPLE) + list(FITTED)
    d = W.dropna(subset=["actual"] + cols)
    if lo:
        d = d[d["due"] >= pd.Period(lo, "Q")]
    if hi:
        d = d[d["due"] < pd.Period(hi, "Q")]
    e = d[cols].sub(d["actual"], axis=0).abs().groupby(d["city"]).mean().T
    e["avg"] = e.mean(axis=1)
    return e


def versus(W: pd.DataFrame, other: str, lo: str | None = None) -> dict:
    """How often the forecast landed closer than another guess, and the p-value on the difference in misses."""
    d = W.dropna(subset=["actual"])
    if lo:
        d = d[d["due"] >= pd.Period(lo, "Q")]
    a, b = (d["same"] - d["actual"]).abs(), (d[other] - d["actual"]).abs()
    by_quarter = (a - b).groupby(d["t"]).mean()
    return {"n": len(d), "closer": float((a < b).mean()), "diff": float(by_quarter.mean()), "p": hac_pvalue(by_quarter, 4)}


def usual_miss(err: pd.Series, least: int = MIN_RANGE) -> float:
    """The size that 80% of past misses stayed within, in either direction."""
    e = err.dropna().abs()
    return float(np.quantile(e, config.HOUSING_RANGE)) if len(e) >= least else np.nan


def range_test(W: pd.DataFrame) -> pd.DataFrame:
    """Whether each past range, built only from earlier misses, held the outcome."""
    rows = []
    for k, d in W.groupby("city"):
        err = (d["actual"] - d["same"]).set_axis(pd.PeriodIndex(d["t"]))
        for t in err.dropna().index:
            m = usual_miss(err[err.index <= t - H])
            if not np.isnan(m):
                rows.append((k, t, abs(err[t]) <= m))
    return pd.DataFrame(rows, columns=["city", "t", "inside"])


def price_now(prices: dict, W: pd.DataFrame) -> pd.DataFrame:
    """The current forecast for each city."""
    rows = {}
    for k, p in prices.items():
        p = p.dropna()
        t, y = p.index[-1], yearly(p).iloc[-1]
        d = W[W["city"] == k]
        m = usual_miss(d["actual"] - d["same"])
        rows[k] = {"name": config.HOUSING_METROS[k][0], "t": t, "due": t + H, "now": y, "forecast": y, "lo": y - m, "hi": y + m,
                   "flat": p.iloc[-1] / p.iloc[-1 - H] - 1, "call": label(y)}
    return pd.DataFrame(rows).T


def rate_now(mortgage: pd.Series) -> dict:
    """The mortgage rate's likely range 13 weeks out, from the last ten years of 13-week moves."""
    m = mortgage.dropna()
    move = usual_miss(m.diff(13).dropna().iloc[-config.RATE_WINDOW:])
    return {"name": "30-year mortgage", "date": m.index[-1], "due": m.index[-1] + pd.Timedelta(weeks=13),
            "now": float(m.iloc[-1]), "lo": float(m.iloc[-1] - move), "hi": float(m.iloc[-1] + move)}


def rate_range_test(mortgage: pd.Series, start: str = "1985-01-01") -> pd.Series:
    """Whether each month's range held the rate 13 weeks later."""
    m = mortgage.dropna()
    d = m.diff(13)
    pos = pd.Series(np.arange(len(m)), index=m.index).groupby(m.index.to_period("M")).last()
    out = {}
    for month, i in pos[pos.index >= pd.Period(start, "M")].items():
        past = d.iloc[max(0, i + 1 - config.RATE_WINDOW):i + 1].dropna()
        if i + 13 < len(m) and len(past) >= 260:
            out[month] = abs(d.iloc[i + 13]) <= usual_miss(past)
    return pd.Series(out, dtype=bool)


def rate_rules(mortgage: pd.Series, treasury: pd.Series, start: str = "1985-01") -> pd.DataFrame:
    """Simple rules for the rate's change over the next three months, month by month."""
    m = mortgage.dropna()
    monthly = m.groupby(m.index.to_period("M")).last()
    dates = pd.Series(m.index, index=m.index).groupby(m.index.to_period("M")).last()
    ty = treasury.dropna().reindex(pd.DatetimeIndex(dates.values), method="ffill").set_axis(monthly.index)
    gap = monthly - ty
    r = pd.DataFrame({"trend": monthly.diff(3), "spread": gap - gap.rolling(120, min_periods=60).mean(),
                      "catch": ty.diff() - monthly.diff(), "actual": monthly.shift(-3) - monthly})
    specs = {"fit_trend": ["trend"], "fit_spread": ["spread"], "fit_catch": ["catch"], "fit_all": ["trend", "spread", "catch"]}
    ords, rows = r.index.asi8, {}
    for t in r.index[r.index >= pd.Period(start, "M")]:
        row = {"none": 0.0, "trend": r.at[t, "trend"], "actual": r.at[t, "actual"]}
        for name, cols in specs.items():
            tr = r[ords <= t.ordinal - 3][cols + ["actual"]].dropna()
            row[name] = float(np.r_[1, r.loc[t, cols]] @ _ols(tr[cols].to_numpy(), tr["actual"].to_numpy())) if len(tr) >= 60 else np.nan
        rows[t] = row
    return pd.DataFrame(rows).T.astype(float)


def rate_misses(R: pd.DataFrame, lo: str | None = None, hi: str | None = None) -> pd.DataFrame:
    d = R.loc[lo:hi].dropna()
    cols = list(RATE_RULES)
    return pd.DataFrame({"miss": d[cols].sub(d["actual"], axis=0).abs().mean(),
                         "right": [np.nan if c == "none" else float((np.sign(d[c]) == np.sign(d["actual"])).mean()) for c in cols]})


def run(inputs: dict) -> dict:
    prices, mort = inputs["prices"], inputs["mortgage"]
    W = walk(prices, mort)
    return {"walk": W, "now": price_now(prices, W), "rate": rate_now(mort), "early": misses(W, hi=config.HOUSING_SPLIT),
            "late": misses(W, lo=config.HOUSING_SPLIT), "vs_flat": versus(W, "flat"), "vs_flat_late": versus(W, "flat", config.HOUSING_SPLIT),
            "vs_average": versus(W, "average"), "held": range_test(W), "rate_held": rate_range_test(mort),
            "rate_rules": rate_rules(mort, inputs["treasury"])}


# ---------------------------------------------------------------------------
# Ledger: forecasts lock once a quarter and are graded when the official number is published
# ---------------------------------------------------------------------------
BOOK_PRICE, BOOK_RATE = "housing-price", "housing-rate"


def ledger_rows(res: dict, when: pd.Timestamp) -> list[dict]:
    """This quarter's forecasts, or nothing if the latest index is not the one expected at a quarter's start."""
    now, r, rows = res["now"], res["rate"], []
    for k, c in now.iterrows():
        if c["due"] != when.to_period("Q") or pd.isna(c["lo"]):
            continue
        rows.append({"book": BOOK_PRICE, "issued": f"{when:%Y-%m-%d}", "data_date": f"{c['t'].end_time:%Y-%m-%d}", "target": k,
                     "name": c["name"], "call": c["call"], "score": f"{c['forecast']:.4f}", "horizon_weeks": "26",
                     "due": f"{c['due'].end_time:%Y-%m-%d}", "benchmark": f"flat={c['flat']:.4f}",
                     "detail": f"range={c['lo']:.4f},{c['hi']:.4f}"})
    if rows and (when - r["date"]).days <= 21:
        rows.append({"book": BOOK_RATE, "issued": f"{when:%Y-%m-%d}", "data_date": f"{r['date']:%Y-%m-%d}", "target": "MORT30",
                     "name": r["name"], "call": "Range", "score": f"{r['now']:.2f}", "horizon_weeks": "13",
                     "due": f"{r['due']:%Y-%m-%d}", "benchmark": f"same={r['now']:.2f}", "detail": f"range={r['lo']:.2f},{r['hi']:.2f}"})
    return rows


def read_range(detail: str) -> tuple[float, float]:
    lo, _, hi = detail.partition("=")[2].partition(",")
    return float(lo), float(hi)


def grade(df: pd.DataFrame, inputs: dict, when: pd.Timestamp) -> pd.DataFrame:
    """Fill outcomes once the official figure for the due date exists. Graded rows never change."""
    if df.empty:
        return df
    df = df.copy()
    mort = inputs["mortgage"].dropna()
    for i, r in df.iterrows():
        if r["graded"] or r["book"] not in (BOOK_PRICE, BOOK_RATE):
            continue
        guess, due = float(r["benchmark"].partition("=")[2]), pd.Timestamp(r["due"])
        lo, hi = read_range(r["detail"])
        if r["book"] == BOOK_PRICE:
            y = yearly(inputs["prices"].get(r["target"], pd.Series(dtype=float)).dropna())
            q = due.to_period("Q")
            if q not in y.index or pd.isna(y[q]):
                continue
            actual, d = float(y[q]), 4
            closer = abs(guess - actual) - abs(float(r["score"]) - actual)
            result = ("Closer" if closer > 0 else "Farther") + (", in range" if lo <= actual <= hi else ", out of range")
            excess = f"{closer:.4f}"
        else:
            near = mort[(mort.index >= due - pd.Timedelta(days=3)) & (mort.index <= due + pd.Timedelta(days=7))]
            if near.empty:
                continue
            actual, d = float(near.iloc[0]), 2
            result, excess = ("In range" if lo <= actual <= hi else "Out of range"), f"{actual - guess:.2f}"
        df.loc[i, ["graded", "ret", "bench_ret", "excess", "result"]] = [f"{when:%Y-%m-%d}", f"{actual:.{d}f}", f"{guess:.{d}f}", excess, result]
    return df


def record(df: pd.DataFrame) -> dict:
    g = df[df["book"].isin([BOOK_PRICE, BOOK_RATE]) & (df["graded"] != "")] if not df.empty else df
    if g.empty:
        return {"n": 0, "prices": 0, "closer": 0, "inside": 0}
    p = g[g["book"] == BOOK_PRICE]
    return {"n": len(g), "prices": len(p), "closer": int(p["result"].str.startswith("Closer").sum()),
            "inside": int(g["result"].str.lower().str.contains("in range").sum())}
