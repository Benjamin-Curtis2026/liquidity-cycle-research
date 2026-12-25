"""Plain-language definitions, and the pop-ups that show them.

Each term is underlined once per page, at its first mention in regular text. Headlines, charts, buttons, and
cards that are links are left alone. A term with no mention in regular text is marked in a table heading or in
the methodology instead. Without JavaScript the same links open the glossary page.
"""
from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass

FED, INVEST, CHARTS, TESTS = "The Fed and the economy", "Investing and risk", "Charts and timing", "How the tests are judged"
Q = r"(?:'|&#x27;|&#39;|’|&rsquo;)"


@dataclass(frozen=True)
class Term:
    key: str
    name: str
    group: str
    what: str
    why: str
    pattern: str
    captions: bool = False          # may be marked in the line under a chart title
    skip: tuple = ()                # pages where the word means something narrower


TERMS = [
    Term("net-liquidity", "Net liquidity", FED,
         "A rough count of the cash the Fed has put into the financial system, minus money parked in the government's own account and in an overnight program at the Fed.",
         "Many investors think more of it lifts stocks and crypto. This site tests whether that's true.", r"net liquidity"),
    Term("fed-balance-sheet", "Fed balance sheet", FED,
         "Everything the Fed owns, mostly government and mortgage bonds. When it buys more, it adds new money to the system.",
         "It's the biggest piece of net liquidity.", rf"(?:Fed(?:eral Reserve)?(?:{Q}s)? )?balance[- ]sheets?"),
    Term("fomc", "FOMC", FED,
         "The group at the Fed that votes on interest rates. It normally meets eight times a year.",
         "Markets often move on the days it announces a decision.", r"\bFOMC\b"),
    Term("fed-funds-rate", "Fed funds rate", FED,
         "The rate banks charge each other to borrow overnight. The Fed steers it, and it affects rates on savings, credit cards, and loans.",
         "It's the rate people mean when they say the Fed hiked or cut.", r"fed(?:eral)? funds(?: rate)?"),
    Term("basis-point", "Basis point (bp)", FED,
         "One hundredth of a percentage point. A 25 basis point hike raises a rate by 0.25 points, like 4.00% to 4.25%.",
         "It's how traders describe small rate changes.", r"\bbp\b|basis points?"),
    Term("yield-curve", "Yield curve", FED,
         "A comparison of what the government pays to borrow for a short time and for a long time. Longer loans usually pay more.",
         "When short-term rates climb above long-term ones, a recession has often followed.", r"yield[- ]curve"),
    Term("credit-spread", "Credit spread", FED,
         "The extra interest companies pay to borrow compared with the government.",
         "When it jumps, lenders are getting nervous about being paid back.", r"credit spreads?|high-yield (?:bond )?spreads?"),
    Term("financial-conditions", "Financial conditions", FED,
         "How easy or hard it is to borrow and raise money right now, rolled into one score.",
         "Easy money tends to help markets, and tight money tends to slow things down. On the Chicago Fed's index used here, below zero means easier than average.",
         r"financial conditions|\bNFCI\b"),
    Term("taylor-rule", "Taylor rule", FED,
         "A formula that suggests where the Fed's rate should be, based on inflation and how strong the economy is.",
         "Comparing it with the actual rate shows whether the Fed looks strict or relaxed.", r"Taylor[- ]rules?"),
    Term("cpi-pce", "CPI and PCE", FED,
         "Two government measures of how fast prices are rising. The Fed's 2% inflation goal is based on PCE.",
         "Inflation is a big part of why the Fed raises or cuts rates.", r"(?:core )?\b(?:CPI|PCE)\b"),
    Term("t-bill", "T-bill", FED,
         "A short-term loan to the U.S. government, and about as safe as investing gets.",
         "It's what waiting cash earns in these tests.", r"T-bills?|Treasury bills?"),
    Term("prediction-market", "Prediction market", FED,
         "A site where people bet real money on what will happen, such as Kalshi or Polymarket. The price of a bet works like the odds.",
         "The odds of a Fed hike or cut on this site come from these prices.", r"prediction[- ]markets?|\bKalshi\b|\bPolymarket\b"),
    Term("sharpe-ratio", "Sharpe ratio", INVEST,
         "How much extra return you earned for the ups and downs you sat through. Higher is better.",
         "It shows whether a strategy was actually better or just took more risk.", r"Sharpe(?: ratios?)?"),
    Term("drawdown", "Drawdown", INVEST,
         "How far something falls from a high point before it recovers.",
         "It tells you how painful an investment would have been to hold.", r"(?:max(?:imum)? )?drawdowns?"),
    Term("volatility", "Volatility", INVEST,
         "How much a price swings around. Bigger swings mean higher volatility.",
         "Two investments can earn the same return with very different rides.", r"volatility"),
    Term("vix", "VIX", INVEST,
         "A gauge of how bumpy traders expect the stock market to be over the next month. People call it the fear index.",
         "A high number means investors are paying up for protection.", r"\bVIX\b"),
    Term("sixty-forty", "60/40 portfolio", INVEST,
         "A classic mix of 60% stocks for growth and 40% bonds for stability.",
         "It's the starting point for testing whether adding Bitcoin helps.", r"60/40(?: portfolio| mix)?"),
    Term("rebalancing", "Rebalancing", INVEST,
         "Selling some of what grew and buying what lagged, to get back to your original mix.",
         "Without it, one winner can slowly take over the whole portfolio.", r"\brebalanc(?:ing|ed|es|e)\b"),
    Term("dollar-cost-averaging", "Dollar-cost averaging", INVEST,
         "Investing the same amount on a regular schedule, whatever the price is.",
         "It's the simple habit that buying the fear has to beat.", r"dollar-cost averaging|\bDCA\b"),
    Term("fear-and-greed", "Fear & Greed Index", INVEST,
         "A score from 0 to 100 for the mood of a market. Low means scared, and high means overconfident.",
         "Some investors buy when it's low. This site tests whether that pays.", r"fear[- ](?:&amp;|and)[- ]greed(?: index)?"),
    Term("beta", "Beta", INVEST,
         "How much something tends to move when the market moves. A beta of 2 means about twice as much, up or down.",
         "It shows whether a winner was truly strong or just riding the market.", r"\bbetas?\b", skip=("btc-factors",)),
    Term("annualized-return", "Annualized return", INVEST,
         "The steady yearly growth rate that would take you from the starting amount to the ending amount.",
         "It lets you compare results from different lengths of time.", r"annualized(?: returns?)?|\bCAGR\b"),
    Term("correlation", "Correlation", INVEST,
         "How closely two things move together, from -1 (opposite) to +1 (in step). Zero means no pattern.",
         "Moving together doesn't prove that one causes the other.", r"\bcorrelations?\b"),
    Term("capital-spending", "Capital spending (capex)", INVEST,
         "Money a company spends on things that last, like buildings, data centers, and equipment.",
         "It shows how much big tech is really putting into AI.", r"capital (?:spending|expenditures?)|\bcapex\b"),
    Term("hyperscaler", "Hyperscaler", INVEST,
         "One of the giant tech companies that run enormous data centers, like Amazon, Microsoft, and Google.",
         "Their spending drives most of the AI build-out.", r"\bhyperscalers?\b"),
    Term("halving", "Halving", INVEST,
         "About every four years, the reward for creating new Bitcoin is cut in half, so new supply slows down.",
         "Many people think it drives Bitcoin's big cycles.", r"\bhalvings?\b"),
    Term("risk-contribution", "Risk contribution", INVEST,
         "How much of a portfolio's total ups and downs comes from one holding.",
         "A 5% slice of Bitcoin can cause much more than 5% of the swings.", r"risk contributions?|share of (?:the )?(?:portfolio(?:'s)? )?risk"),
    Term("moving-average", "Moving average", CHARTS,
         "The average price over a set stretch, such as the last 50 or 200 weeks. It smooths out the noise.",
         "Many investors watch it to judge the long-term trend.", r"(?:\d+-week )?moving averages?|(?:50|100|200)-week averages?"),
    Term("pullback", "Pullback (retest)", CHARTS,
         "When a rising price drops back down to a level people are watching, such as a moving average.",
         "This site tests whether those dips are good times to buy.", r"\b(?:pullbacks?|retests?|retracements?)\b"),
    Term("momentum", "Momentum", CHARTS,
         "The tendency of recent winners to keep winning, and recent losers to keep losing, for a while.",
         "For decades it helped pick stock sectors. This site finds the effect has faded since 2006, which doesn't mean it's gone.", r"\bmomentum\b"),
    Term("regime", "Regime", CHARTS,
         "The kind of environment the market is in, such as liquidity growing or shrinking.",
         "A strategy can work in one regime and fail in another.", r"\bregimes?\b", skip=("fear-and-greed",)),
    Term("log-scale", "Log scale", CHARTS,
         "A chart where equal distances mean equal percentage moves, so $10 to $20 looks as big as $1,000 to $2,000.",
         "It keeps old price moves from looking tiny next to recent ones.", r"log scale", captions=True),
    Term("baseline", "Baseline", TESTS,
         "What you'd get by doing nothing special, like buying on any random day.",
         "A strategy only matters if it beats this.", r"\bbaselines?\b"),
    Term("p-value", "P-value", TESTS,
         "How often pure luck would give a result at least this strong. Below 0.05 is the usual cutoff for taking it seriously.",
         "It helps separate a real pattern from a lucky streak.", r"\bp-values?\b|\bp (?:=|&lt;) ?0?\.\d+"),
    Term("many-tests", "Correction for many tests", TESTS,
         "A higher bar used when you test a lot of ideas, because some will look good by luck.",
         "It keeps this site from calling lucky results real.",
         r"Bonferroni(?:[- ]correct(?:ion|ed))?|corrections? for (?:\d+|many|multiple|several|the number of)(?: \w+){0,2} (?:tests|comparisons)|correcting for \d+ tests"),
    Term("edge", "Edge", TESTS,
         "How much better a strategy did than the comparison, on average.",
         "No edge means you could have skipped the effort.", r"\bedge\b"),
]
BY_KEY = {t.key: t for t in TERMS}
_RX = {t.key: re.compile(t.pattern, re.I) for t in TERMS}

