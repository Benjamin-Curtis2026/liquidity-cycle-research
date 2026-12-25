"""Does sector momentum still work? A century-long test with a clean holdout."""
from __future__ import annotations

import pandas as pd

from .. import config, data, fmt, momentum, sectors
from ..web import charts as C
from ..web.model import H2, Chart, More, P, Row, Stat, Study, Table, Tbl, Verdict, unavailable
from .common import save

MO_TITLE = "Does sector momentum still work?"
MO_Q = "For most of the last century, the sectors that led over the past year tended to keep leading. Do they still?"
DOC = "16-sector-momentum.md"
# Final result of a retired model, from its last build in December 2026 (see the methodology for the code)
MACRO_MODEL = {"right": 744, "calls": 1494}


def _p1(v) -> str:
    return fmt.pct(v, 1, False)


def verdict_for(b: dict, a: dict) -> Verdict:
    early, late = sectors.backtest_result(b), sectors.backtest_result(a)
    since = (f"From 1927 to 2005, betting on the past year's leaders and against its laggards was right {_p1(b['hit'])} of the time. "
             f"Since 2006 it has been right {_p1(a['hit'])}")
    if late == "Beats random picks":
        return Verdict("Still works", "supported", since + ", still better than chance.")
    if early == "Beats random picks":
        return Verdict("Faded", "faded", since + ", close enough to a coin flip that it could be luck.")
    return Verdict("Not supported", "rejected", since + ". Neither period clearly beats chance.")


