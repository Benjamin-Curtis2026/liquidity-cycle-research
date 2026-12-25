"""Fed studies: the policy monitor and FOMC event study, and rate expectations with macro models."""
from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd

from .. import config, expectations, fed, fmt, snapshot
from ..web import charts as C
from ..web.model import Chart, H2, Row, Stat, Study, Table, Tbl, Verdict, unavailable
from .common import pct, save


FOMC_NAMES = {"BTC-USD": "Bitcoin", "QQQ": "Nasdaq-100", "SPY": "S&P 500", "TLT": "Long Treasuries"}


def _as_of(indicator: str, when) -> str:
    """Quarterly series show their quarter, everything else its month."""
    ts = pd.Timestamp(when)
    return f"Q{ts.quarter} {ts:%Y}" if indicator.startswith(("Real GDP", "Output gap")) else f"{ts:%b %Y}"


def _pp(x, d=2):
    return fmt.DASH if fmt._missing(x) else f"{x:.{d}f}%"


# ---------------------------------------------------------------------------
# 5. Fed policy monitor and FOMC event study
# ---------------------------------------------------------------------------
def fed_policy(ctx) -> Study:
    fred, prices, liq = ctx["fred"], ctx["prices"], ctx["liq"]
    table, _ = fed.policy_table(fred, liq["net_liquidity"])
    save(ctx, table, "policy_monitor.csv")
    fomc = fed.load_fomc_dates(fred.get("DFEDTARU"))
    today = pd.Timestamp(datetime.now(timezone.utc).date())
    upcoming = fomc[fomc["date"] > today]
    next_fomc = upcoming["date"].iloc[0] if len(upcoming) else None
    ctx["next_fomc"] = next_fomc
    done = fomc[fomc.get("decision", pd.Series("Hold", index=fomc.index)) != "Pending"]

    def val(label, col="Latest"):
        s = table.loc[table["Indicator"] == label, col]
        return float(s.iloc[0]) if len(s) else float("nan")

    upper = val("Fed funds target, upper bound (%)")
    spread = val("2-year minus fed funds (pp)")
    real = val("10-year real yield, TIPS (%)")
    last_dec = done.iloc[-1] if len(done) and "decision" in done else None
    dec_txt = ""
    if last_dec is not None:
        if last_dec["decision"] == "Hold":
            dec_txt = f"The {fmt.date(last_dec['date'])} decision held rates steady."
        else:
            verb = "raised" if last_dec["decision"] == "Hike" else "lowered"
            dec_txt = f"The {fmt.date(last_dec['date'])} decision {verb} the target range by {abs(int(last_dec['change_bp']))} bp."
    if spread < -0.25:
        read = "pricing cuts"
    elif spread > 0.25:
        read = "pricing hikes"
    else:
        read = "pricing little change"
    verdict = Verdict("Monitor", "monitor",
                      f"Target range upper bound {_pp(upper)}. {dec_txt} The 2-year yield sits {abs(spread):.2f} pp {'above' if spread >= 0 else 'below'} fed funds, consistent with markets {read} over two years."
                      + (f" Next decision: {fmt.date(next_fomc)}." if next_fomc is not None else ""))
    stats = [Stat("Fed funds, upper bound", _pp(upper), dec_txt.replace("The ", "").rstrip(".") or ""),
             Stat("2-year minus fed funds", f"{spread:+.2f} pp", f"Markets {read}", "warn" if abs(spread) > 0.25 else ""),
             Stat("10-year real yield", _pp(real), f"{val('10-year real yield, TIPS (%)', '13W change'):+.2f} pp over 13 weeks")]

    rates = C.timeseries("Policy rate and Treasury yields", fmt="rate", default="10Y", series=[
        C.line("Target, upper bound", fred["DFEDTARU"], "ink", step=True) if "DFEDTARU" in fred else None,
        C.line("2-year Treasury", fred["DGS2"], "s1") if "DGS2" in fred else None,
        C.line("10-year Treasury", fred["DGS10"], "s2") if "DGS10" in fred else None,
        C.line("10-year real (TIPS)", fred["DFII10"], "s3", dash=True) if "DFII10" in fred else None], hlines=[{"y": 0}], y_label="Interest rate")
    rates["panels"][0]["series"] = [s for s in rates["panels"][0]["series"] if s]
    curve_series = []
    if "T10Y2Y" in fred:
        curve_series.append(C.line("10-year minus 2-year", fred["T10Y2Y"], "s1"))
    if "DGS2" in fred and "DFF" in fred:
        d = pd.concat([fred["DGS2"], fred["DFF"]], axis=1).dropna()
        curve_series.append(C.line("2-year minus fed funds", d.iloc[:, 0] - d.iloc[:, 1], "s2"))
    curve = C.timeseries("Curve slope and market-implied direction", fmt="pp", default="10Y", height=300,
                         series=curve_series, hlines=[{"y": 0}],
                         subtitle="A negative 2-year minus fed funds spread is consistent with markets pricing cuts", y_label="Percentage points")

    trows = []
    usd = table["Indicator"].str.contains(r"\$bn")
    for (_, r), u in zip(table.iterrows(), usd):
        d = 0 if u else 2
        trows.append([r["Indicator"], Table.num(r["Latest"], d), Table.date(r["As of"]), Table.num(r["4W change"], d, True),
                      Table.num(r["13W change"], d, True), Table.num(r["52W change"], d, True)])

    ev_rows, raw, bar_series = [], [], {}
    groups = ["All decisions", "Cut", "Hold", "Hike"]
    for t in config.FOMC_TICKERS:
        if t not in prices:
            continue
        close = prices[t]["Close"]
        ev = fed.fomc_event_returns(close, done)
        if ev.empty:
            continue
        raw.append(ev.assign(asset=t))
        b1, b6 = fed.baseline_returns(close, 1).mean(), fed.baseline_returns(close, 6).mean()
        vals = []
        for g in groups:
            sub = ev if g == "All decisions" else ev[ev["decision"] == g]
            vals.append(sub["day0"].mean() if len(sub) else None)
            if len(sub):
                ev_rows.append([FOMC_NAMES.get(t, t), (g, groups.index(g)), (str(len(sub)), len(sub)), Table.pct(sub["day0"].mean(), 2, color=True),
                                Table.pct((sub["day0"] > 0).mean(), 0, False), Table.pct(sub["day0_to_5"].mean(), 2, color=True),
                                Table.pct(b1, 2), Table.pct(b6, 2)])
        bar_series[FOMC_NAMES.get(t, t)] = vals
    if raw:
        save(ctx, pd.concat(raw), "fomc_events.csv")
    blocks = [Chart(rates), Row(Chart(curve), Tbl(Table(["Indicator", "Latest", "As of", "4W", "13W", "52W"], trows,
                                                        title="Policy monitor", sortable=False)))]
    if bar_series:
        blocks += [H2("How markets move on decision days"),
                   Chart(C.bars("Average return on FOMC decision days", groups, bar_series, fmt="pct", height=300,
                                colors={"Bitcoin": "s2", "Nasdaq-100": "s3", "S&P 500": "s1", "Long Treasuries": "s8"},
                                subtitle="Prior close to decision-day close; statements are released at 2:00 p.m. ET", x_label="Type of decision", y_label="Average one-day return")),
                   Tbl(Table(["Asset", "Decision", "Count", "Decision day", "Days up", "Through 5 days later", "Any day", "Any 6 days"],
                             ev_rows, title="Decision-day returns", note="Average returns; the last two columns are the baseline for comparison. Hikes and cuts cluster in a few cycles, so their averages rest on few observations.",
                             text_cols=(0, 1)))]
    ctx["snap"]["fed_upper"] = upper
    return Study("fed-policy", "Fed policy monitor and FOMC event study",
                 "Where does Fed policy stand, what is the market pricing next, and how do Bitcoin, stocks, and long Treasuries move on decision days?",
                 "fed", verdict, stats, blocks, doc="05-fed-policy-monitor.md",
                 card=f"Upper bound {_pp(upper)}; 2-year yield {abs(spread):.2f} pp {'above' if spread >= 0 else 'below'} fed funds.",
                 downloads=[("Policy monitor", "policy_monitor.csv"), ("Decision-day returns", "fomc_events.csv")])


