"""Housing outlook page: Texas home prices and the 30-year mortgage rate, about a quarter ahead."""
from __future__ import annotations

import pandas as pd

from .. import config, data, fmt, forecasts, housing
from ..web import charts as C
from ..web.model import Chart, More, P, Row, Table, Tbl
from .common import save

COLORS = {"SAT": "s1", "AUS": "s2", "DAL": "s3"}
QUARTER_MONTHS = {1: "January to March", 2: "April to June", 3: "July to September", 4: "October to December"}


def months(q: pd.Period) -> str:
    return f"{QUARTER_MONTHS[q.quarter]} {q.year}"


def _join(names: list[str]) -> str:
    return " and ".join(names) if len(names) < 3 else ", ".join(names[:-1]) + ", and " + names[-1]


def _next_lock(today: pd.Timestamp) -> pd.Timestamp:
    """The first Monday of the next quarter, or of the first one on record."""
    start = max((today.to_period("Q") + 1).start_time, pd.Timestamp(config.CALLS_START))
    return start + pd.Timedelta(days=(7 - start.weekday()) % 7)


def headline(now: pd.DataFrame, rate: dict) -> str:
    groups = [(list(now["name"][now["call"] == c]), text) for c, text in
              (("Rising", "up in"), ("Flat", "about flat in"), ("Falling", "down in"))]
    parts = [f"{text} **{_join(names)}**" for names, text in groups if names]
    unsure = [r["name"] for _, r in now.iterrows() if r["lo"] < 0 < r["hi"]]
    tail = ""
    if len(unsure) == len(now):
        tail = " Every range includes both gains and losses, so none of these is a sure thing."
    elif unsure:
        tail = f" The range for {_join(unsure)} includes both gains and losses."
    said = parts[0] if len(parts) == 1 else " and ".join(parts) if len(parts) == 2 else ", ".join(parts[:-1]) + ", and " + parts[-1]
    return f"For {months(now['due'].iloc[0])}, the forecast has home prices {said} compared with a year earlier.{tail}"


def _locked_view(rows: pd.DataFrame, now: pd.DataFrame, rate: dict) -> tuple[pd.DataFrame, dict]:
    """Swap in the numbers that were locked this quarter."""
    now, rate = now.copy(), dict(rate)
    for _, r in rows.iterrows():
        lo, hi = housing.read_range(r["detail"])
        if r["book"] == housing.BOOK_RATE:
            rate.update(now=float(r["score"]), lo=lo, hi=hi, date=pd.Timestamp(r["data_date"]), due=pd.Timestamp(r["due"]))
        elif r["target"] in now.index:
            for col, v in (("forecast", float(r["score"])), ("lo", lo), ("hi", hi), ("call", r["call"]),
                           ("due", pd.Timestamp(r["due"]).to_period("Q"))):
                now.at[r["target"], col] = v
    return now, rate