def sector_momentum(ctx) -> Study:
    inputs = data.load_sector_inputs()
    W = sectors.weekly_closes(inputs["prices"])
    panel, mkt, source = sectors.history_panel(inputs.get("french", {}), W)
    if source != "french":
        return unavailable("sector-momentum", MO_TITLE, MO_Q, "timing", DOC, "The long-run industry data was unavailable for this build.")
    r = momentum.run(panel, mkt, W)
    b, a, f = r["before"], r["after"], r["funds"]
    verdict = verdict_for(b, a)

    stats = [
        Stat("1927 to 2005", f"{_p1(b['hit'])} right", f"Random picks: {_p1(b['rand_lo'])} to {_p1(b['rand_hi'])}"),
        Stat("Since 2006", f"{_p1(a['hit'])} right", f"Random picks: {_p1(a['rand_lo'])} to {_p1(a['rand_hi'])}"),
    ]
    if f:
        stats.append(Stat("Real sector funds since 2006", f"{_p1(f['hit'])} right", f"Average edge {fmt.pct(f['edge'], 2)} per call"))

    rolling = C.timeseries("Share of calls that were right, trailing 10 years",
                           series=[C.line("Right", r["rolling"], "s1", area=False)], fmt="pct", height=360,
                           subtitle="Past year's top three sectors to beat the market, bottom three to trail it; 50% is a coin flip",
                           hlines=[{"y": 0.5, "label": "Coin flip"}], ranges=("20Y", "50Y", "All"), default="All", y_label="Share of calls right")
    growth = C.timeseries("Leaders minus laggards, growth of 100", series=[C.line("Leaders minus laggards", r["growth"], "s1")],
                          fmt="num", log=True, height=340, rebase=True, ranges=("10Y", "20Y", "50Y", "All"), default="All",
                          subtitle="Own the past year's three best sectors against its three worst; no trading costs; log scale", y_label="Value (start = 100)")
    eras = C.bars("Average edge per call by period", [n for n, _ in r["eras"]], {"Edge": [s["edge"] for _, s in r["eras"]]},
                  fmt="pct", sign_colors=True, height=340, labels=False,
                  subtitle="How far the average call moved the right way over three months", x_label="Period", y_label="Average edge per call")

    names = list(r["table"])
    seven = C.bars("Seven signals, before and since 2006", names,
                   {"1927 to 2005": [r["table"][k][0]["hit"] - 0.5 for k in names], "Since 2006": [r["table"][k][1]["hit"] - 0.5 for k in names]},
                   fmt="pct1", horizontal=True, height=460, colors={"1927 to 2005": "s1", "Since 2006": "s2"},
                   subtitle="Share of calls that were right, in points above or below a 50% coin flip", x_label="Points above or below 50%", y_label="Signal")
    g = r["grid"]
    lo = min(float(x.min().min()) for x in g.values())
    hi = max(float(x.max().max()) for x in g.values())
    span = max(abs(hi - 0.5), abs(0.5 - lo))
    heat = {label: C.heatmap(f"Every version of the rule, {label.lower()}", [f"{h} mo" for h in momentum.HOLDS],
                             [f"Past {n} month{'s' if n > 1 else ''}" for n in momentum.LOOKBACKS], g[key].to_numpy(), fmt="pct1",
                             vmin=0.5 - span, vmax=0.5 + span, height=390,
                             subtitle="Share right. Rows: how far back to rank sectors. Columns: how long each call is held", x_label="How long each call is held", y_label="How far back sectors are ranked")
            for label, key in (("Since 2006", "after"), ("1927 to 2005", "before"))}
    worse = int((g["after"] < g["before"]).sum().sum())
    cells = g["after"].size

    dr, de = r["drop_right"], r["drop_edge"]
    if sectors.backtest_result(a) == "Beats random picks":
        sure = "It still beats chance since 2006, so there is no fade to explain."
    else:
        sure = (f"**What the data supports:** the effect has faded since 2006, to a level luck alone could explain. **What it doesn't prove:** that it's gone for good. "
                f"A drop this size in the hit rate would show up by luck about {max(1, round(dr['p'] * 100))}% of the time, and the drop in the average edge "
                f"{'is within what chance would explain' if de['p'] > 0.1 else 'is also hard to put down to chance'}. "
                + (f"The pattern is consistent, though: {worse} of {cells} versions of the rule did worse after 2006." if worse >= 0.75 * cells else
                   f"Across {cells} versions of the rule, {worse} did worse after 2006."))

    def row(label, s):
        return [label, f"{s['calls']:,}", Table.pct(s["hit"], 1, False), (f"{_p1(s['rand_lo'])} to {_p1(s['rand_hi'])}", s["rand_lo"]),
                Table.pct(s["edge"], 2, color=True), Table.p(s["p"]), sectors.backtest_result(s)]
    rows = [row(n, s) for n, s in r["eras"]] + [row("All of 1927–2005", b), row("All since 2006", a)] + ([row("Real funds since 2006", f)] if f else [])
    sig_rows = [[k, Table.pct(x["hit"], 1, False), Table.pct(x["edge"], 2, color=True), Table.num(x["rank"], 3, True),
                 Table.pct(y["hit"], 1, False), Table.pct(y["edge"], 2, color=True), Table.num(y["rank"], 3, True)] for k, (x, y) in r["table"].items()]
    now = r["now"]
    k = config.SECTOR_TOP_N
    now_rows = [[(config.SECTORS.get(t, t), None), Table.pct(v, color=True), Table.pct(v - r["now_spy"], color=True),
                 "Leader" if i < k else "Laggard" if i >= len(now) - k else "–"] for i, (t, v) in enumerate(now.items())]

    blocks = [
        P("**The idea:** winners keep winning. Every month, rank the sectors by their return over the past year. Expect the top three to beat the market "
          "over the next three months and the bottom three to trail it. If momentum is real, those calls should be right clearly more than half the time."),
        Chart(rolling), Row(Chart(growth), Chart(eras)),
        H2("Is the fade real?", "fade"), P(sure),
        P("**A more complicated model did no better.** I also built one that added interest rates, credit, oil, and Fed liquidity to momentum. "
          f"From 2006 to 2026 it was right {_p1(MACRO_MODEL['right'] / MACRO_MODEL['calls'])} of the time on {MACRO_MODEL['calls']:,} calls."),
        More("How I picked the rule",
             P("Testing many ideas and showing only the best one makes luck look like skill. So I tested seven published signals on 1927 to 2005 only, "
               f"picked the strongest, {momentum.LEAD}, and only then checked it on the years since 2006. That is also where the site's sector-fund tests begin."),
             Chart(seven),
             Tbl(Table(["Signal", "Right, 1927–2005", "Edge", "Ranking score", "Right, since 2006", "Edge", "Ranking score"], sig_rows, title="All seven signals",
                       note="The ranking score decided the pick, because it judges the order of all ten sectors, not just the six called: 0 is no skill, 1 is perfect. "
                            f"The winner's edge from 1927 to 2005 has a p-value {'below 0.001' if b['p'] < 0.001 else 'of ' + fmt.pval(b['p'])}; after seven tries, the bar for standing out is about 0.007.", sortable=False))),
        More("Does the answer change with different settings?", Chart(C.variants(heat, "Period"))),
        More("Results by period",
             Tbl(Table(["Period", "Calls", "Right", "Random picks", "Average edge per call", "p-value", "Result"], rows, title="12-month momentum by period",
                       text_cols=(0, 6), sortable=False,
                       note="Edge is the return against the market over three months, with the sign flipped for sectors expected to trail. "
                            "The last row uses the actual sector funds, graded against the S&P 500 after 13 weeks."))),
        More("Where sectors stand today",
             Tbl(Table(["Sector", "Past year", "vs S&P 500", "Momentum says"], now_rows, title="Sectors ranked by the past year",
                       note=f"Total return over the 52 weeks to {fmt.date(W.index[-1])}. Shown for reference, not as a recommendation.",
                       text_cols=(0, 3), sortable=False))),
    ]
    out = pd.DataFrame([{"period": n, **{c: s[c] for c in ("calls", "hit", "rand_lo", "rand_hi", "edge", "p")}} for n, s in
                        r["eras"] + [("1927-2005", b), ("since 2006", a)] + ([("sector funds since 2006", f)] if f else [])])
    save(ctx, out, "sector_momentum_periods.csv")
    save(ctx, pd.DataFrame([{"signal": n, "right_before": x["hit"], "edge_before": x["edge"], "p_before": x["p"],
                             "right_since": y["hit"], "edge_since": y["edge"], "p_since": y["p"]} for n, (x, y) in r["table"].items()]),
         "sector_momentum_signals.csv")
    return Study("sector-momentum", MO_TITLE, MO_Q, "timing", verdict, stats, blocks, doc=DOC,
                 card=f"Right {_p1(b['hit'])} of the time from 1927 to 2005, and {_p1(a['hit'])} since 2006.",
                 plain={"Still works": "It has worked for decades, and it still beats chance today.",
                        "Faded": "It worked for decades. Since 2006 it has been close to a coin flip."}.get(verdict.tag, "It has not clearly beaten chance."),
                 downloads=[("Results by period (CSV)", "sector_momentum_periods.csv"), ("All seven signals (CSV)", "sector_momentum_signals.csv")])
