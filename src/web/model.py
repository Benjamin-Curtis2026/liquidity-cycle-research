"""Page model: what a study produces before it becomes HTML."""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from .. import fmt

TONES = ("supported", "mixed", "faded", "rejected", "monitor", "unavailable")

TOPICS = {
    "liquidity": "Liquidity",
    "fed": "Fed and macro",
    "crypto": "Crypto",
    "equities": "Equities and AI",
    "portfolio": "Portfolio and risk",
    "timing": "Timing signals",
}


@dataclass
class Stat:
    label: str
    value: str
    note: str = ""
    tone: str = ""          # up | down | warn | info (colors the note)
    href: str | None = None
    arrow: bool = False     # show a direction arrow; only for notes that describe a change


@dataclass
class Verdict:
    tag: str
    tone: str               # one of TONES
    headline: str


class Table:
    """A display table. Cells are strings or (display, sort_value[, css_class]) tuples."""

    def __init__(self, columns: list[str], rows: list[list], title: str | None = None,
                 note: str | None = None, sortable: bool = True, text_cols: tuple = (0,)):
        self.columns, self.rows, self.title, self.note = columns, rows, title, note
        self.sortable, self.text_cols = sortable, set(text_cols)

    @staticmethod
    def pct(v, digits: int = 1, sign: bool = True, color: bool = False):
        cls = None
        if color and not fmt._missing(v):
            cls = "pos" if v > 0 else "neg" if v < 0 else None
        return (fmt.pct(v, digits, sign), None if fmt._missing(v) else float(v), cls)

    @staticmethod
    def num(v, digits: int = 2, sign: bool = False):
        return (fmt.num(v, digits, sign), None if fmt._missing(v) else float(v))

    @staticmethod
    def date(v):
        return (fmt.date(v), None if fmt._missing(v) else pd.Timestamp(v).value // 10**9)

    @staticmethod
    def p(v):
        return (fmt.pval(v), None if fmt._missing(v) else float(v))


def H2(text: str, anchor: str | None = None) -> dict:
    return {"type": "h2", "text": text, "id": anchor}


def P(text: str) -> dict:
    return {"type": "p", "text": text}


def Chart(spec: dict, note: str | None = None) -> dict:
    return {"type": "chart", "spec": spec, "note": note}


def Tbl(table: Table) -> dict:
    return {"type": "table", "table": table}


def Row(*blocks) -> dict:
    return {"type": "row", "items": [b for b in blocks if b]}


def Html(html: str) -> dict:
    return {"type": "html", "html": html}


def More(title: str, *blocks) -> dict:
    """A closed section the reader opens for detail."""
    return {"type": "more", "title": title, "items": [b for b in blocks if b]}


@dataclass
class Study:
    key: str
    title: str
    question: str
    topic: str
    verdict: Verdict
    stats: list[Stat] = field(default_factory=list)
    blocks: list[dict] = field(default_factory=list)
    doc: str = ""
    card: str = ""                      # one-line result for research cards
    hook: str = ""                      # short question used as the card headline
    plain: str = ""                     # the result in everyday words, for the front page
    downloads: list[tuple[str, str]] = field(default_factory=list)


def unavailable(key: str, title: str, question: str, topic: str, doc: str, why: str) -> Study:
    return Study(key, title, question, topic, Verdict("Data unavailable", "unavailable", why),
                 doc=doc, card=why)
