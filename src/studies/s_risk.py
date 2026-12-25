"""Portfolio and risk studies: cross-asset conditions and Bitcoin in a 60/40 portfolio."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import config, fmt, portfolio, risk
from ..stats import perf_stats
from ..web import charts as C
from ..web.model import Chart, H2, Row, Stat, Study, Table, Tbl, Verdict, unavailable
from .common import pct, save


# ---------------------------------------------------------------------------
# 7. Cross-asset risk and financial conditions
# ---------------------------------------------------------------------------
def cross_asset_risk(ctx) -> Study:
    fred, prices, rf = ctx["fred"], ctx["prices"], ctx["rf"]
    ct = risk.conditions_table(fred)
    blocks, stats, bits = [], [], []
    if not ct.empty:
        save(ctx, ct, "financial_conditions.csv")
        pct_bars = C.bars("Where each indicator sits in its recent range", ct["Indicator"].tolist(),
                          {"Percentile": ct["Percentile"].tolist()}, fmt="pct0", horizontal=True, height=300, labels=True,
                          colors={"Percentile": "s1"}, xmin=0, xmax=1, hlines=[{"y": 0.5, "label": "Median"}],
                          subtitle="Percentile of the latest reading within up to five years of history", x_label="Percentile (0% = lowest, 100% = highest)", y_label="Indicator")
        rows = [[r["Indicator"], Table.num(r["Latest"]), Table.date(r["As of"]), Table.num(r["13W change"], 2, True),
                 (fmt.ordinal(r["Percentile"]), r["Percentile"]), Table.num(r["z-score"], 2, True),
                 (f"{r['Window low']:.2f} to {r['Window high']:.2f}", None), (f"{r['Window years']:.1f} yrs", r["Window years"])]
                for _, r in ct.iterrows()]
        panels = [C.panel([C.line(lbl, fred[k], c, width=1.5)], fmt="num", title=lbl, y_label=unit)
                  for k, lbl, c, unit in (("VIXCLS", "VIX", "s8", "Index"), ("BAMLH0A0HYM2", "High-yield spread (%)", "s2", "Percent"),
                                    ("NFCI", "Chicago Fed NFCI (above 0 = tighter than average)", "s1", "Index")) if k in fred]
        blocks += [Row(Chart(pct_bars), Chart(C.timeseries("Volatility, credit, and financial conditions", panels=panels,
                                                           default="5Y", height=420))),
                   Tbl(Table(["Indicator", "Latest", "As of", "13W change", "Percentile", "z-score", "Range", "Window"], rows,
                             title="Financial conditions", sortable=False))]
        for key in ("NFCI", "BAMLH0A0HYM2", "VIXCLS"):
            r = ct[ct["series"] == key]
            if not len(r):
                continue
            r = r.iloc[0]
            if key == "NFCI":
                stats.append(Stat("Chicago Fed NFCI", f"{r['Latest']:+.2f}", "Looser than average" if r["Latest"] < 0 else "Tighter than average",
                                  "up" if r["Latest"] < 0 else "down"))
                bits.append(f"Financial conditions are {'looser' if r['Latest'] < 0 else 'tighter'} than average (NFCI {r['Latest']:+.2f})")
                ctx["snap"]["nfci"] = float(r["Latest"])
            elif key == "BAMLH0A0HYM2":
                stats.append(Stat("High-yield spread", f"{r['Latest']:.2f}%", f"{fmt.ordinal(r['Percentile'])} percentile; {r['13W change']:+.2f} over 13 weeks",
                                  "down" if r["Percentile"] > 0.7 else ""))
                bits.append(f"high-yield spreads sit at the {fmt.ordinal(r['Percentile'])} percentile of the last {r['Window years']:.0f} years")
                ctx["snap"]["hy"] = float(r["Latest"])
            else:
                ctx["snap"]["vix"] = float(r["Latest"])
                bits.append(f"the VIX is {r['Latest']:.1f}")
    at = risk.asset_risk_table(prices, rf)
    if not at.empty:
        save(ctx, at, "asset_risk.csv")
        rows = [[r["Asset"], Table.pct(r["13W"], color=True), Table.pct(r["52W"], color=True), Table.pct(r["Vol 13W"], sign=False),
                 Table.pct(r["Vol 52W"], sign=False), Table.num(r["Sharpe 3Y"]), Table.pct(r["From peak"]), Table.pct(r["Max drawdown 3Y"])]
                for _, r in at.iterrows()]
        scatter = C.scatter("Return and volatility, last 52 weeks", [{
            "name": "Assets", "color": "s1", "labels": True,
            "data": [[round(r["Vol 52W"], 4), round(r["52W"], 4), r["Asset"]] for _, r in at.iterrows() if pd.notna(r["52W"])]}],
            "pct", "pct", "Volatility (yearly)", "Return over 52 weeks", height=340)
        blocks += [H2("Volatility, drawdowns, and risk-adjusted returns"),
                   Row(Chart(scatter), Tbl(Table(["Asset", "13W", "52W", "Vol 13W", "Vol 52W", "Sharpe 3Y", "From peak", "Max drawdown 3Y"],
                                                 rows, title="Risk table")))]
    corr = risk.correlation_matrix(prices)
    heat = None
    if corr.shape[0] >= 3:
        save(ctx, corr, "correlation_matrix.csv", index=True)
        heat = C.heatmap("Correlation of weekly returns, last two years", list(corr.columns), list(corr.index),
                         corr.to_numpy(), fmt="num2", vmin=-1, vmax=1, x_label="Asset", y_label="Asset")
        ctx["tools"]["heat"] = heat
    rc = risk.rolling_pair_correlations(prices, [("BTC-USD", "QQQ"), ("BTC-USD", "GLD"), ("SPY", "TLT")])
    rc = {k: v[v.index >= v.index[-1] - pd.DateOffset(years=8)] for k, v in rc.items() if len(v)}
    blocks.append(H2("Correlations"))
    if heat:
        pair = C.timeseries("Rolling 26-week correlations", default="All", height=380, fmt="num2", hlines=[{"y": 0}],
                            series=[C.line(k, v, c) for (k, v), c in zip(rc.items(), ("s2", "s4", "s1"))], y_label="Correlation (-1 to +1)") if rc else None
        blocks.append(Row(Chart(heat), Chart(pair) if pair else None))
    sb = rc.get("S&P 500 vs Long Treasuries")
    if sb is not None and len(sb):
        cushion = ("Below zero over 26 weeks: bonds have tended to cushion stocks" if sb.iloc[-1] < 0
                   else "Above zero over 26 weeks: bonds have tended to fall with stocks")
        ctx["sb_text"] = f"The stock-bond correlation is {sb.iloc[-1]:+.2f}. {cushion}."
        stats.append(Stat("Stock-bond correlation", f"{sb.iloc[-1]:+.2f}", cushion,
                          "down" if sb.iloc[-1] > 0 else "up"))
    verdict = Verdict("Monitor", "monitor", ("; ".join(bits) + ".") if bits else "Conditions data unavailable in this build.")
    if verdict.headline:
        verdict.headline = verdict.headline[0].upper() + verdict.headline[1:]
    if not ct.empty:
        ctx["home"]["tabs"]["risk"] = {"spec": blocks[0]["items"][0]["spec"],
                                       "cards": [{"title": "Conditions", "text": verdict.headline},
                                                 {"title": "Do bonds still cushion stocks?", "text": ctx.get("sb_text", "")}]}
    return Study("cross-asset-risk", "Cross-asset risk and financial conditions",
                 "How tight are financial conditions, how much risk is each asset carrying, and are correlations across crypto, stocks, bonds, and gold stable enough to diversify across?",
                 "portfolio", verdict, stats, blocks, doc="07-cross-asset-risk.md", card=verdict.headline,
                 downloads=[("Financial conditions", "financial_conditions.csv"), ("Risk table", "asset_risk.csv"),
                            ("Correlation matrix", "correlation_matrix.csv")])


# ---------------------------------------------------------------------------
# 9. Bitcoin in a 60/40 portfolio
# ---------------------------------------------------------------------------
PF_TITLE = "Bitcoin in a 60/40 portfolio"
PF_Q = "Does adding a small Bitcoin allocation to a 60/40 stock and bond portfolio improve its risk-adjusted return, and how much risk does it add?"


def btc_portfolio(ctx) -> Study:
    prices, rf = ctx["prices"], ctx["rf"]
    rets = portfolio.weekly_returns(prices)
    if rets.empty or rf is None:
        return unavailable("btc-portfolio", PF_TITLE, PF_Q, "portfolio", "09-btc-portfolio.md", "Price data was unavailable for this build.")
    rfw = rf.reindex(rets.index).ffill().fillna(0)
    g = portfolio.grid(rets, rfw)
    save(ctx, g, "btc_portfolio_grid.csv")
    q = g[g["rebalance"] == "Quarterly"].set_index("btc")
    base, five = q.loc[0.0], q.loc[0.05]
    halves = portfolio.halves_sharpe(rets, rfw, 0.05, 13)
    both = all(a > b for _, a, b in halves)
    if five["Sharpe"] > base["Sharpe"] and both:
        dd = five["Max drawdown"] - base["Max drawdown"]
        dd_txt = (f"at the cost of a deeper worst drawdown ({pct(five['Max drawdown'], 0)} vs {pct(base['Max drawdown'], 0)})" if dd < -0.01
                  else f"with a similar worst drawdown ({pct(five['Max drawdown'], 0)} vs {pct(base['Max drawdown'], 0)})")
        verdict = Verdict("Supported", "supported", f"A 5% Bitcoin allocation, rebalanced quarterly, raised the Sharpe ratio from {base['Sharpe']:.2f} to {five['Sharpe']:.2f} and did so in both halves of the sample, {dd_txt}.")
    elif five["Sharpe"] > base["Sharpe"]:
        verdict = Verdict("Mixed", "mixed", f"A 5% allocation raised the full-sample Sharpe ratio from {base['Sharpe']:.2f} to {five['Sharpe']:.2f}, but not in both halves of the sample, so the gain leans on one period.")
    else:
        verdict = Verdict("Not supported", "rejected", f"A 5% allocation did not raise the Sharpe ratio ({five['Sharpe']:.2f} vs {base['Sharpe']:.2f}).")
    rc = portfolio.risk_contribution(rets, portfolio.mix(0.05))
    plain = {"Supported": "Adding 5% Bitcoin earned more for the risk taken, in both halves of the test.",
             "Mixed": "Adding 5% Bitcoin earned more for the risk taken, but only in part of the test."}.get(
        verdict.tag, "Adding 5% Bitcoin did not earn more for the risk taken.")
    stats = [Stat("Sharpe ratio, 5% Bitcoin", f"{five['Sharpe']:.2f}", f"vs {base['Sharpe']:.2f} for 60/40, quarterly rebalancing",
                  "up" if five["Sharpe"] > base["Sharpe"] else "down"),
             Stat("Annual return", pct(five["CAGR"], 1, False), f"vs {pct(base['CAGR'], 1, False)}", "up" if five["CAGR"] > base["CAGR"] else "down"),
             Stat("Bitcoin's share of risk", pct(rc["bitcoin"], 0, False), "At a 5% weight, by contribution to variance")]
    curves = {}
    for b, k in zip(config.BTC_WEIGHTS, ("muted", "s1", "s3", "s2", "s8")):
        r = portfolio.simulate(rets, portfolio.mix(b), 13)
        curves[f"{b:.1%} Bitcoin".replace(".0%", "%")] = ((1 + r).cumprod() * 10000, k)
    growth = C.timeseries("Growth of $10,000 by Bitcoin weight", fmt="usd", log=True, rebase=False, default="All",
                          series=[C.line(n, s, k) for n, (s, k) in curves.items()],
                          subtitle="The rest split 60/40 between SPY and AGG; rebalanced quarterly; log scale", y_label="Value of $10,000")
    dd = C.timeseries("Drawdown from peak", fmt="pct", default="All", height=280,
                      series=[C.line(n, s / s.cummax() - 1, k, width=1.4) for n, (s, k) in curves.items() if n in ("0% Bitcoin", "5% Bitcoin", "10% Bitcoin")], y_label="Fall from peak")
    reb_names = list(config.REBALANCE)
    sharpe_bars = C.bars("Sharpe ratio by Bitcoin weight and rebalancing", [f"{b:.1%}".replace(".0%", "%") for b in config.BTC_WEIGHTS],
                         {rn: g[g["rebalance"] == rn].sort_values("btc")["Sharpe"].tolist() for rn in reb_names}, fmt="num2", height=300,
                         colors={"Monthly": "s1", "Quarterly": "s3", "Annually": "s7", "Never": "muted"}, x_label="Bitcoin weight", y_label="Sharpe ratio")
    rows = [[f"{r['btc']:.1%}".replace(".0%", "%"), (r["rebalance"], reb_names.index(r["rebalance"])), Table.pct(r["CAGR"], sign=False),
             Table.pct(r["Volatility"], sign=False), Table.num(r["Sharpe"]), Table.pct(r["Max drawdown"]), Table.num(r["Calmar"]),
             Table.pct(r["Worst year"])] for _, r in g.iterrows()]
    roll = {}
    for b in (0.0, 0.05):
        r = portfolio.simulate(rets, portfolio.mix(b), 13)
        roll[f"{b:.0%} Bitcoin"] = portfolio.rolling_sharpe(r, rfw).dropna()
    roll_chart = C.timeseries("Rolling three-year Sharpe ratio", fmt="num2", default="All", height=280,
                              series=[C.line("0% Bitcoin", roll["0% Bitcoin"], "muted"), C.line("5% Bitcoin", roll["5% Bitcoin"], "s2")], y_label="Sharpe ratio")
    rc_bars = C.bars("Share of portfolio risk at a 5% Bitcoin weight", ["Stocks (SPY)", "Bonds (AGG)", "Bitcoin"],
                     {"Weight": [portfolio.mix(0.05)[k] for k in ("stocks", "bonds", "bitcoin")],
                      "Share of risk": [rc[k] for k in ("stocks", "bonds", "bitcoin")]}, fmt="pct0", height=260, labels=True,
                     colors={"Weight": "muted", "Share of risk": "s2"}, x_label="Holding", y_label="Share of portfolio")
    blocks = [Chart(growth),
              Row(Chart(sharpe_bars), Chart(rc_bars)),
              Row(Chart(dd), Chart(roll_chart)),
              Tbl(Table(["Bitcoin weight", "Rebalancing", "CAGR", "Volatility", "Sharpe", "Max drawdown", "Calmar", "Worst year"], rows,
                        title="Every combination", note=f"Weekly data from {rets.index[0]:%B %Y}; Sharpe ratios are in excess of 3-month T-bills; before costs and taxes.",
                        text_cols=(0, 1))),
              Tbl(Table(["Period", "Sharpe, 5% Bitcoin", "Sharpe, 60/40"], [[lbl, Table.num(a), Table.num(b)] for lbl, a, b in halves],
                        title="Stability across the two halves of the sample", sortable=False)),
              {"type": "p", "text": "Set your own weights, split, and start year in the [portfolio builder](../tools.html#portfolio)."}]
    pf = pd.DataFrame({"t": rets.index.strftime("%Y-%m-%d"), **{c: rets[c].round(6) for c in rets.columns}, "rf": rfw.round(7)})
    ctx["portfolio_json"] = {k: pf[k].tolist() for k in pf.columns}
    return Study("btc-portfolio", PF_TITLE, PF_Q, "portfolio", verdict, stats, blocks, doc="09-btc-portfolio.md",
                 card=f"5% Bitcoin: Sharpe {five['Sharpe']:.2f} vs {base['Sharpe']:.2f}; worst drawdown {pct(five['Max drawdown'], 0)} vs {pct(base['Max drawdown'], 0)}.", plain=plain,
                 downloads=[("Every combination", "btc_portfolio_grid.csv")])
