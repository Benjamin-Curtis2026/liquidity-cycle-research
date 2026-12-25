"""Liquidity studies: US net liquidity, the regime-and-trend rules, and global liquidity."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as st

from .. import backtest, config, fmt, globalliq, liquidity
from ..web import charts as C
from ..web.model import Chart, H2, P, Row, Stat, Study, Table, Tbl, Verdict, unavailable
from .common import asset_name, bn, hypothesis_verdict, pct, save, short, signed_bn, weekly_close


# ---------------------------------------------------------------------------
# 1. Net liquidity and risk assets
# ---------------------------------------------------------------------------
def net_liquidity(ctx) -> Study:
    liq, prices = ctx["liq"], ctx["prices"]
    nl = liq["net_liquidity"]
    last = liq.dropna(subset=["impulse_bn"]).iloc[-1]
    asof = last.name - pd.Timedelta(days=2)
    bands = C.spans(liq["regime"] == "Contracting")

    main = C.timeseries(
        "Fed total assets and net liquidity", fmt="bn", default="5Y", bands=bands,
        subtitle="Shaded weeks: net liquidity below its level 13 weeks earlier (contracting)",
        series=[C.line("Fed total assets", liq["fed_assets"], "muted"), C.line("Net liquidity", nl, "s1")], y_label="U.S. dollars")
    drains = C.timeseries(
        "Drains on bank reserves", fmt="bn", default="5Y", height=280,
        series=[C.line("Treasury General Account", liq["tga"], "s3"), C.line("Overnight reverse repo", liq["rrp"], "s2")], y_label="U.S. dollars")

    compare_series = [C.line("Net liquidity", nl, "s1")]
    for t in ("BTC-USD", "QQQ"):
        if t in prices:
            name = short(asset_name(t))
            compare_series.append(C.line(name, weekly_close(prices, t), C.color_for(name)))
    compare = C.timeseries("Net liquidity, Bitcoin, and the Nasdaq-100", series=compare_series, fmt="idx",
                           log=True, rebase=True, default="3Y", bands=bands,
                           subtitle="Rebased to 100 at the start of the selected range, log scale", y_label="Value (start = 100)")

    tables, rolling = {}, {}
    for t in config.LEAD_LAG_ASSETS:
        if t in prices:
            cw = weekly_close(prices, t)
            name = short(asset_name(t))
            tables[name] = liquidity.lead_lag(nl, cw)
            rolling[name] = liquidity.rolling_correlation(nl, cw).dropna()
    n_tests = sum(len(v) for v in tables.values())
    bonf = 0.05 / n_tests if n_tests else np.nan

    blocks = [Chart(main)]
    stats = [
        Stat("Net liquidity", bn(last["net_liquidity"]), f"Fed balance sheet as of {fmt.date(asof)}"),
        Stat("13-week change", signed_bn(last["impulse_bn"]), f"{pct(last['impulse_pct'])}; {str(last['regime']).lower()}",
             "up" if last["impulse_bn"] >= 0 else "down", arrow=True),
    ]
    best = None
    if tables:
        leads = tables[next(iter(tables))]["lead_weeks"].tolist()
        lag_bars = C.bars("Correlation of net liquidity changes with later returns", [f"+{w}w" for w in leads],
                          {k: v["corr"].tolist() for k, v in tables.items()}, fmt="r", height=300,
                          subtitle="Four-week log changes on non-overlapping blocks; bars right of +0w test whether liquidity leads", x_label="Weeks after the liquidity change", y_label="Correlation")
        long = pd.concat([t.assign(asset=k) for k, t in tables.items()], ignore_index=True)
        save(ctx, long, "lead_lag.csv")
        cands = long[long["lead_weeks"] >= 4].dropna(subset=["corr"])
        if len(cands):
            best = cands.loc[cands["corr"].idxmax()]
        any_bonf = bool(((long["p_value"] < bonf) & (long["corr"] > 0) & (long["lead_weeks"] >= 4)).any())
        any_nom = bool(((long["p_value"] < 0.05) & (long["corr"] > 0)).any())
        rows = []
        for lead in leads:
            row = [f"+{lead} weeks"]
            for k, t in tables.items():
                r = t[t["lead_weeks"] == lead].iloc[0]
                row.append((f"{fmt.num(r['corr'], 2, True)} (p {fmt.pval(r['p_value'])})", r["corr"]))
            rows.append(row)
        lag_table = Table(["Asset return measured"] + list(tables), rows, title="Lead-lag correlations",
                          note=f"{n_tests} tests; the Bonferroni threshold is p < {bonf:.4f}.", sortable=False)
        best_txt = (f"{best['asset']} at +{int(best['lead_weeks'])} weeks: r = {best['corr']:+.2f}, p = {fmt.pval(best['p_value'])}"
                    if best is not None else "no positive lead")
        verdict = hypothesis_verdict(
            any_bonf, any_nom,
            f"At least one lead survives a Bonferroni correction for {n_tests} tests. Strongest: {best_txt}.",
            f"Some correlations clear p < 0.05 on their own, but none survives a correction for {n_tests} tests. Strongest lead: {best_txt}.",
            f"No lead from 4 to 24 weeks is significant, even before correcting for {n_tests} tests. Strongest: {best_txt}.")
        if best is not None:
            stats.append(Stat("Strongest lead", f"r = {best['corr']:+.2f}", f"{best['asset']}, +{int(best['lead_weeks'])} weeks, p = {fmt.pval(best['p_value'])}"))
        blocks += [H2("Does liquidity lead prices?"), Chart(lag_bars), Tbl(lag_table)]
    else:
        verdict = Verdict("Data unavailable", "unavailable", "Price data was unavailable for this build.")

    blocks += [H2("Liquidity and prices"), Chart(compare)]
    if rolling:
        roll = C.timeseries("Rolling 52-week correlation of four-week changes",
                            series=[C.line(k, v, C.color_for(k)) for k, v in rolling.items()],
                            fmt="num2", hlines=[{"y": 0}], default="All", height=280,
                            subtitle="Descriptive only: overlapping windows overstate precision", y_label="Correlation (-1 to +1)")
        blocks += [Row(Chart(drains), Chart(roll))]
    liq.reset_index().to_csv(ctx["tables"] / "net_liquidity.csv", index=False)

    ctx["home"]["metrics"]["net_liquidity"] = Stat(
        "Net liquidity", bn(last["net_liquidity"]),
        f"{signed_bn(last['impulse_bn'])} over 13 weeks", "up" if last["impulse_bn"] >= 0 else "down",
        href="research/net-liquidity.html", arrow=True)
    ctx["home"]["tabs"]["liquidity"] = {
        "spec": compare,
        "cards": [{"title": f"Regime: {str(last['regime']).lower()}",
                   "text": f"Net liquidity is {bn(last['net_liquidity'])}, {signed_bn(last['impulse_bn'])} over 13 weeks "
                           f"({pct(last['impulse_pct'])}). Shaded weeks mark contracting liquidity."},
                  {"title": "What the tests say", "text": verdict.headline}]}
    ctx["snap"]["liq_regime"] = str(last["regime"])
    ctx["snap"]["net_liq"] = float(last["net_liquidity"])
    ctx["snap"]["liq_impulse_pct"] = float(last["impulse_pct"])
    hist = liq.dropna(subset=["impulse_bn"])
    if len(hist) > 1:
        ctx["snap_prev"]["net_liq"] = float(hist["net_liquidity"].iloc[-2])
        ctx["snap_prev"]["liq_regime"] = str(hist["regime"].iloc[-2])

    return Study("net-liquidity", "Net liquidity and risk assets",
                 "Does the Fed's net liquidity lead Bitcoin and the Nasdaq-100, and at what horizon?",
                 "liquidity", verdict, stats, blocks, doc="01-net-liquidity-and-risk-assets.md",
                 card=f"Net liquidity {bn(last['net_liquidity'])}, {str(last['regime']).lower()}. " + (
                     f"Best lead r = {best['corr']:+.2f} ({best['asset']})." if best is not None else ""),
                 downloads=[("Weekly net liquidity", "net_liquidity.csv"), ("Lead-lag results", "lead_lag.csv")])


# ---------------------------------------------------------------------------
# 3. Liquidity regime and trend rules
# ---------------------------------------------------------------------------
def regime_model(ctx) -> Study:
    prices, liq, rf = ctx["prices"], ctx["liq"], ctx["rf"]
    if rf is None:
        return unavailable("regime-model", "Liquidity regime and trend: a rules-based test",
                           "Does holding risk assets only when liquidity or the trend is supportive improve risk-adjusted returns?",
                           "liquidity", "03-liquidity-regime-and-trend.md", "T-bill data was unavailable for this build.")
    curves_opts, stat_rows, sub_rows, cond_rows, sig_rows, results, splits = {}, [], [], [], [], [], []
    colors = {"Buy and hold": "muted", f"Trend (above {config.TREND_MA}-week average)": "s1",
              "Liquidity (expanding)": "s3", "Liquidity and trend": "s2"}
    all_stats = []
    for t in config.REGIME_TEST_ASSETS:
        if t not in prices:
            continue
        name = asset_name(t)
        cw = weekly_close(prices, t)
        signals = backtest.build_signals(cw, liq["expanding"])
        curves, stats_df, rets = backtest.run_backtest(cw, signals, rf)
        if stats_df.empty:
            continue
        all_stats.append(stats_df.assign(asset=name))
        curves_opts[name] = C.timeseries(f"{name}: growth by rule, after costs",
                                         series=[C.line(k, curves[k], colors.get(k)) for k in curves],
                                         fmt="idx", log=True, rebase=True, default="All",
                                         subtitle="Rebased to 100 at the start of the selected range, log scale", y_label="Value (start = 100)")
        for _, r in stats_df.iterrows():
            stat_rows.append([name, (r["Strategy"], None), Table.pct(r["CAGR"], sign=False), Table.pct(r["Volatility"], sign=False),
                              Table.num(r["Sharpe"]), Table.pct(r["Max drawdown"]), Table.pct(r["Time invested"], 0, sign=False),
                              (str(int(r["Switches"])), int(r["Switches"]))])
        sub = backtest.subperiod_sharpe(rets)
        halves = list(sub.columns[1:])
        splits.append(f"{short(name)} at {sub.attrs['split']:%B %Y}")
        for _, r in sub.iterrows():
            sub_rows.append([name, (r["Strategy"], None)] + [Table.num(r[c]) for c in halves])
        ret = (cw / cw.shift(1) - 1).rename("ret")
        df = pd.concat([ret, liq["expanding"].shift(1).reindex(ret.index).rename("exp")], axis=1).dropna()
        a, b = df.loc[df["exp"] == 1, "ret"], df.loc[df["exp"] == 0, "ret"]
        if len(a) > 20 and len(b) > 20:
            tstat, p = st.ttest_ind(a, b, equal_var=False)
            cond_rows.append([name, (str(len(a)), len(a)), Table.pct(a.mean() * 52), (str(len(b)), len(b)),
                              Table.pct(b.mean() * 52), Table.num(tstat), Table.p(p)])
        state = []
        for k, v in signals.items():
            if k == "Buy and hold" or not v.notna().any():
                continue
            state.append(("Invested" if v.dropna().iloc[-1] == 1 else "T-bills", None))
        sig_rows.append([name] + state)
        bh, combo = stats_df.iloc[0], stats_df[stats_df["Strategy"] == "Liquidity and trend"].iloc[0]
        results.append({"name": name, "bh": bh, "combo": combo})

    if not results:
        return unavailable("regime-model", "Liquidity regime and trend: a rules-based test",
                           "Does holding risk assets only when liquidity or the trend is supportive improve risk-adjusted returns?",
                           "liquidity", "03-liquidity-regime-and-trend.md", "Price data was unavailable for this build.")
    pd.concat(all_stats).to_csv(ctx["tables"] / "regime_backtests.csv", index=False)
    dd_cut = sum(r["combo"]["Max drawdown"] > r["bh"]["Max drawdown"] for r in results)
    sh_up = sum(r["combo"]["Sharpe"] > r["bh"]["Sharpe"] for r in results)
    n = len(results)
    if dd_cut == n and sh_up == n:
        verdict = Verdict("Supported", "supported", f"The combined rule raised the Sharpe ratio and cut the maximum drawdown for all {n} assets.")
    elif dd_cut == n:
        verdict = Verdict("Mixed", "mixed", f"The combined rule cut the worst drawdown for all {n} assets but raised the Sharpe ratio for only {sh_up} of {n}: it mainly trades return for a smoother ride.")
    else:
        verdict = Verdict("Not supported", "rejected", f"The combined rule cut drawdowns for {dd_cut} of {n} assets and raised the Sharpe ratio for {sh_up} of {n}.")
    stats = [Stat(f"{short(r['name'])} max drawdown", pct(r["combo"]["Max drawdown"], 0),
                  f"vs {pct(r['bh']['Max drawdown'], 0)} buy and hold; Sharpe {r['combo']['Sharpe']:.2f} vs {r['bh']['Sharpe']:.2f}",
                  "up" if r["combo"]["Max drawdown"] > r["bh"]["Max drawdown"] else "down") for r in results]
    strat_cols = [k for k in colors if k != "Buy and hold"]
    blocks = [
        Chart(C.variants(curves_opts, "Asset")),
        Tbl(Table(["Asset", "Strategy", "CAGR", "Volatility", "Sharpe", "Max drawdown", "Time invested", "Switches"],
                  stat_rows, title="Performance by rule", note=f"Weekly, {config.COST_BPS} bp per switch; cash earns the 3-month T-bill rate.",
                  text_cols=(0, 1))),
        Row(Tbl(Table(["Asset", "Strategy"] + halves, sub_rows, title="Sharpe ratio by half of the sample",
                      note=f"Each asset's own history, cut in two: {', '.join(splits)}. An edge in only one half is more likely to reflect one episode.", text_cols=(0, 1))),
            Tbl(Table(["Asset", "Expanding weeks", "Expanding, annualized", "Contracting weeks", "Contracting, annualized", "Welch t", "p"],
                      cond_rows, title="Returns in the week after each liquidity reading", note="Average weekly return, times 52."))),
        Tbl(Table(["Asset"] + strat_cols, sig_rows, title="Signals as of the latest week", sortable=False, text_cols=tuple(range(len(strat_cols) + 1)))),
    ]
    return Study("regime-model", "Liquidity regime and trend: a rules-based test",
                 "Does holding Bitcoin, the Nasdaq-100, or semiconductors only when liquidity is expanding, the trend is up, or both, improve risk-adjusted returns after costs?",
                 "liquidity", verdict, stats, blocks, doc="03-liquidity-regime-and-trend.md",
                 card=f"Drawdowns cut for {dd_cut} of {n} assets; Sharpe ratio higher for {sh_up} of {n}.",
                 downloads=[("Backtest statistics", "regime_backtests.csv")])


# ---------------------------------------------------------------------------
# 11. Global liquidity
# ---------------------------------------------------------------------------
GL_TITLE = "Global central-bank liquidity and Bitcoin"
GL_Q = "Do the Fed, ECB, and Bank of Japan balance sheets, measured together in dollars, lead Bitcoin better than U.S. liquidity alone?"


def global_liquidity(ctx) -> Study:
    fred, prices, liq = ctx["fred"], ctx["prices"], ctx["liq"]
    df = globalliq.global_balance_sheets(fred)
    if df is None or "BTC-USD" not in prices:
        return unavailable("global-liquidity", GL_TITLE, GL_Q, "liquidity", "11-global-liquidity.md",
                           "Central-bank or exchange-rate data was unavailable for this build.")
    save(ctx, df.reset_index().rename(columns={"index": "month"}), "global_liquidity.csv")
    btc_m = globalliq.monthly_close(prices["BTC-USD"]["Close"])
    us_m = globalliq._month_end(liq["net_liquidity"])
    measures = {"Global (USD)": df["total"], "Global (constant FX)": df["total_const_fx"],
                "U.S. net liquidity": us_m, "Fed assets": df["fed"]}
    tables = {k: globalliq.lead_lag_monthly(v, btc_m) for k, v in measures.items()}
    long = pd.concat([t.assign(measure=k) for k, t in tables.items()], ignore_index=True)
    save(ctx, long, "global_liquidity_lead_lag.csv")
    n_tests = len(long)
    bonf = 0.05 / n_tests
    leads = long[long["lead_months"] >= 1].dropna(subset=["corr"])
    best = leads.loc[leads["corr"].idxmax()] if len(leads) else None
    any_bonf = bool(((leads["p_value"] < bonf) & (leads["corr"] > 0)).any()) if len(leads) else False
    any_nom = bool(((long["p_value"] < 0.05) & (long["corr"] > 0)).any())
    best_txt = (f"{best['measure']} at +{int(best['lead_months'])} months, r = {best['corr']:+.2f}, p = {fmt.pval(best['p_value'])}"
                if best is not None else "none")
    verdict = hypothesis_verdict(
        any_bonf, any_nom,
        f"At least one global-liquidity lead survives a correction for {n_tests} tests. Strongest: {best_txt}.",
        f"Some monthly correlations clear p < 0.05 alone but none survives a correction for {n_tests} tests. Strongest lead: {best_txt}.",
        f"No measure leads Bitcoin significantly at one to six months. Strongest: {best_txt}.")
    dec = globalliq.decomposition(df)
    last = df.iloc[-1]
    stats = [Stat("Global central-bank assets", bn(last["total"]), f"Fed, ECB, and BoJ, {last.name:%B %Y}")]
    if dec:
        stats.append(Stat("12-month change", signed_bn(dec["total"]),
                          f"{signed_bn(dec['balance_sheet'])} balance sheets, {signed_bn(dec['currency'])} currency",
                          "up" if dec["total"] >= 0 else "down", arrow=True))
    if best is not None:
        stats.append(Stat("Strongest lead", f"r = {best['corr']:+.2f}", f"{best['measure']}, +{int(best['lead_months'])} months"))

    totals = C.timeseries("Fed, ECB, and Bank of Japan assets in U.S. dollars", fmt="bn", default="10Y",
                          series=[C.line("Total", df["total"], "s1"),
                                  C.line("Total at today's exchange rates", df["total_const_fx"], "muted", dash=True)],
                          subtitle="The dashed line removes currency effects", y_label="U.S. dollars")
    parts = C.timeseries("By central bank", fmt="bn", default="10Y", height=420,
                         series=[C.line("Federal Reserve", df["fed"], "s1"), C.line("European Central Bank", df["ecb"], "s3"),
                                 C.line("Bank of Japan", df["boj"], "s4")], y_label="U.S. dollars")
    g_yoy, b_yoy = globalliq.yoy(df["total"]), globalliq.yoy(btc_m)
    yoy_chart = C.timeseries("Year-over-year growth", default="10Y", height=420, panels=[
        C.panel([C.line("Global liquidity", g_yoy, "s1")], fmt="pct", title="Global central-bank assets (USD)", hlines=[{"y": 0}], y_label="Yearly change"),
        C.panel([C.line("Bitcoin", b_yoy, "s2")], fmt="pct", title="Bitcoin", hlines=[{"y": 0}], y_label="Yearly change")])
    lead_labels = [f"+{m}m" for m in tables[next(iter(tables))]["lead_months"]]
    bars = C.bars("Correlation of monthly liquidity changes with later Bitcoin returns", lead_labels,
                  {k: v["corr"].tolist() for k, v in tables.items()}, fmt="r", height=300,
                  colors={"Global (USD)": "s1", "Global (constant FX)": "s7", "U.S. net liquidity": "s3", "Fed assets": "muted"}, x_label="Months after the liquidity change", y_label="Correlation")
    lead_months = tables[next(iter(tables))]["lead_months"].tolist()
    rows = []
    for k, t in tables.items():
        row = [k]
        for m in lead_months:
            r = t[t["lead_months"] == m].iloc[0]
            row.append((f"{fmt.num(r['corr'], 2, True)} (p {fmt.pval(r['p_value'])})", r["corr"]))
        rows.append(row)
    n_months = int(min(t["n"].min() for t in tables.values()))
    blocks = [Chart(totals),
              Row(Chart(parts), Chart(yoy_chart)),
              H2("Does global liquidity lead Bitcoin?"), Chart(bars),
              Tbl(Table(["Measure"] + [f"+{int(m)}m" for m in lead_months], rows, title="Monthly lead-lag tests",
                        note=f"Correlation (p-value) with Bitcoin's return the given number of months later; at least {n_months} months each. "
                             f"{n_tests} tests; Bonferroni threshold p < {bonf:.4f}.", sortable=False))]
    return Study("global-liquidity", GL_TITLE, GL_Q, "liquidity", verdict, stats, blocks, doc="11-global-liquidity.md",
                 card=f"{bn(last['total'])} across three central banks; strongest lead r = {best['corr']:+.2f}." if best is not None else verdict.headline,
                 downloads=[("Monthly balance sheets", "global_liquidity.csv"), ("Lead-lag results", "global_liquidity_lead_lag.csv")])
