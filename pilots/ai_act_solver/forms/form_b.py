"""Form B: Articles 113 and 111 of Regulation (EU) 2024/1689, as consolidated on 27 July 2026.

Written from the locked English text only.
"""

import z3
from vocab import DEPLOYER, PROVIDER, UNITS, D, Rule

# ---------------------------------------------------------------------------------
# Clauses: the exact words each rule or part of ``binding`` comes from.
# ---------------------------------------------------------------------------------
CLAUSES = {
    "113.p2": {
        "article": "113",
        "where": "second paragraph",
        "quote": "It shall apply from 2 August 2026.",
    },
    "113.a1": {
        "article": "113",
        "where": "third paragraph, point (a), main rule",
        "quote": "(a) Chapters I and II shall apply from 2 February 2025",
    },
    "113.a2": {
        "article": "113",
        "where": "third paragraph, point (a), exception",
        "quote": (
            "with the exception of Article 5(1), first subparagraph, points (ba) and (bb), "
            "and Article 5(1a) and (1b) which shall apply from 2 December 2026"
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
            "(c) Chapter III, Sections 1, 2, and 3, with the exception of Article 6(5), "
            "shall apply from: (i) 2 December 2027 as regards AI systems classified as "
            "high-risk pursuant to Article 6(2) and Annex III"
        ),
    },
    "113.c.ii": {
        "article": "113",
        "where": "third paragraph, point (c)(ii)",
        "quote": (
            "(c) Chapter III, Sections 1, 2, and 3, with the exception of Article 6(5), "
            "shall apply from: (i) 2 December 2027 as regards AI systems classified as "
            "high-risk pursuant to Article 6(2) and Annex III; and (ii) 2 August 2028 as "
            "regards AI systems classified as high-risk pursuant to Article 6(1) and Annex I"
        ),
    },
    "113.d": {
        "article": "113",
        "where": "third paragraph, point (d)",
        "quote": "(d) Articles 102 to 110 shall apply from 27 July 2026",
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
    "111.2a": {
        "article": "111",
        "where": "paragraph 2, first sentence",
        "quote": (
            "Without prejudice to the application of Article 5 as referred to in Article 113, "
            "third paragraph, point (a), this Regulation shall apply to operators of high-risk "
            "AI systems, other than the systems referred to in paragraph 1 of this Article, that "
            "have been placed on the market or put into service before the date of application "
            "of Chapter III referred to in Article 113, only if, as from that date, those systems "
            "are subject to significant changes in their designs."
        ),
    },
    "111.2b": {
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


# ---------------------------------------------------------------------------------
# Classification, as far as Article 113(c) needs it.
# ---------------------------------------------------------------------------------
def high_risk_annex_III(c):
    """High-risk pursuant to Article 6(2) and Annex III: in Annex III, and either the
    Article 6(3) derogation does not hold or the system performs profiling."""
    return z3.And(c.annex_III, z3.Or(z3.Not(c.derogation), c.profiling))


def high_risk_annex_I(c):
    """High-risk pursuant to Article 6(1) and Annex I: both conditions of Article 6(1)."""
    return z3.And(c.annex_I, c.third_party)


def high_risk_exception_covers(c):
    return z3.Or(high_risk_annex_III(c), high_risk_annex_I(c))


# ---------------------------------------------------------------------------------
# Article 113.
# ---------------------------------------------------------------------------------
RULES = [
    # "It shall apply from 2 August 2026": the general rule, for every part that no
    # exception of the third paragraph gives another date. In particular this is the date
    # of Chapter III Section 5, of Article 6(5), of Article 101 (excluded from (b) and
    # not named elsewhere), of Chapter IV including Article 50(2), and of Chapters VI,
    # VIII, IX (except 78), X and XI. For Sections 1 to 3 of Chapter III it is also the
    # date for AI systems that are not high-risk (point (c) only speaks of high-risk
    # systems), e.g. an Annex III system that benefits from the Article 6(3) derogation.
    Rule("113.p2", tuple(UNITS), D("2026-08-02"), general=True),
    Rule("113.a1", ("Ch.I", "Art.5"), D("2025-02-02")),
    Rule(
        "113.a2",
        ("Art.5(1)(ba)", "Art.5(1)(bb)", "Art.5(1a)", "Art.5(1b)"),
        D("2026-12-02"),
    ),
    Rule(
        "113.b",
        ("Ch.III.S4", "Ch.V", "Ch.VII", "Ch.XII", "Art.78"),
        D("2025-08-02"),
    ),
    # Point (c): Sections 1, 2, 3 (Article 6(5) excepted) from different days depending on
    # the classification. A system that is high-risk under both Article 6(1) and 6(2)
    # gets two different dates: both rules are written, the solver reports the conflict.
    Rule(
        "113.c.i",
        ("Ch.III.S1", "Ch.III.S2", "Ch.III.S3"),
        D("2027-12-02"),
        when=high_risk_annex_III,
        displaces=high_risk_exception_covers,
    ),
    Rule(
        "113.c.ii",
        ("Ch.III.S1", "Ch.III.S2", "Ch.III.S3"),
        D("2028-08-02"),
        when=high_risk_annex_I,
        displaces=high_risk_exception_covers,
    ),
    Rule("113.d", ("Arts.102-110",), D("2026-07-27")),
]

# ---------------------------------------------------------------------------------
# Readings.
# ---------------------------------------------------------------------------------
READINGS = {
    # Article 111(2), first sentence: "this Regulation shall apply to operators of
    # high-risk AI systems ... only if ... significant changes".
    # whole_regulation: the words are "this Regulation", so every unit (except Article 5,
    #   expressly reserved) is suspended for a legacy high-risk system until it is changed.
    # chapter_III_only: the date of reference is the date of application of Chapter III,
    #   and the paragraph is about the requirements for high-risk systems, so only
    #   Chapter III Sections 1, 2, 3 and 5 are suspended; Chapters I, IV and V follow
    #   Article 113 alone.
    "scope_111_2": ("whole_regulation", "chapter_III_only"),
    # "only if, as from that date, those systems are subject to significant changes":
    # ignored: a change made before the date of application of Chapter III does not count,
    #   only a change from that date on does.
    # counts_from_date: a system already changed before that date is "subject to" the
    #   change as from that date, so the Regulation applies to it from that date.
    "change_before_date": ("ignored", "counts_from_date"),
    # A legacy high-risk system (Article 111(2) suspends the Regulation) that also
    # generates synthetic content and was placed before 2 August 2026 (Article 111(4)
    # obliges its provider to comply with Article 50(2) by 2 December 2026).
    # 111_4_prevails: the specific duty in paragraph 4 stands despite paragraph 2.
    # 111_2_prevails: paragraph 2 says the Regulation applies "only if" the system is
    #   changed, so Article 50(2) too waits for the change.
    "legacy_vs_50_2": ("111_4_prevails", "111_2_prevails"),
}
reading = {}

# ---------------------------------------------------------------------------------
# Article 111 read with Article 113.
#
# "by <date>" (111(1), (2) second sentence, (3), (4)): I read it as "no later than that
# date, the date itself included": the operator is not bound before the date, and is
# bound from the date itself (the deadline day is the day on which compliance is due).
# The "take the necessary steps" wording in (2), (3), (4) is not modelled as a separate
# earlier duty: the question is whether compliance with the unit is due on case.day.
#
# Article 5 (units Art.5, Art.5(1)(ba), Art.5(1)(bb)) is reserved by 111(1) and 111(2)
# ("without prejudice to the application of Article 5"): for these units Article 111
# changes nothing and Article 113 alone answers. Paragraphs 3 and 4 do not mention it;
# paragraph 3 is about "obligations" for models, and Article 5 prohibits uses of systems,
# so I leave it outside paragraph 3 as well; paragraph 4 names only Article 50(2).
# ---------------------------------------------------------------------------------
ART5_UNITS = ("Art.5", "Art.5(1)(ba)", "Art.5(1)(bb)")
CHAPTER_III_UNITS = ("Ch.III.S1", "Ch.III.S2", "Ch.III.S3", "Ch.III.S5")

BINDING_USES = ("111.1", "111.2a", "111.2b", "111.3", "111.4")


def binding(unit, case, applies):
    base = applies(unit)
    if unit in ART5_UNITS:
        return base

    day = case.day
    provider = case.role == PROVIDER

    # 111(1): Annex X components placed before 2 August 2027 have until 31 December 2030
    # (any operator; the whole Regulation except Article 5).
    in_para_1 = z3.And(case.annex_X, case.placed < D("2027-08-02"))
    wait_1 = z3.And(in_para_1, day < D("2030-12-31"))

    # 111(3): providers of general-purpose AI models placed before 2 August 2025.
    wait_3 = z3.And(
        case.gpai_model,
        provider,
        case.placed < D("2025-08-02"),
        day < D("2027-08-02"),
    )

    # 111(4): providers of synthetic-content systems placed before 2 August 2026, as
    # regards Article 50(2) only.
    para_4 = z3.And(case.synthetic, provider, case.placed < D("2026-08-02"))
    wait_4 = z3.BoolVal(False)
    duty_4 = z3.BoolVal(False)
    if unit == "Art.50(2)":
        wait_4 = z3.And(para_4, day < D("2026-12-02"))
        duty_4 = z3.And(para_4, day >= D("2026-12-02"))

    # 111(2): legacy high-risk systems, other than those of paragraph 1. "The date of
    # application of Chapter III": for a system high-risk under Annex III it is
    # 2 December 2027, for one high-risk only under Annex I it is 2 August 2028 (for a
    # system high-risk under both, which 113 dates twice, I take the earlier date).
    date_iii = high_risk_annex_III(case)
    chapter_date = z3.If(date_iii, z3.IntVal(D("2027-12-02")), z3.IntVal(D("2028-08-02")))
    high_risk = high_risk_exception_covers(case)
    legacy = z3.And(high_risk, z3.Not(in_para_1), case.placed < chapter_date)

    in_scope = True
    if reading["scope_111_2"] == "chapter_III_only":
        in_scope = unit in CHAPTER_III_UNITS

    suspended_2 = z3.BoolVal(False)
    if in_scope:
        trigger = z3.If(
            case.changed >= chapter_date,
            case.changed,
            chapter_date if reading["change_before_date"] == "counts_from_date" else z3.IntVal(10**9),
        )
        # 111(2), second sentence ("in any case"): providers and deployers of such
        # systems intended for public authorities are bound from 2 August 2030. I read it
        # as limited to legacy systems (otherwise it would say nothing useful).
        public_duty = z3.And(
            case.public_authority,
            z3.Or(provider, case.role == DEPLOYER),
            day >= D("2030-08-02"),
        )
        suspended_2 = z3.And(legacy, day < trigger, z3.Not(public_duty))
        if reading["legacy_vs_50_2"] == "111_4_prevails":
            suspended_2 = z3.And(suspended_2, z3.Not(duty_4))

    return z3.And(base, z3.Not(wait_1), z3.Not(wait_3), z3.Not(wait_4), z3.Not(suspended_2))
