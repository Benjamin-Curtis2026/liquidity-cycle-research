"""Forecasts page: monthly sector calls from the model and from history, with a live scorecard."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from .. import config, fmt, forecasts, sectors
from ..web import charts as C
from ..web.model import H2, Chart, P, Row, Stat, Table, Tbl
from .common import save, sector_inputs

log = logging.getLogger(__name__)

BOOK_MODEL, BOOK_HIST = "sector-model", "sector-history"


def _model_detail(r) -> str:
    """'Strong momentum, favorable macro' from the two standardized parts of the score."""
    m, c = r["z_mom"], r["z_macro"]
    mom = "Strong" if m >= 0.5 else "Weak" if m <= -0.5 else "Average"
    if pd.isna(c):
        return f"{mom} momentum"
    return f"{mom} momentum, {'favorable' if c >= 0.5 else 'unfavorable' if c <= -0.5 else 'neutral'} macro"


def testing_note(st_m: dict, st_h: dict) -> str:
    """One honest paragraph on how the two methods did in testing."""
    if not st_m or not st_h:
        return ""
    lead = (f"I ran both methods on every month since {st_m['first']:%Y}. The model was right on {fmt.pct(st_m['hit'], 1, False)} of its calls "
            f"and history on {fmt.pct(st_h['hit'], 1, False)}. Random picks would land between {fmt.pct(st_m['rand_lo'], 1, False)} "
            f"and {fmt.pct(st_m['rand_hi'], 1, False)}. ")
    good = [n for n, st in (("the model", st_m), ("history", st_h)) if sectors.backtest_result(st) == "Beats random picks"]
    if not good:
        return lead + ("So neither method has shown an edge in testing. Treat the calls as a public experiment: "
                       "the live record will show whether either one can do better.")
    return lead + (f"In testing, {' and '.join(good)} did better than chance. A backtest is easier to pass than the real thing, so the live record is what counts.")



def _names(tickers) -> str:
    names = [config.SECTORS.get(t, t) for t in tickers]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


def _first_monday(after: pd.Timestamp) -> pd.Timestamp:
    nxt = (after.to_period("M") + 1).to_timestamp()
    return nxt + pd.Timedelta(days=(7 - nxt.weekday()) % 7)


def _calls_from(df: pd.DataFrame, book: str, month_rows: pd.DataFrame, now: pd.DataFrame, score_col: str):
    """This month's locked calls for a book if they exist, otherwise this week's reading."""
    rows = month_rows[month_rows["book"] == book] if not month_rows.empty else month_rows
    if len(rows):
        out = rows.set_index("target")[["call", "score", "detail"]].rename(columns={"call": "tier"})
        out["score"] = pd.to_numeric(out["score"], errors="coerce")
        return out, True
    if now is None or now.empty:
        return pd.DataFrame(columns=["tier", "score", "detail"]), False
    return now[["tier", score_col, "detail"]].rename(columns={score_col: "score"}), False


def sector_calls(ctx) -> dict:
    inputs = sector_inputs(ctx)
    res = sectors.run(inputs)
    W, t, today = res["W"], res["t"], forecasts.today()
    mnow, hnow = res["model_now"], res["history_now"]
    if mnow.empty:
        raise ValueError("the sector model has no current scores")
    mnow["detail"] = [_model_detail(r) for _, r in mnow.iterrows()]
    if hnow.empty:
        hnow = pd.DataFrame(columns=["mean", "beat", "n", "tier", "name", "detail"])
    else:
        hnow["detail"] = ["" if pd.isna(r["mean"]) else
                          f"{fmt.pct(r['mean'])} avg, beat the market in {int(r['beat'])} of {int(r['n'])}" for _, r in hnow.iterrows()]

    # Ledger: grade what is due, lock this month's calls on committed runs
    ledger = forecasts.grade(forecasts.current(ctx), W, today)
    if forecasts.lock_enabled():
        if forecasts.issued_in_month(ledger, BOOK_MODEL, today).empty and not mnow.empty:
            ledger = forecasts.issue(ledger, BOOK_MODEL, mnow, t, today, sectors.BENCH, config.SECTOR_HORIZON, "score")
        if forecasts.issued_in_month(ledger, BOOK_HIST, today).empty and not hnow.empty and res["source"] == "french":
            ledger = forecasts.issue(ledger, BOOK_HIST, hnow, t, today, sectors.BENCH, config.SECTOR_HORIZON, "mean")
        forecasts.save(ledger)
    ctx["ledger"] = ledger
    ledger = ledger[ledger["book"].isin([BOOK_MODEL, BOOK_HIST])] if not ledger.empty else ledger
    month_rows = ledger[ledger["issued"].str[:7] == today.strftime("%Y-%m")] if not ledger.empty else ledger
    m_calls, m_locked = _calls_from(ledger, BOOK_MODEL, month_rows, mnow, "score")
    h_calls, h_locked = _calls_from(ledger, BOOK_HIST, month_rows, hnow, "mean")
    locked = m_locked
    lock_row = month_rows.iloc[0] if locked and len(month_rows) else None

    # Calls table rows
    order = list(m_calls.sort_values("score", ascending=False).index) + [s for s in config.SECTORS if s not in m_calls.index]
    rows = []
    for tk in order:
        mt = m_calls["tier"].get(tk) if tk in m_calls.index else None
        ht = h_calls["tier"].get(tk) if tk in h_calls.index else None
        mt = None if pd.isna(mt) else mt
        ht = None if pd.isna(ht) else ht
        agree = ""
        if mt and ht and mt == ht and mt != "Neutral":
            agree = f"Both {mt}"
        elif {mt, ht} == {"Overweight", "Underweight"}:
            agree = "Split"
        m_detail = m_calls["detail"].get(tk, "")
        h_detail = h_calls["detail"].get(tk, "")
        rows.append({"ticker": tk, "name": config.SECTORS.get(tk, tk), "model": mt, "model_detail": m_detail,
                     "history": ht, "history_detail": h_detail or ("No long-run history" if tk == "XLRE" else ""),
                     "agree": agree})
    both_ow = [r["ticker"] for r in rows if r["agree"] == "Both Overweight"]
    both_uw = [r["ticker"] for r in rows if r["agree"] == "Both Underweight"]
    month_name = f"{today:%B %Y}"
    if both_ow or both_uw:
        parts = []
        if both_ow:
            parts.append(f"both methods favor **{_names(both_ow)}**")
        if both_uw:
            parts.append(f"both are cautious on **{_names(both_uw)}**")
        headline = f"{month_name}: " + "; ".join(parts) + "."
    else:
        headline = (f"{month_name}: the two methods agree on no sector. The model favors {_names(m_calls.index[m_calls['tier'] == 'Overweight'])}; "
                    f"history favors {_names(h_calls.index[h_calls['tier'] == 'Overweight'])}.")

    # Track record
    rec = {b: forecasts.record(ledger, b) for b in (BOOK_MODEL, BOOK_HIST)}
    agree_rows = forecasts.agreement(ledger)
    rec["both"] = forecasts.record(agree_rows) if not agree_rows.empty else forecasts.record(ledger.iloc[0:0])
    total = forecasts.record(ledger[ledger["book"].isin([BOOK_MODEL, BOOK_HIST])]) if not ledger.empty else rec["both"]
    open_calls = forecasts.progress(ledger, W)
    graded = ledger[ledger["result"].isin(["Win", "Loss"])] if not ledger.empty else ledger
    start = pd.Timestamp(config.CALLS_START)
    started = today >= start
    next_lock = _first_monday(today) if started else start + pd.Timedelta(days=(7 - start.weekday()) % 7)
    first_due = pd.to_datetime(open_calls["due"]).min() if len(open_calls) else None

    st_m, st_h, st_l = res["st_model"], res["st_hist"], res["st_long"]
    stats = [
        Stat("Live record", f"{total['wins']}–{total['losses']}" if total["calls"] else "0–0",
             (f"{fmt.pct(total['hit'], 0, False)} of graded calls right" if total["calls"]
              else f"First calls graded {fmt.date(first_due)}" if first_due is not None else "Starts with the first locked calls")),
        Stat("Model, in testing", f"{fmt.pct(st_m['hit'], 1, False)} right" if st_m else "–",
             f"Random picks: {fmt.pct(st_m['rand_lo'], 1, False)} to {fmt.pct(st_m['rand_hi'], 1, False)}" if st_m else ""),
        Stat("History, in testing", f"{fmt.pct(st_h['hit'], 1, False)} right" if st_h else "–",
             f"Random picks: {fmt.pct(st_h['rand_lo'], 1, False)} to {fmt.pct(st_h['rand_hi'], 1, False)}" if st_h else ""),
        Stat("First calls lock" if not started else "Next calls lock", fmt.date(next_lock) if locked or not started else "Next build",
             "then the first build of each month" if not started else "first build of each month"),
    ]

    # Charts: this week's reading
    blocks = []
    if not mnow.empty:
        mm = mnow.sort_values("score", ascending=False)
        comp = C.bars("Model score by sector", list(mm["name"]),
                      {"Momentum": list(mm["z_mom"].round(3)), "Macro fit": list(mm["z_macro"].round(3))},
                      fmt="num2", horizontal=True, height=420, subtitle="Standardized across sectors; the score averages the two",
                      colors={"Momentum": "s1", "Macro fit": "s2"})
        hh = hnow.dropna(subset=["mean"]).sort_values("mean", ascending=False)
        hist_bar = C.bars("What history says", list(hh["name"]), {"Average over the next 3 months": list(hh["mean"].round(4))},
                          fmt="pct", horizontal=True, sign_colors=True, height=420,
                          subtitle=f"Return relative to the market after the {len(res['analogs'])} closest months") if len(hh) else None
        blocks += [H2("This week's reading", "reading"), Row(Chart(comp), Chart(hist_bar)) if hist_bar else Chart(comp)]

    # Model detail: current macro trends and sensitivities
    d_now = res["drivers_now"]
    beta_cols = [f"beta_{c}" for c in sectors.DRIVERS]
    if not mnow.empty and all(c in mnow for c in beta_cols):
        bm = mnow.dropna(subset=beta_cols).sort_values("score", ascending=False)
        heat = C.heatmap("How each sector has reacted to macro moves", list(sectors.DRIVERS.values()), list(bm["name"]),
                         (bm[beta_cols].to_numpy(dtype=float) * 100).round(1), fmt="num1", height=440,
                         subtitle="Relative 13-week return, in percentage points, for a typical (one standard deviation) rise in each")
        drows = []
        for k, label in sectors.DRIVERS.items():
            v = d_now.get(k)
            disp = (f"{v:+.2f} pp" if sectors.DRIVER_UNITS[k] == "pp" else fmt.pct(np.expm1(v))) if not pd.isna(v) else "–"
            eff = (bm[f"beta_{k}"] * (1 if v >= 0 else -1)).sort_values(ascending=False) if not pd.isna(v) else pd.Series(dtype=float)
            nm = lambda ix: ", ".join(config.SECTORS.get(t_, t_) for t_ in ix) or "–"  # noqa: E731
            drows.append([label, (disp, None if pd.isna(v) else float(v)), nm(eff.index[:2]), nm(eff.index[::-1][:2])])
        blocks += [H2("Inside the model", "model"),
                   P("The model averages two things. **Momentum** is each sector's return relative to the S&P 500 from 26 weeks ago to 4 weeks ago. "
                     "**Macro fit** asks which sectors usually do well when rates, credit, oil, and Fed liquidity move the way they have over the last 13 weeks."),
                   Tbl(Table(["Driver", "Last 13 weeks", "Usually helps", "Usually hurts"], drows, title="Current macro trends",
                             note=f"Changes over the 13 weeks to {fmt.date(t)}, and the sectors that have gained or lost most when each moved that way.",
                             sortable=False, text_cols=(0, 2, 3))),
                   Chart(heat)]

    # History detail: the matched months
    an = res["analogs"]
    if len(an):
        fwd, mkt_fwd = res["fwd_m"], res["mkt_fwd"]
        arows = []
        for i, (m, r) in enumerate(an.iterrows(), start=1):
            f = fwd.loc[m].dropna()
            best = config.SECTORS.get(f.idxmax(), f.idxmax()) if len(f) else "–"
            worst = config.SECTORS.get(f.idxmin(), f.idxmin()) if len(f) else "–"
            arows.append([(f"{m.to_timestamp():%B %Y}", m.ordinal), Table.num(r["closeness"] * 100, 1),
                          Table.pct(mkt_fwd.get(m), color=True), best, worst])
        X = res["X"]
        srows = []
        for k, (label, unit) in sectors.FEATURES.items():
            now_v, match_v, med = X.at[res["at"], k], X.loc[an.index, k].mean(), X[k].median()
            f = (lambda v: f"{v:+.2f} pp" if unit == "pp" else fmt.pct(v)) if k not in ("curve", "credit") else (lambda v: f"{v:.2f} pp")
            if k in ("infl", "vol"):
                f = lambda v: fmt.pct(v, 1, False)  # noqa: E731
            srows.append([label, (f(now_v), float(now_v)), (f(match_v), float(match_v)), (f(med), float(med))])
        src = ("Kenneth French industry returns" if res["source"] == "french" else "sector fund returns since 1999 (industry data unavailable this build)")
        blocks += [H2("Closest matches in history", "history"),
                   P(f"Each month since 1955 is described by nine readings: rates, the yield curve, credit spreads, inflation, unemployment, oil, "
                     f"and the stock market's trend and volatility. These are the {len(an)} months most like {res['at'].to_timestamp():%B %Y}, "
                     f"skipping the last two years and at least six months apart. Sector results use {src}."),
                   Tbl(Table(["Month", "Closeness", "Market, next 3 months", "Best sector", "Worst sector"], arows,
                                 title="The matched months", note="Closeness is the percentage of past months that were a worse match.",
                                 text_cols=(0, 3, 4))),
                   Tbl(Table(["Reading", f"{res['at'].to_timestamp():%b %Y}", "Matches, average", "Since 1955, median"], srows,
                                 title="Today compared with the matches", sortable=False))]

    # Track record
    tr_rows = []
    for key, label in ((BOOK_MODEL, "Model"), (BOOK_HIST, "History"), ("both", "Both agree")):
        r = rec[key]
        tr_rows.append([label, str(r["calls"]), str(r["wins"]), str(r["losses"]), Table.pct(r["hit"], 0, False),
                        Table.pct(r["ow_excess"], color=True), Table.pct(r["uw_excess"], color=True)])
    rec_note = ("Overweight calls win when the sector beats the S&P 500 over the 13 weeks after the call; Underweight calls win when it lags. "
                "Neutral calls are not graded. Every call is committed to `history/forecasts.csv` the day it is made.")
    blocks += [H2("Track record", "record")]
    if not total["calls"]:
        blocks.append(P("No calls have come due yet. " + (f"The first ones are graded on {fmt.date(first_due)}." if first_due is not None
                                                          else f"The first calls lock on {fmt.date(next_lock)} and are graded 13 weeks later." if not started
                                                          else "The first calls lock on the next build.")))
    blocks.append(Tbl(Table(["Method", "Graded calls", "Wins", "Losses", "Hit rate", "Overweight vs S&P", "Underweight vs S&P"],
                            tr_rows, title="Live record", note=rec_note, sortable=False)))
    if len(open_calls):
        orows = [[(config.SECTORS.get(r["target"], r["target"]), None), forecasts.BOOKS.get(r["book"], r["book"]), r["call"],
                  Table.date(r["issued"]), Table.date(r["due"]), Table.pct(r["so_far"], color=True)]
                 for _, r in open_calls.sort_values(["due", "book", "call"]).iterrows()]
        blocks.append(Tbl(Table(["Sector", "Method", "Call", "Issued", "Graded on", "vs S&P so far"], orows,
                                title="Open calls", note=f"Progress through {fmt.date(open_calls['asof'].iloc[0])}; not counted until graded.",
                                text_cols=(0, 1, 2))))
    if len(graded):
        grows = [[(config.SECTORS.get(r["target"], r["target"]), None), forecasts.BOOKS.get(r["book"], r["book"]), r["call"],
                  Table.date(r["issued"]), Table.pct(float(r["ret"])), Table.pct(float(r["bench_ret"])),
                  Table.pct(float(r["excess"]), color=True), r["result"]]
                 for _, r in graded.sort_values("issued", ascending=False).iterrows()]
        blocks.append(Tbl(Table(["Sector", "Method", "Call", "Issued", "Sector return", "S&P 500", "Difference", "Result"], grows,
                                title="Graded calls", text_cols=(0, 1, 2, 7))))

    # Backtest
    curves = [C.line("Model", res["curve_model"], "s1")] if len(res["curve_model"]) else []
    if len(res["curve_hist"]):
        curves.append(C.line("History", res["curve_hist"], "s2"))
    bt_rows = []
    for label, st in (("Model", st_m), ("History", st_h), ("Both agree", res["st_both"]), ("History, industry data", st_l)):
        if st:
            bt_rows.append([label, f"{st['first']:%Y}–{st['last']:%Y}", f"{st['calls']:,}", Table.pct(st["hit"], 1, False),
                            (f"{fmt.pct(st['rand_lo'], 1, False)} to {fmt.pct(st['rand_hi'], 1, False)}", st["rand_lo"]),
                            Table.pct(st["edge"], 2, color=True), Table.p(st["p"]), Table.num(st["rank"], 3, True), sectors.backtest_result(st)])
    st_agree = res["st_both"].get("calls", 0) / max(1, min(st_m.get("calls", 1), st_h.get("calls", 1)))
    blocks += [H2("How the methods did in testing", "backtest"), P(testing_note(st_m, st_h)),
               P("**Why so close to 50%?** Each call is a yes-or-no question: did the sector beat the S&P 500? Any single sector does that a little "
                 "less than half the time, so guessing scores about 50%. "
                 f"The two methods landing on nearly the same number doesn't mean they make the same calls: they agreed on only {st_agree:.0%} of them."
                 if st_m and st_h and abs(st_m["hit"] - 0.5) < 0.03 and abs(st_h["hit"] - 0.5) < 0.03 else
                 "Each call is a yes-or-no question: did the sector beat the S&P 500? Guessing scores about 50%, so that is the number to beat.")]
    blocks.append(P("**Can it be improved?** I tested seven well-known signals on nearly a century of data. The best one worked for decades, then faded. "
                    "[Does sector momentum still work?](research/sector-momentum.html)"))
    if bt_rows:
        blocks.append(Tbl(Table(["Method", "Period", "Calls", "Right", "Random picks", "Average edge per call", "p-value", "Ranking score", "Result"],
                                bt_rows, title="Test results", text_cols=(0, 1, 8), sortable=False,
                                note=("Every call uses only data available on its date. The random range holds 95% of the scores from dealing the same number of "
                                      "calls to random sectors. The edge is how far the average call moved the right way against the S&P 500 over 13 weeks. "
                                      "A p-value under 0.05 would mean the edge is unlikely to be luck. The ranking score asks a harder question, whether all the sectors "
                                      "were ranked in the right order: 0 is no skill and 1 is perfect. The last row tests History on industry returns back to 1975."))))
    if curves:
        blocks.append(Chart(C.timeseries("Overweight minus Underweight, in testing", series=curves, fmt="num", log=False,
                                         subtitle="Growth of 100 from owning the Overweight sectors against the Underweight ones; above 100 means the calls helped",
                                         hlines=[{"y": 100, "label": ""}], default="All", rebase=True)))

    # Downloads
    current = pd.DataFrame({"sector": [r["name"] for r in rows], "ticker": [r["ticker"] for r in rows],
                            "model_call": [r["model"] for r in rows], "history_call": [r["history"] for r in rows]})
    save(ctx, current, "sector_calls_current.csv")
    bt = pd.concat([res["bt_model"].assign(method="model"), res["bt_hist"].assign(method="history")], ignore_index=True)
    if len(bt):
        save(ctx, bt, "sector_backtest_calls.csv")
    if len(an):
        save(ctx, an.assign(month=[str(m) for m in an.index]).reset_index(drop=True), "sector_analogs.csv")
    save(ctx, ctx["ledger"].reindex(columns=forecasts.COLUMNS), "forecasts.csv")

    # Home page and weekly snapshot
    m_ow = list(m_calls.index[m_calls["tier"] == "Overweight"])
    m_uw = list(m_calls.index[m_calls["tier"] == "Underweight"])
    h_ow = list(h_calls.index[h_calls["tier"] == "Overweight"])
    h_uw = list(h_calls.index[h_calls["tier"] == "Underweight"])
    ctx["home"]["calls"] = {"month": month_name, "locked": locked, "model_ow": m_ow, "model_uw": m_uw,
                            "hist_ow": h_ow, "hist_uw": h_uw, "both_ow": both_ow, "both_uw": both_uw,
                            "record": f"{total['wins']}–{total['losses']}" if total["calls"] else None,
                            "hit_m": st_m.get("hit"), "hit_h": st_h.get("hit"), "proven": any(sectors.backtest_result(x) == "Beats random picks" for x in (st_m, st_h)),
                            "first_lock": None if started else next_lock}
    if not mnow.empty:
        ctx["snap"]["sector_model_ow"] = "|".join(mnow.index[mnow["tier"] == "Overweight"])
        ctx["snap"]["sector_model_uw"] = "|".join(mnow.index[mnow["tier"] == "Underweight"])

    status = {"locked": locked, "month": month_name, "data_date": t,
              "issued": pd.Timestamp(lock_row["issued"]) if lock_row is not None else None,
              "lock_data_date": pd.Timestamp(lock_row["data_date"]) if lock_row is not None else None,
              "next": next_lock, "started": started}
    return {"status": status, "headline": headline, "stats": stats, "rows": rows, "blocks": blocks, "testing": testing_note(st_m, st_h),
            "doc": "15-sector-calls.md",
            "downloads": [("Call ledger (CSV)", "forecasts.csv"), ("This month's calls (CSV)", "sector_calls_current.csv"),
                          ("Backtest calls (CSV)", "sector_backtest_calls.csv"), ("Matched months (CSV)", "sector_analogs.csv")]}
