"""The parts of an article wherever the document writes them.

The second round of the review of 29 December 2026 found references that came out as fine because
the paragraph, the letter or the point was written in a place where it was not read: after the act
("art. 33 GDPR, par. 9"), before the article with its letter ("comma 9, lett. a), dell'art. 24"),
in a list ("punti 7 e 27") or in roman numbers ("lett. h), punto iv)").
"""

from __future__ import annotations

import re
import time
from typing import TYPE_CHECKING

import pytest

from src.document_check.check import MISSING, VALID, check_text
from src.document_check.extract import extract_references
from src.document_check.report import outcome
from tests.documents_support import article
from tests.test_document_check_letters import GDPR_6_IT
from tests.test_document_check_points import DEFINITIONS, PRINCIPLES, TRANSFERS
from tests.test_document_check_points import _Source as _Points

if TYPE_CHECKING:
    from src.document_check.official import ArticleText, Version

# Invented wording, with the shape of Article 5(1) of the AI Act: roman points under a letter.
PROHIBITED = (
    "Articolo 5\nPratiche vietate\n1. Sono vietate le pratiche seguenti:\n"
    "a) l'immissione sul mercato di un sistema ingannevole;\n"
    "h) l'uso di un sistema in tempo reale, a meno che sia necessario per:\n"
    "i) la ricerca di una vittima;\nii) la prevenzione di una minaccia;\n"
    "iii) la localizzazione di una persona.\n2. L'uso è autorizzato."
)
# Invented wording: an annex with eight points, as Annex III of the AI Act.
ANNEX = "ALLEGATO III\nSistemi ad alto rischio\n" + "\n".join(
    f"{n}. Settore numero {n}." for n in range(1, 9)
)
# Invented wording, with the shape of art. 2(1) of D.Lgs. 24/2023: numbers under a letter.
WHISTLEBLOWING = (
    "Art. 2\n(Definizioni)\n1. Ai fini del presente decreto si intendono per:\n"
    "a) violazioni: i comportamenti che consistono in:\n"
    + "\n".join(f"{n}) la violazione numero {n};" for n in range(1, 7))
    + "\nb) informazioni sulle violazioni: i sospetti fondati."
)
AI_ACT = "32024R1689"


class _Source(_Points):
    def __init__(self) -> None:
        super().__init__()
        decree = "urn:nir:stato:decreto.legislativo:2023;24"
        self.italian.add(decree, "art:2", "Art. 2", WHISTLEBLOWING, "2023-03-30")

    def articles(self, version: Version, lang: str) -> list[ArticleText]:
        if version.celex[1:10] == AI_ACT[1:]:
            return [article("Art. 5", PROHIBITED), article("Allegato III", ANNEX)]
        return [
            article("Art. 4", DEFINITIONS),
            article("Art. 5", PRINCIPLES),
            article("Art. 6", GDPR_6_IT),
            article("Art. 44", TRANSFERS),
        ]


def _outcomes(text: str) -> list[tuple[str, bool]]:
    """What each reference names, and whether it is there."""
    findings = check_text(text, _Source(), lang="IT", today="2026-12-29").findings
    assert all(f.status in (VALID, MISSING) for f in findings), [f.status for f in findings]
    return [(f.provision.cited if f.provision else "", f.status is VALID) for f in findings]


# ─── After the act ───────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("Vale l'art. 5 GDPR, par. 9.", "art. 5, par. 9"),
        ("Vale l'art. 5 del Regolamento (UE) 2016/679 (GDPR), par. 9.", "art. 5, par. 9"),
        (
            "Vale l'art. 5 del GDPR (Regolamento (UE) 2016/679 del 27 aprile 2016), par. 9.",
            "art. 5, par. 9",
        ),
        ("Vale l'art. 6 GDPR, par. 1, lett. z).", "art. 6, par. 1, lett. z)"),
        ("Article 6 GDPR, paragraph 1, point (z), applies.", "art. 6, par. 1, lett. z)"),
        ("La definizione è all'art. 4 GDPR, punto 27.", "art. 4, punto 27"),
        ("Si applica l'art. 640 c.p., comma 9.", "art. 640, comma 9"),
        ("Si applica l'art. 640 c.p., comma 2, n. 9.", "art. 640, comma 2, punto 9"),
        ("Si applica l'art. 24 del D.Lgs. 138/2024, comma 9.", "art. 24, comma 9"),
        ("Vale il GDPR. L'art. 5 del Regolamento, par. 9, lo dice.", "art. 5, par. 9"),
        ("Vale il GDPR. L'art. 5 dello stesso, par. 9, lo dice.", "art. 5, par. 9"),
        ("I sistemi sono all'allegato III AI Act, punto 9.", "allegato III, punto 9"),
    ],
)
def test_a_part_written_after_the_act_is_looked_for(text, cited):
    assert _outcomes(text) == [(cited, False)]
    right = re.sub(r"\b(par\.|comma|punto|n\.) 9\b", r"\1 1", text).replace("punto 27", "punto 26")
    right = right.replace("lett. z", "lett. a").replace("(z)", "(a)")
    assert [fine for _, fine in _outcomes(right)] == [True]


