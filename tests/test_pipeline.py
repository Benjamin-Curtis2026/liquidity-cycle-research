"""Offline tests. Synthetic data only exercise the code paths; they say nothing about markets.

    pytest -q
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import config, technicals as tech

LISTINGS = {"BTC-USD": "2014-09-17", "ETH-USD": "2017-11-09", "SOL-USD": "2020-04-10",
            "OKLO": "2024-05-10", "SMR": "2022-05-03", "CEG": "2022-02-02", "PLTR": "2020-09-30"}
END = (pd.Timestamp.now().normalize() - pd.Timedelta(days=3)).strftime("%Y-%m-%d")


def _gbm(index, seed, drift=0.10, vol=0.30, periods=252):
    rng = np.random.default_rng(seed)
    r = rng.normal(drift / periods, vol / np.sqrt(periods), len(index))
    return 100 * np.exp(np.cumsum(r))


def synthetic_prices(tickers) -> dict:
    out = {}
    for i, t in enumerate(tickers):
        crypto = t in config.CRYPTO
        start = LISTINGS.get(t, config.START_DATE)
        idx = pd.date_range(start, END, freq="D" if crypto else "B")
        close = _gbm(idx, seed=i, drift=0.4 if crypto else 0.12, vol=0.7 if crypto else 0.3,
                     periods=365 if crypto else 252)
        if t == "BTC-USD":              # give the cycle study four-year waves to find
            n = np.arange(len(idx))
            close = 450 * (close / close[0]) ** 0.15 * np.exp(n / 900 + 1.4 * np.sin(2 * np.pi * (n - 818) / 1430))
        rng = np.random.default_rng(100 + i)
        spread = np.abs(rng.normal(0, 0.01, len(idx)))
        out[t] = pd.DataFrame({
            "Open": close * (1 - spread / 2), "High": close * (1 + spread), "Low": close * (1 - spread),
            "Close": close, "Volume": rng.integers(1_000, 10_000, len(idx)).astype(float),
        }, index=idx)
    return out


def synthetic_fred() -> dict:
    rng = np.random.default_rng(42)
    wed = pd.date_range(config.START_DATE, END, freq="W-WED")
    day = pd.date_range(config.START_DATE, END, freq="B")
    walcl = pd.Series(2_300_000 * np.exp(np.cumsum(rng.normal(0.002, 0.01, len(wed)))), index=wed)
    tga = pd.Series(np.clip(400_000 + np.cumsum(rng.normal(0, 30_000, len(wed))), 20_000, 1_000_000), index=wed)
    rrp = pd.Series(np.clip(np.cumsum(rng.normal(0, 15, len(day))), 0, 2500), index=day)
    upper = pd.Series(np.select([day < "2016-01-01", day < "2019-08-01", day < "2020-03-04", day < "2022-03-17",
                                 day < "2023-07-27", day < "2024-09-19"],
                                [0.25, 2.5, 2.0, 0.25, 5.5, 5.5], 4.0), index=day)
    dff = upper - 0.17
    dgs2 = upper + rng.normal(-0.2, 0.2, len(day))
    dgs10 = dgs2 + 0.5
    month = pd.date_range(config.START_DATE, END, freq="MS")
    quarter = pd.date_range(config.START_DATE, END, freq="QS")
    week_fri = pd.date_range(config.START_DATE, END, freq="W-FRI")
    gdp = pd.Series(15000 * np.exp(np.cumsum(rng.normal(0.005, 0.006, len(quarter)))), index=quarter)
    return {
        "WALCL": walcl, "WTREGEN": tga, "RRPONTSYD": rrp, "DFEDTARU": upper, "DFEDTARL": upper - 0.25,
        "DFF": dff, "DTB3": dff - 0.05, "DGS2": dgs2, "DGS10": dgs10, "T10Y2Y": dgs10 - dgs2,
        "DFII10": dgs10 - 2.2,
        "CPIAUCSL": pd.Series(220 * np.exp(np.cumsum(rng.normal(0.002, 0.002, len(month)))), index=month),
        "CPILFESL": pd.Series(225 * np.exp(np.cumsum(rng.normal(0.002, 0.001, len(month)))), index=month),
        "PCEPILFE": pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0018, 0.001, len(month)))), index=month),
        "UNRATE": pd.Series(np.clip(5 + np.cumsum(rng.normal(0, 0.1, len(month))), 3, 10), index=month),
        "PAYEMS": pd.Series(130000 + np.cumsum(rng.normal(150, 80, len(month))), index=month),
        "SAHMREALTIME": pd.Series(np.abs(rng.normal(0.2, 0.15, len(month))), index=month),
        "GDPC1": gdp, "GDPPOT": gdp * (1 + rng.normal(0, 0.01, len(quarter))),
        "T10Y3M": dgs10 - (dff - 0.05), "T10YIE": pd.Series(2.2 + rng.normal(0, 0.1, len(day)), index=day),
        "T5YIFR": pd.Series(2.3 + rng.normal(0, 0.1, len(day)), index=day),
        "USREC": pd.Series(((month >= "2020-03-01") & (month <= "2020-04-01")).astype(float), index=month),
        "VIXCLS": pd.Series(np.abs(18 + np.cumsum(rng.normal(0, 0.5, len(day)))) % 40 + 10, index=day),
        "BAMLH0A0HYM2": pd.Series(np.clip(4 + np.cumsum(rng.normal(0, 0.03, len(day))), 2.5, 10), index=day),
        "BAMLC0A0CM": pd.Series(np.clip(1.2 + np.cumsum(rng.normal(0, 0.01, len(day))), 0.8, 3), index=day),
        "NFCI": pd.Series(rng.normal(-0.4, 0.2, len(week_fri)), index=week_fri),
        "DTWEXBGS": pd.Series(110 + np.cumsum(rng.normal(0, 0.2, len(day))), index=day),
        "DCOILWTICO": pd.Series(np.clip(70 + np.cumsum(rng.normal(0, 1, len(day))), 20, 140), index=day),
        "ECBASSETSW": pd.Series(2_500_000 * np.exp(np.cumsum(rng.normal(0.002, 0.008, len(week_fri)))), index=week_fri),
        "JPNASSETS": pd.Series(2_000_000 * np.exp(np.cumsum(rng.normal(0.006, 0.01, len(month)))), index=month),
        "DEXUSEU": pd.Series(np.clip(1.15 + np.cumsum(rng.normal(0, 0.004, len(day))), 0.9, 1.5), index=day),
        "DEXJPUS": pd.Series(np.clip(110 + np.cumsum(rng.normal(0, 0.5, len(day))), 75, 160), index=day),
    }


SECTOR_LISTINGS = {"XLRE": "2015-10-08", "XLC": "2018-06-19"}


def synthetic_sector_inputs(seed: int = 7) -> dict:
    """Sector funds since 1998 and French-style industries since 1926."""
    rng = np.random.default_rng(seed)
    bday = pd.date_range(config.SECTOR_START, END, freq="B")
    prices = {}
    market = _gbm(bday, seed=seed, drift=0.08, vol=0.18)
    for i, t in enumerate(list(config.SECTORS) + [config.SECTOR_BENCH]):
        if t == config.SECTOR_BENCH:
            close = market
        else:
            close = market * _gbm(bday, seed=seed + 10 + i, drift=0.0, vol=0.12) / 100
        df = pd.DataFrame({"Open": close, "High": close * 1.01, "Low": close * 0.99, "Close": close,
                           "Volume": 1e6}, index=bday)
        prices[t] = df[df.index >= SECTOR_LISTINGS.get(t, config.SECTOR_START)]
    months = pd.period_range("1926-07", pd.Timestamp(END).to_period("M") - 2, freq="M")
    cols = ["NoDur", "Durbl", "Manuf", "Enrgy", "Chems", "BusEq", "Telcm", "Utils", "Shops", "Hlth", "Money", "Other"]
    mkt = rng.normal(0.009, 0.045, len(months))
    ind = pd.DataFrame({c: mkt + rng.normal(0, 0.03, len(months)) for c in cols}, index=months)
    fac = pd.DataFrame({"Mkt-RF": mkt - 0.003, "SMB": 0.0, "HML": 0.0, "RF": 0.003}, index=months)
    return {"prices": prices,
            "french": {config.FRENCH_INDUSTRIES: ind, config.FRENCH_FACTORS: fac}}


def synthetic_sec_facts(cik, concept):
    """10-Q year-to-date facts and 10-K annual facts, fiscal year = calendar year."""
    rng = np.random.default_rng(int(cik) % 1000)
    facts, level = [], 3e9
    for y in range(2014, pd.Timestamp.now().year + 1):
        ytd = 0.0
        for q, end in enumerate(("03-31", "06-30", "09-30", "12-31"), start=1):
            if pd.Timestamp(f"{y}-{end}") > pd.Timestamp.now() - pd.Timedelta(days=45):
                break
            level *= 1 + rng.normal(0.04, 0.03)
            ytd += level * (3 if "Operating" in concept else 1)
            facts.append({"start": f"{y}-01-01", "end": f"{y}-{end}", "val": ytd, "form": "10-K" if q == 4 else "10-Q",
                          "filed": f"{y + (1 if q == 4 else 0)}-{'02' if q == 4 else str(q * 3 + 1).zfill(2)}-15"})
    return facts if concept != "PaymentsToAcquireProductiveAssets" else None


TODAY = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
MEETING_1 = TODAY + pd.Timedelta(days=25)
MEETING_2 = TODAY + pd.Timedelta(days=67)


def kalshi_payload():
    """Mimics GET /events?series_ticker=KXFED&with_nested_markets=true (documented fields)."""
    def ev(code, date, probs):
        return {"event_ticker": f"KXFED-{code}", "strike_date": f"{date}T18:00:00Z", "markets": [
            {"ticker": f"KXFED-{code}-T{k:.2f}", "floor_strike": k, "strike_type": "greater",
             "yes_bid_dollars": f"{max(p - 0.01, 0):.4f}", "yes_ask_dollars": f"{min(p + 0.01, 1):.4f}",
             "last_price_dollars": f"{p:.4f}", "volume_fp": "1000.00"} for k, p in probs.items()]}
    return {"events": [
        ev("M1", f"{MEETING_1:%Y-%m-%d}", {3.25: 0.99, 3.50: 0.97, 3.75: 0.80, 4.00: 0.10, 4.25: 0.02}),
        ev("M2", f"{MEETING_2:%Y-%m-%d}", {3.25: 0.97, 3.50: 0.85, 3.75: 0.55, 4.00: 0.15, 4.25: 0.04}),
    ], "cursor": ""}


def polymarket_payload():
    return {"events": [{"title": f"Fed decision in {MEETING_1:%B}?", "endDate": f"{MEETING_1:%Y-%m-%d}T00:00:00Z",
                        "closed": False, "slug": "fed-decision", "markets": [
        {"groupItemTitle": "50+ bps decrease", "outcomes": "[\"Yes\", \"No\"]", "outcomePrices": "[\"0.02\", \"0.98\"]"},
        {"groupItemTitle": "25 bps decrease", "outcomes": "[\"Yes\", \"No\"]", "outcomePrices": "[\"0.18\", \"0.82\"]"},
        {"groupItemTitle": "No change", "outcomes": "[\"Yes\", \"No\"]", "outcomePrices": "[\"0.72\", \"0.28\"]"},
        {"groupItemTitle": "25+ bps increase", "outcomes": "[\"Yes\", \"No\"]", "outcomePrices": "[\"0.08\", \"0.92\"]"},
    ]}]}


def synthetic_crypto_fng():
    idx = pd.date_range("2018-02-01", END, freq="D")
    rng = np.random.default_rng(5)
    v = 50 + 30 * np.sin(np.arange(len(idx)) / 60) + rng.normal(0, 8, len(idx))
    return pd.Series(np.clip(v, 1, 99), index=idx, name="crypto_fng")


def test_sentiment_regimes_events_and_dca():
    from src import sentiment as se
    assert list(se.classify(pd.Series([10, 30, 50, 60, 90])).values) == \
        ["Extreme Fear", "Fear", "Neutral", "Greed", "Extreme Greed"]
    s = pd.Series([50, 20, 18, 30, 50, 22, 50], index=pd.date_range("2024-01-01", periods=7))
    assert se.entry_events(s, 25, cooldown=1) == [s.index[1], s.index[5]]
    assert se.entry_events(s, 25, cooldown=10) == [s.index[1]]
    fng = synthetic_crypto_fng()
    close = synthetic_prices(["BTC-USD"])["BTC-USD"]["Close"]
    curves, stats = se.dca_compare(close, fng, None, rule="W-SUN")
    assert curves.shape[1] == 3 and (stats["Contributed"] == stats["Contributed"].iloc[0]).all()
    assert stats.iloc[0]["Weeks buying"] == len(curves)


def test_kalshi_ladder_to_distribution():
    from src import expectations as ex
    path = ex.parse_kalshi_events(kalshi_payload()["events"], current_upper=4.00)
    assert path is not None and len(path) == 2
    oct_ = path.iloc[0]
    assert abs(oct_["dist"].sum() - 1) < 1e-9
    # "above 3.75" -> P(upper >= 4.00) = 0.80, "above 4.00" -> P(>= 4.25) = 0.10, so P(4.00) = 0.70
    assert abs(oct_["dist"][4.00] - 0.70) < 0.02
    assert oct_["mode"] == 4.00
    b = ex.to_buckets(pd.Series(oct_["dist"].to_numpy(), index=oct_["dist"].index - 4.00))
    assert abs(b["Hold"] - 0.70) < 0.02 and abs(b.sum() - 1) < 1e-9


def test_kalshi_rejects_empty_books():
    from src import expectations as ex
    empty = [{"ticker": f"KXFED-X-T{k:.2f}", "floor_strike": k, "strike_type": "greater",
              "yes_bid_dollars": "0.0000", "yes_ask_dollars": "1.0000", "last_price_dollars": "0.0000",
              "volume_fp": "0.00"} for k in (3.0, 3.25, 3.5, 3.75, 4.0)]
    assert ex.ladder_distribution(empty) is None
    assert abs(ex.kalshi_price({"yes_bid_dollars": "0", "yes_ask_dollars": "0.02"}) - 0.01) < 1e-9


def test_polymarket_buckets():
    from src import expectations as ex
    b = ex.parse_polymarket_event(polymarket_payload()["events"][0])
    assert abs(b["Hold"] - 0.72) < 1e-9 and abs(b["Cut 50+ bp"] - 0.02) < 1e-9 and abs(b["Hike 25 bp"] - 0.08) < 1e-9


def test_retracement_event_detection():
    idx = pd.date_range("2015-01-02", periods=300, freq="W-FRI")
    rise = 100 * 1.01 ** np.arange(250)
    close = np.concatenate([rise, np.linspace(rise[-1], rise[-1] * 0.6, 50)])
    w = pd.DataFrame({"Close": close, "High": close * 1.01, "Low": close * 0.99}, index=idx)
    w = tech.add_moving_averages(w, (50,))
    events = tech.retracement_events(w, "SMA50")
    assert len(events) >= 1
    first = events[0]
    assert w["Low"].iloc[first] <= w["SMA50"].iloc[first] * (1 + config.RETRACE_BAND)
    assert w["Close"].iloc[first - 1] > w["SMA50"].iloc[first - 1] * (1 + config.RETRACE_BAND)


def test_no_events_without_prior_extension():
    idx = pd.date_range("2015-01-02", periods=200, freq="W-FRI")
    close = 100 + np.sin(np.arange(200) / 3)
    w = pd.DataFrame({"Close": close, "High": close + 0.5, "Low": close - 0.5}, index=idx)
    w = tech.add_moving_averages(w, (50,))
    assert tech.retracement_events(w, "SMA50") == []


def test_level_map_has_confluence_column():
    prices = synthetic_prices(["QQQ"])
    w = tech.weekly_with_mas(prices["QQQ"], "QQQ")
    lv = tech.level_map(prices["QQQ"], w)
    assert {"level", "price", "distance", "confluence"} <= set(lv.columns)
    assert (lv["confluence"] >= 0).all()


def test_capex_quarterly_from_ytd():
    from src import capex
    facts = synthetic_sec_facts("0000789019", "PaymentsToAcquirePropertyPlantAndEquipment")
    q = capex.quarterly(facts)
    ytd = {f["end"]: f["val"] for f in facts}
    assert abs(q[pd.Timestamp("2020-06-30")] - (ytd["2020-06-30"] - ytd["2020-03-31"])) < 1
    assert abs(q[pd.Timestamp("2020-03-31")] - ytd["2020-03-31"]) < 1


def test_portfolio_simulation_rebalances():
    from src import portfolio
    idx = pd.date_range("2020-01-03", periods=104, freq="W-FRI")
    rets = pd.DataFrame({"stocks": 0.01, "bonds": 0.0, "bitcoin": 0.05}, index=idx)
    never = portfolio.simulate(rets, portfolio.mix(0.05), 0)
    quarterly = portfolio.simulate(rets, portfolio.mix(0.05), 13)
    assert never.iloc[-1] > quarterly.iloc[-1]  # without rebalancing the fast-growing sleeve takes over
    assert abs(quarterly.iloc[12] - quarterly.iloc[0]) > 0 and abs(quarterly.iloc[13] - quarterly.iloc[0]) < 1e-12


def test_cycle_rule_finds_bitcoins_known_early_tops_and_lows():
    from src import cycles
    early = pd.read_csv(cycles.EARLY_FILE, parse_dates=["date"], index_col="date")["close"]
    later = pd.Series([300.0, 176.0, 900.0, 1200.0], index=pd.to_datetime(["2015-01-01", "2015-01-14", "2016-12-31", "2017-02-23"]))
    t = cycles.cycle_table(cycles.full_history(later.asfreq("D").ffill()))
    assert [f"{d:%Y-%m}" for d in t["Top"]][:2] == ["2011-06", "2013-12"]
    assert f"{t['Low'][0]:%Y-%m-%d}" == "2011-11-18" and t["Days down"][0] == (t["Low"][0] - t["Top"][0]).days
    assert early.index[0] == pd.Timestamp("2010-07-18") and (early > 0).all() and early.asfreq("D").notna().all()


def test_cycle_study_starts_after_2011_and_still_reports_the_full_history():
    from src import cycles
    x = cycles.full_history(synthetic_prices(["BTC-USD"])["BTC-USD"]["Close"])
    since, full = cycles.cycle_table(x[cycles.START:]), cycles.cycle_table(x)
    assert f"{since['Top'][0]:%Y-%m}" == "2013-12" and f"{full['Top'][0]:%Y-%m}" == "2011-06"
    assert list(full["Top"][1:]) == list(since["Top"])          # moving the start only drops 2011


def test_cycle_rule_ignores_size_and_short_lived_records():
    from src import cycles
    days = pd.date_range("2011-01-01", periods=3000)
    wave = np.sin(np.arange(3000) * 2 * np.pi / 1000)
    big, small = np.exp(np.arange(3000) / 300 + 3 * wave), np.exp(np.arange(3000) / 3000 + 3 * wave)
    for x in (big, small):
        gaps = np.diff(cycles.top_positions(x))
        assert len(gaps) >= 1 and np.ptp(gaps) <= 1 and abs(gaps[0] - 1000) <= 1
    assert len(cycles.top_positions(np.r_[np.arange(1, 400), np.full(300, 5.0), np.arange(400, 900)])) == 0   # beaten within a year
    assert cycles.cycle_table(pd.Series(big, index=days))["Low final"].iloc[0]


def test_luck_test_separates_regular_from_irregular_cycles():
    from src import cycles
    assert cycles.unevenness(np.array([1400, 1400, 1400])) == 0
    assert cycles.tightest_three(np.array([900, 1470, 1420, 1430])) == pytest.approx(50 / 1440)
    n = 6000
    x = pd.Series(np.exp(np.arange(n) / 700 + 1.6 * np.sin(np.arange(n) * 2 * np.pi / 1100)), index=pd.date_range("2010-07-18", periods=n))
    r = cycles.luck_test(x, shrinking=False, sims=300)
    assert len(r["gaps"]) >= 3 and (not r.get("p_all") or r["p_all"] < 0.05)


def test_every_chart_names_both_axes():
    from src.web import charts as C
    import ast
    from pathlib import Path
    for f in (Path(C.__file__).parents[1] / "studies").glob("s_*.py"):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and getattr(n.func.value, "id", "") == "C"):
                continue
            kw = {k.arg for k in n.keywords}
            if n.func.attr in ("bars", "heatmap"):
                assert {"x_label", "y_label"} <= kw, (f.name, n.lineno)
            if n.func.attr == "panel" or (n.func.attr == "timeseries" and "panels" not in kw):
                assert "y_label" in kw, (f.name, n.lineno)


def test_parse_french_reads_first_monthly_block():
    from src.data import parse_french
    text = ("Created using the 202510 CRSP database.\n\n  Average Value Weighted Returns -- Monthly\n"
            ",NoDur,Hlth ,Money\n192607,   1.45,   1.77,  -99.99\n192608,   3.97,   4.25,   4.32\n\n"
            "  Average Equal Weighted Returns -- Monthly\n,NoDur,Hlth ,Money\n192607,  9.0,  9.0,  9.0\n")
    df = parse_french(text)
    assert list(df.columns) == ["NoDur", "Hlth", "Money"] and len(df) == 2
    assert df.iloc[0, 0] == pytest.approx(0.0145) and np.isnan(df.iloc[0, 2])


def test_weekly_closes_handles_holidays_and_partial_weeks():
    from src import sectors
    days = pd.bdate_range("2026-12-14", "2026-12-31").drop(pd.Timestamp("2026-12-25"))
    px = {"SPY": pd.DataFrame({"Close": np.arange(len(days), dtype=float) + 1}, index=days)}
    last = lambda today: sectors.weekly_closes(px, pd.Timestamp(today)).index[-1]  # noqa: E731
    assert last("2027-01-04") == pd.Timestamp("2027-01-01")        # New Year's Day holiday: Thursday close counts
    assert last("2026-12-31") == pd.Timestamp("2026-12-25")        # week still open


def test_forward_returns_start_after_the_month():
    from src import sectors
    inp = synthetic_sector_inputs()
    panel, mkt, source = sectors.history_panel(inp["french"], sectors.weekly_closes(inp["prices"]))
    fwd, _ = sectors.forward_excess(panel, mkt)
    m = pd.Period("1990-06", "M")
    want = (1 + panel.loc[m + 1: m + 3, "XLE"]).prod() - (1 + mkt.loc[m + 1: m + 3]).prod()
    assert source == "french" and fwd.at[m, "XLE"] == pytest.approx(want)


def test_momentum_uses_only_the_past_and_grades_the_future():
    from src import momentum, sectors
    inp = synthetic_sector_inputs()
    panel, mkt, _ = sectors.history_panel(inp["french"], sectors.weekly_closes(inp["prices"]))
    fwd, _ = sectors.forward_excess(panel, mkt, 3)
    m = pd.Period("1980-06", "M")
    sig = momentum.signals(panel)
    assert sig[momentum.LEAD].at[m, "XLE"] == pytest.approx((1 + panel.loc[m - 11: m, "XLE"]).prod() - 1)
    assert sig["6-month, skip last month"].at[m, "XLE"] == pytest.approx((1 + panel.loc[m - 5: m - 1, "XLE"]).prod() - 1)
    changed = panel.copy()
    changed.loc[changed.index > m] = 0.5
    for k, v in momentum.signals(changed).items():
        pd.testing.assert_series_equal(v.loc[m], sig[k].loc[m])
    df = momentum.calls(sig[momentum.LEAD], fwd)
    one = df[df["month"] == m].set_index("ticker")
    order = sig[momentum.LEAD].loc[m].sort_values(ascending=False).index
    assert set(one.index[one["tier"] == "Overweight"]) == set(order[:3]) and set(one.index[one["tier"] == "Underweight"]) == set(order[-3:])
    part = momentum.between(df, None, "2005-12", 3)
    assert part["month"].max() == pd.Period("2005-09", "M")


def test_momentum_finds_a_planted_pattern():
    from src import momentum, sectors
    rng = np.random.default_rng(3)
    idx = pd.period_range("1926-07", "2026-09", freq="M")
    drift = np.repeat(rng.normal(0, 0.006, (len(idx) // 24 + 1, 10)), 24, axis=0)[: len(idx)]
    mkt = pd.Series(rng.normal(0.008, 0.04, len(idx)), index=idx)
    panel = pd.DataFrame(mkt.to_numpy()[:, None] + drift + rng.normal(0, 0.02, (len(idx), 10)), index=idx, columns=list(config.FRENCH_MAP))
    fwd, _ = sectors.forward_excess(panel, mkt, 3)
    st = sectors.call_stats(momentum.calls(momentum.signals(panel)[momentum.LEAD], fwd))
    assert sectors.backtest_result(st) == "Beats random picks" and st["hit"] > st["rand_hi"]


def test_call_stats_counts_edge_and_random_range():
    from src import sectors
    rng = np.random.default_rng(1)
    rows = []
    for d in pd.date_range("2006-01-06", periods=120, freq="4W"):
        ex = rng.normal(0, .05, 9)
        for i, tier in enumerate(["Overweight"] * 3 + ["Neutral"] * 3 + ["Underweight"] * 3):
            rows.append({"date": d, "ticker": f"S{i}", "tier": tier, "excess": ex[i]})
    df = pd.DataFrame(rows)
    st = sectors.call_stats(df)
    hand = sum((r["excess"] > 0) if r["tier"] == "Overweight" else (r["excess"] < 0) for r in rows if r["tier"] != "Neutral")
    assert st["calls"] == 720 and st["wins"] == hand and 0.45 < st["rand_lo"] < 0.5 < st["rand_hi"] < 0.55
    assert sectors.backtest_result(st) == "No clear edge"
    skill = df.assign(excess=df["excess"] + df["tier"].map({"Overweight": .03, "Neutral": 0, "Underweight": -.03}))
    assert sectors.backtest_result(sectors.call_stats(skill)) == "Beats random picks"
    perfect = df.assign(score=df["excess"])
    assert sectors.call_stats(perfect)["rank"] == pytest.approx(1.0)


def test_no_calls_lock_before_the_start_date(monkeypatch):
    from src import forecasts as fx
    monkeypatch.setenv("LOCK_CALLS", "1")
    monkeypatch.setattr(config, "CALLS_START", "2027-01-01")
    monkeypatch.setattr(fx, "today", lambda: pd.Timestamp("2026-12-28"))
    assert not fx.lock_enabled()
    monkeypatch.setattr(fx, "today", lambda: pd.Timestamp("2027-01-04"))
    assert fx.lock_enabled()


def test_waiting_for_fear_invests_the_same_money():
    from src import sentiment
    day = pd.date_range("2018-01-01", periods=1400, freq="D")
    rng = np.random.default_rng(3)
    close = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0005, 0.02, len(day)))), index=day)
    fear = pd.Series(50.0, index=day)
    fear.iloc[300:320] = fear.iloc[900:915] = 10.0
    curves, st = sentiment.dca_compare(close, fear, None, rule="W-SUN")
    every, extreme = st.iloc[0], st.iloc[2]
    assert every["Contributed"] == extreme["Contributed"]
    wk = close.resample("W-SUN").last()
    buy = fear.shift(1).resample("W-SUN").last() < 25
    waited = np.flatnonzero(buy.to_numpy())
    assert extreme["Largest buy"] == pytest.approx(100 * max(waited[0] + 1, np.diff(waited).max()), rel=0.02)   # all waiting cash goes in at once
    rel = sentiment.dca_start_dates(close, fear, None, rule="W-SUN")
    assert rel.iloc[0] == pytest.approx(extreme["Ending value"] / every["Ending value"] - 1)
    assert len(rel) == len(curves) - 104 + 1 and len(wk) >= len(curves)


def test_front_page_figures_show_direction():
    from src import snapshot
    now = {"net_liq": 5890.0, "next_meeting": "2027-01-27", "top_outcome": "Hike 25 bp", "top_p": 0.86, "recession_p": 0.17, "crypto_fng": 13.0}
    before = {"net_liq": 5875.0, "next_meeting": "2027-01-27", "top_outcome": "Hike 25 bp", "top_p": 0.76, "recession_p": 0.17, "crypto_fng": 20.0}
    f = {x["label"]: x for x in snapshot.figures(now, {}, before)}
    assert [x["dir"] for x in f.values()] == ["up", "up", "flat", "down"]
    assert [x["tone"] for x in f.values()] == ["good", "bad", "flat", "bad"]     # rising hike odds are bad for stocks
    worse = snapshot.figures({**now, "recession_p": 0.25}, {}, before)[2]
    assert (worse["dir"], worse["tone"]) == ("up", "bad")
    cut = [{**x, "top_outcome": "Cut 25 bp"} for x in (now, before)]
    assert snapshot.figures(cut[0], {}, cut[1])[1]["tone"] == "good"
    hold = [{**x, "top_outcome": "Hold"} for x in (now, before)]
    assert snapshot.figures(hold[0], {}, hold[1])[1]["tone"] == "flat"
    listed = {c["text"][:12]: c for c in snapshot.changes({**now, "recession_p": 0.25}, {}, before)}
    assert listed["The odds of "]["tone"] == "bad" and listed["The yield-cu"]["tone"] == "bad" and listed["The yield-cu"]["dir"] == "up"
    odds = f["Odds of a quarter-point Fed hike"]
    assert odds["value"] == "86%" and odds["note"] == "Jan 27 meeting, was 76%"
    assert snapshot.odds_label("Hold") == "Odds the Fed holds rates" and snapshot.odds_label("Cut 25 bp") == "Odds of a quarter-point Fed cut"
    assert f["Mood in crypto"]["value"] == "Extreme fear"
    moved = snapshot.figures(now, {}, {**before, "next_meeting": "2026-12-09"})
    assert moved[1]["dir"] == "" and moved[1]["note"] == "Jan 27 meeting"                                            # a different meeting is not comparable
    assert snapshot.outcome_words("Cut 50+ bp") == "a half-point cut or more" and snapshot.outcome_words("Hold") == "no change"


def synthetic_housing_inputs(seed: int = 11) -> dict:
    """Metro indexes whose yearly growth is persistent, plus a weekly mortgage rate that drifts at random."""
    rng = np.random.default_rng(seed)
    now = pd.Timestamp.now(tz="UTC").tz_localize(None).to_period("Q")
    q = pd.period_range("1979Q1", now - 2, freq="Q")          # as at the start of a quarter
    prices = {}
    for k in config.HOUSING_METROS:
        g = np.zeros(len(q))
        for i in range(1, len(q)):
            g[i] = 0.95 * g[i - 1] + rng.normal(0, 0.004)
        prices[k] = pd.Series(100 * np.exp(np.cumsum(0.008 + g)), index=q)
    week = pd.date_range("1975-01-02", END, freq="W-THU")
    mort = pd.Series(np.clip(7 + np.cumsum(rng.normal(0, 0.06, len(week))), 2.5, 16), index=week)
    day = pd.date_range("1975-01-01", END, freq="B")
    return {"prices": prices, "mortgage": mort, "treasury": mort.reindex(day, method="ffill").bfill() - 1.7}


def test_housing_forecasts_use_only_published_outcomes():
    from src import housing
    inp = synthetic_housing_inputs()
    full = housing.walk(inp["prices"], inp["mortgage"])
    cut = pd.Period("2015Q2", "Q")
    past = {k: p[p.index <= cut].copy() for k, p in inp["prices"].items()}
    short = housing.walk(past, inp["mortgage"][inp["mortgage"].index.to_period("Q") <= cut + 1])
    cols = list(housing.SIMPLE) + list(housing.FITTED)
    a = full[full["t"] == cut].set_index("city")[cols].astype(float)
    b = short[short["t"] == cut].set_index("city")[cols].astype(float)
    pd.testing.assert_frame_equal(a, b)
    assert (full["due"] == full["t"] + config.HOUSING_HORIZON).all()
    row = full[(full["city"] == "SAT") & (full["t"] == cut)].iloc[0]
    y = housing.yearly(inp["prices"]["SAT"])
    assert row["same"] == pytest.approx(y[cut]) and row["actual"] == pytest.approx(y[cut + 2])


def test_housing_ledger_locks_quarterly_and_grades_once():
    from src import forecasts, housing
    inp = synthetic_housing_inputs()
    past = {k: p[p.index <= pd.Period("2019Q3", "Q")] for k, p in inp["prices"].items()}
    known = {"prices": past, "mortgage": inp["mortgage"][:"2020-01-02"], "treasury": inp["treasury"][:"2020-01-02"]}
    res, when = housing.run(known), pd.Timestamp("2020-01-06")
    rows = housing.ledger_rows(res, when)
    assert [r["target"] for r in rows] == ["SAT", "AUS", "DAL", "MORT30"] and rows[0]["due"] == "2020-03-31"
    assert housing.ledger_rows(res, pd.Timestamp("2020-04-06")) == []      # stale data never locks
    led = forecasts.append(pd.DataFrame(columns=forecasts.COLUMNS), rows)
    assert len(forecasts.issued_in_quarter(led, ("housing-price", "housing-rate"), pd.Timestamp("2020-03-30"))) == 4
    assert (housing.grade(led, known, when)["graded"] == "").all()         # nothing is due yet
    done = housing.grade(led, inp, pd.Timestamp("2020-06-01"))
    assert (done["graded"] == "2020-06-01").all()
    y = housing.yearly(inp["prices"]["AUS"])[pd.Period("2020Q1", "Q")]
    aus = done.set_index("target").loc["AUS"]
    lo, hi = housing.read_range(aus["detail"])
    flat = float(aus["benchmark"].partition("=")[2])
    assert float(aus["ret"]) == pytest.approx(y, abs=1e-4)
    assert aus["result"].startswith("Closer") == (abs(float(aus["score"]) - y) < abs(flat - y))
    assert ("out of range" in aus["result"]) != (lo <= y <= hi)
    again = housing.grade(done, synthetic_housing_inputs(seed=5), pd.Timestamp("2020-09-01"))
    pd.testing.assert_frame_equal(done, again)
    r = housing.record(done)
    assert r["n"] == 4 and r["prices"] == 3


def test_full_build(tmp_path, monkeypatch):
    import run_all
    from src import capex, data, snapshot

    from src import expectations as ex

    def fake_get_json(url, params=None, timeout=20):
        return kalshi_payload() if "kalshi" in url else polymarket_payload()

    monkeypatch.setattr(ex, "_get_json", fake_get_json)
    from src import sentiment as se
    monkeypatch.setattr(se, "crypto_fear_greed", synthetic_crypto_fng)
    monkeypatch.setattr(data, "load_fred", lambda ids: synthetic_fred())
    monkeypatch.setattr(data, "load_prices", lambda tickers: synthetic_prices(tickers))
    monkeypatch.setattr(data, "load_long_history",
                        lambda: {"SPY": synthetic_prices(["SPY"])["SPY"].reindex(pd.date_range("1993-01-29", END, freq="B")).bfill()})
    monkeypatch.setattr(capex, "_fetch", synthetic_sec_facts)
    from src import forecasts
    monkeypatch.setattr(data, "load_sector_inputs", synthetic_sector_inputs)
    monkeypatch.setattr(data, "load_housing_inputs", synthetic_housing_inputs)
    monkeypatch.setattr(forecasts, "LEDGER", tmp_path / "history" / "forecasts.csv")
    monkeypatch.setenv("LOCK_CALLS", "1")
    monkeypatch.setattr(config, "CALLS_START", "2020-01-01")
    monkeypatch.setattr(snapshot, "HISTORY", tmp_path / "history" / "weekly.csv")
    monkeypatch.setattr(run_all, "OUT", tmp_path / "site")
    monkeypatch.setattr(run_all, "TABLES", tmp_path / "site" / "data")
    monkeypatch.setenv("STRICT_BUILD", "1")
    run_all.main()
    out = tmp_path / "site"
    assert (out / "index.html").exists() and (out / "tools.html").exists() and (out / "about.html").exists()
    for _, key, *_ in run_all.BUILDERS:
        page = (out / "research" / f"{key}.html").read_text()
        assert 'class="verdict"' in page and "Data unavailable" not in page, key
    assert (out / "data" / "assets" / "BTC-USD.json").exists() and (out / "data" / "portfolio.json").exists()
    assert (tmp_path / "history" / "weekly.csv").exists()
    index = (out / "index.html").read_text()
    assert 'url=housing.html' in (out / "forecasts.html").read_text() and 'href="housing.html"' in index      # the old address still works
    ledger = pd.read_csv(tmp_path / "history" / "forecasts.csv")
    assert set(ledger["book"]) == {"housing-price", "housing-rate"} and ledger["result"].isna().all()
    hs = (out / "housing.html").read_text()
    assert "Locked" in hs and "San Antonio" in hs and "Track record" in hs and "Pending" in hs
    mo = (out / "research" / "sector-momentum.html").read_text()
    assert "49.8%" in mo and "1,494 calls" in mo
    assert not any("ector call" in f.read_text() for f in out.rglob("*.html"))
    markets = (out / "markets.html").read_text()
    assert 'role="tablist"' in markets and "Current readings" in markets and "data-chart" in markets
    assert "This week in figures" in index and "What changed" in index and "Start here" in index
    assert "data-chart" not in index and index.count('class="card rcard feature"') == 3      # the front page stays light


if __name__ == "__main__":
    pytest.main([__file__, "-q"])


# ---------------------------------------------------------------------------
# Glossary and definition pop-ups
# ---------------------------------------------------------------------------
def test_terms_are_marked_once_and_never_inside_links_or_headings():
    from src.web import glossary
    body = ('<h2>Net liquidity</h2><a href="x">net liquidity</a><button>Sharpe ratio</button>'
            '<p>First net liquidity, then net liquidity again.</p><p>The Sharpe ratio and <a href="y">its drawdown</a>.</p>'
            '<details><summary>References</summary><div><ul><li>Time series momentum. Journal.</li></ul></div></details>')
    out, used = glossary.annotate(body, "any", "../")
    assert used and set(used) == {"net-liquidity", "sharpe-ratio"}
    assert out.count("data-term") == 2
    assert "First <a class=\"term\" href=\"../glossary.html#net-liquidity\"" in out
    assert "<h2>Net liquidity</h2>" in out and "<button>Sharpe ratio</button>" in out and '<a href="y">its drawdown</a>' in out


def test_a_paragraph_is_never_crowded_with_terms():
    from src.web import glossary
    out, _ = glossary.annotate("<p>drawdown volatility VIX halving capex hyperscaler</p>", "any")
    assert out.count("data-term") <= glossary.PER_BLOCK + 1


def test_glossary_page_lists_every_term_once():
    from src.web import glossary, render
    page = render.glossary_page()
    assert len(glossary.TERMS) == len(glossary.BY_KEY) == 36
    for t in glossary.TERMS:
        assert page.count(f'id="{t.key}"') == 1
        assert t.what.endswith(".") and t.why.endswith(".")
    assert 'href="glossary.html">Glossary</a>' in page          # footer link
    assert "data-term" not in page
    for t in ("Percentile", "Hit rate", "Money-weighted return", "Statistically significant"):
        assert f"<dt>{t}</dt>" not in page


# ---------------------------------------------------------------------------
# Errors found in the December 2026 page-by-page check
# ---------------------------------------------------------------------------
def _ladder(levels: dict) -> list[dict]:
    """Contracts priced so that P(upper bound >= level) matches the given values."""
    return [{"floor_strike": k - 0.25, "strike_type": "greater", "yes_bid_dollars": f"{max(p - 0.005, 0.001):.4f}",
             "yes_ask_dollars": f"{min(p + 0.005, 0.999):.4f}", "volume_fp": "10"} for k, p in levels.items()]


def test_untradeable_fed_ladders_are_left_out():
    from src import expectations as ex
    good = {0.25: 0.98, 4.0: 0.97, 4.25: 0.95, 4.5: 0.85, 4.75: 0.55, 5.0: 0.20, 5.25: 0.05}
    d = ex.ladder_distribution(_ladder(good))
    assert d is not None and abs(d.sum() - 1) < 1e-9
    assert ex.ladder_distribution(_ladder({**good, 0.25: 0.90, 4.0: 0.82, 4.25: 0.70, 4.5: 0.60})) is None      # 10% odds of a near-zero rate
    assert ex.ladder_distribution(_ladder({3.5: 0.96, 4.25: 0.93, 4.5: 0.70, 5.75: 0.07, 6.0: 0.07})) is None    # no prices from 4.75 to 5.50
    one_missing = {k: v for k, v in good.items() if k != 4.5}
    d = ex.ladder_distribution(_ladder(one_missing))
    assert abs(d[4.25] - d[4.5]) < 1e-6                         # the missing rung shares its neighbors' probability


def test_numbers_never_show_a_negative_zero():
    from src import fmt
    assert fmt.num(-0.004) == "0.00" and fmt.num(-0.004, 2, True) == "0.00" and fmt.num(-0.006, 2, True) == "-0.01"
    assert fmt.pct(-0.00001) == "0.0%"