_TOKEN = re.compile(r"(<!--.*?-->|<script\b.*?</script>|<style\b.*?</style>|<[^>]+>)", re.S)
_VOID = {"br", "img", "input", "hr", "meta", "link", "path", "circle", "col", "source"}
_NEVER = {"a", "button", "h1", "h2", "h3", "h4", "label", "select", "option", "output", "summary", "code", "pre", "svg", "nav"}
_NEVER_CLASS = {"metric", "tag", "downloads", "crumbs", "status-line", "fine", "tool-note", "tool-controls", "hero", "rcard"}
PER_BLOCK = 2           # underlines per paragraph; a third only when a term appears nowhere else in view
ONLY = {"": {"net-liquidity"}, "about": set(), "glossary": set()}      # pages kept nearly or fully clear of underlines


def _place(stack: list[tuple[str, frozenset, str]]) -> str | None:
    """Where a piece of text sits: body text, a table heading, a chart's subtitle, the methodology, or nowhere to mark."""
    names = {n for n, _, _ in stack}
    classes = frozenset().union(*(c for _, c, _ in stack)) if stack else frozenset()
    if names & _NEVER or classes & _NEVER_CLASS:
        return None
    if "fig-sub" in classes:
        return "caption"
    if "question" in classes:
        return "question"
    closed = "details" in names
    if names & {"p", "li", "figcaption"}:
        return "method" if closed else "text"
    if "thead" in names and "sortable" not in classes:
        return "method" if closed else "heading"
    return None