@pytest.mark.parametrize(
    "text",
    [
        "Vale l'art. 5 GDPR, par. 9 del presente contratto.",
        "Vale l'art. 5 GDPR, paragrafo 9 seguente.",
        "Article 5 GDPR, paragraph 9 below, applies.",
        "Vale l'art. 5 GDPR (b) secondo punto dell'elenco.",
        "Vale l'art. 5 GDPR\npar. 9 della relazione.",
        "Vale l'art. 5 GDPR, par. 9.4 della relazione.",
    ],
)
def test_the_part_of_something_else_is_not_given_to_the_article(text):
    assert _outcomes(text) == [("art. 5", True)]


def test_the_part_after_the_act_is_not_taken_from_the_next_reference():
    text = "Vale l'art. 5 GDPR, comma 2 dell'art. 24 del D.Lgs. 138/2024."
    assert _outcomes(text) == [("art. 5", True), ("art. 24, comma 2", True)]


# ─── Before the article ──────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "outcomes"),
    [
        ("Il comma 2, lett. a), dell'art. 24 del D.Lgs. 138/2024.", ["art. 24, comma 2, lett. a)"]),
        ("Il par. 1, lettera f), dell'articolo 6 del GDPR.", ["art. 6, par. 1, lett. f)"]),
        ("Paragraph 1(f) of Article 6 GDPR applies.", ["art. 6, par. 1, lett. f)"]),
        (
            "Il comma 1, lett. a), n. 3, dell'art. 2 del D.Lgs. 24/2023.",
            ["art. 2, comma 1, lett. a), punto 3"],
        ),
    ],
)
def test_a_paragraph_with_its_letter_before_the_article(text, outcomes):
    assert _outcomes(text) == [(cited, True) for cited in outcomes]


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("Il comma 9, lett. a), dell'art. 24 del D.Lgs. 138/2024.", "art. 24, comma 9, lett. a)"),
        ("Il par. 1, lett. z), dell'art. 6 del GDPR.", "art. 6, par. 1, lett. z)"),
        ("Paragraph 9(a) of Article 6 GDPR applies.", "art. 6, par. 9, lett. a)"),
        (
            "Il comma 1, lett. a), n. 7, dell'art. 2 del D.Lgs. 24/2023.",
            "art. 2, comma 1, lett. a), punto 7",
        ),
    ],
)
def test_a_paragraph_or_a_letter_that_is_not_there_before_the_article(text, cited):
    assert _outcomes(text) == [(cited, False)]


def test_a_second_paragraph_given_to_another_article():
    text = "Valgono l'art. 5, par. 1, lett. a), e par. 1, lett. f), dell'art. 6 GDPR."
    assert _outcomes(text) == [
        ("art. 5, par. 1, lett. a)", True),
        ("art. 6, par. 1, lett. f)", True),
    ]


@pytest.mark.parametrize("words", ["e par. 9", "e il par. 9", "e il paragrafo 9"])
def test_a_second_paragraph_of_the_same_article(words):
    assert _outcomes(f"Vale l'art. 5, par. 1, lett. a), {words}, del GDPR.") == [
        ("art. 5, par. 1, lett. a)", True),
        ("art. 5, par. 9", False),
    ]


@pytest.mark.parametrize(
    "text",
    [
        "The supplier shall (4) comply with Article 6(1)(a), (5) train its staff and (6) keep the "
        "GDPR records.",
        "Vale l'art. 6, par. 1, lett. a), e § 8 della presente relazione, sul GDPR.",
        "Come detto (art. 6, par. 1, lett. a), e par. 9 del presente parere) vale il GDPR.",
    ],
)
def test_the_next_item_of_a_list_is_no_paragraph(text):
    assert _outcomes(text) == [("art. 6, par. 1, lett. a)", True)]


