"""HTML rendering for the static site."""
from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import markdown as md
import pandas as pd

from .. import config, fmt
from . import glossary
from .model import TOPICS, Stat, Study, Table

ROOT = Path(__file__).resolve().parents[2]
STATIC = ROOT / "web"

ICONS = {
    "supported": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "mixed": '<path d="M5 12h14"/>',
    "faded": '<path d="M2.5 12c1.8-6 4.6-6 6.4 0s4.6 6 6.4 0 4.4-5 6.2 0"/>',
    "rejected": '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
    "monitor": '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
    "unavailable": '<circle cx="12" cy="12" r="8"/><path d="M6.5 17.5l11-11"/>',
    "up": '<path d="M12 19V5M6 11l6-6 6 6"/>',
    "down": '<path d="M12 5v14M6 13l6 6 6-6"/>',
    "flat": '<path d="M5 12h14"/>',
    "alert": '<path d="M12 8v5M12 16.5v.5"/><circle cx="12" cy="12" r="9"/>',
}


def icon(name: str, size: int = 14) -> str:
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="currentColor" '
            f'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            f'{ICONS.get(name, "")}</svg>')


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def inline_md(text: str) -> str:
    out = md.markdown(text or "", extensions=["tables"])
    return re.sub(r"^<p>(.*)</p>$", r"\1", out.strip(), flags=re.S)


# ---------------------------------------------------------------------------
# Page shell
# ---------------------------------------------------------------------------
THEME_INIT = ("<script>try{var t=localStorage.getItem('lcr-theme');if(!t){t=window.matchMedia&&"
              "matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'}"
              "document.documentElement.setAttribute('data-theme',t)}catch(e){}</script>")

FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
           "%3Crect width='32' height='32' rx='7' fill='%2314213a'/%3E%3Cpath d='M6 21c4 0 5-9 10-9s6 6 10 6' "
           "fill='none' stroke='%2300b894' stroke-width='3' stroke-linecap='round'/%3E%3C/svg%3E")

NAV = [("Research", "research/index.html", "research"), ("Housing", "housing.html", "housing"),
       ("Markets", "markets.html", "markets"), ("Tools", "tools.html", "tools"), ("About", "about.html", "about")]


def built_stamp() -> str:
    now = datetime.now(timezone.utc)
    return f"{now:%b} {now.day}, {now:%Y}"


@lru_cache
def asset_version(name: str) -> str:
    """Changes whenever the file changes, so browsers fetch the new one instead of reusing a saved copy."""
    return hashlib.md5((Path(__file__).resolve().parents[2] / "web" / name).read_bytes()).hexdigest()[:8]


def page(title: str, body: str, root: str, active: str, description: str | None = None,
         path: str = "", scripts: tuple = ("echarts",)) -> str:
    desc = esc(description or config.SITE_DESCRIPTION)
    full_title = esc(title if title == config.SITE_TITLE else f"{title} | {config.SITE_TITLE}")
    cur = ' aria-current="page"'
    links = "".join(f'<a href="{root}{href}"{cur if key == active else ""}>{label}</a>'
                    for label, href, key in NAV)
    vendor = {"echarts": "vendor/echarts.min.js", "lwc": "vendor/lightweight-charts.js"}
    body, terms = glossary.annotate(body, Path(path).stem, root)
    script_tags = "".join(f'<script src="{root}assets/{vendor[s]}" defer></script>' for s in scripts)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{full_title}</title>
