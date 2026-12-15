"""Digital gold or tech stock: Bitcoin's sensitivity to the Nasdaq-100, gold, the dollar, and real yields."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as st

from .technicals import to_weekly

FACTORS = {"nasdaq": "Nasdaq-100", "gold": "Gold", "dollar": "U.S. dollar", "real_yield": "10-year real yield"}


def factor_data(prices: dict, fred: dict) -> pd.DataFrame | None:
    need = ("BTC-USD", "QQQ", "GLD")
    if any(t not in prices for t in need) or "DTWEXBGS" not in fred or "DFII10" not in fred:
        return None

    def lr(t):
        c = to_weekly(prices[t], "W-FRI")["Close"]
        return np.log(c).diff()

    dollar = fred["DTWEXBGS"].resample("W-FRI").last()
    real = fred["DFII10"].resample("W-FRI").last()
    df = pd.DataFrame({"btc": lr("BTC-USD"), "nasdaq": lr("QQQ"), "gold": lr("GLD"),
                       "dollar": np.log(dollar).diff(), "real_yield": real.diff()}).dropna()
    return df


def ols(y: np.ndarray, X: np.ndarray) -> dict:
    """OLS with an intercept. Returns coefficients, standard errors, t-stats, and R-squared."""
    n = len(y)
    Xc = np.column_stack([np.ones(n), X])
    beta, *_ = np.linalg.lstsq(Xc, y, rcond=None)
    resid = y - Xc @ beta
    k = Xc.shape[1]
    s2 = resid @ resid / (n - k)
    cov = s2 * np.linalg.pinv(Xc.T @ Xc)
    se = np.sqrt(np.diag(cov))
    r2 = 1 - (resid @ resid) / ((y - y.mean()) @ (y - y.mean()))
    return {"beta": beta[1:], "se": se[1:], "t": beta[1:] / se[1:], "r2": r2, "n": n,
            "p": 2 * (1 - st.t.cdf(np.abs(beta[1:] / se[1:]), n - k))}


def regression_table(df: pd.DataFrame) -> pd.DataFrame:
    """Full sample and two halves, standardized betas so factors are comparable."""
    cols = list(FACTORS)
    z = (df - df.mean()) / df.std()
    mid = len(df) // 2
    periods = {f"{df.index[0]:%Y}–{df.index[-1]:%Y}": slice(None),
               f"{df.index[0]:%Y}–{df.index[mid - 1]:%Y}": slice(0, mid),
               f"{df.index[mid]:%Y}–{df.index[-1]:%Y}": slice(mid, None)}
    rows = []
    for label, sl in periods.items():
        sub = z.iloc[sl]
        res = ols(sub["btc"].to_numpy(), sub[cols].to_numpy())
        row = {"Period": label, "Weeks": res["n"], "R²": res["r2"]}
        for i, c in enumerate(cols):
            row[FACTORS[c]] = res["beta"][i]
            row[FACTORS[c] + " t"] = res["t"][i]
        rows.append(row)
    return pd.DataFrame(rows)


def rolling_betas(df: pd.DataFrame, window: int = 52) -> pd.DataFrame:
    cols = list(FACTORS)
    out = []
    for end in range(window, len(df) + 1):
        sub = df.iloc[end - window:end]
        z = (sub - sub.mean()) / sub.std()
        res = ols(z["btc"].to_numpy(), z[cols].to_numpy())
        out.append([df.index[end - 1], *res["beta"], res["r2"]])
    return pd.DataFrame(out, columns=["date", *cols, "r2"]).set_index("date")


def rolling_corr(df: pd.DataFrame, window: int = 26) -> pd.DataFrame:
    return pd.DataFrame({c: df["btc"].rolling(window).corr(df[c]) for c in ("nasdaq", "gold")}).dropna()
