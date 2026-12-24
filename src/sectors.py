"""Sector calls: a factor model and a historical-analog view of the 11 S&P 500 sectors.

Both methods rank the Select Sector SPDR funds every week. On the first scheduled build of
each month the ranking is locked into history/forecasts.csv and graded against SPY 13 weeks
later (see forecasts.py). Every input is restricted to data available on the call date.

Model: equal parts relative momentum and macro fit. Macro fit multiplies each sector's
estimated sensitivity to 13-week changes in the 10-year yield, the Baa credit spread, oil, and
Fed net liquidity (a regression on data available at the time) by the current 13-week changes,
so it assumes recent macro trends persist.

History: describe each month by nine economic and market readings, find the ten most similar
months since 1955 (skipping the last two years, at least six months apart), and average what
each sector did over the next three months. Kenneth French's industry returns stand in for the
sectors before the funds existed.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from . import config
from .liquidity import net_liquidity

BENCH = config.SECTOR_BENCH
TIERS = ("Overweight", "Neutral", "Underweight")
DRIVERS = {"rates": "10-year yield", "credit": "Credit spread", "oil": "Oil price", "liquidity": "Fed net liquidity"}
DRIVER_UNITS = {"rates": "pp", "credit": "pp", "oil": "pct", "liquidity": "pct"}
FEATURES = {
    "ff_6m": ("Fed funds rate, 6-month change", "pp"),
    "y10_6m": ("10-year yield, 6-month change", "pp"),
    "curve": ("Yield curve, 10-year minus 3-month", "pp"),
    "credit": ("Credit spread, Baa minus 10-year", "pp"),
    "infl": ("CPI inflation, year over year", "pct"),
    "unemp_12m": ("Unemployment rate, 12-month change", "pp"),
    "oil_12m": ("Oil price, 12-month change", "pct"),
    "trend": ("Stocks vs their 10-month average", "pct"),
    "vol": ("Stock volatility, trailing 12 months", "pct"),
}


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------
def weekly_closes(prices: dict[str, pd.DataFrame], today: pd.Timestamp | None = None) -> pd.DataFrame:
    """Friday closes (adjusted, so returns include dividends) for complete weeks only.

    A week counts once its Friday has passed and prices run through that Friday, or through
    Thursday when Friday was a market holiday.
    """
    today = today or pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    cols = {}
    for t in list(config.SECTORS) + [BENCH]:
        df = prices.get(t)
        if df is None or df.empty:
            continue
        close = df["Close"].dropna()
        w = close.resample("W-FRI").last()
        cols[t] = w[(w.index < today) & (w.index <= close.index.max() + pd.Timedelta(days=1))]
    if BENCH not in cols:
        raise ValueError("benchmark prices unavailable")
    W = pd.DataFrame(cols).sort_index()
    return W[W[BENCH].notna()]


def weekly_drivers(fred: dict[str, pd.Series], h: int = config.SECTOR_HORIZON) -> pd.DataFrame:
    """13-week changes in rates, credit, oil, and net liquidity, dated to the Friday they are known."""
    def wk(sid):
        return fred[sid].dropna().resample("W-FRI").last().ffill(limit=2)

    liq = net_liquidity(fred, start="1990-01-01")["net_liquidity"].resample("W-FRI").last().ffill(limit=2)
    return pd.DataFrame({
        "rates": wk("DGS10").diff(h),
        "credit": wk("BAA10Y").diff(h),
        "oil": np.log(wk("DCOILWTICO").clip(lower=1.0)).diff(h),
        "liquidity": np.log(liq).diff(h),
    })


def monthly_returns(W: pd.DataFrame) -> pd.DataFrame:
    """Calendar-month returns of the funds from weekly closes (complete months only)."""
    m = W.groupby(W.index.to_period("M")).last()
    last = W.index[-1]
    if last.to_period("M") == m.index[-1] and (last + pd.offsets.Week(1)).month == last.month:
        m = m.iloc[:-1]
    return m.pct_change(fill_method=None)


def history_panel(french: dict[str, pd.DataFrame], W: pd.DataFrame):
    """Monthly sector returns, the market return they are compared with, and the source used."""
    ind, fac = french.get(config.FRENCH_INDUSTRIES), french.get(config.FRENCH_FACTORS)
    etf = monthly_returns(W)
    if ind is not None and fac is not None and len(ind) > 600:
        panel = pd.DataFrame({s: ind[c].mean(axis=1) for s, c in config.FRENCH_MAP.items()
                              if all(x in ind.columns for x in c)})
        mkt = (fac["Mkt-RF"] + fac["RF"]).rename("market")
        source = "french"
    else:
        panel = etf[[s for s in config.SECTORS if s in etf.columns]]
        mkt = etf[BENCH].rename("market")
        source = "etf"
    # The market series used for the trend and volatility readings continues past the end of the
    # French file with SPY, so the current month can be described.
    tail = etf[BENCH][etf.index > mkt.dropna().index[-1]]
    mkt_feat = pd.concat([mkt.dropna(), tail]).rename("market")
    return panel, mkt, mkt_feat, source


def monthly_state(fred: dict[str, pd.Series], mkt: pd.Series) -> pd.DataFrame:
    """Nine readings that describe each month. CPI and unemployment lag one month, as published."""
    def m(sid):
        s = fred[sid].dropna()
        return s.groupby(s.index.to_period("M")).last()

    parts = {k: m(k) for k in ("FEDFUNDS", "GS10", "TB3MS", "BAA", "CPIAUCSL", "UNRATE", "WTISPLC")}
    idx = pd.period_range(min(s.index.min() for s in parts.values()), max(s.index.max() for s in parts.values()), freq="M")
    if "DCOILWTICO" in fred:    # continue the monthly oil series with daily prices if it lags
        parts["WTISPLC"] = parts["WTISPLC"].combine_first(m("DCOILWTICO")[lambda s: s.index > parts["WTISPLC"].index[-1]])
        parts["WTISPLC"] = parts["WTISPLC"][parts["WTISPLC"].index <= idx[-1]]
    p = {k: v.reindex(idx).ffill(limit=2) for k, v in parts.items()}
    r = mkt.reindex(idx)
    level = (1 + r.fillna(0)).cumprod().where(r.notna())
    X = pd.DataFrame({
        "ff_6m": p["FEDFUNDS"] - p["FEDFUNDS"].shift(6),
        "y10_6m": p["GS10"] - p["GS10"].shift(6),
        "curve": p["GS10"] - p["TB3MS"],
        "credit": p["BAA"] - p["GS10"],
        "infl": p["CPIAUCSL"].shift(1).pct_change(12, fill_method=None),
        "unemp_12m": p["UNRATE"].shift(1) - p["UNRATE"].shift(13),
        "oil_12m": np.log(p["WTISPLC"].clip(lower=0.5)).diff(12),
        "trend": level / level.rolling(10).mean() - 1,
        "vol": r.rolling(12).std() * np.sqrt(12),
    }, index=idx)
    return X


def forward_excess(panel: pd.DataFrame, mkt: pd.Series, months: int = config.ANALOG_HORIZON):
    """Sector return minus market return over the `months` after each month (both compounded)."""
    def fwd(r):
        return np.exp(np.log1p(r).rolling(months).sum().shift(-months)) - 1
    m_fwd = fwd(mkt.reindex(panel.index))
    return panel.apply(fwd).sub(m_fwd, axis=0), m_fwd


# ---------------------------------------------------------------------------
# Ranking helpers
# ---------------------------------------------------------------------------
def zscore(s: pd.Series) -> pd.Series:
    v = s.dropna()
    if len(v) < 2 or v.std(ddof=0) == 0:
        return s * 0
    return (s - v.mean()) / v.std(ddof=0)


def assign_tiers(score: pd.Series, n: int = config.SECTOR_TOP_N) -> pd.Series:
    v = score.dropna().sort_values(ascending=False)
    out = pd.Series(pd.NA, index=score.index, dtype="object")
    if len(v) < 2 * n + 1:
        return out
    out[v.index] = "Neutral"
    out[v.index[:n]] = "Overweight"
    out[v.index[-n:]] = "Underweight"
    return out


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------
class SectorModel:
    def __init__(self, W: pd.DataFrame, D: pd.DataFrame, h: int = config.SECTOR_HORIZON):
        self.W, self.h = W, h
        self.sectors = [c for c in W.columns if c != BENCH]
        b = W[BENCH]
        S = W[self.sectors]
        self.D = D.reindex(W.index)
        self.rel = (S / S.shift(h)).sub(b / b.shift(h), axis=0)
        L, K = config.MODEL_MOMENTUM
        self.mom = (S.shift(K) / S.shift(L)).sub(b.shift(K) / b.shift(L), axis=0)
        self.fwd = (S.shift(-h) / S).sub(b.shift(-h) / b, axis=0)    # outcomes, used only to grade backtests

    def scores(self, t: pd.Timestamp) -> pd.DataFrame:
        """Model ranking on Friday t from data dated t or earlier."""
        i = self.W.index.get_loc(t)
        d_now = self.D.iloc[i]
        cols = list(DRIVERS)
        rows = []
        for s in self.sectors:
            mom = self.mom[s].iloc[i]
            if pd.isna(mom) or pd.isna(self.W[s].iloc[i]):
                continue
            row = {"ticker": s, "momentum": mom, "macro": np.nan}
            train = pd.concat([self.rel[s].iloc[: i + 1], self.D[cols].iloc[: i + 1]], axis=1).dropna()
            if len(train) >= config.MODEL_MIN_TRAIN and d_now.notna().all():
                X = np.column_stack([np.ones(len(train)), train[cols].to_numpy()])
                beta = np.linalg.lstsq(X, train[s].to_numpy(), rcond=None)[0]
                row["macro"] = float(d_now[cols].to_numpy() @ beta[1:])
                sd = train[cols].std(ddof=0).to_numpy()
                for j, c in enumerate(cols):
                    row[f"beta_{c}"] = beta[1 + j] * sd[j]   # relative return per one-s.d. 13-week move
            rows.append(row)
        df = pd.DataFrame(rows).set_index("ticker") if rows else pd.DataFrame()
        if df.empty:
            return df
        df["z_mom"] = zscore(df["momentum"])
        df["z_macro"] = zscore(df["macro"])
        df["score"] = df[["z_mom", "z_macro"]].mean(axis=1)
        df["tier"] = assign_tiers(df["score"])
        df["name"] = [config.SECTORS.get(t, t) for t in df.index]
        return df.sort_values("score", ascending=False)


# ---------------------------------------------------------------------------
# History (analogs)
# ---------------------------------------------------------------------------
def find_analogs(X: pd.DataFrame, at: pd.Period, valid: pd.Index, k: int = config.ANALOG_K,
                 spacing: int = config.ANALOG_SPACING, exclude: int = config.ANALOG_EXCLUDE):
    """The k months most like `at`, scored on z-scores that use only data through `at`.

    Candidates must be at least `exclude` months before `at`, have forward returns (`valid`),
    and sit at least `spacing` months from any match already chosen.
    """
    hist = X.loc[:at].dropna()
    if at not in hist.index:
        return pd.DataFrame()
    sd = hist.std(ddof=0).replace(0, np.nan)
    Z = (hist - hist.mean()) / sd
    z0 = Z.loc[at]
    cand = Z[(Z.index.map(lambda p: p.ordinal) <= at.ordinal - exclude) & Z.index.isin(valid)]
    if cand.empty:
        return pd.DataFrame()
    dist = np.sqrt(((cand - z0) ** 2).sum(axis=1)).sort_values()
    picks = []
    for m, dv in dist.items():
        if all(abs(m.ordinal - p.ordinal) >= spacing for p, _ in picks):
            picks.append((m, dv))
            if len(picks) == k:
                break
    out = pd.DataFrame(picks, columns=["month", "distance"]).set_index("month")
    out["closeness"] = [float((dist > dv).mean()) for dv in out["distance"]]
    return out


def analog_forecast(analogs: pd.DataFrame, fwd: pd.DataFrame, min_n: int = 5) -> pd.DataFrame:
    if analogs.empty:
        return pd.DataFrame()
    f = fwd.reindex(analogs.index)
    df = pd.DataFrame({"mean": f.mean(), "beat": (f > 0).sum(), "n": f.notna().sum()})
    df.loc[df["n"] < min_n, "mean"] = np.nan
    df["tier"] = assign_tiers(df["mean"])
    # A top-three sector that still lagged the market on average is not a reason to expect it to beat the market
    df.loc[((df["tier"] == "Overweight") & (df["mean"] <= 0)) | ((df["tier"] == "Underweight") & (df["mean"] >= 0)), "tier"] = "Neutral"
    df["name"] = [config.SECTORS.get(t, t) for t in df.index]
    return df.sort_values("mean", ascending=False)


def latest_state_month(X: pd.DataFrame, t: pd.Timestamp) -> pd.Period | None:
    """Most recent complete month before the call date with every reading available.

    Returns None when the readings are more than three months old, so stale data never makes a call.
    """
    prev = t.to_period("M") - 1
    ok = X.dropna()
    ok = ok[ok.index <= prev]
    return ok.index[-1] if len(ok) and prev.ordinal - ok.index[-1].ordinal <= 2 else None


# ---------------------------------------------------------------------------
# Backtests
# ---------------------------------------------------------------------------
def call_dates(W: pd.DataFrame, start: str, h: int = config.SECTOR_HORIZON) -> list[pd.Timestamp]:
    """First Friday close of each month with a full horizon of outcomes after it."""
    idx = W.index[W.index >= pd.Timestamp(start)]
    if len(W.index) <= h:
        return []
    last_ok = W.index[-h - 1]
    firsts = idx.to_series().groupby(idx.to_period("M")).first()
    return [d for d in firsts if d <= last_ok]


def hac_pvalue(x: pd.Series, lag: int = 3) -> float:
    """Two-sided p-value that the mean is zero, with Newey-West errors for overlapping outcomes.

    Calls are monthly but each is held 13 weeks, so neighboring months share returns.
    """
    v = np.asarray(x, dtype=float)
    v = v[~np.isnan(v)]
    n = len(v)
    if n < 24:
        return np.nan
    e = v - v.mean()
    s2 = e @ e / n
    for k in range(1, lag + 1):
        s2 += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    if s2 <= 0:
        return np.nan
    return float(2 * stats.t.sf(abs(v.mean() / np.sqrt(s2 / n)), n - 1))


def random_hit_range(g: pd.DataFrame, draws: int = 2000, seed: int = 0) -> tuple[float, float]:
    """The range that holds 95% of hit rates when the same number of calls is dealt to random sectors each month."""
    rng = np.random.default_rng(seed)
    wins, total = np.zeros(draws), 0
    for _, x in g.groupby("date"):
        k1, k2 = int((x["tier"] == "Overweight").sum()), int((x["tier"] == "Underweight").sum())
        if not k1 + k2:
            continue
        ex = x["excess"].to_numpy()
        order = np.argsort(rng.random((draws, len(ex))), axis=1)
        wins += (ex[order[:, :k1]] > 0).sum(axis=1) + (ex[order[:, k1:k1 + k2]] < 0).sum(axis=1)
        total += k1 + k2
    if not total:
        return np.nan, np.nan
    lo, hi = np.quantile(wins / total, [0.025, 0.975])
    return float(lo), float(hi)


def rank_score(g: pd.DataFrame) -> float:
    """Average monthly rank correlation between the scores and what the sectors then did.

    0 is no skill and 1 is a perfect ranking. It uses every sector, not just the six called, and does
    not depend on the benchmark, so it is a stricter check than the share of calls that were right.
    """
    x = g.dropna(subset=["score", "excess"]) if "score" in g else g.iloc[0:0]
    ics = [d["score"].rank().corr(d["excess"].rank()) for _, d in x.groupby("date") if len(d) >= 7]
    return float(np.nanmean(ics)) if ics else np.nan


def call_stats(calls: pd.DataFrame, both: pd.DataFrame | None = None) -> dict:
    """Hit rate, what random picks would score, and the average edge per call.

    The edge is the sector's return minus the S&P 500's on Overweight calls and the reverse on
    Underweight calls, averaged within each month and then across months. With `both`, only calls
    where the two methods agree are counted.
    """
    g = calls.dropna(subset=["excess", "tier"])
    if both is not None:
        if both.empty or g.empty:
            return {}
        j = g.merge(both[["date", "ticker", "tier"]], on=["date", "ticker"], suffixes=("", "_b")).dropna(subset=["tier_b"])
        g = j.assign(tier=j["tier"].where(j["tier"] == j["tier_b"], "Neutral"))
    c = g[g["tier"].isin(["Overweight", "Underweight"])]
    if c.empty:
        return {}
    signed = c["excess"].where(c["tier"] == "Overweight", -c["excess"])
    monthly = signed.groupby(c["date"]).mean().sort_index()
    wins = int((signed > 0).sum())
    lo, hi = random_hit_range(g)
    return {"dates": int(monthly.size), "calls": len(c), "wins": wins, "losses": len(c) - wins, "hit": wins / len(c),
            "rand_lo": lo, "rand_hi": hi, "edge": float(monthly.mean()), "p": hac_pvalue(monthly),
            "rank": rank_score(g) if both is None else np.nan,
            "first": c["date"].min(), "last": c["date"].max()}


def backtest_result(st: dict) -> str:
    """Plain-language result: an edge has to be statistically distinguishable from zero to count."""
    if not st or np.isnan(st["p"]):
        return "Not enough data"
    if st["p"] < 0.05:
        return "Beats random picks" if st["edge"] > 0 else "Worse than random picks"
    return "No clear edge"


def cohort_curve(calls: pd.DataFrame, W: pd.DataFrame, h: int = config.SECTOR_HORIZON) -> pd.Series:
    """Growth of 100 in Overweight minus Underweight, each monthly cohort held 13 weeks and the
    open cohorts weighted equally (about a third of the book each)."""
    r = W.pct_change(fill_method=None)
    total = pd.Series(0.0, index=W.index)
    count = pd.Series(0, index=W.index)
    for d, grp in calls.dropna(subset=["tier"]).groupby("date"):
        ow = [t for t in grp.loc[grp["tier"] == "Overweight", "ticker"] if t in r]
        uw = [t for t in grp.loc[grp["tier"] == "Underweight", "ticker"] if t in r]
        if not ow or not uw:
            continue
        i = W.index.get_loc(d)
        win = W.index[i + 1: i + 1 + h]
        ls = (r.loc[win, ow].mean(axis=1) - r.loc[win, uw].mean(axis=1)).fillna(0)
        total[win] += ls
        count[win] += 1
    port = (total / count.replace(0, np.nan)).dropna()
    if port.empty:
        return port
    curve = 100 * (1 + port).cumprod()
    start = port.index[0] - pd.Timedelta(days=7)
    return pd.concat([pd.Series([100.0], index=[start]), curve])


# ---------------------------------------------------------------------------
# Everything at once
# ---------------------------------------------------------------------------
def run(inputs: dict) -> dict:
    W = weekly_closes(inputs["prices"])
    D = weekly_drivers(inputs["fred"])
    model = SectorModel(W, D)
    t = W.index[-1]
    out = {"W": W, "D": D, "t": t, "model_now": model.scores(t), "drivers_now": D.reindex(W.index).iloc[-1]}

    panel, mkt, mkt_feat, source = history_panel(inputs.get("french", {}), W)
    fwd_m, mkt_fwd = forward_excess(panel, mkt)
    X = monthly_state(inputs["fred"], mkt_feat)
    valid = fwd_m.dropna(how="all").index.intersection(mkt_fwd.dropna().index)
    at = latest_state_month(X, t)
    analogs = find_analogs(X, at, valid) if at is not None else pd.DataFrame()
    out.update({"source": source, "X": X, "at": at, "analogs": analogs, "fwd_m": fwd_m, "mkt_fwd": mkt_fwd,
                "panel": panel, "history_now": analog_forecast(analogs, fwd_m)})

    # Backtests on the funds (2006 on): both methods, graded on 13-week fund returns
    dates = call_dates(W, config.SECTOR_BACKTEST_START)
    rows_m, rows_h = [], []
    for d in dates:
        sc = model.scores(d)
        for tk, r in sc.iterrows():
            rows_m.append({"date": d, "ticker": tk, "tier": r["tier"], "score": r["score"], "excess": model.fwd.at[d, tk]})
        a_at = latest_state_month(X, d)
        if a_at is None:
            continue
        fc = analog_forecast(find_analogs(X, a_at, valid), fwd_m)
        for tk, r in fc.iterrows():
            if tk in model.fwd.columns:
                rows_h.append({"date": d, "ticker": tk, "tier": r["tier"], "score": r["mean"], "excess": model.fwd.at[d, tk]})
    bt_model, bt_hist = pd.DataFrame(rows_m), pd.DataFrame(rows_h)

    # Long-run test of the History method on the industry data itself (1975 on)
    rows_l = []
    if source == "french":
        last = fwd_m.dropna(how="all").index.max()
        for c in pd.period_range(config.ANALOG_LONG_BACKTEST_START, last, freq="M"):
            fc = analog_forecast(find_analogs(X, c, valid), fwd_m)
            for tk, r in fc.iterrows():
                rows_l.append({"date": c.to_timestamp(how="end").normalize(), "ticker": tk, "tier": r["tier"],
                               "score": r["mean"], "excess": fwd_m.at[c, tk]})
    bt_long = pd.DataFrame(rows_l)

    out.update({
        "bt_model": bt_model, "bt_hist": bt_hist, "bt_long": bt_long,
        "st_model": call_stats(bt_model) if len(bt_model) else {},
        "st_hist": call_stats(bt_hist) if len(bt_hist) else {},
        "st_long": call_stats(bt_long) if len(bt_long) else {},
        "st_both": call_stats(bt_model, bt_hist) if len(bt_model) and len(bt_hist) else {},
        "curve_model": cohort_curve(bt_model, W) if len(bt_model) else pd.Series(dtype=float),
        "curve_hist": cohort_curve(bt_hist, W) if len(bt_hist) else pd.Series(dtype=float),
    })
    return out