<meta name="description" content="{desc}">
<meta name="author" content="{esc(config.AUTHOR)}">
<meta property="og:title" content="{full_title}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="website">
<meta property="og:url" content="{config.SITE_URL}{path}">
<link rel="icon" href="{FAVICON}">
{THEME_INIT}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&family=Newsreader:opsz,wght@6..72,400;6..72,500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{root}assets/site.css?v={asset_version('site.css')}">
{script_tags}
<script src="{root}assets/site.js?v={asset_version('site.js')}" defer></script>
</head>
<body data-root="{root}">
<a class="sr-only" href="#main">Skip to content</a>
<header class="nav"><div class="wrap">
<a class="brand" href="{root}index.html"><strong>{esc(config.SITE_TITLE)}</strong><span>{esc(config.AUTHOR)}</span></a>
<nav class="nav-links" aria-label="Primary">{links}</nav>
<button class="theme-toggle" type="button" aria-label="Switch theme">
<svg class="sun" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>
<svg class="moon" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>
</button>
</div></header>
<main id="main" class="wrap">
{body}
</main>
{glossary.payload(terms)}
<footer class="foot"><div class="wrap">
<div>
<p>Built {built_stamp()} by {esc(config.AUTHOR)}. Data from FRED, Yahoo Finance, Coin Metrics, Kalshi, Polymarket, Alternative.me, SEC EDGAR, and the Kenneth R. French Data Library.</p>
<p>For research and education only; not investment advice.</p>
</div>
<div>
<p><a href="{root}glossary.html">Glossary</a> &middot; <a href="https://github.com/{config.REPO}">Source code and methodology</a></p>
<p>Charts by <a href="https://echarts.apache.org">Apache ECharts</a> and <a href="https://www.tradingview.com/">TradingView</a> Lightweight Charts</p>
</div>
</div></footer>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Blocks
# ---------------------------------------------------------------------------
class Renderer:
    def __init__(self):
        self.n = 0

    def chart(self, spec: dict, note: str | None = None) -> str:
        if not spec:
            return ""
        self.n += 1
        cid = f"c{self.n}"
        inner = spec["options"][spec["default"]] if spec.get("kind") == "variants" else spec
        if not inner:
            return ""
        payload = json.dumps(spec, separators=(",", ":"), allow_nan=False).replace("</", "<\\/")
        title = esc(inner.get("title") or "")
        sub = inner.get("subtitle") or ""
        height = inner.get("height", 320)
        return (f'<figure class="fig" data-chart="{cid}"><div class="fig-head"><div>'
                f'<h3 class="fig-title">{title}</h3><p class="fig-sub"{"" if sub else " hidden"}>{esc(sub)}</p></div>'
                f'<div class="fig-controls"></div></div>'
                f'<div class="chart" style="height:{height}px" role="img" aria-label="{title}"></div>'
                + (f'<figcaption class="fig-note">{inline_md(note)}</figcaption>' if note else "")
                + f'</figure><script type="application/json" id="{cid}">{payload}</script>')

    @staticmethod
    def table(t: Table) -> str:
        txt = ' class="txt"'
        head = "".join(f'<th scope="col"{txt if i in t.text_cols else ""}>{esc(c)}</th>'
                       for i, c in enumerate(t.columns))
        rows = []
        for r in t.rows:
            cells = []
            for i, c in enumerate(r):
                cls = ["txt"] if i in t.text_cols else []
                if isinstance(c, tuple):
                    disp, val = c[0], c[1]
                    if len(c) > 2 and c[2]:
                        cls.append(c[2])
                    v = "" if val is None else f' data-v="{val}"'
                else:
                    disp, v = c, ""
                ca = f' class="{" ".join(cls)}"' if cls else ""
                tag = "th scope=\"row\"" if i == 0 else "td"
                end = "th" if i == 0 else "td"
                cells.append(f"<{tag}{ca}{v}>{esc(disp)}</{end}>")
            rows.append("<tr>" + "".join(cells) + "</tr>")
        head_html = ""
        if t.title or t.note:
            head_html = ('<div class="tbl-head">' + (f"<h3>{esc(t.title)}</h3>" if t.title else "")
                         + (f"<p>{inline_md(t.note)}</p>" if t.note else "") + "</div>")
        cls = "data sortable" if t.sortable and len(t.rows) > 2 else "data"
        collapse = ' data-collapse="8"' if len(t.rows) > 12 else ""
        return (f'<div class="tbl"{collapse}>{head_html}<div class="tbl-scroll"><table class="{cls}"><thead><tr>{head}</tr></thead>'
                f'<tbody>{"".join(rows)}</tbody></table></div></div>')

    def block(self, b: dict) -> str:
        t = b["type"]
        if t == "h2":
            anchor = f' id="{esc(b["id"])}"' if b.get("id") else ""
            return f"<h2{anchor}>{esc(b['text'])}</h2>"
        if t == "p":
            return f"<p>{inline_md(b['text'])}</p>"
        if t == "chart":
            return self.chart(b["spec"], b.get("note"))
        if t == "table":
            return self.table(b["table"])
        if t == "row":
            return '<div class="row2">' + "".join(self.block(x) for x in b["items"]) + "</div>"
        if t == "more":
            return (f'<details class="acc"><summary>{esc(b["title"])}</summary><div class="acc-body blocks">'
                    + "".join(self.block(x) for x in b["items"]) + "</div></details>")
        if t == "html":
            return b["html"]
        return ""


