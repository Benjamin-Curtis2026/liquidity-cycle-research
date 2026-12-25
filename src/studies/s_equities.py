"""Equity studies: the AI infrastructure baskets and hyperscaler capital spending."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import capex, config, fmt, themes
from ..web import charts as C
from ..web.model import Chart, H2, Row, Stat, Study, Table, Tbl, Verdict, unavailable
from .common import pct, save, weekly_close

THEME_COLORS = {"AI compute": "s1", "Software": "s5", "Photonics and optical networking": "s3",
                "Nuclear and power": "s4", "Crypto": "s2"}


# ---------------------------------------------------------------------------
# 4. AI infrastructure baskets
# ---------------------------------------------------------------------------
def ai_infrastructure(ctx) -> Study:
    prices, liq = ctx["prices"], ctx["liq"]
    if config.BENCHMARK not in prices:
        return unavailable("ai-infrastructure", "The AI infrastructure trade", "How do the layers of the AI build-out compare?",
                           "equities", "04-ai-infrastructure-trade.md", "Benchmark data was unavailable for this build.")
    bench = weekly_close(prices, config.BENCHMARK)
    indices = {}
    for name, members in config.THEMES.items():
        level, _ = themes.basket_index(prices, members)
        if not level.empty:
            indices[name] = level
    ctx["baskets"] = indices
    summary = themes.theme_summary(indices, bench, liq["net_liquidity"])
    save(ctx, summary, "theme_summary.csv")
    chart = C.timeseries("Thematic baskets against the Nasdaq-100", fmt="idx", log=True, rebase=True, default="3Y",
                         series=[C.line(k, v, THEME_COLORS.get(k)) for k, v in indices.items()]
                         + [C.line("Nasdaq-100 (QQQ)", bench, "muted", dash=True)],
                         subtitle="Equal-weight, rebalanced weekly; rebased to 100 at the start of the range, log scale", y_label="Value (start = 100)")
    ranked = summary.sort_values("26W", ascending=False)
    lead, lag = ranked.iloc[0], ranked.iloc[-1]
    bcol = f"Beta to {config.BENCHMARK} (3Y)"
    rel = f"Rel. to {config.BENCHMARK} 26W"
    rows = [[r["Theme"], Table.pct(r["4W"], color=True), Table.pct(r["13W"], color=True), Table.pct(r["26W"], color=True),
             Table.pct(r["52W"], color=True), Table.pct(r["YTD"], color=True), Table.pct(r[rel], color=True),
             Table.pct(r["From 52W high"]), Table.pct(r["vs 50W SMA"]), Table.pct(r["vs 200W SMA"]), Table.num(r[bcol]),
             Table.num(r["Liquidity corr."], 2, True)] for _, r in summary.iterrows()]
    member_rows = []
    for theme, members in config.THEMES.items():
        mt = themes.member_table(prices, members)
        for _, m in mt.iterrows():
            member_rows.append([m["Ticker"], (theme, None), Table.pct(m["13W"], color=True), Table.pct(m["52W"], color=True),
                                Table.pct(m["From 52W high"]), Table.pct(m["vs 50W SMA"]), Table.pct(m["vs 200W SMA"]),
                                Table.num(m["History (yrs)"], 1)])
    bars = C.bars("26-week return by basket", ranked["Theme"].tolist(), {"26 weeks": ranked["26W"].tolist()},
                  fmt="pct", horizontal=True, sign_colors=True, height=240, labels=True, x_label="Return over 26 weeks", y_label="Basket")
    above = summary[(summary["vs 50W SMA"] > 0) & (summary["vs 200W SMA"] > 0)]["Theme"].tolist()
    verdict = Verdict("Monitor", "monitor",
                      f"{lead['Theme']} leads over 26 weeks ({pct(lead['26W'])}); {lag['Theme']} lags ({pct(lag['26W'])}). "
                      f"{len(above)} of {len(summary)} baskets {'is' if len(above) == 1 else 'are'} above both the 50 and 200-week averages.")
    hb = summary.loc[summary[bcol].idxmax()] if summary[bcol].notna().any() else None
    stats = [Stat("Leader, 26 weeks", lead["Theme"], pct(lead["26W"]), "up"),
             Stat("Laggard, 26 weeks", lag["Theme"], pct(lag["26W"]), "down" if lag["26W"] < 0 else "")]
    if hb is not None:
        stats.append(Stat("Highest beta to the Nasdaq-100", hb["Theme"], f"{hb[bcol]:.2f}, three years of weekly returns"))
    blocks = [Chart(chart), Row(Chart(bars), Tbl(Table(["Theme", "26W"], [[r["Theme"], Table.pct(r["26W"], color=True)] for _, r in ranked.iterrows()],
                                                       title="Ranking", sortable=False))),
              Tbl(Table(["Theme", "4W", "13W", "26W", "52W", "YTD", "vs QQQ 26W", "From 52W high", "vs 50-week avg", "vs 200-week avg", "Beta", "Liquidity r"],
                        rows, title="Basket statistics", note="Liquidity r is the same-period correlation of four-week returns with four-week net-liquidity changes.")),
              Tbl(Table(["Ticker", "Basket", "13W", "52W", "From 52W high", "vs 50-week avg", "vs 200-week avg", "History (yrs)"],
                        member_rows, title="Constituents", text_cols=(0, 1)))]
    ctx["home"]["tabs"]["themes"] = {
        "spec": chart,
        "cards": [{"title": "Leadership", "text": verdict.headline},
                  {"title": "Capital spending", "text": ctx["home"].get("capex_text", "See the hyperscaler capex study for the spending behind the trade.")}]}
    return Study("ai-infrastructure", "The AI infrastructure trade",
                 "AI spending flows through chips, optical links, power, and software. Which layers are leading, and how sensitive is each to the market and to liquidity?",
                 "equities", verdict, stats, blocks, doc="04-ai-infrastructure-trade.md",
                 card=f"{lead['Theme']} leads ({pct(lead['26W'])} over 26 weeks); {lag['Theme']} lags.",
                 downloads=[("Basket statistics", "theme_summary.csv")])


# ---------------------------------------------------------------------------
# 10. Hyperscaler capex
# ---------------------------------------------------------------------------
CX_TITLE = "Hyperscaler capital spending and the AI trade"
def _q(period) -> str:
    """2026Q3 -> 'Q3 2026'."""
    return f"Q{period.quarter} {period.year}"


CX_Q = "How fast are five hyperscalers (Microsoft, Alphabet, Amazon, Meta, and Oracle) growing capital spending, how much of their cash flow does it absorb, and does it line up with the AI baskets?"
CO_COLORS = {"Microsoft": "s1", "Alphabet": "s3", "Amazon": "s2", "Meta": "s7", "Oracle": "s4"}


def ai_capex(ctx) -> Study:
    res = capex.company_capex()
    if res is None:
        return unavailable("ai-capex", CX_TITLE, CX_Q, "equities", "10-ai-capex.md", "SEC filing data was unavailable for this build.")
    cap, ocf = res
    full = cap.dropna(how="any")
    if full.empty:
        full = cap.dropna(thresh=max(1, cap.shape[1] - 1))
    total_q = cap.sum(axis=1, min_count=cap.shape[1])
    total_ttm = total_q.rolling(4, min_periods=4).sum()
    latest = total_ttm.dropna().index.max()
    out = cap.copy()
    out.index = out.index.astype(str)
    save(ctx, out.reset_index().rename(columns={"index": "quarter"}), "hyperscaler_capex.csv")
    to_ts = lambda s: pd.Series(s.to_numpy(), index=s.index.to_timestamp(how="end").normalize())  # noqa: E731
    # End the bar chart at the latest quarter every company has reported, so an early
    # fiscal-quarter filer (Oracle) does not show as a lone partial bar.
    end = full.index.max() if not full.empty else cap.index.max()
    recent = cap[(cap.index <= end) & (cap.index >= end - 19)]
    stacked = C.bars("Quarterly capital spending by company ($bn)", [_q(q) for q in recent.index],
                     {c: recent[c].round(2).tolist() for c in recent.columns}, fmt="num1", stacked=True, height=340,
                     colors=CO_COLORS, subtitle="Cash paid for property and equipment, calendar quarters, from 10-Q and 10-K filings", x_label="Quarter", y_label="Billions of dollars")
    ttm_chart = C.timeseries("Trailing four-quarter capital spending, all five companies", fmt="num",
                             series=[C.line("Total, trailing 12 months ($bn)", to_ts(total_ttm.dropna()), "s1", area=True)],
                             default="All", height=300, y_label="Billions of dollars")
    share = capex.capex_share_of_ocf(cap, ocf)
    share_chart = C.timeseries("Capital spending as a share of operating cash flow", fmt="pct", default="All", height=320,
                               series=[C.line(c, to_ts(share[c].dropna()), CO_COLORS.get(c)) for c in share.columns if share[c].notna().any()],
                               hlines=[{"y": 1, "label": "100%: spending all operating cash"}], subtitle="Trailing four quarters", y_label="Share of operating cash flow")
    stats, rows = [], []
    verdict_txt = "Capital spending data loaded."
    if latest is not None and pd.notna(latest):
        yoy = total_ttm.loc[latest] / total_ttm.shift(4).loc[latest] - 1 if latest - 4 in total_ttm.index else np.nan
        stats.append(Stat("Trailing 12-month capex", f"${total_ttm.loc[latest]:,.0f}bn", f"Five companies through {_q(latest)}"))
        if not np.isnan(yoy):
            stats.append(Stat("Year-over-year growth", pct(yoy, 0), "Trailing 12 months", "up" if yoy > 0 else "down", arrow=True))
        last_share = share.ffill().iloc[-1].dropna()             # each company's latest quarter, as in the table below
        if len(last_share):
            stats.append(Stat("Highest capex / cash flow", last_share.idxmax(), f"{pct(last_share.max(), 0, False)} of operating cash flow, four quarters to {_q(share[last_share.idxmax()].last_valid_index())}"))
        verdict_txt = (f"The five companies spent ${total_ttm.loc[latest]:,.0f}bn on property and equipment over the four quarters to {_q(latest)}"
                       + (f", {pct(yoy, 0)} from a year earlier." if not np.isnan(yoy) else "."))
        ctx["home"]["capex_text"] = verdict_txt
        tab = ctx["home"]["tabs"].get("themes")
        if tab and len(tab["cards"]) > 1:
            tab["cards"][1] = {"title": "Capital spending", "text": verdict_txt}
        ctx["home"]["metrics"]["capex"] = Stat("Hyperscaler capex, 12 months", f"${total_ttm.loc[latest]:,.0f}bn",
                                              f"{pct(yoy, 0)} y/y" if not np.isnan(yoy) else _q(latest),
                                              "up" if not np.isnan(yoy) and yoy > 0 else "", href="research/ai-capex.html")
        for c in cap.columns:
            q = cap[c].dropna()
            if len(q) < 8:
                continue
            t12 = q.rolling(4).sum()
            rows.append([c, (_q(q.index[-1]), None), (f"${q.iloc[-1]:,.1f}bn", q.iloc[-1]), (f"${t12.iloc[-1]:,.0f}bn", t12.iloc[-1]),
                         Table.pct(t12.iloc[-1] / t12.iloc[-5] - 1 if len(t12) > 4 else np.nan, 0),
                         Table.pct(share[c].dropna().iloc[-1] if share[c].notna().any() else np.nan, 0, False)])
    blocks = [Chart(stacked), Row(Chart(ttm_chart), Chart(share_chart)),
              Tbl(Table(["Company", "Latest quarter", "Quarter capex", "Trailing 12 months", "Growth, y/y", "Share of operating cash flow"],
                        rows, title="By company", text_cols=(0, 1)))]
    baskets = {k: v for k, v in ctx.get("baskets", {}).items() if k in ("AI compute", "Photonics and optical networking", "Nuclear and power")}
    if baskets and total_ttm.notna().sum() > 8:
        corr = capex.capex_vs_baskets(total_ttm, baskets)
        save(ctx, corr, "capex_vs_baskets.csv")
        blocks += [H2("Does spending growth line up with the baskets?"),
                   Tbl(Table(["Basket", "Same quarter r", "p", "Next quarter r", "p", "Quarters"],
                             [[r["Basket"], Table.num(r["Same quarter r"], 2, True), Table.p(r["Same quarter p"]),
                               Table.num(r["Next quarter r"], 2, True), Table.p(r["Next quarter p"]), (str(int(r["Quarters"])), r["Quarters"])]
                              for _, r in corr.iterrows()], title="Year-over-year capex growth vs. basket returns",
                             note="Pearson correlation of trailing-capex growth with the basket's return in the same and the following quarter. Few quarters, so read as descriptive."))]
    return Study("ai-capex", CX_TITLE, CX_Q, "equities", Verdict("Monitor", "monitor", verdict_txt), stats, blocks,
                 doc="10-ai-capex.md", card=verdict_txt, downloads=[("Quarterly capex by company", "hyperscaler_capex.csv")])