def housing_outlook(ctx) -> dict:
    inputs = data.load_housing_inputs()
    res, today = housing.run(inputs), forecasts.today()
    now, rate, W = res["now"], res["rate"], res["walk"]
    books = (housing.BOOK_PRICE, housing.BOOK_RATE)

    ledger = housing.grade(forecasts.current(ctx), inputs, today)
    if forecasts.lock_enabled():
        if forecasts.issued_in_quarter(ledger, books, today).empty:
            ledger = forecasts.append(ledger, housing.ledger_rows(res, today))
        forecasts.save(ledger)
    ctx["ledger"] = ledger
    mine = forecasts.issued_in_quarter(ledger, books, today)
    locked = len(mine) > 0
    if locked:
        now, rate = _locked_view(mine, now, rate)
    started = today >= pd.Timestamp(config.CALLS_START)

    # Main charts
    growth = [C.line(config.HOUSING_METROS[k][0], housing.yearly(p.dropna()).dropna().pipe(lambda s: s.set_axis(s.index.to_timestamp(how="end").normalize())),
                     COLORS[k]) for k, p in inputs["prices"].items()]
    mort = inputs["mortgage"].dropna()
    charts = Row(
        Chart(C.timeseries("Yearly home-price growth", series=growth, fmt="pct1", hlines=[{"y": 0, "label": ""}],
                           ranges=("5Y", "10Y", "20Y", "All"), default="10Y", subtitle="Change from the same quarter a year earlier")),
        Chart(C.timeseries("30-year mortgage rate", series=[C.line("30-year fixed", mort, "s7")], fmt="rate",
                           ranges=("1Y", "5Y", "10Y", "20Y", "All"), default="10Y", subtitle="Freddie Mac weekly average")))

    # Did it work in testing?
    early, late, vf, vl, held = res["early"], res["late"], res["vs_flat"], res["vs_flat_late"], res["held"]
    split, first = pd.Period(config.HOUSING_SPLIT, "Q").year, pd.Period(config.HOUSING_TEST_START, "Q").year
    fitted = list(housing.FITTED)
    pp = lambda v: (f"{v * 100:.1f} pts", float(v))  # noqa: E731
    rows = [[label, pp(early.at[k, "avg"]), pp(late.at[k, "avg"])] for k, label in housing.SIMPLE.items()]
    rows[0][0] += " (used here)"
    rows.append([f"Best of {len(fitted)} fitted models", pp(early.loc[fitted, "avg"].min()), pp(late.loc[fitted, "avg"].min())])
    best_early = early["avg"].idxmin() == "same"
    actual = []
    for k in now.index:
        d = W[(W["city"] == k)].set_index("due")
        ts = d.index.to_timestamp(how="end").normalize()
        actual.append((now.at[k, "name"], C.timeseries("Forecast and what happened", fmt="pct1", default="20Y", ranges=("10Y", "20Y", "All"),
                                                       hlines=[{"y": 0, "label": ""}], subtitle="Yearly home-price growth; each forecast was made two quarters earlier",
                                                       series=[C.line("What happened", d["actual"].set_axis(ts), COLORS[k]),
                                                               C.line("Forecast", d["same"].set_axis(ts), "muted", dash=True)])))
    sure = "That gap is unlikely to be luck over the full period" if vf["p"] < 0.05 else "That gap could still be luck"
    sure += f" (p-value {fmt.pval(vf['p'])})"
    if vl["p"] >= 0.05 > vf["p"]:
        sure += f", but the years since {split} alone are too few to be sure ({fmt.pval(vl['p'])})"
    range_note = ""
    if len(held):
        boom = pd.PeriodIndex(held["t"]).year.isin(range(2020, 2024))
        range_note = f"**The likely ranges** are built to hold the result 80% of the time. In testing they held it {fmt.pct(held['inside'].mean(), 0, False)} of the time"
        if boom.any() and held["inside"][boom].mean() < held["inside"].mean() - 0.1:
            range_note += (f". They failed badly from 2020 to 2023, when prices boomed and then stalled: only {fmt.pct(held['inside'][boom].mean(), 0, False)}. "
                           f"In all other years they held {fmt.pct(held['inside'][~boom].mean(), 0, False)}")
        range_note += "."
    test = More("Did the home-price forecast work in testing?",
                P(f"I replayed it every quarter since {first}. It landed closer than assuming prices stop moving **{fmt.pct(vf['closer'], 0, False)}** of the time. {sure}."),
                Tbl(Table(["Guess", f"Average miss, {first}–{split - 1}", f"Average miss, {split} on"], rows, title="Average miss by method", sortable=False,
                          note=(f"In percentage points of yearly growth, averaged across the three cities; smaller is better. I chose the method using only the years before {split}."
                                if best_early else "In percentage points of yearly growth, averaged across the three cities; smaller is better."))),
                P(range_note) if range_note else None,
                P("**One thing that flatters it:** half of each year's growth is already known when a forecast is made, so the job is easier than it sounds."),
                Chart(C.variants(dict(actual), label="City")))

    # Why there is no direction call on mortgage rates
    R = res["rate_rules"]
    a, b = housing.rate_misses(R, hi=f"{split - 1}-12"), housing.rate_misses(R, lo=f"{split}-01")
    rrows = [[label, (f"{a.at[k, 'miss']:.2f} pts", a.at[k, "miss"]), (f"{b.at[k, 'miss']:.2f} pts", b.at[k, "miss"]),
              Table.pct(a.at[k, "right"], 0, False), Table.pct(b.at[k, "right"], 0, False)] for k, label in housing.RATE_RULES.items()]
    r_held = res["rate_held"]
    r_late = r_held[r_held.index >= pd.Period(f"{split}-01", "M")]
    gain = 1 - a.loc[a.index != "none", "miss"].min() / a.at["none", "miss"]
    found = "none of them did better than" if gain <= 0 else f"the best one trimmed the average miss by only {gain:.0%} compared with"
    no_call = More("Why is there no up-or-down call on mortgage rates?",
                   P(f"Because I couldn't find one worth making. I tested five rules on data since 1985. In the years before {split}, {found} simply assuming the rate stays where it is, "
                     "so this page gives a likely range instead. "
                     + (f"Since {split}, that range has held the rate {fmt.pct(r_late.mean(), 0, False)} of the time." if len(r_late) else "")),
                   Tbl(Table(["Rule", f"Average miss, 1985–{split - 1}", f"Average miss, {split} on", f"Right direction, 1985–{split - 1}", f"Right direction, {split} on"],
                             rrows, title="Rules for the rate three months out", sortable=False, note="In percentage points; smaller is better.")))

    # Track record
    rec = housing.record(ledger)
    book = ledger[ledger["book"].isin(books)] if not ledger.empty else ledger
    if len(book):
        trows = []
        for _, r in book.sort_values(["issued", "book", "name"], ascending=[False, True, True]).iterrows():
            price = r["book"] == housing.BOOK_PRICE
            show = (lambda v: fmt.pct(float(v))) if price else (lambda v: f"{float(v):.2f}%")  # noqa: B023
            lo, hi = housing.read_range(r["detail"])
            trows.append([r["name"], Table.date(r["issued"]), months(pd.Timestamp(r["due"]).to_period("Q")) if price else fmt.date(r["due"]),
                          show(r["score"]), f"{show(lo)} to {show(hi)}", show(r["ret"]) if r["ret"] else "Pending", r["result"] or "–"])
        summary = (f"Graded so far: closer than the flat-price guess on {rec['closer']} of {rec['prices']} home-price forecasts, and inside the range on {rec['inside']} of {rec['n']}."
                   if rec["n"] else "Nothing has come due yet.")
        track = More("Track record", P(summary), Tbl(Table(["Forecast", "Locked", "For", "Forecast value", "Likely range", "Actual", "Result"], trows, text_cols=(0, 1, 2, 6), sortable=False,
                                                           note="A home-price forecast is Closer when it beats the guess that prices stay flat.")))
    else:
        track = More("Track record", P(f"The first forecasts lock on {fmt.date(_next_lock(today))}, then every three months. Mortgage rates are graded 13 weeks later. "
                                       "Home prices are graded when the official figure comes out, about two months after the quarter ends."))

    # Downloads
    save(ctx, now.assign(latest=now["t"].astype(str), due=now["due"].astype(str)).drop(columns="t").rename_axis("target").reset_index(), "housing_outlook.csv")
    save(ctx, W.assign(t=W["t"].astype(str), due=W["due"].astype(str)), "housing_backtest.csv")
    save(ctx, ctx["ledger"].reindex(columns=forecasts.COLUMNS), "forecasts.csv")

    status = {"locked": locked, "issued": pd.Timestamp(mine["issued"].iloc[0]) if locked else None, "next": _next_lock(today), "started": started,
              "t": now["t"].iloc[0], "due": months(now["due"].iloc[0])}
    cities = [{"name": r["name"], "call": r["call"], "forecast": float(r["forecast"]), "lo": float(r["lo"]), "hi": float(r["hi"]), "now": float(r["now"])}
              for _, r in now.iterrows()]
    ctx["home"]["housing"] = {"cities": cities, "rate": rate, "due": status["due"], "record": rec}
    return {"status": status, "headline": headline(now, rate), "cities": cities, "rate": rate, "charts": charts, "details": [test, no_call, track],
            "doc": "17-housing-outlook.md",
            "downloads": [("Current outlook (CSV)", "housing_outlook.csv"), ("Every forecast since 1990 (CSV)", "housing_backtest.csv"), ("Call ledger (CSV)", "forecasts.csv")]}
