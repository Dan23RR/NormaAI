"""Agreed form: Articles 113 and 111 of the AI Act (consolidated text of 27 July 2026).

Form A after the comparison with form B (see ``../REGISTRO.md``): the error the
comparison found in A is corrected, and every reading choice either form named is
kept here, so the questions of step 5 can be asked under each of them. Where A and B
had different defaults (Article 50(2) for a system under two transitional rules),
the default is B's: no reason makes it the right one, the questions ask all readings.
Every rule names the clause it comes from; every clause quotes the text word for word.
"""

import z3
from vocab import DEPLOYER, PROVIDER, UNITS, Case, D, Rule

CLAUSES = {
    "113.p2": {
        "article": "113",
        "where": "second paragraph",
        "quote": "It shall apply from 2 August 2026.",
    },
    "113.a": {
        "article": "113",
        "where": "third paragraph, point (a)",
        "quote": "(a) Chapters I and II shall apply from 2 February 2025",
    },
    "113.a.exc": {
        "article": "113",
        "where": "third paragraph, point (a), exception",
        "quote": (
            "with the exception of Article 5(1), first subparagraph, points (ba) and (bb), and "
            "Article 5(1a) and (1b) which shall apply from 2 December 2026"
        ),
    },
    "113.b": {
        "article": "113",
        "where": "third paragraph, point (b)",
        "quote": (
            "(b) Chapter III Section 4, Chapter V, Chapter VII and Chapter XII and Article 78 "
            "shall apply from 2 August 2025, with the exception of Article 101"
        ),
    },
    "113.c.i": {
        "article": "113",
        "where": "third paragraph, point (c)(i)",
        "quote": (
            "(c) Chapter III, Sections 1, 2, and 3, with the exception of Article 6(5), shall "
            "apply from: (i) 2 December 2027 as regards AI systems classified as high-risk "
            "pursuant to Article 6(2) and Annex III"
        ),
    },
    "113.c.ii": {
        "article": "113",
        "where": "third paragraph, point (c)(ii)",
        "quote": (
            "(ii) 2 August 2028 as regards AI systems classified as high-risk pursuant to "
            "Article 6(1) and Annex I"
        ),
    },
    "113.d": {
        "article": "113",
        "where": "third paragraph, point (d)",
        "quote": "(d) Articles 102 to 110 shall apply from 27 July 2026.",
    },
    "6.1": {
        "article": "6",
        "where": "paragraph 1, first subparagraph",
        "quote": (
            "that AI system shall be considered to be high-risk where both of the following "
            "conditions are fulfilled"
        ),
    },
    "6.2": {
        "article": "6",
        "where": "paragraph 2",
        "quote": (
            "In addition to the high-risk AI systems referred to in paragraph 1, AI systems "
            "referred to in Annex III shall be considered to be high-risk."
        ),
    },
    "6.3": {
        "article": "6",
        "where": "paragraph 3, first subparagraph",
        "quote": (
            "By derogation from paragraph 2, an AI system referred to in Annex III shall not be "
            "considered to be high-risk where it does not pose a significant risk of harm to the "
            "health, safety or fundamental rights of natural persons"
        ),
    },
    "6.3.profiling": {
        "article": "6",
        "where": "paragraph 3, third subparagraph",
        "quote": (
            "Notwithstanding the first subparagraph, an AI system referred to in Annex III shall "
            "always be considered to be high-risk where the AI system performs profiling of "
            "natural persons."
        ),
    },
    "111.1": {
        "article": "111",
        "where": "paragraph 1, first subparagraph",
        "quote": (
            "Without prejudice to the application of Article 5 as referred to in Article 113(3), "
            "point (a), AI systems which are components of the large-scale IT systems established "
            "by the legal acts listed in Annex X that have been placed on the market or put into "
            "service before 2 August 2027 shall be brought into compliance with this Regulation "
            "by 31 December 2030."
        ),
    },
    "111.2.first": {
        "article": "111",
        "where": "paragraph 2, first sentence",
        "quote": (
            "Without prejudice to the application of Article 5 as referred to in Article 113, "
            "third paragraph, point (a), this Regulation shall apply to operators of high-risk AI "
            "systems, other than the systems referred to in paragraph 1 of this Article, that "
            "have been placed on the market or put into service before the date of application "
            "of Chapter III referred to in Article 113, only if, as from that date, those systems "
            "are subject to significant changes in their designs."
        ),
    },
    "111.2.second": {
        "article": "111",
        "where": "paragraph 2, second sentence",
        "quote": (
            "In any case, the providers and deployers of high-risk AI systems intended to be used "
            "by public authorities shall take the necessary steps to comply with the requirements "
            "and obligations laid down in this Regulation by 2 August 2030."
        ),
    },
    "111.3": {
        "article": "111",
        "where": "paragraph 3",
        "quote": (
            "Providers of general-purpose AI models that have been placed on the market before "
            "2 August 2025 shall take the necessary steps in order to comply with the obligations "
            "laid down in this Regulation by 2 August 2027."
        ),
    },
    "111.4": {
        "article": "111",
        "where": "paragraph 4",
        "quote": (
            "Providers of AI systems, including general-purpose AI systems, generating synthetic "
            "audio, image, video or text content, that have been placed on the market before "
            "2 August 2026 shall take the necessary steps in order to comply with Article 50(2) "
            "by 2 December 2026."
        ),
    },
}