@pytest.mark.parametrize(
    "text",
    [
        "Il parere sull'art. 6 GDPR, n. 27 del 2024, è pubblico.",
        "Il parere sull'art. 6 GDPR, n. 27/2024, è pubblico.",
        "La delibera sull'art. 6, n. 27 del 2024, applica il GDPR.",
        "La delibera sull'art. 6, n. 27 del 3 maggio 2024, applica il GDPR.",
        "Base giuridica: art. 6 GDPR\nParagrafo 9\nDurata del contratto",
        "Valgono: (y) art. 6 GDPR (z) altre norme.",
        "Vale l'art. 6 GDPR, par. 9 del presente contratto.",
    ],
)
def test_what_follows_the_act_and_is_not_of_the_article(text):
    """The number of an opinion, the heading of the next line, another item of a list."""
    assert _outcomes(text) == [("art. 6", True)]


@pytest.mark.parametrize(
    "text",
    [
        "Gli articoli 44 e seguenti, 72 ore dopo la scoperta, valgono secondo il GDPR.",
        "Ai sensi degli artt. 44 e ss. e 30 giorni dopo, vale il GDPR.",
        "Secondo gli artt. 44 ss., 3 consulenti sono nominati ai sensi del GDPR.",
    ],
)
def test_how_long_or_how_many_is_no_article(text):
    assert _outcomes(text) == [("art. 44", True)]


# ─── Between brackets ────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "outcomes"),
    [
        ("Vale l'art. 5 (par. 9) del GDPR.", [("art. 5, par. 9", False)]),
        ("Vale l'art. 5 (par. 2) del GDPR.", [("art. 5, par. 2", True)]),
        ("Vale l'art. 5 (parr. 1 e 9) del GDPR.", [("art. 5, parr. 1, 9", False)]),
        ("Vale l'art. 6 (par. 1, lett. z) del GDPR.", [("art. 6, par. 1, lett. z)", False)]),
        ("Vale l'art. 6 (par. 1, lett. a)) del GDPR.", [("art. 6, par. 1, lett. a)", True)]),
        ("Vale l'art. 4 (punto 27) del GDPR.", [("art. 4, punto 27", False)]),
        ("Vale l'art. 5 GDPR (par. 9).", [("art. 5, par. 9", False)]),
        ("Vale l'art. 5 GDPR (parr. da 1 a 2).", [("art. 5, parr. 1, 2", True)]),
        ("Article 5 GDPR (paragraph 9) applies.", [("art. 5, par. 9", False)]),
        ("Vale l'art. 24 D.Lgs. 138/2024 (comma 9).", [("art. 24, comma 9", False)]),
        ("Vale l'allegato III (punto 9) dell'AI Act.", [("allegato III, punto 9", False)]),
        ("Vale l'allegato III AI Act (punto 1).", [("allegato III, punto 1", True)]),
        # A list, each with its own; it stopped at the first bracket.
        (
            "Valgono gli artt. 5 (par. 1) e 6 (par. 9) del GDPR.",
            [("art. 5, par. 1", True), ("art. 6, par. 9", False)],
        ),
        (
            "Articles 5 (paragraph 9), 6 (paragraph 1) and 44 GDPR apply.",
            [("art. 5, par. 9", False), ("art. 6, par. 1", True), ("art. 44", True)],
        ),
    ],
)
def test_the_parts_between_brackets_are_looked_for(text, outcomes):
    """Until 29 December 2026 the article alone was read: "Riferimento valido"."""
    assert _outcomes(text) == outcomes


@pytest.mark.parametrize(
    "text",
    [
        "Vale l'art. 5 GDPR (par. 9 del presente parere).",
        "Vale l'art. 5 GDPR (v. par. 9).",
        "Vale l'art. 5 GDPR (comma aggiunto nel 2021).",
        "Vale l'art. 5 (Principi) GDPR.",
        "Vale l'art. 5 GDPR\n(par. 9)",
        "Valgono: (y) art. 5 GDPR (z) altre norme.",
    ],
)
def test_a_bracket_that_holds_something_else_is_left_alone(text):
    assert _outcomes(text) == [("art. 5", True)]


# ─── Lists of points, and roman points ───────────────────────────────


@pytest.mark.parametrize(
    "text",
    [
        "Le definizioni sono all'art. 4, punti 7 e 27, del GDPR.",
        "Le definizioni sono all'art. 4, nn. 7 e 27, GDPR.",
        "Le definizioni sono all'art. 4, punto 7 e punto 27, del GDPR.",
        "Le definizioni sono ai punti 7 e 27 dell'articolo 4 del GDPR.",
        "Le definizioni sono all'art. 4 GDPR, nn. 7 e 27.",
        "The definitions are in points (7) and (27) of Article 4 GDPR.",
    ],
)
def test_every_point_of_a_list_is_looked_for(text):
    assert _outcomes(text) == [("art. 4, punto 7", True), ("art. 4, punto 27", False)]


