"""Data access: FRED and Yahoo Finance via yfinance, with a local CSV cache.

FRED is read through its official API when a FRED_API_KEY environment variable is set
(the GitHub Actions build supplies it from a repository secret). FRED's website
download endpoint tends to stall requests from cloud servers, so it is only a fallback
for local runs without a key.

If a download fails, the last cached copy is used, so a weekly rebuild degrades
gracefully instead of failing outright.
"""
from __future__ import annotations

import io
import logging
import zipfile
import os
import re
import time
from pathlib import Path

import pandas as pd
import requests

from . import config

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
FRED_API = "https://api.stlouisfed.org/fred/series/observations"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; liquidity-cycle-research/1.0)"}
BROWSER_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/128.0 Safari/537.36"),
    "Accept": "text/csv,text/plain,*/*",
}
OHLCV = ["Open", "High", "Low", "Close", "Volume"]


def _cache_path(kind: str, key: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", key)
    return DATA_DIR / kind / f"{safe}.csv"


def _http_get(url: str, params: dict | None = None, headers: dict | None = None,
              retries: int = 3, timeout: int = 20) -> requests.Response:
    """GET with retries. Error messages omit the query string so an API key never reaches the log."""
    last_err = None
    for attempt in range(retries):
        try:
            resp = requests.get(url, params=params, headers=headers or HEADERS, timeout=timeout)
            resp.raise_for_status()
            return resp
        except requests.RequestException as err:
            status = getattr(getattr(err, "response", None), "status_code", None)
            last_err = f"{type(err).__name__}" + (f" (HTTP {status})" if status else "")
            if status in (400, 401, 403, 404):
                break
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"GET {url} failed: {last_err}")


# ---------------------------------------------------------------------------
# FRED
# ---------------------------------------------------------------------------
def _fred_api(series_id: str, key: str, start: str = "2000-01-01") -> pd.Series:
    params = {"series_id": series_id, "api_key": key, "file_type": "json",
              "observation_start": min(start, "2000-01-01")}
    obs = _http_get(FRED_API, params=params).json()["observations"]
    dates = pd.to_datetime([o["date"] for o in obs])
    values = pd.to_numeric(pd.Series([o["value"] for o in obs]), errors="coerce")
    return pd.Series(values.to_numpy(), index=pd.DatetimeIndex(dates), name=series_id)


def _fred_csv(series_id: str) -> pd.Series:
    text = _http_get(FRED_CSV.format(sid=series_id), headers=BROWSER_HEADERS, retries=2, timeout=15).text
    raw = pd.read_csv(io.StringIO(text))
    dates = pd.to_datetime(raw.iloc[:, 0])
    values = pd.to_numeric(raw.iloc[:, 1], errors="coerce")
    return pd.Series(values.to_numpy(), index=pd.DatetimeIndex(dates), name=series_id)


def fred_series(series_id: str, start: str = config.START_DATE) -> pd.Series:
    """Download one FRED series as a float Series indexed by date."""
    cache = _cache_path("fred", series_id)
    key = os.environ.get("FRED_API_KEY", "").strip()
    try:
        s = (_fred_api(series_id, key, start) if key else _fred_csv(series_id)).dropna()
        if s.empty:
            raise ValueError("empty series")
        cache.parent.mkdir(parents=True, exist_ok=True)
        s.to_csv(cache, header=True)
        log.info("FRED %-9s %5d observations (%s)", series_id, len(s), "API" if key else "CSV")
    except Exception as err:  # noqa: BLE001 - any failure falls back to cache
        if not cache.exists():
            raise
        log.warning("FRED %s download failed (%s); using cached copy", series_id, err)
        s = pd.read_csv(cache, index_col=0, parse_dates=True).iloc[:, 0].astype(float)
        s.name = series_id
    s.index.name = "date"
    return s[s.index >= pd.Timestamp(start)]


def load_fred(series_ids) -> dict[str, pd.Series]:
    out = {}
    for sid in series_ids:
        try:
            out[sid] = fred_series(sid, config.SERIES_START.get(sid, config.START_DATE))
        except Exception as err:  # noqa: BLE001
            log.error("FRED %s unavailable: %s", sid, err)
    return out