def tag_html(tone: str, label: str) -> str:
    return f'<span class="tag tag-{tone}">{icon(tone, 13)}{esc(label)}</span>'


def metric_html(s: Stat, root: str = "") -> str:
    tone_icon = {"up": "up", "down": "down"}.get(s.tone) if s.arrow else None
    note = ""
    if s.note:
        note = (f'<div class="metric-note{" tone-" + s.tone if s.tone else ""}">'
                + (icon(tone_icon, 13) if tone_icon else "") + f"<span>{esc(s.note)}</span></div>")
    inner = (f'<div class="metric-label">{esc(s.label)}</div><div class="metric-value">{esc(s.value)}</div>{note}')
    if s.href:
        return f'<a class="metric" href="{root}{s.href}">{inner}</a>'
    return f'<div class="metric">{inner}</div>'


# ---------------------------------------------------------------------------
# Methodology documents
# ---------------------------------------------------------------------------
def parse_doc(path: Path) -> tuple[dict, list[tuple[str, str]]]:
    if not path.exists():
        return {}, []
    text = path.read_text(encoding="utf-8")
    meta, body = {}, text
    head, sep, rest = text.partition("\n\n")
    if sep and all(re.match(r"^[a-z_]+:\s", ln) for ln in head.strip().splitlines()):
        for ln in head.strip().splitlines():
            k, _, v = ln.partition(":")
            meta[k.strip()] = v.strip()
        body = rest
    sections = []
    for chunk in re.split(r"^## ", body, flags=re.M):
        chunk = chunk.strip()
        if not chunk:
            continue
        title, _, content = chunk.partition("\n")
        sections.append((title.strip(), md.markdown(content.strip(), extensions=["tables"])))
    return meta, sections


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
def study_page(study: Study, prev: Study | None, nxt: Study | None, research_dir: Path) -> str:
    r = Renderer()
    _, sections = parse_doc(research_dir / study.doc) if study.doc else ({}, [])
    stats = "".join(metric_html(s, "") for s in study.stats)
    blocks = "".join(r.block(b) for b in study.blocks)
    method = ""
    if sections:
        method = ('<section class="method" aria-labelledby="method-h"><h2 id="method-h">Methodology and sources</h2>'
                  + "".join(f'<details class="acc"><summary>{esc(t)}</summary><div class="prose">{c}</div></details>'
                            for t, c in sections) + "</section>")
    downloads = ""
    if study.downloads:
        downloads = ('<div class="downloads" aria-label="Downloads">'
                     + "".join(f'<a href="../data/{esc(f)}" download>{icon("down", 13)} {esc(lbl)}</a>'
                               for lbl, f in study.downloads) + "</div>")
    pager = '<nav class="pager" aria-label="More research">'
    pager += (f'<a class="card" href="{prev.key}.html"><span>Previous</span>{esc(prev.title)}</a>' if prev else "<div></div>")
    pager += (f'<a class="card next" href="{nxt.key}.html"><span>Next</span>{esc(nxt.title)}</a>' if nxt else "<div></div>")
    pager += "</nav>"
    body = f"""<nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">Research</a> / {esc(TOPICS.get(study.topic, study.topic))}</nav>
<header class="study-head"><h1>{esc(study.title)}</h1><p class="question">{esc(study.question)}</p></header>
<div class="verdict">{tag_html(study.verdict.tone, study.verdict.tag)}<p>{inline_md(study.verdict.headline)}</p></div>
{f'<div class="metrics">{stats}</div>' if stats else ''}
<div class="blocks">{blocks}</div>
{method}
{downloads}
{pager}"""
    return page(study.title, body, "../", "research", description=study.question,
                path=f"research/{study.key}.html")


