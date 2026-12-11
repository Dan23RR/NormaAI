"""Article 113 of the AI Act as adopted in 2024 (32024R1689), only to compare.

The comparison with the agreed form (consolidated text of 27 July 2026) must find
again what the hand-written rules R1 and R2 of src/document_check/stale_facts.py say:
the dates of the high-risk obligations moved. Only Article 113 is written here
(``binding`` is Article 113 alone); the quotes are of the act as adopted
("version": "original"), checked by verify_quotes.py against texts/ai_act_original.json.
"""

import z3
from vocab import UNITS, Case, D, Rule

CLAUSES = {
    "orig.113.p2": {
        "article": "113",
        "version": "original",
        "where": "second paragraph",
        "quote": "It shall apply from 2 August 2026.",
    },
    "orig.113.a": {
        "article": "113",
        "version": "original",
        "where": "third paragraph, point (a)",
        "quote": "(a) Chapters I and II shall apply from 2 February 2025;",
    },
    "orig.113.b": {
        "article": "113",
        "version": "original",
        "where": "third paragraph, point (b)",
        "quote": (
            "(b) Chapter III Section 4, Chapter V, Chapter VII and Chapter XII and Article 78 shall "
            "apply from 2 August 2025, with the exception of Article 101;"
        ),
    },
    "orig.113.c": {
        "article": "113",
        "version": "original",
        "where": "third paragraph, point (c)",
        "quote": (
            "(c) Article 6(1) and the corresponding obligations in this Regulation shall apply from "
            "2 August 2027."
        ),
    },
}


def _annex_i(c: Case) -> z3.BoolRef:
    return z3.And(c.annex_I, c.third_party)


RULES = [
    Rule("orig.113.p2", tuple(UNITS), D("2026-08-02"), general=True),
    Rule("orig.113.a", ("Ch.I", "Art.5"), D("2025-02-02")),
    Rule("orig.113.b", ("Ch.III.S4", "Ch.V", "Ch.VII", "Ch.XII", "Art.78"), D("2025-08-02")),
    # "Article 6(1) and the corresponding obligations": read as Sections 1 to 3 for the
    # systems of Article 6(1).
    Rule(
        "orig.113.c",
        ("Ch.III.S1", "Ch.III.S2", "Ch.III.S3"),
        D("2027-08-02"),
        when=_annex_i,
        displaces=_annex_i,
    ),
]


def binding(unit, case, applies):
    return applies(unit)


BINDING_USES = ()