# ---------------------------------------------------------------------------
# Prices
# ---------------------------------------------------------------------------
def _yahoo_daily(ticker: str, start: str) -> pd.DataFrame:
    import yfinance as yf

    df = yf.Ticker(ticker).history(start=start, auto_adjust=True, actions=False)
    if df is None or df.empty:
        raise ValueError(f"no data returned for {ticker}")
    idx = pd.DatetimeIndex(df.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    df.index = idx.normalize()
    df = df[[c for c in OHLCV if c in df.columns]].astype(float)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df.index.name = "date"
    return df


def daily_prices(ticker: str, start: str = config.START_DATE) -> pd.DataFrame:
    """Daily split- and dividend-adjusted OHLCV for one ticker."""
    key = ticker if start == config.START_DATE else f"{ticker}__{start}"
    cache = _cache_path("prices", key)
    try:
        df = _yahoo_daily(ticker, start)
        cache.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(cache)
        log.info("Prices %-8s %5d days", ticker, len(df))
        return df
    except Exception as err:  # noqa: BLE001
        log.warning("Yahoo Finance %s failed (%s)", ticker, err)
    if cache.exists():
        log.warning("Using cached prices for %s", ticker)
        return pd.read_csv(cache, index_col=0, parse_dates=True).astype(float)
    sid = config.FRED_PRICE_FALLBACK.get(ticker)
    if sid:
        log.warning("Using FRED %s as the price source for %s", sid, ticker)
        close = fred_series(sid, start)
        return pd.DataFrame({"Open": close, "High": close, "Low": close, "Close": close})
    raise RuntimeError(f"no price source available for {ticker}")


def load_prices(tickers) -> dict[str, pd.DataFrame]:
    out = {}
    for t in tickers:
        try:
            out[t] = daily_prices(t)
        except Exception as err:  # noqa: BLE001
            log.error("Skipping %s: %s", t, err)
        time.sleep(0.25)
    return out


def load_long_history() -> dict[str, pd.DataFrame]:
    """Longer daily histories for the seasonality study."""
    out = {}
    for t, start in config.LONG_HISTORY.items():
        try:
            out[t] = daily_prices(t, start)
        except Exception as err:  # noqa: BLE001
            log.error("Skipping long history for %s: %s", t, err)
    return out


# ---------------------------------------------------------------------------
# Kenneth French data library (industry returns back to 1926)
# ---------------------------------------------------------------------------
FRENCH_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/{name}_CSV.zip"


def parse_french(text: str) -> pd.DataFrame:
    """First monthly block of a French data-library CSV, as decimal returns indexed by month.

    The files open with a few description lines, then a header row that starts with a comma
    (",NoDur,Durbl,..."), then rows keyed by YYYYMM until a blank line; annual blocks follow.
    """
    cols, rows = None, []
    for line in text.splitlines():
        cells = [c.strip() for c in line.split(",")]
        if cols is None:
            if len(cells) > 2 and cells[0] == "" and all(c and not re.fullmatch(r"[-\d.]+", c) for c in cells[1:]):
                cols = cells[1:]
            continue
        if re.fullmatch(r"\d{6}", cells[0] or ""):
            rows.append(cells[: len(cols) + 1])
        elif rows:
            break
    if not cols or not rows:
        raise ValueError("unrecognized French data-library format")
    df = pd.DataFrame([r[1:] for r in rows], columns=cols,
                      index=pd.PeriodIndex([r[0] for r in rows], freq="M")).apply(pd.to_numeric, errors="coerce")
    df = df.mask(df <= -99.99) / 100.0
    df.index.name = "month"
    return df


def french_monthly(name: str) -> pd.DataFrame:
    """Monthly returns from the French data library, cached like every other source."""
    cache = _cache_path("french", name)
    try:
        resp = _http_get(FRENCH_URL.format(name=name), headers=BROWSER_HEADERS, retries=2, timeout=30)
        with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
            member = next(n for n in zf.namelist() if n.lower().endswith(".csv"))
            text = zf.read(member).decode("latin-1")
        df = parse_french(text)
        cache.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(cache)
        log.info("French %s through %s", name, df.index[-1])
        return df
    except Exception as err:  # noqa: BLE001
        if not cache.exists():
            raise
        log.warning("French %s download failed (%s); using cached copy", name, err)
        df = pd.read_csv(cache, index_col=0)
        df.index = pd.PeriodIndex(df.index.astype(str), freq="M")
        return df.astype(float)


def load_sector_inputs() -> dict:
    """Everything the sector calls need: fund prices since 1998, long FRED histories, French industries."""
    prices = {}
    for t in list(config.SECTORS) + [config.SECTOR_BENCH]:
        try:
            prices[t] = daily_prices(t, config.SECTOR_START)
        except Exception as err:  # noqa: BLE001
            log.error("Sector prices %s unavailable: %s", t, err)
        time.sleep(0.25)
    fred = {}
    for sid, start in config.SECTOR_FRED.items():
        try:
            fred[sid] = fred_series(sid, start)
        except Exception as err:  # noqa: BLE001
            log.error("FRED %s unavailable for the sector calls: %s", sid, err)
    french = {}
    for name in (config.FRENCH_INDUSTRIES, config.FRENCH_FACTORS):
        try:
            french[name] = french_monthly(name)
        except Exception as err:  # noqa: BLE001
            log.error("French %s unavailable: %s", name, err)
    return {"prices": prices, "fred": fred, "french": french}


def load_housing_inputs() -> dict:
    """Metro house price indexes by quarter, the weekly mortgage rate, and the 10-year Treasury yield."""
    prices = {}
    for key, (_, sid) in config.HOUSING_METROS.items():
        s = fred_series(sid, "1975-01-01")
        s.index = s.index.to_period("Q")
        prices[key] = s
    return {"prices": prices, "mortgage": fred_series(config.HOUSING_RATE, "1971-01-01"),
            "treasury": fred_series(config.HOUSING_TREASURY, "1971-01-01")}