def research_card(s: Study, root: str) -> str:
    return (f'<article class="card rcard" data-topic="{esc(s.topic)}">'
            f'<div class="meta">{tag_html(s.verdict.tone, s.verdict.tag)}<span class="topic">{esc(TOPICS.get(s.topic, s.topic))}</span></div>'
            f'<h3><a href="{root}research/{s.key}.html">{esc(s.hook or s.question or s.title)}</a></h3>'
            f'<p class="result">{esc(s.card or s.verdict.headline)}</p></article>')


def filter_chips(studies: list[Study], target: str) -> str:
    present = [k for k in TOPICS if any(s.topic == k for s in studies)]
    chips = '<button type="button" data-filter="all" aria-pressed="true">All</button>' + "".join(
        f'<button type="button" data-filter="{k}" aria-pressed="false">{esc(TOPICS[k])}</button>' for k in present)
    return f'<div class="chips" role="group" aria-label="Filter by topic" data-filter-group="{target}">{chips}</div>'


def research_index(studies: list[Study]) -> str:
    counts = {t: sum(1 for s in studies if s.verdict.tone == t) for t in ("supported", "mixed", "faded", "rejected", "monitor")}
    named = [("supported", "supported"), ("mixed", "mixed"), ("faded", "faded"), ("rejected", "not supported")]
    tested = sum(counts[k] for k, _ in named)
    summary = (f"{len(studies)} studies. {tested} test an idea: " + ", ".join(f"{counts[k]} {w}" for k, w in named if counts[k])
               + f". The other {len(studies) - tested} track what's happening now. Results update every week.")
    body = (f'<header class="study-head"><h1>Research</h1><p class="question">{esc(summary)}</p></header>'
            f'<div class="section">{filter_chips(studies, "#all-cards")}'
            f'<div class="cards" id="all-cards">{"".join(research_card(s, "../") for s in studies)}</div></div>')
    return page("Research", body, "../", "research", path="research/")


def changes_html(changes: list[dict], note: str = "", heading: str = "What changed this week") -> str:
    if not changes:
        return ""
    items = "".join(f'<li><span class="chg-ico chg-{c.get("tone") or c["dir"]}">{icon(c["dir"], 15)}</span><span>{inline_md(c["text"])}</span></li>' for c in changes)
    return (f'<section class="section" aria-labelledby="chg-h"><div class="section-head"><h2 id="chg-h">{esc(heading)}</h2>'
            f'<p>{esc(note)}</p></div><div class="changes"><ul>{items}</ul></div></section>')


def figure_html(f: dict) -> str:
    """A headline number with an arrow for its move since last week."""
    words = {"up": "Up from last week", "down": "Down from last week", "flat": "Same as last week"}
    arrow = f'<span class="wk wk-{f["tone"]}" title="{words[f["dir"]]}">{icon(f["dir"], 15)}</span>' if f["dir"] else ""
    note = f'<div class="metric-note">{arrow}<span>{esc(f["note"])}</span></div>' if f["note"] else ""
    label = esc(f["label"])
    if f["label"] == glossary.BY_KEY["net-liquidity"].name:
        label = glossary.link("net-liquidity", label)
    return (f'<div class="metric linked"><a class="cover" href="{f["href"]}" aria-label="{esc(f["label"])}: {esc(f["value"])}"></a>'
            f'<div class="metric-label">{label}</div><div class="metric-value">{esc(f["value"])}</div>{note}</div>')


def feature_card(s: Study) -> str:
    return (f'<article class="card rcard feature"><div class="meta">{tag_html(s.verdict.tone, s.verdict.tag)}</div>'
            f'<h3><a href="research/{s.key}.html">{esc(s.hook or s.title)}</a></h3><p class="result">{esc(s.plain or s.card)}</p></article>')


EXPLORE = [("Research", "research/index.html", "{n} studies on markets, crypto, and the Fed"),
           ("Housing", "housing.html", "My Texas home price and mortgage rate forecast, graded in public"),
           ("Markets", "markets.html", "Live charts of the Fed, stocks, and crypto"),
           ("Tools", "tools.html", "Calculators to test ideas yourself")]