@pytest.mark.parametrize("written", ["n. 27", "numero 27", "num. 27", "No 27", "punto 27)"])
def test_a_point_written_as_a_number_before_the_name_of_the_act(written):
    assert _outcomes(f"La definizione è all'art. 4, {written}, del GDPR.") == [
        ("art. 4, punto 27", False)
    ]


@pytest.mark.parametrize(
    "text",
    [
        "Vale l'art. 4, n. 5 del 2020, del GDPR.",
        "Vale l'art. 4 GDPR, n. 24 del 10 marzo 2023.",
        "Vale l'art. 4 GDPR, n. 24/2023.",
        "Vale l'art. 4 GDPR, n. 27 copie.",
    ],
)
def test_the_number_of_an_act_or_of_things_is_no_point(text):
    [ref] = extract_references(text)[:1]
    assert [p.point for p in ref.provisions] == [""]


@pytest.mark.parametrize(
    ("written", "cited", "fine"),
    [
        ("lett. h), punto iii)", "iii", True),
        ("lett. h), punto iv)", "iv", False),
        ("lett. h), sub iv)", "iv", False),
        ("lett. h), punto (iv)", "iv", False),
    ],
)
def test_a_roman_point_under_a_letter(written, cited, fine):
    text = f"Vale l'art. 5, par. 1, {written}, dell'AI Act."
    assert _outcomes(text) == [(f"art. 5, par. 1, lett. h), punto {cited}", fine)]


@pytest.mark.parametrize(("written", "fine"), [("(h)(iii)", True), ("(h)(iv)", False)])
def test_a_roman_point_in_brackets(written, fine):
    [(_, there)] = _outcomes(f"Article 5(1){written} of the AI Act applies.")
    assert there is fine


def test_a_roman_point_that_cannot_be_checked_is_said():
    """Letter a) has no inner list."""
    text = "Vale l'art. 5, par. 1, lett. a), punto ii), dell'AI Act."
    [found] = check_text(text, _Source(), lang="IT", today="2026-12-29").findings
    assert outcome(found) == "Riferimento valido (punto ii non controllato)"


def test_the_points_are_those_of_the_letter_cited():
    """Six numbers under letter a), none under letter b)."""
    for number, fine in ((6, True), (7, False)):
        text = f"Vale l'art. 2, comma 1, lett. a), n. {number}, del D.Lgs. 24/2023."
        assert _outcomes(text) == [(f"art. 2, comma 1, lett. a), punto {number}", fine)]


def test_a_list_that_is_not_in_order_proves_nothing():
    """Points 1, 2 and 4: "the list stops at point 4" would be a guess."""
    broken = DEFINITIONS.replace("3) «termine 3»", "3-bis) «termine 3»")

    class _Broken(_Source):
        def articles(self, version: Version, lang: str) -> list[ArticleText]:
            return [article("Art. 4", broken)]

    text = "La definizione è all'art. 4, punto 27, del GDPR."
    [found] = check_text(text, _Broken(), lang="IT", today="2026-12-29").findings
    assert outcome(found) == "Riferimento valido (punto 27 non controllato)"


# ─── Hostile text ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "text",
    [
        "art. 4 GDPR" + " " * 60_000 + "2018/1725",
        "art. 4 GDPR, par." + " " * 60_000 + "x",
        "art. 5(1)(h)" + " " * 60_000 + "(iv",
        "art. 6, par. 1, lett. a)" + " " * 60_000 + "e",
        "la Costituzione" + " " * 60_000 + "x",
        "D.L. 1/2020 converted" + " " * 60_000 + "x",
        "comma 2, lett. a)" + " " * 60_000 + "x dell'art. 4 GDPR",
        "art. 4, punti " + "7, " * 20_000 + "del GDPR",
        "comma 1, " * 15_000 + "dell'art. 4 GDPR",
        "par. 1, lett. a), " * 6_000 + "dell'art. 4 GDPR",
        "art. 4 GDPR, punto 7 e punto 8, " * 3_000,
        "art. 5 GDPR (" + " " * 60_000 + "par. 9)",
        "art. 5 GDPR (par. 9" + ", 9" * 20_000,
        "art. 5 (par. 1, lett. a) " * 3_000,
        "artt. " + "5 (par. 1), " * 3_000 + "6 GDPR",
    ],
    ids=["number", "paragraph", "roman", "letter", "constitution", "converted", "letter first"]
    + ["points", "commi", "letters", "acts", "bracket", "open bracket", "brackets"]
    + ["list of brackets"],
)
def test_a_long_run_of_signs_takes_no_time(text):
    start = time.perf_counter()
    extract_references(text)
    assert time.perf_counter() - start < 8
