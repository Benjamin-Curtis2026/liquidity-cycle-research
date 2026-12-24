#!/usr/bin/env python
"""Build the research site: download data, run every study, and write an interactive static site.

    python run_all.py            # output in ./site; serve it with: python -m http.server -d site
"""
from __future__ import annotations

import logging
import os
import shutil
import traceback
from pathlib import Path

from src import backtest, config, data, explorer, liquidity, snapshot
from src import technicals as tech
from src.studies import s_crypto, s_equities, s_fed, s_forecasts, s_housing, s_liquidity, s_momentum, s_risk, s_trend
from src.web import render
from src.web.model import Stat, Study, Verdict

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "site"
TABLES = OUT / "data"
RESEARCH = ROOT / "research"

log = logging.getLogger("build")

# (builder, key, title, question, topic, doc) in build order; display order is DISPLAY below
BUILDERS = [
    (s_liquidity.net_liquidity, "net-liquidity", "Net liquidity and risk assets", "liquidity", "01-net-liquidity-and-risk-assets.md"),
    (s_liquidity.global_liquidity, "global-liquidity", s_liquidity.GL_TITLE, "liquidity", "11-global-liquidity.md"),
    (s_liquidity.regime_model, "regime-model", "Liquidity regime and trend: a rules-based test", "liquidity", "03-liquidity-regime-and-trend.md"),
    (s_fed.fed_policy, "fed-policy", "Fed policy monitor and FOMC event study", "fed", "05-fed-policy-monitor.md"),
    (s_fed.rate_expectations, "rate-expectations", s_fed.RE_TITLE, "fed", "06-rate-expectations-and-macro.md"),
    (s_trend.ma_retracements, "ma-retracements", "Buying retracements to the 50, 100, and 200-week averages", "timing", "02-weekly-moving-average-retracements.md"),
    (s_trend.fear_and_greed, "fear-and-greed", s_trend.FG_TITLE, "timing", "08-buying-fear.md"),
    (s_trend.seasonality_study, "seasonality", s_trend.SE_TITLE, "timing", "14-seasonality.md"),
    (s_momentum.sector_momentum, "sector-momentum", s_momentum.MO_TITLE, "timing", "16-sector-momentum.md"),
    (s_equities.ai_infrastructure, "ai-infrastructure", "The AI infrastructure trade", "equities", "04-ai-infrastructure-trade.md"),
    (s_equities.ai_capex, "ai-capex", s_equities.CX_TITLE, "equities", "10-ai-capex.md"),
    (s_risk.btc_portfolio, "btc-portfolio", s_risk.PF_TITLE, "portfolio", "09-btc-portfolio.md"),
    (s_risk.cross_asset_risk, "cross-asset-risk", "Cross-asset risk and financial conditions", "portfolio", "07-cross-asset-risk.md"),
    (s_crypto.halving_cycles, "halving-cycles", s_crypto.HC_TITLE, "crypto", "12-halving-cycles.md"),
    (s_crypto.btc_factors, "btc-factors", s_crypto.BF_TITLE, "crypto", "13-btc-factors.md"),
]