def home_page(home: dict, studies: list[Study]) -> str:
    by_key = {s.key: s for s in studies}
    featured = [by_key[k] for k in config.FEATURED if k in by_key and by_key[k].verdict.tone != "unavailable"]
    explore = "".join(f'<article class="card rcard"><h3><a href="{href}">{label}</a></h3><p class="result">{esc(text.format(n=len(studies)))}</p></article>'
                      for label, href, text in EXPLORE)
    figures = "".join(figure_html(f) for f in home.get("figures", []))
    week = (f'<section class="section" aria-labelledby="wk-h"><div class="section-head"><h2 id="wk-h">This week in figures</h2>'
            f'<p>Change from last week. Green usually helps markets, red usually hurts.</p></div><div class="metrics">{figures}</div></section>') if figures else ""
    body = f"""<section class="hero intro">
<h1>{esc(config.HOME_HEADLINE)}</h1>
<p class="lede">{esc(config.HOME_INTRO)}</p>
<p class="actions"><a class="btn primary" href="research/index.html">See the research</a><a class="btn" href="about.html">About me</a></p>
</section>
<section class="section" aria-labelledby="start-h"><div class="section-head"><h2 id="start-h">Start here</h2><p><a href="research/index.html">All {len(studies)} studies</a></p></div>
<div class="cards three">{"".join(feature_card(s) for s in featured)}</div></section>
{week}
{changes_html([c for c in home.get("changes", []) if not c.get("detail")][:3])}
<section class="section" aria-labelledby="ex-h"><div class="section-head"><h2 id="ex-h">Explore</h2><p>Updated {esc(home.get("asof", built_stamp()))}; rebuilt every Monday</p></div>
<div class="cards four">{explore}</div></section>"""
    return page(config.SITE_TITLE, body, "", "home", path="", scripts=())


def markets_page(home: dict) -> str:
    """Current conditions: the readings and live charts that used to sit on the front page."""
    r = Renderer()
    metrics = "".join(metric_html(s, "") for s in home.get("metrics", []))
    tabs, panels = [], []
    for i, tab in enumerate(home.get("tabs", [])):
        sel = i == 0
        tabs.append(f'<button role="tab" id="tab-{tab["id"]}" aria-controls="panel-{tab["id"]}" '
                    f'aria-selected="{"true" if sel else "false"}" tabindex="{0 if sel else -1}">{esc(tab["label"])}</button>')
        links = "".join(f'<li><a href="{href}">{esc(lbl)}</a></li>' for lbl, href in tab.get("links", []))
        side = "".join(f'<div class="card"><h3>{esc(c["title"])}</h3><p>{inline_md(c["text"])}</p></div>'
                       for c in tab.get("cards", []))
        panels.append(
            f'<div role="tabpanel" id="panel-{tab["id"]}" aria-labelledby="tab-{tab["id"]}" class="tab-panel"{"" if sel else " hidden"}>'
            f'<div>{r.chart(tab["spec"], tab.get("note"))}</div>'
            f'<div class="tab-side">{side}<div class="card"><h3>Related research</h3><ul class="link-list">{links}</ul></div></div></div>')
    more = changes_html(home.get("changes", []))
    body = f"""<header class="study-head"><h1>Markets</h1><p class="question">{esc(home.get("hero", ""))}</p></header>
<section class="section tight" aria-labelledby="ch-h"><h2 id="ch-h" class="sr-only">Charts by topic</h2>
<div class="tabs" role="tablist" aria-label="Topics">{"".join(tabs)}</div>
{"".join(panels)}</section>
<section class="section" aria-labelledby="now-h"><div class="section-head"><h2 id="now-h">Current readings</h2><p>Select a card for the full study.</p></div>
<div class="metrics">{metrics}</div></section>
{more}"""
    return page("Markets", body, "", "markets", path="markets.html",
                description="Live charts and current readings for Fed liquidity, interest rates, stocks, crypto, and sentiment.")