# ---------------------------------------------------------------------------
# 6. Rate expectations, policy rules, and recession risk
# ---------------------------------------------------------------------------
RE_TITLE = "Rate expectations, policy rules, and recession risk"
RE_Q = "What path for the federal funds rate are markets pricing, how does policy compare with Taylor-type rules, and what do the yield curve and labor market say about recession risk?"


def rate_expectations(ctx) -> Study:
    fred = ctx["fred"]
    current = float(fred["DFEDTARU"].dropna().iloc[-1]) if "DFEDTARU" in fred else float("nan")
    path = expectations.kalshi_rate_path(current) if not np.isnan(current) else None
    blocks, stats, fed_tools = [], [], []
    headline_bits = []
    meeting = path.iloc[0]["meeting"] if path is not None else ctx.get("next_fomc")
    buckets = {}
    if path is not None:
        first = path.iloc[0]
        buckets["Kalshi"] = expectations.to_buckets(pd.Series(first["dist"].to_numpy(), index=first["dist"].index - current))
    poly = expectations.polymarket_next_meeting(pd.Timestamp(meeting)) if meeting is not None else None
    if poly is not None:
        buckets["Polymarket"] = poly
    if path is not None:
        fan = C.timeseries("Market-implied path for the fed funds upper bound", fmt="rate", ranges=(), height=340, series=[
            C.band("10th to 90th percentile", path.set_index("meeting")["p10"], path.set_index("meeting")["p90"], "s1"),
            C.line("Expected", path.set_index("meeting")["expected"], "s1", width=2.4),
            C.line("Most likely", path.set_index("meeting")["mode"], "s3", dash=True)],
            hlines=[{"y": current, "label": f"Today {current:.2f}%"}], subtitle="From Kalshi contracts on each upcoming FOMC meeting", x_label="Fed meeting", y_label="Fed funds upper bound")
        for s in fan["panels"][0]["series"]:
            s["symbols"] = True
        dist_opts = {}
        for _, r in path.iterrows():
            d = r["dist"]
            d = d[d > 0.004]
            dist_opts[fmt.date(r["meeting"])] = C.bars(
                f"Probability distribution after the {fmt.date(r['meeting'])} meeting", [f"{lvl:.2f}%" for lvl in d.index],
                {"Probability": d.tolist()}, fmt="pct0", height=280, labels=True, colors={"Probability": "s1"},
                subtitle=f"Expected {r['expected']:.2f}%; today {current:.2f}%", x_label="Fed funds upper bound after the meeting", y_label="Probability")
        dist = C.variants(dist_opts, "Meeting")
        fed_tools = [fan, dist]
        ptab = Table(["Meeting", "Expected", "Most likely", "10th–90th percentile", "Below today", "Above today"],
                     [[Table.date(r["meeting"]), (f"{r['expected']:.2f}%", r["expected"]), (f"{r['mode']:.2f}% ({fmt.pct(r['mode_p'], 0, False)})", r["mode"]),
                       (f"{r['p10']:.2f}–{r['p90']:.2f}%", r["p10"]), Table.pct(r["p_lower"], 0, False), Table.pct(r["p_higher"], 0, False)]
                      for _, r in path.iterrows()], title="Implied path by meeting", sortable=False)
        save(ctx, path.drop(columns=["dist"]), "kalshi_rate_path.csv")
        long = pd.concat([pd.DataFrame({"meeting": r["meeting"], "upper_bound": r["dist"].index, "probability": r["dist"].to_numpy()})
                          for _, r in path.iterrows()])
        save(ctx, long, "kalshi_rate_distributions.csv")
        ctx["kalshi"] = path
        last = path.iloc[-1]
        stats.append(Stat(f"Expected rate by {last['meeting']:%b %Y}", f"{last['expected']:.2f}%",
                          f"{(last['expected'] - current) * 100:+.0f} bp from today; 80% range {last['p10']:.2f}–{last['p90']:.2f}%"))
        headline_bits.append(f"Kalshi implies an expected upper bound of {last['expected']:.2f}% by {last['meeting']:%B %Y}, {(last['expected'] - current) * 100:+.0f} bp from today.")
        ctx["snap"]["expected_last"] = float(last["expected"])
        ctx["snap"]["expected_last_meeting"] = str(last["meeting"].date())
    if buckets:
        src = "Kalshi" if "Kalshi" in buckets else next(iter(buckets))
        b = buckets[src]
        top = b.idxmax()
        phrase = expectations.BUCKET_PHRASES[top]
        p_txt = fmt.pct(b.max(), 0, False)
        headline_bits.insert(0, f"{src} prices {fmt.article(p_txt)} {p_txt} probability of {phrase} on {fmt.date(meeting)}.")
        stats.insert(0, Stat(snapshot.odds_label(top), p_txt, f"{src}, {fmt.date(meeting)}"))
        odds = C.bars(f"Odds for the {fmt.date(meeting)} decision", list(b.index), {k: v.tolist() for k, v in buckets.items()},
                      fmt="pct0", height=280, labels=True, colors={"Kalshi": "s1", "Polymarket": "s7"}, x_label="Decision", y_label="Probability")
        save(ctx, pd.DataFrame(buckets).rename_axis("Outcome").reset_index(), "next_meeting_odds.csv")
        ctx["home"]["metrics"]["fomc"] = Stat(snapshot.odds_label(top), p_txt, f"{src}, {fmt.date(meeting)}",
                                             href="research/rate-expectations.html")
        ctx["snap"]["next_meeting"] = str(pd.Timestamp(meeting).date())
        ctx["snap"]["top_outcome"] = top
        ctx["snap"]["top_p"] = float(b.max())
        ctx["snap"]["hold_p"] = float(b.get("Hold", np.nan))
        ctx["hero_fed"] = (p_txt, phrase, meeting)
        blocks.append(Row(Chart(odds), Chart(fed_tools[0]) if fed_tools else None) if fed_tools else Chart(odds))
        if fed_tools:
            blocks += [Chart(fed_tools[1]), Tbl(ptab)]
    else:
        blocks.append({"type": "p", "text": "Prediction-market data was unavailable for this build."})
    ctx["tools"]["fed"] = fed_tools

    tr = expectations.taylor_rules(fred)
    if tr is not None and not tr.empty:
        latest = tr.iloc[-1]
        base = next(iter(config.TAYLOR_RULES))
        taylor = C.timeseries("Policy rate vs. Taylor-type rules", fmt="rate", default="10Y", height=320,
                              series=[C.line("Fed funds target, midpoint", tr["actual"], "ink", step=True, width=2.4)]
                              + [C.line(n, tr[n], k, dash=i > 0) for i, (n, k) in enumerate(zip(config.TAYLOR_RULES, ("s1", "s3", "s2")))],
                              subtitle="Core PCE inflation and the output gap against CBO potential GDP", y_label="Interest rate")
        rows = [[n, (f"{r:.1f}%", r), (str(a), a), (str(b), b), Table.num(latest[n]), Table.num(latest["actual"]),
                 Table.num(latest["actual"] - latest[n], 2, True)] for n, (r, a, b) in config.TAYLOR_RULES.items()]
        save(ctx, tr.reset_index(), "taylor_rules.csv")
        gap = latest["actual"] - latest[base]
        stats.append(Stat("Taylor (1993) gap", f"{gap:+.2f} pp", f"{latest.name:%B %Y}: policy {'above' if gap > 0 else 'below'} the rule's {latest[base]:.2f}%",
                          "warn" if abs(gap) > 1 else ""))
        headline_bits.append(f"In {latest.name:%B}, policy was {abs(gap):.2f} pp {'above' if gap > 0 else 'below'} the original Taylor rule.")
        blocks += [H2("Policy rules"), Row(Chart(taylor), Tbl(Table(
            ["Rule", "r*", "Inflation weight", "Gap weight", "Prescribed", "Actual", "Actual minus rule"], rows,
            title=f"Inputs for {latest.name:%B %Y}", note=f"Core PCE inflation {latest['inflation']:.2f}%, output gap {latest['output_gap']:+.2f}%.",
            sortable=False)))]

    rp = expectations.recession_probability(fred)
    blocks.append(H2("Inflation, labor, and recession risk"))
    yoy = lambda s: (s.resample("MS").last() / s.resample("MS").last().shift(12) - 1)  # noqa: E731
    infl = [C.line(n, yoy(fred[k]), c) for k, n, c in (("CPIAUCSL", "CPI", "muted"), ("CPILFESL", "Core CPI", "s1"), ("PCEPILFE", "Core PCE", "s2")) if k in fred]
    labor_panels = []
    if "UNRATE" in fred:
        labor_panels.append(C.panel([C.line("Unemployment rate", fred["UNRATE"], "s1")], fmt="rate", title="Unemployment rate", y_label="% of labor force"))
    if "SAHMREALTIME" in fred:
        labor_panels.append(C.panel([C.line("Sahm rule", fred["SAHMREALTIME"], "s2")], fmt="pp", title="Real-time Sahm rule (0.50 = recession signal)",
                                    hlines=[{"y": 0.5, "label": "0.50"}], y_label="Percentage points"))
    charts_row = []
    if infl:
        charts_row.append(Chart(C.timeseries("Inflation, year over year", series=infl, fmt="pct", default="10Y", height=320,
                                             hlines=[{"y": 0.02, "label": "2% target"}], y_label="Change from a year earlier")))
    if labor_panels:
        charts_row.append(Chart(C.timeseries("Labor market", panels=labor_panels, default="10Y", height=320)))
    if charts_row:
        blocks.append(Row(*charts_row))
    if rp is not None and len(rp):
        rec_bands = C.spans(fred["USREC"] > 0.5) if "USREC" in fred else []
        blocks.append(Chart(C.timeseries("Probability of recession within 12 months", fmt="pct", default="All", height=300,
                                         series=[C.line("Yield-curve model", rp, "s8", area=True)], bands=rec_bands,
                                         hlines=[{"y": 0.3, "label": "30%"}], band_label="NBER recession",
                                         subtitle="Probit on the 10-year minus 3-month spread; shaded months are NBER recessions", y_label="Probability of recession")))
        stats.append(Stat("Recession probability", fmt.pct(rp.iloc[-1], 0, False), f"Yield-curve model, {rp.index[-1]:%B %Y}"))
        ctx["home"]["metrics"]["recession"] = Stat("Recession odds, 12 months", fmt.pct(rp.iloc[-1], 0, False),
                                                  "Yield-curve model", "up" if rp.iloc[-1] < 0.3 else "down",
                                                  href="research/rate-expectations.html")
        ctx["snap"]["recession_p"] = float(rp.iloc[-1])
        if len(rp) > 1:
            ctx["snap_prev"]["recession_p"] = float(rp.iloc[-2])
    mt = expectations.macro_table(fred)
    if not mt.empty:
        save(ctx, mt.drop(columns=["note"]), "macro_dashboard.csv")
        f = lambda v, u: (fmt.num(v, 0) if u == "k" else fmt.num(v, 2), None if fmt._missing(v) else float(v))  # noqa: E731
        blocks.append(Tbl(Table(["Indicator", "Latest", "As of", "3 months ago", "12 months ago"],
                                [[r["Indicator"], f(r["Latest"], r["unit"]), (_as_of(r["Indicator"], r["As of"]), None),
                                  f(r["3 months ago"], r["unit"]), f(r["12 months ago"], r["unit"])] for _, r in mt.iterrows()],
                                title="Macro dashboard", sortable=False)))
        ctx["macro_table"] = mt

    if fed_tools:
        ctx["home"]["tabs"]["fed"] = {"spec": fed_tools[0],
                                      "cards": [{"title": "Next decision", "text": headline_bits[0] if headline_bits else ""},
                                                {"title": "Policy and recession risk", "text": " ".join(headline_bits[1:])}]}
    verdict = Verdict("Monitor", "monitor", " ".join(headline_bits) or "Rate-expectation data was unavailable for this build.")
    return Study("rate-expectations", RE_TITLE, RE_Q, "fed", verdict, stats, blocks, doc="06-rate-expectations-and-macro.md",
                 card=headline_bits[0] if headline_bits else verdict.headline,
                 downloads=[("Implied path", "kalshi_rate_path.csv"), ("Distributions by meeting", "kalshi_rate_distributions.csv"),
                            ("Taylor rules", "taylor_rules.csv"), ("Macro dashboard", "macro_dashboard.csv")])