def annotate(body: str, page: str = "", root: str = "") -> tuple[str, list[str]]:
    """Mark each term's first mention on a page. Returns the new HTML and the terms used."""
    parts = _TOKEN.split(body)
    stack, spots, block = [], [], 0
    for i, tok in enumerate(parts):
        if i % 2:
            m = re.match(r"<(/?)([a-zA-Z][\w-]*)([^>]*)>", tok, re.S)
            if not m or m.group(2).lower() in _VOID or tok.endswith("/>") or m.group(2).lower() in ("script", "style"):
                continue
            name = m.group(2).lower()
            if m.group(1):
                while stack:
                    if stack.pop()[2] == name:
                        break
            else:
                cls = re.search(r'class="([^"]*)"', m.group(3))
                stack.append((name, frozenset(cls.group(1).split()) if cls else frozenset(), name))
                if name in ("p", "li", "th", "figcaption"):
                    block += 1
        elif tok.strip():
            if stack and stack[-1][0] == "summary" and tok.strip() == "References":       # paper titles stay as published
                stack[-2] = ("nav", *stack[-2][1:])
            where = _place(stack)
            if where:
                spots.append((i, where, block))
    chosen: dict[int, list[tuple[int, int, str]]] = {}
    load: dict[int, int] = {}
    used = []

    def mark(term: Term, places: tuple, most: int) -> bool:
        for i, where, blk in spots:
            if where not in places or load.get(blk, 0) >= most:
                continue
            for m in _RX[term.key].finditer(parts[i]):
                if all(m.end() <= a or m.start() >= b for a, b, _ in chosen.get(i, [])):
                    chosen.setdefault(i, []).append((m.start(), m.end(), term.key))
                    load[blk] = load.get(blk, 0) + 1
                    return True
        return False

    given = set(re.findall(r'data-term="([^"]+)"', body))         # already marked by hand
    used += [t.key for t in TERMS if t.key in given]
    allowed = ONLY.get(page, set(BY_KEY))
    left = [t for t in TERMS if t.key in allowed and page not in t.skip and t.key not in given]
    for places, most in ((("text",), PER_BLOCK), (("heading",), PER_BLOCK), (("caption",), PER_BLOCK), (("question",), PER_BLOCK),
                         (("text", "question"), PER_BLOCK + 1), (("method",), PER_BLOCK)):
        for t in list(left):
            if places == ("caption",) and not t.captions:
                continue
            if mark(t, places, most):
                used.append(t.key)
                left.remove(t)
    for i, marks in chosen.items():
        s = parts[i]
        for a, b, key in sorted(marks, reverse=True):
            s = s[:a] + link(key, s[a:b], root) + s[b:]
        parts[i] = s
    return "".join(parts), used