def tools_page(fed_specs: list[dict], heat_spec: dict | None, years: list[int], portfolio_years: list[int]) -> str:
    r = Renderer()
    opts = "".join(f'<option value="{esc(t)}"{" selected" if i == 0 else ""}>{esc(n)}</option>'
                   for i, (t, n) in enumerate(config.EXPLORER_ASSETS.items()))
    dca_opts = "".join(f'<option value="{esc(t)}">{esc(config.EXPLORER_ASSETS.get(t, t))}</option>' for t in config.DCA_ASSETS)
    year_opts = "".join(f'<option{" selected" if i == 0 else ""}>{y}</option>' for i, y in enumerate(years))
    fed = "".join(r.chart(s) for s in fed_specs if s) or '<p class="muted">Prediction-market data is unavailable in this build.</p>'
    heat = r.chart(heat_spec) if heat_spec else ""
    body = f"""<header class="study-head"><h1>Tools</h1><p class="question">Interactive versions of the research. Every tool runs in your browser on data from the latest weekly build.</p></header>

<section class="section" id="explorer" aria-labelledby="ex-h">
<div class="section-head"><h2 id="ex-h">Asset explorer</h2><p>Weekly candles, log scale. Dashed lines are the nearest tracked levels; arrows mark retests of an average.</p></div>
<div class="card tool" id="asset-explorer">
<div class="tool-controls">
<label class="field">Asset<select name="asset">{opts}</select></label>
<div class="checks" role="group" aria-label="Moving averages">
<label><input type="checkbox" data-ma="50" checked> 50W</label>
<label><input type="checkbox" data-ma="100" checked> 100W</label>
<label><input type="checkbox" data-ma="200" checked> 200W</label>
</div>
</div>
<div class="tool-grid">
<div class="lw-wrap"><div class="lw-chart" role="img" aria-label="Weekly price chart"></div><span class="ax ax-y">Price (U.S. dollars)</span><span class="ax ax-x">Date</span></div>
<div class="explorer-side"></div>
</div>
<div class="tbl" style="margin-top:1rem"><div class="tbl-head"><h3>Recent retests</h3><p>Return from the week of the retest.</p></div>
<div class="tbl-scroll"><table class="data explorer-events"><thead><tr><th class="txt">Week</th><th>Average</th><th>13 weeks</th><th>26 weeks</th><th>52 weeks</th></tr></thead><tbody></tbody></table></div></div>
</div>
</section>

<section class="section" id="fed-path" aria-labelledby="fed-h">
<div class="section-head"><h2 id="fed-h">Fed path explorer</h2><p>From Kalshi contracts on the upper bound of the federal funds target range.</p></div>
<div class="blocks">{fed}</div>
</section>

<section class="section" id="dca" aria-labelledby="dca-h">
<div class="section-head"><h2 id="dca-h">Dollar-cost averaging calculator</h2><p>Cash waiting for a signal earns the 3-month T-bill rate.</p></div>
<div class="card tool" id="dca-tool">
<form class="tool-controls" novalidate>
<label class="field">Asset<select name="asset">{dca_opts}</select></label>
<label class="field">Weekly amount ($)<input type="number" name="amount" value="100" min="1" step="1" inputmode="decimal" style="width:7rem"></label>
<label class="field">Start year<select name="start">{year_opts}</select></label>
<label class="field">Rule<select name="rule">
<option value="every">Buy every week</option>
<option value="45" selected>Only in fear (index below 45)</option>
<option value="25">Only in extreme fear (below 25)</option>
<option value="custom">Custom threshold</option>
</select></label>
<label class="field thr-field" hidden>Buy when index is below <output name="threshold-out">35</output><input type="range" name="threshold" min="5" max="75" step="1" value="35"></label>
<span class="field-error" hidden>Enter a weekly amount above zero.</span>
</form>
<div class="tool-out dca-out"></div>
<div class="tool-chart dca-chart" role="img" aria-label="Portfolio value over time"></div>
<p class="tool-note">Crypto uses the Crypto Fear &amp; Greed Index; stocks use this site's equity fear-and-greed composite. Each decision uses the reading from the day before. Results run through the last full week, so they can differ a little from the study. See <a href="research/fear-and-greed.html">Buying fear</a>.</p>
</div>
</section>

<section class="section" id="portfolio" aria-labelledby="pf-h">
<div class="section-head"><h2 id="pf-h">Portfolio builder</h2><p>S&amp;P 500 (SPY), U.S. bonds (AGG), and Bitcoin, weekly, before costs and taxes.</p></div>
<div class="card tool" id="portfolio-tool">
<form class="tool-controls" novalidate>
<label class="field">Bitcoin weight <output name="btc-out">5%</output><input type="range" name="btc" min="0" max="20" step="0.5" value="5"></label>
<label class="field">Stocks / bonds in the rest <output name="stocks-out">60% / 40%</output><input type="range" name="stocks" min="0" max="100" step="5" value="60"></label>
<label class="field">Rebalance<select name="rebalance"><option value="4">Monthly</option><option value="13" selected>Quarterly</option><option value="52">Annually</option><option value="0">Never</option></select></label>
<label class="field">Start year<select name="start"></select></label>
</form>
<div class="tool-out pf-out"></div>
<div class="tool-chart pf-chart" role="img" aria-label="Growth of $10,000"></div>
<p class="tool-note">Growth of $10,000, log scale. The comparison keeps the same stock and bond split with no Bitcoin. See <a href="research/btc-portfolio.html">Bitcoin in a 60/40 portfolio</a>.</p>
</div>
</section>

{f'<section class="section" id="correlations" aria-labelledby="cor-h"><div class="section-head"><h2 id="cor-h">Correlation matrix</h2><p>Weekly returns over the last two years.</p></div>{heat}</section>' if heat else ''}
"""
    return page("Tools", body, "", "tools", path="tools.html", scripts=("echarts", "lwc"))