TABS = [
    ("liquidity", "Liquidity", [("Net liquidity and risk assets", "research/net-liquidity.html"),
                                ("Global central-bank liquidity", "research/global-liquidity.html"),
                                ("Liquidity regime and trend", "research/regime-model.html")]),
    ("fed", "Fed and rates", [("Rate expectations and recession risk", "research/rate-expectations.html"),
                              ("Fed policy monitor", "research/fed-policy.html"),
                              ("Fed path explorer", "tools.html#fed-path")]),
    ("trend", "Trend and levels", [("Moving-average retracements", "research/ma-retracements.html"),
                                   ("Asset explorer", "tools.html#explorer"),
                                   ("Seasonality", "research/seasonality.html")]),
    ("themes", "AI themes", [("The AI infrastructure trade", "research/ai-infrastructure.html"),
                             ("Hyperscaler capital spending", "research/ai-capex.html")]),
    ("risk", "Risk", [("Cross-asset risk", "research/cross-asset-risk.html"),
                      ("Bitcoin in a 60/40 portfolio", "research/btc-portfolio.html"),
                      ("Digital gold or tech stock?", "research/btc-factors.html")]),
    ("sentiment", "Sentiment", [("Buying fear", "research/fear-and-greed.html"),
                                ("Bitcoin's halving cycle", "research/halving-cycles.html"),
                                ("DCA calculator", "tools.html#dca")]),
]
HOOKS = {
    "net-liquidity": "Does Fed liquidity lead Bitcoin and the Nasdaq?",
    "global-liquidity": "Does global liquidity lead Bitcoin?",
    "regime-model": "Does trading the liquidity regime pay?",
    "fed-policy": "Where does Fed policy stand?",
    "rate-expectations": "What are markets pricing for the Fed?",
    "ma-retracements": "Do pullbacks to the 50, 100, and 200-week averages pay?",
    "fear-and-greed": "Does buying fear pay?",
    "seasonality": "Is 'Sell in May' real?",
    "sector-momentum": "Does sector momentum still work?",
    "ai-infrastructure": "Which layer of the AI trade is leading?",
    "ai-capex": "How fast is AI capital spending growing?",
    "btc-portfolio": "Does Bitcoin improve a 60/40 portfolio?",
    "cross-asset-risk": "How tight are financial conditions?",
    "halving-cycles": "Does Bitcoin's four-year cycle repeat?",
    "btc-factors": "Is Bitcoin digital gold or a tech stock?",
}
METRIC_ORDER = ["net_liquidity", "fomc", "recession", "crypto_fng", "equity_fng", "btc200"]


def load_context() -> dict:
    required = ["WALCL", "WTREGEN", "RRPONTSYD"]
    fred = data.load_fred(required)
    missing = [sid for sid in required if sid not in fred]
    if missing:
        hint = "" if os.environ.get("FRED_API_KEY") else " FRED_API_KEY is not set; add it as a repository secret."
        raise SystemExit(f"Required FRED series unavailable: {', '.join(missing)}.{hint}")
    fred.update(data.load_fred([sid for sid in config.FRED_SERIES if sid not in fred]))
    prices = data.load_prices(config.all_tickers())
    liq = liquidity.add_regime(liquidity.net_liquidity(fred))
    return {
        "fred": fred, "prices": prices, "long": data.load_long_history(), "liq": liq,
        "weekly": {t: tech.weekly_with_mas(prices[t], t) for t in config.CORE_ASSETS if t in prices},
        "rf": backtest.weekly_rf(fred["DTB3"]) if "DTB3" in fred else None,
        "tables": TABLES, "home": {"metrics": {}, "tabs": {}}, "snap": {}, "snap_prev": {}, "tools": {},
    }


def run_study(builder, key, title, topic, doc, ctx) -> Study:
    try:
        return builder(ctx)
    except Exception as err:  # noqa: BLE001 - one failed study should not take down the site
        if os.environ.get("STRICT_BUILD"):
            raise
        log.error("Study %s failed: %s\n%s", key, err, traceback.format_exc())
        return Study(key, title, "", topic, Verdict("Data unavailable", "unavailable",
                                                    "This study could not be computed in this build; it will retry next week."), doc=doc)


def build_forecasts(ctx: dict) -> str:
    """The forecasts page. A failure here leaves the ledger untouched and the rest of the site intact."""
    try:
        return render.forecasts_page(s_forecasts.sector_calls(ctx), RESEARCH)
    except Exception as err:  # noqa: BLE001
        if os.environ.get("STRICT_BUILD"):
            raise
        log.error("Forecasts failed: %s\n%s", err, traceback.format_exc())
        ctx["home"].pop("calls", None)
        return render.page("Sector calls", render.forecast_tabs("sectors") + '<header class="study-head top"><h1>Sector calls</h1><p class="question">The sector calls '
                           "could not be computed in this build; they will retry next week.</p></header>", "", "forecasts", path="forecasts.html")


def build_housing(ctx: dict) -> str:
    """The housing page. Like the sector calls, a failure here leaves everything else intact."""
    try:
        return render.housing_page(s_housing.housing_outlook(ctx), RESEARCH)
    except Exception as err:  # noqa: BLE001
        if os.environ.get("STRICT_BUILD"):
            raise
        log.error("Housing outlook failed: %s\n%s", err, traceback.format_exc())
        ctx["home"].pop("housing", None)
        return render.page("Housing outlook", render.forecast_tabs("housing") + '<header class="study-head top"><h1>Housing outlook</h1><p class="question">The housing '
                           "outlook could not be computed in this build; it will retry next week.</p></header>", "", "forecasts", path="housing.html")