READINGS = {
    # Point (c) gives Sections 1 to 3 two dates "as regards" two classes of systems. For
    # a case in neither class (an Annex III system that Article 6(3) makes not high-risk,
    # a general-purpose AI model): "as_regards", point (c) displaces the general rule only
    # for the two classes, the others keep 2 August 2026; "whole_sections", point (c)
    # takes the three sections out of the general rule for every case, and gives no date
    # to the others; "annex_listed", point (i) is read as every system referred to in
    # Annex III, high-risk or not.
    "c_scope": ("as_regards", "whole_sections", "annex_listed"),
    # A system classified as high-risk both under Article 6(1) and under Article 6(2):
    # "both", points (i) and (ii) give it two dates; "annex_I_first", "In addition to the
    # high-risk AI systems referred to in paragraph 1" keeps it out of Article 6(2).
    "overlap": ("both", "annex_I_first"),
    # Article 111(2), "the date of application of Chapter III referred to in Article 113":
    # Article 113 now gives Chapter III several dates. "per_system", the date of point (c)
    # for the system's class; "earliest_part", the first day a part of Chapter III applies
    # (point (b), Section 4); "general_date", the second paragraph of Article 113;
    # "latest_part", the last date of point (c).
    "ch3_date": ("per_system", "earliest_part", "general_date", "latest_part"),
    # "by <date>": compliance is due on that day ("on_the_day") or from the next day.
    "by": ("on_the_day", "day_after"),
    # Article 111(2), second sentence, "In any case": the high-risk systems of the first
    # sentence only ("legacy_only"), or every high-risk system intended to be used by
    # public authorities, the Annex X components of paragraph 1 included.
    "in_any_case": ("legacy_only", "all_public_high_risk"),
    # A provider of a system placed before 2 August 2026 that generates synthetic content
    # and is also under paragraph 1 or 2 of Article 111. Paragraph 4 always gives it until
    # 2 December 2026 for Article 50(2); after that: "over_2_only" (form B), paragraph 4
    # prevails over paragraph 2 but paragraph 1 keeps the Annex X components until
    # 31 December 2030; "over_1_and_2" (form A), paragraph 4 prevails over both;
    # "yields", paragraphs 1 and 2 still apply on top of paragraph 4.
    "art50_2_transition": ("over_2_only", "over_1_and_2", "yields"),
    # Form B: Article 111(2), first sentence, "this Regulation shall apply ... only if":
    # every unit ("whole_regulation") or, since the cut-off is the date of Chapter III,
    # only Chapter III, Sections 1, 2, 3 and 5 ("chapter_III_only").
    "scope_111_2": ("whole_regulation", "chapter_III_only"),
    # Form B: "only if, as from that date, those systems are subject to significant
    # changes": a change made before the cut-off does not count ("ignored"), or counts as
    # from the cut-off day ("counts_from_date").
    "change_before_date": ("ignored", "counts_from_date"),
}
reading: dict[str, str] = {}


# ─── Article 6: the classes point (c) uses ────────────────────────────────────


def hr_6_1(c: Case) -> z3.BoolRef:
    """Classified as high-risk pursuant to Article 6(1): conditions (a) and (b)."""
    return z3.And(c.annex_I, c.third_party)


def hr_6_2(c: Case) -> z3.BoolRef:
    """Classified as high-risk pursuant to Article 6(2) and Annex III."""
    listed = z3.And(c.annex_III, z3.Or(z3.Not(c.derogation), c.profiling))
    if reading.get("overlap") == "annex_I_first":
        return z3.And(listed, z3.Not(hr_6_1(c)))
    return listed


def high_risk(c: Case) -> z3.BoolRef:
    return z3.Or(hr_6_1(c), hr_6_2(c))


# ─── Article 113 ──────────────────────────────────────────────────────────────


def _c_i(c: Case) -> z3.BoolRef:
    if reading.get("c_scope") == "annex_listed":
        listed = c.annex_III
        if reading.get("overlap") == "annex_I_first":
            listed = z3.And(listed, z3.Not(hr_6_1(c)))
        return listed
    return hr_6_2(c)


def _c_ii(c: Case) -> z3.BoolRef:
    return hr_6_1(c)


def _displaces_i(c: Case) -> z3.BoolRef:
    return z3.BoolVal(True) if reading.get("c_scope") == "whole_sections" else _c_i(c)


def _displaces_ii(c: Case) -> z3.BoolRef:
    return z3.BoolVal(True) if reading.get("c_scope") == "whole_sections" else _c_ii(c)


SECTIONS_1_TO_3 = ("Ch.III.S1", "Ch.III.S2", "Ch.III.S3")