TIER_CLASS = {"Rising": "ow", "Falling": "uw", "Flat": "nt"}


def range_bar(lo: float, hi: float, at: float, axis: tuple[float, float], label: str, zero: bool = False) -> str:
    """A likely range as a bar, with a dot at the forecast."""
    a, b = axis
    pos = lambda v: f"{100 * (min(max(v, a), b) - a) / (b - a):.1f}%"  # noqa: E731
    mark = f'<i class="rng-zero" style="left:{pos(0)}"></i>' if zero else ""
    return (f'<span class="rng" role="img" aria-label="{esc(label)}">{mark}'
            f'<i class="rng-bar" style="left:{pos(lo)};right:calc(100% - {pos(hi)})"></i><i class="rng-dot" style="left:{pos(at)}"></i></span>')


def detail_section(blocks_html: str, doc: str | None, research_dir: Path) -> str:
    """Everything past the main answer, closed by default, with the whole methodology in a single section."""
    _, sections = parse_doc(research_dir / doc) if doc else ({}, [])
    method = ""
    if sections:
        method = ('<details class="acc"><summary>Methodology, limitations, and sources</summary><div class="prose">'
                  + "".join(f"<h3>{esc(t)}</h3>{c}" for t, c in sections) + "</div></details>")
    return f'<section class="method" aria-labelledby="method-h"><h2 id="method-h">More detail</h2>{blocks_html}{method}</section>'


def downloads_html(items) -> str:
    return ('<div class="downloads" aria-label="Downloads">'
            + "".join(f'<a href="data/{esc(f)}" download>{icon("down", 13)} {esc(lbl)}</a>' for lbl, f in items) + "</div>")


def _signed(v: float) -> str:
    return fmt.pct(v, 1)