def link(key: str, text_html: str, root: str = "") -> str:
    return f'<a class="term" href="{root}glossary.html#{key}" data-term="{key}" aria-haspopup="dialog">{text_html}</a>'


def payload(keys: list[str]) -> str:
    """Definitions for the terms on this page, read by the pop-up script."""
    if not keys:
        return ""
    data = {k: [BY_KEY[k].name, BY_KEY[k].what, BY_KEY[k].why] for k in keys}
    return f'<script type="application/json" id="terms">{json.dumps(data, ensure_ascii=False).replace("</", "<" + chr(92) + "/")}</script>'


def page_html() -> str:
    """The glossary page: every term, by group."""
    e = lambda s: html.escape(s, quote=False)  # noqa: E731
    out = []
    for g in (FED, INVEST, CHARTS, TESTS):
        items = "".join(f'<div class="gl" id="{t.key}"><dt>{e(t.name)}</dt><dd>{e(t.what)}</dd><dd class="gl-why">{e(t.why)}</dd></div>'
                        for t in sorted((t for t in TERMS if t.group == g), key=lambda t: t.name.lower()))
        out.append(f'<section class="section"><h2>{e(g)}</h2><dl class="gl-list">{items}</dl></section>')
    return ('<header class="study-head"><h1>Glossary</h1><p class="question">The finance and statistics terms used on this site, in plain English.</p></header>'
            + "".join(out))
