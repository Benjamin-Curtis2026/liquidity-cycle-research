"""Timing-signal studies: moving-average retracements, fear and greed, and seasonality."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import backtest, config, fmt, seasonality, sentiment
from .. import technicals as tech
from ..stats import random_entry_pvalue
from ..web import charts as C
from ..web.model import Chart, H2, P, Row, Stat, Study, Table, Tbl, Verdict, unavailable
from .common import asset_name, pct, save, short

MA_COLORS = {"SMA50": "s1", "SMA100": "s7", "SMA200": "s2"}


# ---------------------------------------------------------------------------
# 2. Weekly moving-average retracements
# ---------------------------------------------------------------------------
def _and(items: list) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])}{',' if len(items) > 2 else ''} and {items[-1]}"


def structure_chart(name: str, w_full: pd.DataFrame, ev_by_ma: dict, supports: pd.DataFrame, years: int = 8) -> dict:
    start = w_full.index[-1] - pd.DateOffset(years=years)
    w = w_full[w_full.index >= start]
    ev_by_ma = {col: [w.index.get_loc(w_full.index[i]) for i in idxs if w_full.index[i] >= start] for col, idxs in ev_by_ma.items()}
    series = [C.line("Weekly close", w["Close"], "ink", width=1.6)]
    for n in config.MA_WINDOWS:
        col = f"SMA{n}"
        if col in w and w[col].notna().any():
            series.append(C.line(f"{n}-week average", w[col], MA_COLORS[col], width=1.6))
    for col, idxs in ev_by_ma.items():
        if idxs:
            pts = w[col].iloc[idxs]
            series.append(C.markers(f"Retest of {col[3:]}W", pts, MA_COLORS[col], size=8))
    def px(v: float) -> str:
        return f"{v:,.0f}" if v >= 100 else f"{v:,.2f}"
    hl = [{"y": float(r["price"]), "label": f"{r['level']}: {px(float(r['price']))}", "color": "expand", "pos": "start"}
          for _, r in supports.head(2).iterrows()]
    return C.timeseries(f"{name}: weekly structure", series=series, fmt="price", log=True, default="All",
                        hlines=hl, height=380, subtitle="Dots mark retests that met the study's rules; dashed lines are the nearest supports", y_label="Price (U.S. dollars)")


def ma_retracements(ctx) -> Study:
    prices, weekly = ctx["prices"], ctx["weekly"]
    summary, events_all, level_rows, testing_now, struct_opts = [], [], [], [], {}
    above50_now, above50_prev = {}, {}
    for t, w in weekly.items():
        name = asset_name(t)
        ev_by_ma = {}
        for n in config.MA_WINDOWS:
            col = f"SMA{n}"
            if w[col].notna().sum() < 10:
                continue
            idxs = tech.retracement_events(w, col)
            ev_by_ma[col] = idxs
            et = tech.event_table(w, col, idxs)
            baseline = tech.unconditional_forward_returns(w, col, 26)
            row = {"Asset": name, "Average": f"{n}W", "Events": len(idxs), "Baseline 26W": baseline.mean()}
            if not et.empty:
                events_all.append(et.assign(asset=name, average=f"{n}W"))
                row.update({
                    "Avg 13W": et["fwd_13w"].mean(), "Avg 26W": et["fwd_26w"].mean(),
                    "Hit rate 26W": (et["fwd_26w"].dropna() > 0).mean() if et["fwd_26w"].notna().any() else np.nan,
                    "p (26W)": random_entry_pvalue(et["fwd_26w"], baseline), "Avg 52W": et["fwd_52w"].mean(),
                    "Max DD 13W": et["max_drawdown_13w"].mean(), "Held 4W": et["held_4w"].mean(),
                    "n26": int(et["fwd_26w"].notna().sum())})
            summary.append(row)
            low, close_last, ma_last = w["Low"].iloc[-1], w["Close"].iloc[-1], w[col].iloc[-1]
            band = config.RETRACE_BAND
            if pd.notna(ma_last) and low <= ma_last * (1 + band) and close_last >= ma_last * (1 - band):
                testing_now.append(f"{short(name)} at the {n}W SMA ({fmt.price(ma_last)})")
        if w["SMA50"].notna().sum() > 2:
            above50_now[short(name)] = bool(w["Close"].iloc[-1] > w["SMA50"].iloc[-1])
            above50_prev[short(name)] = bool(w["Close"].iloc[-2] > w["SMA50"].iloc[-2])
        levels = tech.level_map(prices[t], w)
        supports = tech.nearest_levels(levels, "support", 3)
        resist = tech.nearest_levels(levels, "resistance", 3)
        for side, df in (("Resistance", resist), ("Support", supports)):
            for _, lv in df.iterrows():
                level_rows.append([short(name), (side, None), (lv["level"], None), (fmt.price(lv["price"]), lv["price"]),
                                   Table.pct(lv["distance"], color=True), (str(int(lv["confluence"])), int(lv["confluence"]))])
        struct_opts[name] = structure_chart(name, w, ev_by_ma, supports)

    sm = pd.DataFrame(summary)
    save(ctx, sm, "retracement_summary.csv")
    ev = pd.concat(events_all) if events_all else pd.DataFrame()
    if not ev.empty:
        save(ctx, ev, "retracement_events.csv")
    valid = sm.dropna(subset=["Avg 26W"]) if "Avg 26W" in sm else pd.DataFrame()
    robust = valid[valid["n26"] >= 5] if len(valid) else valid
    beat = int((valid["Avg 26W"] > valid["Baseline 26W"]).sum()) if len(valid) else 0
    bonf = 0.05 / max(len(robust), 1)
    any_bonf = bool((robust["p (26W)"] < bonf).any()) if len(robust) else False
    any_nom = bool((robust["p (26W)"] < 0.05).any()) if len(robust) else False
    best = robust.sort_values("p (26W)").iloc[0] if len(robust) else None
    best_txt = (f"{short(best['Asset'])} at the {best['Average'][:-1]}-week average: {pct(best['Avg 26W'])} vs {pct(best['Baseline 26W'])} "
                f"baseline over 26 weeks (p = {fmt.pval(best['p (26W)'])})" if best is not None else "")
    if any_bonf and beat > len(valid) / 2:
        verdict = Verdict("Supported", "supported", f"{beat} of {len(valid)} asset-average pairs beat their baseline, and at least one survives a multiple-testing correction. Best: {best_txt}.")
    elif beat > len(valid) / 2 or any_nom:
        verdict = Verdict("Mixed", "mixed", f"{beat} of {len(valid)} asset-average pairs beat their all-weeks baseline, but no pair is significant after correcting for {len(robust)} tests. Best: {best_txt}.")
    else:
        verdict = Verdict("Not supported", "rejected", f"Only {beat} of {len(valid)} pairs beat their baseline. Best: {best_txt}.")

    rows = []
    for _, r in sm.iterrows():
        rows.append([short(r["Asset"]), (r["Average"], int(r["Average"][:-1])), (str(int(r["Events"])), int(r["Events"])),
                     Table.pct(r.get("Avg 26W")), Table.pct(r.get("Baseline 26W")),
                     Table.pct(r.get("Hit rate 26W"), 0, False), Table.p(r.get("p (26W)")), Table.pct(r.get("Avg 52W")),
                     Table.pct(r.get("Max DD 13W")), Table.pct(r.get("Held 4W"), 0, False)])
    blocks = [Chart(C.variants(struct_opts, "Asset")),
              Tbl(Table(["Asset", "Average", "Events", "Avg 26W", "Baseline 26W", "Hit rate 26W", "p (26W)", "Avg 52W",
                         "Max drawdown, 13W", "Held 4W"], rows, title="Event study",
                        note="Returns from the close of the retest week. p is a one-sided random-entry permutation test (5,000 draws). Pairs with fewer than five events carry little weight."))]
    if not ev.empty:
        recent = ev.sort_values("date", ascending=False).head(12)
        blocks.append(Tbl(Table(["Week", "Asset", "Average", "Low vs. average", "13 weeks after", "26 weeks after", "52 weeks after"],
                                [[Table.date(r["date"]), (short(r["asset"]), None), (r["average"], None), Table.pct(r["low_vs_ma"]),
                                  Table.pct(r["fwd_13w"], color=True), Table.pct(r["fwd_26w"], color=True), Table.pct(r["fwd_52w"], color=True)]
                                 for _, r in recent.iterrows()], title="Most recent retests", text_cols=(0, 1, 2))))
    blocks.append(Tbl(Table(["Asset", "Side", "Level", "Price", "Distance", "Confluent levels"], level_rows,
                            title="Nearest levels above and below the latest close",
                            note=f"Confluent levels counts other tracked levels within {config.LEVEL_CONFLUENCE_TOL:.1%}. Explore every asset in the [asset explorer](../tools.html#explorer).",
                            text_cols=(0, 1, 2))))
    stats = [Stat("Pairs beating baseline", f"{beat} of {len(valid)}", "Average 26-week return after a retest")]
    if best is not None:
        stats.append(Stat("Strongest pair", f"{short(best['Asset'])}, {best['Average'][:-1]}-week average", f"{pct(best['Avg 26W'])} vs {pct(best['Baseline 26W'])}; p = {fmt.pval(best['p (26W)'])}"))
    by_asset = {}
    for x in testing_now:                       # "S&P 500 at the 50W SMA (721.67)" -> S&P 500: [50]
        who, level = x.split(" at the ")
        by_asset.setdefault(who, []).append(level.split("W")[0])
    testing_text = [f"{who} at the {_and(ns)}-week average{'s' if len(ns) > 1 else ''}" for who, ns in by_asset.items()]
    stats.append(Stat("Testing an average now", str(len(testing_now)), "; ".join(testing_text) or "None this week"))

    btc_name = asset_name("BTC-USD")
    home_opts = {k: v for k, v in struct_opts.items() if k in [asset_name(t) for t in ("BTC-USD", "ETH-USD", "SPY", "QQQ")]}
    ctx["home"]["tabs"]["trend"] = {
        "spec": C.variants(home_opts or struct_opts, "Asset", default=btc_name),
        "cards": [{"title": "Testing an average this week", "text": "; ".join(testing_text) + "." if testing_now else "No tracked asset is testing its 50, 100, or 200-week average."},
                  {"title": "Do retests pay?", "text": verdict.headline}]}
    ctx["snap"]["testing_now"] = testing_now
    ctx["snap"]["above50"] = above50_now
    ctx["snap_prev"]["above50"] = above50_prev
    btc_w = weekly.get("BTC-USD")
    if btc_w is not None and btc_w["SMA200"].notna().any():
        v = btc_w["Close"].iloc[-1] / btc_w["SMA200"].iloc[-1] - 1
        ctx["home"]["metrics"]["btc200"] = Stat("Bitcoin vs 200-week average", pct(v, 0),
                                                "Above" if v >= 0 else "Below", "up" if v >= 0 else "down",
                                                href="research/ma-retracements.html")
    return Study("ma-retracements", "Buying retracements to the 50, 100, and 200-week averages",
                 "When an asset in an uptrend pulls back to a major weekly moving average, do the returns that follow beat a randomly chosen week?",
                 "timing", verdict, stats, blocks, doc="02-weekly-moving-average-retracements.md",
                 card=f"{beat} of {len(valid)} pairs beat their baseline; {len(testing_now)} testing an average now.",
                 downloads=[("Event summary", "retracement_summary.csv"), ("Every retest", "retracement_events.csv")])


# ---------------------------------------------------------------------------
# 8. Fear and greed
# ---------------------------------------------------------------------------
CRYPTO_H = {"1 month": 30, "3 months": 91, "6 months": 182, "12 months": 365}
EQUITY_H = {"1 month": 21, "3 months": 63, "6 months": 126, "12 months": 252}
FG_TITLE = "Buying fear: testing fear and greed extremes"
FG_Q = "Do Bitcoin and U.S. stocks earn more after fearful sentiment readings, and does buying only in fear beat steady dollar-cost averaging?"


def fear_and_greed(ctx) -> Study:
    fred, prices, rf = ctx["fred"], ctx["prices"], ctx["rf"]
    cfg = sentiment.crypto_fear_greed()
    eq = sentiment.equity_fear_greed(prices, fred)
    efg, comps = eq if eq is not None else (None, None)
    ctx["sentiment"] = {"crypto": cfg, "equity": efg}
    pairs = []
    if cfg is not None:
        pairs += [("BTC-USD", cfg, CRYPTO_H, "Crypto Fear & Greed Index", 30), ("ETH-USD", cfg, CRYPTO_H, "Crypto Fear & Greed Index", 30)]
    if efg is not None:
        pairs += [("SPY", efg, EQUITY_H, "Equity fear-and-greed composite", 21), ("QQQ", efg, EQUITY_H, "Equity fear-and-greed composite", 21)]
    pairs = [p for p in pairs if p[0] in prices]
    if not pairs:
        return unavailable("fear-and-greed", FG_TITLE, FG_Q, "timing", "08-buying-fear.md", "Sentiment data was unavailable for this build.")

    cur_stats = []
    for label, s, key, href in (("Crypto Fear & Greed", cfg, "crypto_fng", "research/fear-and-greed.html"),
                                ("Equity fear and greed", efg, "equity_fng", "research/fear-and-greed.html")):
        if s is None or s.dropna().empty:
            continue
        s = s.dropna()
        reg = sentiment.classify(s.iloc[-1:]).iloc[0].capitalize()
        tone = "down" if "fear" in reg.lower() else "up" if "greed" in reg.lower() else ""
        ctx["home"]["metrics"][key] = Stat(label, f"{s.iloc[-1]:.0f}", reg, tone, href=href)
        ctx["snap"][key] = float(s.iloc[-1])
        prev = s[s.index <= s.index[-1] - pd.Timedelta(days=7)]
        if len(prev):
            ctx["snap_prev"][key] = float(prev.iloc[-1])
        cur_stats.append((label, s, reg))

    regime_opts, hist_opts, dca_opts, starts, ev_rows, recent, dca_rows, regime_all = {}, {}, {}, {}, [], [], [], []
    ef_results = []
    for t, sent, hz, iname, dd in pairs:
        name = short(asset_name(t))
        close = prices[t]["Close"].dropna()
        close = close[close.index >= sent.dropna().index[0] - pd.Timedelta(days=5)]
        tbl = sentiment.regime_table(close, sent, hz, "6 months")
        regime_all.append(tbl.assign(Asset=name))
        regime_opts[name] = C.bars(f"{name}: average return after each sentiment regime", tbl["Regime"].tolist(),
                                   {h: tbl[f"Avg {h}"].tolist() for h in hz}, fmt="pct", height=320,
                                   colors={"1 month": "s1", "3 months": "s3", "6 months": "s2", "12 months": "s7"},
                                   subtitle=f"Days classified by the {iname}; 'All days' is the baseline", x_label="Mood of the market that day", y_label="Average return")
        if t in ("BTC-USD", "SPY"):
            wk = close.resample("W-FRI").last()
            sw = sent.resample("W-FRI").last()
            hist_opts[name] = C.timeseries(f"{name} and the {iname.lower() if iname.startswith('Equity') else iname}", height=440, default="All", panels=[
                C.panel([C.line(name, wk, C.color_for(name))], fmt="price", log=True, weight=1.4, title=f"{name}, weekly, log scale", y_label="Price ($)"),
                C.panel([C.line(iname, sw, "s1", width=1.4)], fmt="idx", title="Sentiment index (below 25 = extreme fear, above 75 = extreme greed)",
                        hlines=[{"y": 25, "label": "Extreme fear"}, {"y": 75, "label": "Extreme greed"}], ymin=0, ymax=100, y_label="Index (0 to 100)")])
        for thr, lab in ((25, "Extreme fear (below 25)"), (45, "Fear (below 45)")):
            evt, summ = sentiment.event_study(close, sent, thr, hz, "6 months", dd, cooldown=dd)
            if summ.get("n", 0) == 0:
                continue
            ev_rows.append([name, (lab, thr), (str(summ["n"]), summ["n"]), Table.pct(summ.get("Avg 3 months")),
                            Table.pct(summ.get("Avg 6 months")), Table.pct(summ.get("Baseline 6 months")),
                            Table.pct(summ.get("Hit rate 6 months"), 0, False), Table.p(summ.get("p")),
                            Table.pct(summ.get("Avg further drawdown"))])
            if thr == 25:
                recent.append(evt.assign(Asset=name))
                ef_results.append({"name": name, **summ})
        if t in ("BTC-USD", "SPY"):
            curves, st_ = sentiment.dca_compare(close, sent, rf, rule="W-SUN" if t in config.CRYPTO else "W-FRI")
            if curves is not None:
                dca_opts[name] = C.timeseries(f"{name}: $100 a week on three rules", default="All", height=320, fmt="usd", log=True,
                                              series=[C.line(c, curves[c], k) for c, k in zip(curves.columns, ("s1", "s2", "s7"))],
                                              subtitle="Value of the account, log scale; waiting cash earns T-bill rates", y_label="Account value")
                dca_rows.append((name, curves, st_))
                starts[name] = sentiment.dca_start_dates(close, sent, rf, rule="W-SUN" if t in config.CRYPTO else "W-FRI")

    sig = [r for r in ef_results if r.get("n", 0) >= 5 and r.get("p", 1) < 0.05 and r["Avg 6 months"] > r["Baseline 6 months"]]
    beat = [r for r in ef_results if r.get("n", 0) >= 5 and r["Avg 6 months"] > r["Baseline 6 months"]]
    n = len([r for r in ef_results if r.get("n", 0) >= 5])
    dca_txt = plain = ""
    for name, curves, st_ in dca_rows:
        if name == "Bitcoin":
            diff = st_.iloc[-1]["Ending value"] / st_.iloc[0]["Ending value"] - 1
            side = "ahead of" if diff > 0 else "behind"
            dca_txt = f" Saving up and buying Bitcoin only in extreme fear ended {pct(abs(diff), 0, False)} {side} buying every week with the same money."
            plain = f"Saving up cash to buy Bitcoin only in extreme fear ended {pct(abs(diff), 0, False)} {side} just buying every week."
    if len(sig) > n / 2:
        verdict = Verdict("Supported", "supported", f"Entries into extreme fear beat random days significantly for {len(sig)} of {n} assets.{dca_txt}")
    elif sig or len(beat) > n / 2:
        verdict = Verdict("Mixed", "mixed", f"Entries into extreme fear beat the baseline for {len(beat)} of {n} assets, significantly for {len(sig)}.{dca_txt}")
    else:
        verdict = Verdict("Not supported", "rejected", f"Entries into extreme fear trailed the all-days baseline for {n - len(beat)} of {n} assets, and none was significant.{dca_txt}")

    stats = []
    for r in ef_results:
        if r["name"] in ("Bitcoin", "S&P 500"):
            stats.append(Stat(f"{r['name']} after extreme fear", pct(r["Avg 6 months"]),
                              f"6 months, vs {pct(r['Baseline 6 months'])} baseline; p = {fmt.pval(r['p'])}",
                              "up" if r["Avg 6 months"] > r["Baseline 6 months"] else "down"))
    for name, curves, st_ in dca_rows:
        if name == "Bitcoin":
            diff = st_.iloc[-1]["Ending value"] / st_.iloc[0]["Ending value"] - 1
            stats.insert(0, Stat("Bitcoin, saving up for extreme fear", pct(diff), "Ending value vs buying every week, same money in", "up" if diff > 0 else "down"))

    cur_table = Table(["Index", "Latest", "Regime", "30-day average", "1-year range"],
                      [[label, (f"{s.iloc[-1]:.0f}", float(s.iloc[-1])), (reg, None), (f"{s.iloc[-30:].mean():.0f}", None),
                        (f"{s[s.index >= s.index[-1] - pd.Timedelta(days=365)].min():.0f} to {s[s.index >= s.index[-1] - pd.Timedelta(days=365)].max():.0f}", None)]
                       for label, s, reg in cur_stats], title="Current readings", sortable=False, text_cols=(0, 2))
    blocks = [H2("Average returns after each reading"), Chart(C.variants(regime_opts, "Asset")), Tbl(cur_table)]
    if hist_opts:
        blocks += [H2("Sentiment history"), Chart(C.variants(hist_opts, "Market"))]
    blocks += [H2("Buying the first day of fear"),
               Tbl(Table(["Asset", "Entry into", "Events", "Avg 3 months", "Avg 6 months", "Baseline 6 months", "Hit rate 6 months",
                          "p (6 months)", "Further drawdown, next month"], ev_rows, title="Entries into fear and extreme fear",
                         note="Each event is the first day below the threshold, with re-entries inside a month ignored. p compares the events with 5,000 sets of random days.",
                         text_cols=(0, 1)))]
    if recent:
        rec = pd.concat(recent).sort_values("date", ascending=False).head(10)
        save(ctx, pd.concat(recent), "sentiment_events.csv")
        blocks.append(Tbl(Table(["Date", "Asset", "Index", "1 month", "3 months", "6 months", "12 months"],
                                [[Table.date(r["date"]), (r["Asset"], None), (f"{r['index']:.0f}", r["index"])] +
                                 [Table.pct(r.get(c), color=True) for c in ("1 month", "3 months", "6 months", "12 months")]
                                 for _, r in rec.iterrows()], title="Most recent entries into extreme fear", text_cols=(0, 1))))
    if dca_opts:
        dca_table_rows = []
        for name, curves, st_ in dca_rows:
            for _, r in st_.iterrows():
                dca_table_rows.append([name, (r["Rule"], None), (str(int(r["Weeks buying"])), r["Weeks buying"]),
                                       (f"${r['Contributed']:,.0f}", r["Contributed"]), (f"${r['Ending value']:,.0f}", r["Ending value"]),
                                       Table.pct(r["Money-weighted return"]), Table.pct(r["Average cost vs. average price"])])
        save(ctx, pd.concat([s.assign(Asset=n) for n, _, s in dca_rows]), "sentiment_dca.csv")
        name, _, st_ = dca_rows[0]
        ef, wins = st_.iloc[-1], starts[name]
        same_money = (f"Each rule sets aside the same $100 a week. When a rule isn't buying, its cash waits and earns interest. At the next fear reading, "
                      f"**all of it goes in at once**, so nobody is short on money. For {name} in extreme fear, the longest wait was {int(ef['Longest wait (weeks)'])} weeks "
                      f"and the largest catch-up buy was ${ef['Largest buy']:,.0f}.")
        when = (f"**Does the starting date matter?** I repeated it from every possible starting week. Waiting for extreme fear came out ahead in "
                + " and ".join(f"{(v > 0).sum()} of {len(v)} for {k}" for k, v in starts.items() if len(v)) + ".") if len(wins) else ""
        blocks = [H2("Same money, three rules"), P(same_money), Chart(C.variants(dca_opts, "Asset")),
                  Tbl(Table(["Asset", "Rule", "Weeks buying", "Contributed", "Ending value", "Money-weighted return", "Average cost vs. average price"],
                            dca_table_rows, title="Results", note="Try other thresholds and start years in the [DCA calculator](../tools.html#dca).",
                            text_cols=(0, 1)))] + ([P(when)] if when else []) + blocks
    if comps is not None and not comps.dropna(how="all").empty:
        last = comps.dropna(how="all").iloc[-1]
        blocks.append(Tbl(Table(["Equity composite component", "Score (0 = most fearful)"],
                                [[k, (f"{v:.0f}" if not np.isnan(v) else fmt.DASH, None if np.isnan(v) else float(v))] for k, v in last.items()],
                                sortable=False)))
    save(ctx, pd.concat(regime_all), "sentiment_regimes.csv")
    if cfg is not None:
        save(ctx, cfg.rename("value").to_frame().assign(regime=sentiment.classify(cfg)), "crypto_fear_greed.csv", index=True)
    if efg is not None:
        save(ctx, comps.assign(composite=efg).dropna(subset=["composite"]), "equity_fear_greed.csv", index=True)

    if hist_opts:
        ctx["home"]["tabs"]["sentiment"] = {
            "spec": C.variants(hist_opts, "Market"),
            "cards": [{"title": "Current readings", "text": "; ".join(f"{l}: {s.iloc[-1]:.0f} ({r.lower()})" for l, s, r in cur_stats) + "."},
                      {"title": "Does buying fear pay?", "text": verdict.headline}]}
    return Study("fear-and-greed", FG_TITLE, FG_Q, "timing", verdict, stats, blocks, doc="08-buying-fear.md",
                 card=verdict.headline.split(".")[0] + ".", plain=plain,
                 downloads=[("Regime returns", "sentiment_regimes.csv"), ("Entry events", "sentiment_events.csv"),
                            ("DCA results", "sentiment_dca.csv"), ("Crypto Fear & Greed history", "crypto_fear_greed.csv")])


# ---------------------------------------------------------------------------
# 14. Seasonality
# ---------------------------------------------------------------------------
SE_TITLE = "Seasonality: Sell in May and Uptober"
SE_Q = "Do calendar patterns in stock and Bitcoin returns, such as 'Sell in May' or Bitcoin's strong Octobers, survive significance testing?"


def seasonality_study(ctx) -> Study:
    prices, long = ctx["prices"], ctx["long"]
    sources = {}
    spy = long.get("SPY", prices.get("SPY"))
    if spy is not None:
        sources["S&P 500"] = spy["Close"]
    if "BTC-USD" in prices:
        sources["Bitcoin"] = prices["BTC-USD"]["Close"]
    if not sources:
        return unavailable("seasonality", SE_TITLE, SE_Q, "timing", "14-seasonality.md", "Price data was unavailable for this build.")
    bar_opts, heat_opts, month_rows, hw_rows, results = {}, {}, [], [], {}
    for name, close in sources.items():
        r = seasonality.monthly_returns(close)
        mt = seasonality.month_table(r)
        hm = seasonality.heatmap(r)
        hw, hs = seasonality.halloween(r)
        results[name] = {"r": r, "mt": mt, "hw": hs}
        years = f"{r.index[0]:%Y}–{r.index[-1]:%Y}"
        bar_opts[name] = C.bars(f"{name}: average return by calendar month, {years}", mt["Month"].tolist(),
                                {"Average": mt["Average"].tolist()}, fmt="pct", sign_colors=True, height=300,
                                subtitle="Bars above zero in teal, below in orange", x_label="Month", y_label="Average return")
        heat_opts[name] = C.heatmap(f"{name}: monthly returns by year", seasonality.MONTHS, [str(y) for y in hm.index],
                                    hm.to_numpy(), fmt="pct", vmax=float(np.nanpercentile(np.abs(hm.to_numpy()), 95)), x_label="Month", y_label="Year")
        for _, m in mt.iterrows():
            month_rows.append([name, (m["Month"], seasonality.MONTHS.index(m["Month"])), (str(m["Years"]), m["Years"]),
                               Table.pct(m["Average"], color=True), Table.pct(m["Median"]), Table.pct(m["Positive"], 0, False),
                               Table.num(m["t"], 2, True), Table.p(m["p"]), ("Yes" if m["Significant after Bonferroni"] else "No", None)])
        if hs:
            hw_rows.append([name, (str(hs["n"]), hs["n"]), Table.pct(hs["winter"]), Table.pct(hs["summer"]), Table.pct(hs["diff"]),
                            Table.pct(hs["share"], 0, False), Table.num(hs["t"], 2, True), Table.p(hs["p"])])
        save(ctx, mt, f"seasonality_{name.lower().replace(' ', '').replace('&', '')}.csv")

    sig_months = [(n, m["Month"]) for n, d in results.items() for _, m in d["mt"].iterrows() if m["Significant after Bonferroni"]]
    spy_hw = results.get("S&P 500", {}).get("hw", {})
    uptober = None
    if "Bitcoin" in results:
        r = results["Bitcoin"]["r"]
        uptober = {"avg": r[r.index.month == 10].mean(), "p": seasonality.month_permutation(r, 10),
                   "n": int((r.index.month == 10).sum()), "pos": (r[r.index.month == 10] > 0).mean()}
    hw_sig = bool(spy_hw) and spy_hw["p"] < 0.05
    if sig_months:
        verdict = Verdict("Mixed", "mixed", f"{len(sig_months)} month(s) stand out after a Bonferroni correction: " + ", ".join(f"{n} in {m}" for n, m in sig_months) + ". Calendar effects are fragile and often fade once published.")
    elif hw_sig:
        verdict = Verdict("Mixed", "mixed", f"No single month is significant after correction, but the S&P 500's November-to-April half beat May-to-October by {pct(spy_hw['diff'])} a year on average (p = {fmt.pval(spy_hw['p'])}).")
    else:
        bits = []
        if spy_hw:
            bits.append(f"the S&P 500's 'Sell in May' gap of {pct(spy_hw['diff'])} a year has p = {fmt.pval(spy_hw['p'])}")
        if uptober:
            bits.append(f"Bitcoin's average October of {pct(uptober['avg'])} has a permutation p of {fmt.pval(uptober['p'])}")
        verdict = Verdict("Not supported", "rejected", "No month survives a correction for 12 tests per asset; " + "; ".join(bits) + ".")
    stats = []
    if spy_hw:
        stats.append(Stat("Sell in May gap (S&P 500)", pct(spy_hw["diff"]), f"Nov–Apr minus May–Oct, {spy_hw['n']} years; p = {fmt.pval(spy_hw['p'])}"))
    if uptober:
        stats.append(Stat("Bitcoin in October", pct(uptober["avg"]), f"Positive {pct(uptober['pos'], 0, False)} of {uptober['n']} years; p = {fmt.pval(uptober['p'])}"))
    stats.append(Stat("Months significant after correction", str(len(sig_months)), "Across both assets, 24 tests"))
    blocks = [Chart(C.variants(bar_opts, "Asset")), Chart(C.variants(heat_opts, "Asset")),
              Tbl(Table(["Asset", "Month", "Years", "Average", "Median", "Positive", "t vs other months", "p", "Significant after correction"],
                        month_rows, title="Return by calendar month",
                        note="Welch's t-test of each month against all other months; the Bonferroni threshold for 12 months is p < 0.0042.",
                        text_cols=(0, 1, 8)))]
    if hw_rows:
        blocks.append(Tbl(Table(["Asset", "Years", "Nov–Apr average", "May–Oct average", "Difference", "Winter half ahead", "Paired t", "p"],
                                hw_rows, title="Sell in May: the two halves of the year", note="Each year's November-to-April return paired with the following May-to-October.")))
    return Study("seasonality", SE_TITLE, SE_Q, "timing", verdict, stats, blocks, doc="14-seasonality.md",
                 card=verdict.headline.split(";")[0] + ".",
                 downloads=[(f"{n} by month", f"seasonality_{n.lower().replace(' ', '').replace('&', '')}.csv") for n in results])