def housing_page(h: dict, research_dir: Path) -> str:
    r, st, rate = Renderer(), h["status"], h["rate"]
    if st["locked"]:
        status = (f'<span class="lock">{icon("supported", 13)} Locked</span> Forecasts for {esc(st["due"])}, made {esc(_d(st["issued"]))}. '
                  f'The next set locks {esc(_d(st["next"]))}.')
    else:
        status = (f'<span class="lock preview">{icon("alert", 13)} Preview</span> Today\'s reading. '
                  + ("The next set" if st["started"] else "The first official set") + f' locks on {esc(_d(st["next"]))}.')
    lim = 1.1 * max(max(abs(c["lo"]), abs(c["hi"])) for c in h["cities"])
    rows = "".join(
        f'<tr><th scope="row" class="txt">{esc(c["name"])}</th><td class="txt">{tier_pill(c["call"])}</td>'
        f'<td class="big">{_signed(c["forecast"])}</td>'
        f'<td class="rng-cell">{range_bar(c["lo"], c["hi"], c["forecast"], (-lim, lim), f"Likely range {_signed(c["lo"])} to {_signed(c["hi"])}", True)}'
        f'<span class="cell-sub">{_signed(c["lo"])} to {_signed(c["hi"])}</span></td></tr>' for c in h["cities"])
    pad = 0.35 * (rate["hi"] - rate["lo"])
    body = f"""<header class="study-head top"><h1>Housing outlook</h1>
<p class="question">Where are home prices in San Antonio, Austin, and Dallas headed, and where could mortgage rates be in three months?</p></header>
<p class="status-line">{status}</p>
<div class="verdict"><p>{inline_md(h["headline"])}</p></div>
<div class="outlook">
<article class="card"><h3>Yearly home-price growth, {esc(st["due"])}</h3>
<table class="outlook-t"><thead><tr><th scope="col" class="txt">City</th><th scope="col" class="txt">Call</th><th scope="col">Forecast</th><th scope="col">Likely range</th></tr></thead><tbody>{rows}</tbody></table></article>
<article class="card"><h3>30-year mortgage rate, {esc(_d(rate["due"]))}</h3>
<p class="rate-now">{rate["now"]:.2f}%<span>on {esc(_d(rate["date"]))}</span></p>
{range_bar(rate["lo"], rate["hi"], rate["now"], (rate["lo"] - pad, rate["hi"] + pad), f"Likely range {rate['lo']:.2f}% to {rate['hi']:.2f}%")}
<p class="cell-sub">Likely between <b>{rate["lo"]:.2f}%</b> and <b>{rate["hi"]:.2f}%</b>. No up-or-down call: nothing I tested reliably beat assuming rates stay put.</p></article>
</div>
<div class="note-box"><strong>How it works.</strong> Home prices tend to keep doing what they have been doing, so the forecast is that the past year's pace continues. The dot is that forecast. The bar is the likely range: 80% of past misses were smaller than that.</div>
<div class="blocks">{r.block(h["charts"])}</div>
{detail_section("".join(r.block(b) for b in h["details"]), h.get("doc"), research_dir)}
{downloads_html(h["downloads"])}
<p class="fine">For research and education. Not financial, real estate, or lending advice.</p>"""
    return page("Housing outlook", body, "", "housing", path="housing.html",
                description="Quarterly forecasts for San Antonio, Austin, and Dallas home prices and the 30-year mortgage rate, with a public track record.")


def tier_pill(tier: str) -> str:
    return f'<span class="tier {TIER_CLASS.get(tier, "nt")}">{esc(tier)}</span>'


def glossary_page() -> str:
    return page("Glossary", glossary.page_html(), "", "", path="glossary.html", scripts=(),
                description="Plain-English definitions of the finance and statistics terms used on this site.")


def redirect_page(to: str) -> str:
    """Keeps an old address working after its page has moved."""
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Moved</title><meta http-equiv="refresh" content="0; url={to}">'
            f'<link rel="canonical" href="{to}"><meta name="robots" content="noindex"></head><body><p>This page is now <a href="{to}">here</a>.</p></body></html>')


def _d(x) -> str:
    if x is None:
        return "–"
    ts = pd.Timestamp(x)
    return f"{ts:%b} {ts.day}, {ts:%Y}"


def about_page(text_md: str) -> str:
    body = (f'<header class="study-head"><h1>About</h1></header>'
            f'<div class="prose" style="margin-top:1.2rem">{md.markdown(text_md, extensions=["tables"])}</div>')
    return page("About", body, "", "about", path="about.html", scripts=())


def write_static(out: Path) -> None:
    assets = out / "assets"
    (assets / "vendor").mkdir(parents=True, exist_ok=True)
    shutil.copy(STATIC / "site.css", assets / "site.css")
    shutil.copy(STATIC / "site.js", assets / "site.js")
    for f in (STATIC / "vendor").iterdir():
        shutil.copy(f, assets / "vendor" / f.name)
    (out / ".nojekyll").write_text("")
