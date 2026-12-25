"""Crypto studies: Bitcoin's halving cycle and its factor exposures."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import config, cycles, factors, fmt
from ..web import charts as C
from ..web.model import Chart, More, P, Row, Stat, Study, Table, Tbl, Verdict, unavailable
from .common import pct, save

# ---------------------------------------------------------------------------
# 12. The four-year cycle
# ---------------------------------------------------------------------------
HC_TITLE = "Bitcoin's four-year cycle"
HC_Q = "Do Bitcoin's tops and lows arrive on a regular schedule, and is it more regular than luck would give?"
HC_DOC = "12-halving-cycles.md"


def _join(items) -> str:
    items = [str(i) for i in items]
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])}{',' if len(items) > 2 else ''} and {items[-1]}"


def _span(values, digits: int = 0) -> str:
    lo, hi = f"{min(values):.{digits}f}", f"{max(values):.{digits}f}"
    return lo if lo == hi else f"{lo} to {hi}"


def halving_cycles(ctx) -> Study:
    prices = ctx["prices"]
    if "BTC-USD" not in prices:
        return unavailable("halving-cycles", HC_TITLE, HC_Q, "crypto", HC_DOC, "Bitcoin prices were unavailable for this build.")
    everything = cycles.full_history(prices["BTC-USD"]["Close"])
    close = everything[cycles.START:]
    t = cycles.cycle_table(close)
    if len(t) < 4:
        return unavailable("halving-cycles", HC_TITLE, HC_Q, "crypto", HC_DOC, "Not enough price history.")
    save(ctx, t, "bitcoin_cycles.csv")
    now, last = close.index[-1], t.iloc[-1]
    falling = not last["Low final"]
    up, down = t["Days up"] / 7, t["Days down"] / 7
    gaps = t["Days since last top"].dropna().astype(int).tolist()
    years = [g / 365.25 for g in gaps]
    past_falls = down[t["Low final"]].tolist()[-3:]
    luck, plain = cycles.luck_test(close), cycles.luck_test(close, shrinking=False)
    luck_full, plain_full = cycles.luck_test(everything), cycles.luck_test(everything, shrinking=False)
    p_since, p_full = luck.get("p_all", 1.0), luck_full.get("p_all", 1.0)
    count = {3: "three", 4: "four", 5: "five", 6: "six"}.get(len(gaps), str(len(gaps)))

    lately = f"Since Bitcoin became a billion-dollar market in 2013, its tops have come {_span(years, 1)} years apart"
    if p_since < 0.05 and p_full < 0.05:
        verdict = Verdict("Supported", "supported", f"{lately}. That's more regular than luck usually gives, even with the early years included.")
    elif p_since < 0.05:
        verdict = Verdict("Mixed", "mixed", f"{lately}, a closer match than luck usually gives. But that's only {count} gaps, and the pattern is less clear if you include Bitcoin's early years.")
    else:
        verdict = Verdict("Not supported", "rejected", f"{lately}, but random price histories often look just as regular.")

    touched = prices["BTC-USD"]["Low"][last["Top"]:].min()          # lowest price traded, not just the lowest close
    stats = [Stat("Top to top", f"{_span(years, 1)} years", f"The {count} gaps since 2013: {_join(f'{g:,}' for g in gaps)} days"),
             Stat("Low to top", f"{_span(up.dropna())} weeks", "Every full climb since 2015"),
             Stat("This fall so far" if falling else "Latest fall", pct(last["Fall"], 0),
                  f"{down.iloc[-1]:.0f} weeks to the lowest close, ${last['Low price']:,.0f} on {fmt.date(last['Low'])}. It traded as low as ${touched:,.0f}. The last three falls took {_span(past_falls)} weeks", "down")]

    day = "%Y-%m-%d"
    phases = [[f"{close.index[0]:{day}}", f"{t['Top'][0]:{day}}", "expand", ""]]
    for i, r in t.iterrows():
        if i:
            phases.append([f"{t['Low'][i - 1]:{day}}", f"{r['Top']:{day}}", "expand", f"{up[i]:.0f}"])
        phases.append([f"{r['Top']:{day}}", f"{r['Low']:{day}}", "contract", f"{down[i]:.0f}"])
    main = C.timeseries("Bitcoin's price since 2013, by phase", series=[C.line("Bitcoin", close, "ink", width=1.8)], fmt="price", log=True, height=420,
                        bands=phases, ranges=("5Y", "10Y", "All"), subtitle="Green: low to top. Orange: top to low. The numbers are weeks. Log scale", y_label="Price (U.S. dollars)")
    lengths = C.bars("How long each climb and fall lasted", [f"{d:%Y}" for d in t["Top"]],
                     {"Low to top": [None if np.isnan(v) else round(v) for v in up], "Top to low": [round(v) for v in down]}, fmt="int", labels=True, height=340,
                     colors={"Low to top": "expand", "Top to low": "contract"}, x_label="Year of the top", y_label="Weeks",
                     subtitle="The first climb began before this chart" + ("; the last fall may not be over" if falling else ""))
    lined = []
    for i in range(1, len(t)):
        start, end = t["Low"][i - 1], t["Low"][i]
        s = close[start:end].iloc[::7] / t["Top price"][i]
        s.index = (s.index - start).days / 7
        live = i == len(t) - 1 and falling
        lined.append(C.line(f"{start:%Y} to {'now' if live else f'{end:%Y}'}", s, ("s8", "s1", "s3", "s2")[(i - len(t)) % 4], numeric_x=True, width=2.6 if live else 1.6))
    longest = max((t["Low"][i] - t["Low"][i - 1]).days for i in range(1, len(t))) / 7
    overlay = C.timeseries("Each cycle, starting from its low", series=lined, numeric_x=True, x_fmt="week", fmt="pct", log=True, height=340,
                           hlines=[{"y": 1, "label": "Top"}], x_axis={"min": 0, "max": float(np.ceil(longest) + 2), "step": 52},
                           subtitle="Scaled so every top is 100%, because gains shrink each cycle. Log scale", x_label="Weeks since the low", y_label="Share of that cycle's top price")

    gains = [f"{g:,.0f}x" for g in t["Gain"].dropna()]
    size = P(f"**Why I only judge timing.** Each climb has been smaller than the last: {_join(gains)}. That's what you'd expect as Bitcoin gets bigger, so a smaller gain doesn't count against the pattern."
             if t["Gain"].dropna().is_monotonic_decreasing else
             f"**Why I only judge timing.** The climbs so far were {_join(gains)}. Gains tend to shrink as Bitcoin gets bigger, so their size doesn't count for or against the pattern.")

    def low_cell(r):
        return Table.date(r["Low"]) if r["Low final"] else (f"{fmt.date(r['Low'])} so far", pd.Timestamp(r["Low"]).value // 10**9)
    rows = [[Table.date(r["Top"]), (fmt.price(r["Top price"]), r["Top price"]), low_cell(r), (fmt.price(r["Low price"]), r["Low price"]),
             ("–" if np.isnan(r["Gain"]) else f"{r['Gain']:,.0f}x", None if np.isnan(r["Gain"]) else r["Gain"]), Table.pct(r["Fall"], 0),
             ("–" if np.isnan(r["Days since last top"]) else f"{r['Days since last top']:,.0f}", None)] for _, r in t.iterrows()]
    gr = cycles.green_red(close, t)
    gr_rows = [[Table.date(r["Top"]), (f"{r['Green']} of {r['Weeks up']}" if r["Weeks up"] else "–", None), (f"{r['Red']} of {r['Weeks down']}", None)] for _, r in gr.iterrows()]
    numbers = More("Every cycle in numbers",
                   Tbl(Table(["Top", "Price", "Low after it", "Price", "Gain from last low", "Fall to low", "Days since last top"], rows, title="Tops and lows", sortable=False, text_cols=(0, 2))),
                   Tbl(Table(["Top", "Green weeks on the way up", "Red weeks on the way down"], gr_rows, title="Green and red weeks", sortable=False,
                             note="A green week closed higher than the week before. The length of each phase has been steadier than the count of green weeks inside it.")))

    rp = cycles.replay(t)
    late = [abs(m) for m in rp[rp["Turn"] == "Top"]["Miss"].iloc[-2:]]
    rp_rows = [[(r["Turn"], None), Table.date(r["Guess"]), low_cell({"Low": r["Actual"], "Low final": r["Final"]}),
                ("on time" if r["Miss"] == 0 else f"{abs(r['Miss'])} days {'late' if r['Miss'] > 0 else 'early'}", r["Miss"])] for _, r in rp.iterrows()]
    real_time = More("Would it have worked in real time?",
                     P(f"The simplest test: guess that each climb or fall lasts exactly as long as the one before it. For the last two tops, that guess was off by {late[0]} and {late[1]} days. "
                       + (f"The current low is already {rp['Miss'].iloc[-1]} days past its guess. " if falling and rp["Miss"].iloc[-1] > 0 else "")
                       + "One catch: you only know a top was the top a year later."),
                     Tbl(Table(["Turn", "Guess", "What happened", "Arrived"], rp_rows, title="Copying the previous cycle", sortable=False, text_cols=(0, 1, 2))))

    share = lambda v: ("–" if v is None else (f"{v:.1%}" if v >= 0.001 else "under 0.1%"), None)  # noqa: E731
    luck_rows = [["Since 2013", share(luck.get("p_all")), share(plain.get("p_all"))],
                 ["Since 2010", share(luck_full.get("p_all")), share(plain_full.get("p_all"))]]
    before = cycles.cycle_table(everything)
    before = before[before["Top"] < cycles.START]
    early = "" if before.empty else (f"That leaves out one cycle: a top in {before['Top'].iloc[-1]:%B %Y} and a low {before['Days down'].iloc[-1] / 7:.0f} weeks later. "
                                     f"It ran much faster, with the next top just {(t['Top'].iloc[0] - before['Top'].iloc[-1]).days / 365.25:.1f} years after it. ")
    since = More("Why I start in 2013",
                 P("In its first years, Bitcoin was barely a market. One exchange, Mt. Gox, handled most of the trading, and at the June 2011 top all the Bitcoin in the world was worth about $190 million. "
                   "So I start when its total value first passed $1 billion, on March 30, 2013. Any cutoff from $200 million to $13 billion gives the same tops."),
                 P(f"{early}I chose 2013 after seeing that the early cycle didn't fit, and a cutoff picked after the fact can make a pattern look stronger than it is. "
                   "So I test it both ways, and the pattern has to pass both to be called Supported."))
    luck_more = More("How I tested it against luck",
                     P(f"I shuffled Bitcoin's own daily moves, in {cycles.BLOCK}-day chunks, into {cycles.SIMS:,} random price histories. In the main version, gains shrink and swings calm down over time, the way Bitcoin's have. "
                       "Then I found the tops in each one with the same rule and checked how often luck spaced them at least as evenly as the real ones."),
                     Tbl(Table(["Starting point", "Shrinking gains", "Plain shuffle"], luck_rows, title="How often luck was this regular", sortable=False,
                               note=f"Among random histories with at least {cycles.MIN_GAPS} gaps to compare. Below 5% is hard to put down to luck.")))

    hd = cycles.halving_days(t)
    tops = [f"{d:%Y} top" for d in t["Top"]]
    cell = lambda v: ("–" if np.isnan(v) else f"{v:,.0f}", None)  # noqa: E731
    yard = [("The previous low", t["Days up"]), ("The halving", hd), ("The previous top", t["Days since last top"])]
    yard_rows = [[n, *[cell(v) for v in s], (f"{np.ptp(s.iloc[-3:]):.0f} days", None)] for n, s in yard]
    best = min(yard, key=lambda y: np.ptp(y[1].iloc[-3:]))[0].lower()
    halving = More("Is it the halving?",
                   P(f"I tried three starting points. Over the last three cycles, counting from {best} lined up best"
                     + (", so that's where the chart above starts. " if best == "the previous low" else ". ")
                     + "Each of the last three halvings also came about 17 to 18 months after a low, so these prices can't show whether the halving causes the cycle or just falls at the same point in it."),
                   Tbl(Table(["Days to each top from", *tops, "Last three within"], yard_rows, title="Three ways to count", sortable=False)))

    blocks = [Chart(main), Row(Chart(lengths), Chart(overlay)), size, numbers, real_time, since, luck_more, halving]
    return Study("halving-cycles", HC_TITLE, HC_Q, "crypto", verdict, stats, blocks, doc=HC_DOC,
                 card=f"Since 2013, its tops have come {_span(years, 1)} years apart.",
                 downloads=[("Every cycle", "bitcoin_cycles.csv")])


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
                              series=[C.line("Bitcoin vs Nasdaq-100", rcorr["nasdaq"], "s3"), C.line("Bitcoin vs gold", rcorr["gold"], "s4")], y_label="Correlation (-1 to +1)")
    beta_chart = C.timeseries("Rolling 52-week standardized betas", fmt="num2", default="All", height=320, hlines=[{"y": 0}],
                              series=[C.line(factors.FACTORS[c], rb[c], k) for c, k in zip(factors.FACTORS, ("s3", "s4", "s1", "s7"))],
                              subtitle="Multiple regression of Bitcoin's weekly return; a beta of 0.5 means a one-standard-deviation move in the factor goes with half a standard deviation in Bitcoin", y_label="Standardized beta")
    r2_chart = C.timeseries("Share of Bitcoin's weekly variance explained", fmt="pct0", default="All", height=260,
                            series=[C.line("R², 52-week window", rb["r2"], "s1", area=True)], y_label="Share explained")
    rows = []
    for _, r in reg.iterrows():
        rows.append([r["Period"], (str(int(r["Weeks"])), r["Weeks"]), (f"{r['R²']:.0%}", r["R²"])]
                    + [(f"{fmt.num(r[n], 2, True)} (t {fmt.num(r[n + ' t'], 1, True)})", r[n]) for n in names])
    blocks = [Chart(corr_chart), Row(Chart(beta_chart), Chart(r2_chart)),
              Tbl(Table(["Period", "Weeks", "R²"] + names, rows, title="Standardized regression of Bitcoin's weekly return",
                        note="Factors: Nasdaq-100 (QQQ) and gold (GLD) log returns, the broad trade-weighted dollar's log change, and the weekly change in the 10-year TIPS yield. Ordinary least-squares standard errors.",
                        sortable=False))]
    ctx["snap"]["btc_qqq_corr"] = float(c52q)
    return Study("btc-factors", BF_TITLE, BF_Q, "crypto", verdict, stats, blocks, doc="13-btc-factors.md",
                 card=f"52-week correlation {c52q:+.2f} with the Nasdaq-100, {c52g:+.2f} with gold.",
                 downloads=[("Regression results", "btc_factor_regressions.csv"), ("Rolling betas", "btc_rolling_betas.csv")])