RULES = [
    # "It shall apply from 2 August 2026": every unit; the points of the third paragraph
    # ("However:") displace it for the units they name.
    Rule("113.p2", tuple(UNITS), D("2026-08-02"), general=True),
    Rule("113.a", ("Ch.I", "Art.5"), D("2025-02-02")),
    Rule("113.a.exc", ("Art.5(1)(ba)", "Art.5(1)(bb)", "Art.5(1a)", "Art.5(1b)"), D("2026-12-02")),
    # Article 101 is left out of point (b): the general rule.
    Rule("113.b", ("Ch.III.S4", "Ch.V", "Ch.VII", "Ch.XII", "Art.78"), D("2025-08-02")),
    # Article 6(5) is left out of point (c): the general rule.
    Rule("113.c.i", SECTIONS_1_TO_3, D("2027-12-02"), when=_c_i, displaces=_displaces_i),
    Rule("113.c.ii", SECTIONS_1_TO_3, D("2028-08-02"), when=_c_ii, displaces=_displaces_ii),
    Rule("113.d", ("Arts.102-110",), D("2026-07-27")),
]


# ─── Article 111 ──────────────────────────────────────────────────────────────


def _due(day_iso: str) -> int:
    """First day compliance is required under "by <day>"."""
    return D(day_iso) + (1 if reading.get("by") == "day_after" else 0)


def chapter_iii_date(c: Case) -> z3.ArithRef:
    """Article 111(2): "the date of application of Chapter III referred to in Article 113"."""
    choice = reading.get("ch3_date")
    if choice == "earliest_part":
        return z3.IntVal(D("2025-08-02"))
    if choice == "general_date":
        return z3.IntVal(D("2026-08-02"))
    if choice == "latest_part":
        return z3.IntVal(D("2028-08-02"))
    return z3.If(hr_6_2(c), D("2027-12-02"), D("2028-08-02"))


def paragraph_1(c: Case) -> z3.BoolRef:
    """Article 111(1): Annex X components placed before 2 August 2027."""
    return z3.And(z3.Not(c.gpai_model), c.annex_X, c.placed < D("2027-08-02"))


def paragraph_2(c: Case) -> z3.BoolRef:
    """Article 111(2), first sentence: the high-risk systems placed before the cut-off."""
    return z3.And(
        z3.Not(c.gpai_model),
        high_risk(c),
        z3.Not(paragraph_1(c)),
        c.placed < chapter_iii_date(c),
    )


ARTICLE_5 = ("Art.5", "Art.5(1)(ba)", "Art.5(1)(bb)", "Art.5(1a)", "Art.5(1b)")
CHAPTER_III = ("Ch.III.S1", "Ch.III.S2", "Ch.III.S3", "Ch.III.S5")


def binding(unit: str, c: Case, applies) -> z3.BoolRef:
    base = applies(unit)
    # Paragraphs 1 and 2: "Without prejudice to the application of Article 5".
    if unit in ARTICLE_5:
        return base
    cutoff = chapter_iii_date(c)
    public = z3.And(c.public_authority, z3.Or(c.role == PROVIDER, c.role == DEPLOYER))
    in_any_case = z3.And(public, c.day >= _due("2030-08-02"))
    # Paragraph 2: the Regulation applies to those operators only from a significant change
    # made as from the cut-off day.
    changed = z3.And(c.changed >= cutoff, c.day >= c.changed)
    if reading.get("change_before_date") == "counts_from_date":
        changed = z3.Or(changed, z3.And(c.changed < cutoff, c.day >= cutoff))
    para_2 = z3.And(base, z3.Or(changed, in_any_case))
    if reading.get("scope_111_2") == "chapter_III_only" and unit not in CHAPTER_III:
        para_2 = base
    para_1 = z3.And(base, c.day >= _due("2030-12-31"))
    if reading.get("in_any_case") == "all_public_high_risk":
        para_1 = z3.And(base, z3.Or(c.day >= _due("2030-12-31"), z3.And(high_risk(c), in_any_case)))
    result = z3.If(paragraph_1(c), para_1, z3.If(paragraph_2(c), para_2, base))
    if unit == "Art.50(2)":
        # Paragraph 4: until 2 December 2026 for every such provider.
        early = z3.And(c.synthetic, c.placed < D("2026-08-02"), c.role == PROVIDER)
        waiting = z3.And(early, c.day < _due("2026-12-02"))
        deadline = z3.And(base, z3.Not(waiting))
        choice = reading.get("art50_2_transition")
        if choice == "over_1_and_2":
            result = z3.If(early, deadline, result)
        elif choice == "over_2_only":
            result = z3.If(
                z3.And(early, z3.Not(paragraph_1(c))), deadline, z3.And(result, z3.Not(waiting))
            )
        else:  # yields
            result = z3.And(result, z3.Not(waiting))
    # Paragraph 3: providers of general-purpose AI models placed before 2 August 2025.
    old_model = z3.And(c.gpai_model, c.placed < D("2025-08-02"), c.role == PROVIDER)
    return z3.If(
        old_model, z3.And(base, c.day >= _due("2027-08-02")), z3.If(c.gpai_model, base, result)
    )


BINDING_USES = (
    "6.1",
    "6.2",
    "6.3",
    "6.3.profiling",
    "111.1",
    "111.2.first",
    "111.2.second",
    "111.3",
    "111.4",
)