def hero_sentence(ctx: dict) -> str:
    parts = []
    reg = ctx["snap"].get("liq_regime")
    if reg:
        parts.append(f"Net liquidity is {reg.lower()}")
    fed = ctx.get("hero_fed")
    if fed:
        p, phrase, meeting = fed
        parts.append(f"markets price {p} odds of {phrase} on {meeting:%B} {meeting.day}")
    s = ctx.get("sentiment", {}).get("crypto") if ctx.get("sentiment") else None
    if s is not None and len(s.dropna()):
        from src.sentiment import classify
        parts.append(f"crypto sentiment reads {classify(s.dropna().iloc[-1:]).iloc[0].lower()}")
    if not parts:
        return config.SITE_TITLE
    text = ", ".join(parts[:-1]) + (", and " if len(parts) > 2 else " and ") + parts[-1] if len(parts) > 1 else parts[0]
    return text[0].upper() + text[1:] + "."


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    if OUT.exists():
        shutil.rmtree(OUT)
    TABLES.mkdir(parents=True, exist_ok=True)
    render.write_static(OUT)

    ctx = load_context()
    hist_prev = snapshot.previous_row(snapshot.load_history())
    built = {key: run_study(b, key, title, topic, doc, ctx) for b, key, title, topic, doc in BUILDERS}
    studies = [built[k] for _, k, *_ in BUILDERS]
    for s in studies:
        s.hook = HOOKS.get(s.key, "")

    # Study pages
    (OUT / "research").mkdir(exist_ok=True)
    for i, s in enumerate(studies):
        prev = studies[i - 1] if i > 0 else None
        nxt = studies[i + 1] if i + 1 < len(studies) else None
        (OUT / "research" / f"{s.key}.html").write_text(render.study_page(s, prev, nxt, RESEARCH), encoding="utf-8")
    (OUT / "research" / "index.html").write_text(render.research_index(studies), encoding="utf-8")

    # Forecasts (locks and grades calls on scheduled and manual builds)
    (OUT / "forecasts.html").write_text(build_forecasts(ctx), encoding="utf-8")
    (OUT / "housing.html").write_text(build_housing(ctx), encoding="utf-8")

    # Tools data
    explorer.export(ctx, TABLES)
    (OUT / "tools.html").write_text(render.tools_page(ctx["tools"].get("fed", []), ctx["tools"].get("heat"),
                                                      explorer.dca_years(ctx), []), encoding="utf-8")

    # Snapshot history and the weekly change log
    snap = ctx["snap"]
    changes = snapshot.changes(snap, ctx["snap_prev"], hist_prev)
    snapshot.save_history(snap)
    if snapshot.HISTORY.exists():
        shutil.copy(snapshot.HISTORY, TABLES / "weekly_history.csv")

    # Home page
    home = ctx["home"]
    tabs = []
    for tid, label, links in TABS:
        t = home["tabs"].get(tid)
        if t:
            tabs.append({"id": tid, "label": label, "links": links, **t})
    liq_last = ctx["liq"].dropna(subset=["impulse_bn"]).index[-1]
    home_ctx = {
        "hero": hero_sentence(ctx),
        "asof": render.built_stamp(),
        "metrics": [home["metrics"][k] for k in METRIC_ORDER if k in home["metrics"]],
        "changes": changes or [{"dir": "flat", "text": "No regime changes this week. Readings are tracked from week to week in the history file."}],
        "changes_note": "Compared with the previous weekly build" if hist_prev else "Compared with the prior week's data",
        "tabs": tabs,
        "calls": home.get("calls"),
        "housing": home.get("housing"),
    }
    (OUT / "index.html").write_text(render.home_page(home_ctx, studies), encoding="utf-8")
    about = (RESEARCH / "about.md").read_text(encoding="utf-8") if (RESEARCH / "about.md").exists() else ""
    (OUT / "about.html").write_text(render.about_page(about), encoding="utf-8")
    log.info("Site written to %s (%d studies, net liquidity as of %s)", OUT, len(studies), liq_last.date())


if __name__ == "__main__":
    main()
