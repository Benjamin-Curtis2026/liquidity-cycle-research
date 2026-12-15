"""Crypto studies: Bitcoin's halving cycle and its factor exposures."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import config, cycles, factors, fmt
from ..web import charts as C
from ..web.model import Chart, H2, Row, Stat, Study, Table, Tbl, Verdict, unavailable
from .common import pct, save

# ---------------------------------------------------------------------------
# 12. Halving cycles
# ---------------------------------------------------------------------------
HC_TITLE = "Bitcoin's four-year halving cycle"
HC_Q = "Has Bitcoin followed a repeatable path after each halving, peaking 12 to 18 months later, and where does the current cycle stand?"
CYCLE_COLORS = {"2016 halving": "s1", "2020 halving": "s3", "2024 halving": "s2"}


def halving_cycles(ctx) -> Study:
    prices = ctx["prices"]
    if "BTC-USD" not in prices:
        return unavailable("halving-cycles", HC_TITLE, HC_Q, "crypto", "12-halving-cycles.md", "Bitcoin prices were unavailable for this build.")
    close = prices["BTC-USD"]["Close"]
    p = cycles.paths(close)
    tbl = cycles.cycle_table(close)
    if tbl.empty:
        return unavailable("halving-cycles", HC_TITLE, HC_Q, "crypto", "12-halving-cycles.md", "Not enough price history.")
    save(ctx, tbl, "halving_cycles.csv")
    current = tbl.iloc[-1]
    cur_name = f"{current['Cycle']} halving"
    days_now = int(current["Days elapsed"])
    overlay = C.timeseries("Bitcoin indexed to 100 on each halving day", numeric_x=True, x_fmt="day", fmt="idx", log=True, height=400,
                           series=[C.line(n, s, CYCLE_COLORS.get(n), numeric_x=True, width=2.4 if n == cur_name else 1.6) for n, s in p.items()],
                           vlines=[{"x": 0, "label": "Halving"}, {"x": 365, "label": "1 year"}, {"x": 548, "label": "18 months"},
                                   {"x": days_now, "label": "Today"}],
                           subtitle="Days before and after each halving; log scale")
    done = tbl[tbl["Status"] == "Complete"]
    rows = [[r["Cycle"], Table.date(r["Halving"]), (fmt.price(r["Price at halving"]), r["Price at halving"]), (r["Status"], None),
             Table.date(r["Peak date"]), (str(int(r["Days to peak"])), r["Days to peak"]), Table.pct(r["Halving to peak"], 0),
             Table.pct(r["Peak to trough"], 0), Table.pct(r["+1 year"], 0), Table.pct(r["+18 months"], 0), Table.pct(r["+2 years"], 0)]
            for _, r in tbl.iterrows()]
    pc = cycles.path_correlation(p, cur_name)
    window_ok = len(done) > 0 and done["Days to peak"].between(365, 640).all()
    cur_peak_in_window = 365 <= current["Days to peak"] <= 640
    if window_ok and cur_peak_in_window and days_now > 640:
        verdict = Verdict("Mixed", "mixed", f"Every completed cycle peaked {int(done['Days to peak'].min())} to {int(done['Days to peak'].max())} days after its halving, and the current cycle's high so far came on day {int(current['Days to peak'])}. The pattern has held, but {len(tbl)} cycles cannot establish a rule.")
    elif window_ok:
        verdict = Verdict("Mixed", "mixed", f"Completed cycles peaked {int(done['Days to peak'].min())} to {int(done['Days to peak'].max())} days after the halving; the current cycle is on day {days_now}, so it has not yet confirmed or broken the pattern. With {len(tbl)} cycles, this is a pattern, not a tested rule.")
    else:
        verdict = Verdict("Not supported", "rejected", f"Peaks came {', '.join(str(int(d)) for d in done['Days to peak'])} days after the halving, outside a consistent window.")
    next_h = pd.Timestamp(config.NEXT_HALVING_ESTIMATE)
    stats = [Stat("Current cycle", f"Day {days_now}", f"Since the {pd.Timestamp(current['Halving']):%B %Y} halving; next expected around {next_h:%B %Y}"),
             Stat("Cycle high so far", pct(current["Halving to peak"], 0), f"Day {int(current['Days to peak'])}, {fmt.date(current['Peak date'])}"),
             Stat("From cycle high", pct(close.iloc[-1] / current["Peak"] - 1, 0), f"Prior cycles fell {', '.join(pct(v, 0) for v in done['Peak to trough'])} peak to trough",
                  "down")]
    blocks = [Chart(overlay),
              Tbl(Table(["Cycle", "Halving", "Price at halving", "Status", "Peak date", "Days to peak", "Halving to peak", "Peak to trough",
                         "+1 year", "+18 months", "+2 years"], rows, title="Cycle by cycle", sortable=False, text_cols=(0, 3))),
              {"type": "p", "text": "Price data begins in September 2014, so the 2012 halving is excluded; it would add a fourth cycle with a similar peak timing (about 12 months)."}]
    if not pc.empty:
        blocks.append(Tbl(Table(["Compared with", "Days compared", "Path correlation", "Weekly-change correlation"],
                                [[r["Compared with"], (str(r["Days compared"]), r["Days compared"]), Table.num(r["Path correlation"], 2, True),
                                  Table.num(r["Weekly-change correlation"], 2, True)] for _, r in pc.iterrows()],
                                title="How closely the current cycle tracks earlier ones",
                                note="Path correlation compares log price levels from the halving to today; it is high for any two trending series. Weekly-change correlation is the stricter test.",
                                sortable=False)))
    return Study("halving-cycles", HC_TITLE, HC_Q, "crypto", verdict, stats, blocks, doc="12-halving-cycles.md",
                 card=f"Day {days_now} of the current cycle; earlier cycles peaked on days {', '.join(str(int(d)) for d in done['Days to peak'])}.",
                 downloads=[("Cycle table", "halving_cycles.csv")])


# ---------------------------------------------------------------------------
# 13. Digital gold or tech stock
# ---------------------------------------------------------------------------
BF_TITLE = "Digital gold or tech stock?"
BF_Q = "Does Bitcoin trade more like a technology stock or like gold, and how sensitive is it to the dollar and real yields?"


def btc_factors(ctx) -> Study:
    df = factors.factor_data(ctx["prices"], ctx["fred"])
    if df is None or len(df) < 120:
        return unavailable("btc-factors", BF_TITLE, BF_Q, "crypto", "13-btc-factors.md", "Factor data was unavailable for this build.")
    reg = factors.regression_table(df)
    save(ctx, reg, "btc_factor_regressions.csv")
    rb = factors.rolling_betas(df)
    rcorr = factors.rolling_corr(df)
    save(ctx, rb.reset_index(), "btc_rolling_betas.csv")
    cq, cg = rcorr["nasdaq"].iloc[-1], rcorr["gold"].iloc[-1]
    c52q = df["btc"].iloc[-52:].corr(df["nasdaq"].iloc[-52:])
    c52g = df["btc"].iloc[-52:].corr(df["gold"].iloc[-52:])
    if c52q > c52g + 0.1:
        tag = "Trades like tech"
    elif c52g > c52q + 0.1:
        tag = "Trades like gold"
    else:
        tag = "Neither clearly"
    full = reg.iloc[0]
    names = list(factors.FACTORS.values())
    strongest = max(names, key=lambda n: abs(full[n]))
    verdict = Verdict(tag, "monitor",
                      f"Over the last 52 weeks Bitcoin's weekly returns correlate {c52q:+.2f} with the Nasdaq-100 and {c52g:+.2f} with gold. "
                      f"Across the full sample the four factors explain {full['R²']:.0%} of its weekly variance; the Nasdaq-100 is "
                      f"{'the largest' if strongest == 'Nasdaq-100' else 'not the largest'} exposure.")
    stats = [Stat("Correlation with Nasdaq-100", f"{c52q:+.2f}", "Last 52 weeks"),
             Stat("Correlation with gold", f"{c52g:+.2f}", "Last 52 weeks"),
             Stat("Variance explained", f"{full['R²']:.0%}", f"Four factors, {full['Period']}")]
    corr_chart = C.timeseries("Rolling 26-week correlation of weekly returns", fmt="num2", default="All", height=320, hlines=[{"y": 0}],
                              series=[C.line("Bitcoin vs Nasdaq-100", rcorr["nasdaq"], "s3"), C.line("Bitcoin vs gold", rcorr["gold"], "s4")])
    beta_chart = C.timeseries("Rolling 52-week standardized betas", fmt="num2", default="All", height=320, hlines=[{"y": 0}],
                              series=[C.line(factors.FACTORS[c], rb[c], k) for c, k in zip(factors.FACTORS, ("s3", "s4", "s1", "s7"))],
                              subtitle="Multiple regression of Bitcoin's weekly return; a beta of 0.5 means a one-standard-deviation move in the factor goes with half a standard deviation in Bitcoin")
    r2_chart = C.timeseries("Share of Bitcoin's weekly variance explained", fmt="pct0", default="All", height=260,
                            series=[C.line("R², 52-week window", rb["r2"], "s1", area=True)])
    rows = []
    for _, r in reg.iterrows():
        rows.append([r["Period"], (str(int(r["Weeks"])), r["Weeks"]), (f"{r['R²']:.0%}", r["R²"])]
                    + [(f"{r[n]:+.2f} (t {r[n + ' t']:+.1f})", r[n]) for n in names])
    blocks = [Chart(corr_chart), Row(Chart(beta_chart), Chart(r2_chart)),
              Tbl(Table(["Period", "Weeks", "R²"] + names, rows, title="Standardized regression of Bitcoin's weekly return",
                        note="Factors: Nasdaq-100 (QQQ) and gold (GLD) log returns, the broad trade-weighted dollar's log change, and the weekly change in the 10-year TIPS yield. Ordinary least-squares standard errors.",
                        sortable=False))]
    ctx["snap"]["btc_qqq_corr"] = float(c52q)
    return Study("btc-factors", BF_TITLE, BF_Q, "crypto", verdict, stats, blocks, doc="13-btc-factors.md",
                 card=f"52-week correlation {c52q:+.2f} with the Nasdaq-100, {c52g:+.2f} with gold.",
                 downloads=[("Regression results", "btc_factor_regressions.csv"), ("Rolling betas", "btc_rolling_betas.csv")])
