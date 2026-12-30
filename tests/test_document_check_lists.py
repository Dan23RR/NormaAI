"""The items of a list, whatever word or sign joins them.

The third round of the review of 29 December 2026 found that the last item of a list was lost,
and nothing said so, after "o", "or", "e/o", "nonché", "&", ";" or "/": "artt. 5 o 140 del GDPR"
came out as fine. The same day the texts of 357 acts, read before and after each change, showed
that the parts of an article were given to the next one of its list ("dell'articolo 6, paragrafo
1, lettera a), dell'articolo 9 del GDPR"), and that the next item of a document's own list was
read as one more letter ("lettera d); k) redige un elenco"). The fourth round found what the
first form of these rules broke: "artt. 13, 14;" and, on the next line, "23. Foro competente"
gave an Article 23.
"""

from __future__ import annotations

import ast
import re
from collections import Counter
from pathlib import Path

import pytest

import src.document_check
from src.document_check.check import VALID, check_text
from src.document_check.extract import extract_references, split_references
from tests.test_document_check_parts import _outcomes, _Source

IT = ["o", "od", "oppure", "ovvero", "e/o", "nonché", "&", "e", "ed"]
EN = ["or", "and/or", "as well as", "&", "and"]


def _cited(text: str) -> list[str]:
    return [p.cited for ref in extract_references(text) for p in ref.provisions]


def _notes(text: str) -> list[str]:
    """What the outcomes say was not looked for."""
    findings = check_text(text, _Source(), lang="IT", today="2026-12-29").findings
    assert all(f.status is VALID for f in findings), [f.status for f in findings]
    return [part for f in findings for part in f.reference.unread]


# ─── The word that joins the last item ───────────────────────────────


@pytest.mark.parametrize("joint", IT)
def test_the_last_article_of_a_list(joint):
    text = f"Valgono gli artt. 5 {joint} 140 del GDPR."
    assert _outcomes(text) == [("art. 5", True), ("art. 140", False)]
    assert _outcomes(text.replace("140", "6")) == [("art. 5", True), ("art. 6", True)]


@pytest.mark.parametrize("joint", IT)
@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("Vale l'art. 5, par. 1", "9, GDPR."),
        ("Vale l'art. 5 GDPR, par. 1", "9."),
        ("Valgono i paragrafi 1", "9 dell'articolo 5 del GDPR."),
        ("Vale l'art. 24, commi 1", "9, del D.Lgs. 138/2024."),
        ("Vale l'art. 24, comma 1", "comma 9, del D.Lgs. 138/2024."),
    ],
)
def test_the_last_paragraph_of_a_list(before, joint, after):
    [(cited, fine)] = _outcomes(f"{before} {joint} {after}")
    assert cited.endswith("1, 9") and not fine
    [(cited, fine)] = _outcomes(f"{before} {joint} {after}".replace("9", "2"))
    assert cited.endswith("1, 2") and fine


@pytest.mark.parametrize("joint", EN)
def test_the_last_item_of_a_list_in_english(joint):
    assert _outcomes(f"See Articles 5 {joint} 140 GDPR.") == [("art. 5", True), ("art. 140", False)]
    assert _outcomes(f"See Article 5(1) {joint} (9) GDPR.") == [("art. 5, parr. 1, 9", False)]
    assert _outcomes(f"See Article 5, paragraph 1 {joint} 9, GDPR.") == [
        ("art. 5, parr. 1, 9", False)
    ]
    assert _outcomes(f"See Articles 5 {joint} 6 GDPR.") == [("art. 5", True), ("art. 6", True)]


@pytest.mark.parametrize("joint", [*IT, "or", "and/or"])
def test_the_last_letter_of_a_list(joint):
    text = f"La base è l'art. 6, par. 1, lett. b) {joint} z), GDPR."
    assert _outcomes(text) == [("art. 6, par. 1, lett. b), z)", False)]
    assert _outcomes(text.replace("z)", "f)")) == [("art. 6, par. 1, lett. b), f)", True)]


@pytest.mark.parametrize(
    ("text", "outcomes"),
    [
        ("Valgono gli artt. 5; 6; 140 del GDPR.", [("5", True), ("6", True), ("140", False)]),
        ("Valgono gli artt. 5, 6; 140 del GDPR.", [("5", True), ("6", True), ("140", False)]),
        ("Vale l'art. 5/140 GDPR.", [("5", True), ("140", False)]),
        ("Vale l'art. 5/6 GDPR.", [("5", True), ("6", True)]),
        ("Valgono gli artt. 5 e 6, o 140, GDPR.", [("5", True), ("6", True), ("140", False)]),
        ("Valgono gli artt. 5; 6; 140 (GDPR).", [("5", True), ("6", True), ("140", False)]),
        ("See Articles 5; 6; and 140 GDPR.", [("5", True), ("6", True), ("140", False)]),
        ("Valgono gli artt. 5; e 140 del GDPR.", [("5", True), ("140", False)]),
        ("Valgono gli artt. 5; 140 del regolamento GDPR.", [("5", True), ("140", False)]),
        ("Vedi gli artt. 5; 140 del regolamento (UE) 2016/679.", [("5", True), ("140", False)]),
        ("Valgono gli artt. 5; 140 dello stesso GDPR.", [("5", True), ("140", False)]),
        ("Valgono gli artt. 5; 6 e 140 del GDPR.", [("5", True), ("6", True), ("140", False)]),
    ],
)
def test_articles_joined_by_a_sign(text, outcomes):
    assert _outcomes(text) == [(f"art. {number}", fine) for number, fine in outcomes]


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("Vale l'art. 24, commi 1° e 9°, del D.Lgs. 138/2024.", "art. 24, commi 1, 9"),
        ("Vale l'art. 24, comma 1° e comma 9°, del D.Lgs. 138/2024.", "art. 24, commi 1, 9"),
        ("Vale l'art. 24, 1° comma e 9° comma, del D.Lgs. 138/2024.", "art. 24, commi 1, 9"),
        ("Vale l'art. 24, 1° o 9° comma, del D.Lgs. 138/2024.", "art. 24, commi 1, 9"),
        ("Vale l'art. 24, primo o nono comma, del D.Lgs. 138/2024.", "art. 24, commi 1, 9"),
        ("Vale l'art. 24, commi 1, 2, e 9, del D.Lgs. 138/2024.", "art. 24, commi 1, 2, 9"),
        ("See Article 5, paragraphs 1, 2, and 9, GDPR.", "art. 5, parr. 1, 2, 9"),
        ("See Article 5(1), (2), or (9) GDPR.", "art. 5, parr. 1, 2, 9"),
    ],
)
def test_the_sign_of_the_ordinal_and_the_comma_before_the_last_item(text, cited):
    assert _outcomes(text) == [(cited, False)]
    right = text.replace("9", "2").replace("nono", "secondo")
    assert [fine for _, fine in _outcomes(right)] == [True]


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("Vedi gli allegati III e XV dell'AI Act.", ["III", "XV"]),
        ("Vedi l'allegato III o XV dell'AI Act.", ["III", "XV"]),
        ("See Annexes III, IV and XV of the AI Act.", ["III", "IV", "XV"]),
        ("See Annexes III and XV (AI Act).", ["III", "XV"]),
        ("See Annexes I to III of the AI Act.", ["I", "III"]),
        # The pronoun, and the next sentence.
        ("See Annex III and I will send the AI Act.", ["III"]),
        ("Vedi l'allegato III. I sistemi sono nell'AI Act.", ["III"]),
    ],
)
def test_every_annex_of_a_list(text, cited):
    assert _cited(text) == [f"allegato {number}" for number in cited]


def test_an_annex_of_a_list_that_is_not_there():
    assert _outcomes("Vedi gli allegati III e XV dell'AI Act.") == [
        ("allegato III", True),
        ("allegato XV", False),
    ]


@pytest.mark.parametrize(
    "text",
    [
        "Vedi i considerando 10 o 200 del GDPR.",
        "Vedi i considerando 10, e 200 del GDPR.",
        "See recitals 10 or 200 of the GDPR.",
        "See recitals 10, and 200 of the GDPR.",
    ],
)
def test_every_recital_of_a_list(text):
    assert _cited(text) == ["considerando 10", "considerando 200"]


# ─── A number that is no item ────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("Vale l'art. 33, par. 1, o 72 ore dopo, secondo il GDPR.", "art. 33, par. 1"),
        ("Vale l'art. 33, par. 1 o 72 ore dopo, secondo il GDPR.", "art. 33, par. 1"),
        ("Valgono l'art. 12, par. 3, e 30 giorni, secondo il GDPR.", "art. 12, par. 3"),
        ("Under Article 83(5) or 4 % of the turnover, GDPR.", "art. 83, par. 5"),
        ("Under Article 83(5) and 4% of the turnover, GDPR.", "art. 83, par. 5"),
        ("Vale l'art. 83, par. 5, e 20.000.000 di euro, GDPR.", "art. 83, par. 5"),
        ("Vale l'art. 83, par. 5 o 20 milioni di euro, GDPR.", "art. 83, par. 5"),
        ("Vale l'art. 13, par. 2, lett. a), 2 anni, GDPR.", "art. 13, par. 2, lett. a)"),
    ],
)
def test_how_much_or_how_long_is_no_item(text, cited):
    """ "4 %" was read as article 4 of the GDPR, "20.000.000 di euro" as paragraph 20."""
    assert _cited(text) == [cited]


@pytest.mark.parametrize("words", ["volte a garantire i dati", "ora citati", "sopra citati"])
def test_a_word_that_only_looks_like_a_quantity(words):
    assert _outcomes(f"Le misure degli artt. 5 e 140 {words}, GDPR.") == [
        ("art. 5", True),
        ("art. 140", False),
    ]


# ─── Articles of a list, each with its own parts ─────────────────────


@pytest.mark.parametrize(
    ("text", "outcomes"),
    [
        (
            "dell'articolo 6, paragrafo 1, lettera a), dell'articolo 5, paragrafo 2, del GDPR",
            [("art. 6, par. 1, lett. a)", True), ("art. 5, par. 2", True)],
        ),
        (
            "dell'articolo 6, paragrafo 1, lettera z), dell'articolo 5, paragrafo 2, del GDPR",
            [("art. 6, par. 1, lett. z)", False), ("art. 5, par. 2", True)],
        ),
        (
            "dell'articolo 6, paragrafo 1, lettera f), dell'articolo 5, paragrafo 9, del GDPR",
            [("art. 6, par. 1, lett. f)", True), ("art. 5, par. 9", False)],
        ),
        (
            "dell'art. 5, par. 9, dell'art. 6, par. 1, e dell'art. 44 del GDPR",
            [("art. 5, par. 9", False), ("art. 6, par. 1", True), ("art. 44", True)],
        ),
        (
            "dell'articolo 4, punto 27), dell'articolo 6 del GDPR",
            [("art. 4, punto 27", False), ("art. 6", True)],
        ),
        (
            "dell'art. 5, dell'art. 140 e dell'art. 6 del GDPR",
            [("art. 5", True), ("art. 140", False), ("art. 6", True)],
        ),
    ],
)
def test_each_article_of_a_list_keeps_its_own_parts(text, outcomes):
    assert _outcomes(f"Il trattamento avviene ai sensi {text}.") == outcomes


def test_each_article_of_a_list_keeps_its_own_parts_in_english():
    text = "The processing is based on the conditions of Article 6(1), point (f), of Article 5(9) "
    assert _outcomes(f"{text}GDPR.") == [
        ("art. 6, par. 1, lett. f)", True),
        ("art. 5, par. 9", False),
    ]


@pytest.mark.parametrize(
    ("text", "outcomes"),
    [
        (
            "Vale l'art. 5, lettera f) dell'art. 6, par. 1, GDPR.",
            ["art. 5", "art. 6, par. 1, lett. f)"],
        ),
        (
            "Vale l'art. 44, lettera f) del paragrafo 1 dell'articolo 6 del GDPR.",
            ["art. 44", "art. 6, par. 1, lett. f)"],
        ),
        (
            "See Article 44, point (f) of the first subparagraph of Article 6(1) GDPR.",
            ["art. 44", "art. 6, par. 1, lett. f)"],
        ),
        (
            "See Article 44, point (f) of paragraph 1 of Article 6 GDPR.",
            ["art. 44", "art. 6, par. 1, lett. f)"],
        ),
    ],
)
def test_the_letter_of_the_next_article_is_not_of_this_one(text, outcomes):
    assert _cited(text) == outcomes


def test_two_paragraphs_and_the_article_of_the_second():
    """The same preposition, and the part written again: it is of the article that follows."""
    text = "Ai sensi dell'art. 5, par. 1, e par. 4, dell'art. 6 GDPR."
    assert _cited(text) == ["art. 5, par. 1", "art. 6, par. 4"]


def test_a_letter_and_its_article_after_another_one():
    """Another preposition: "dell'art. 6" says whose the letter is, and is no item of a list."""
    text = "Si applica l'art. 44, lett. f), dell'art. 6, par. 1, GDPR."
    assert _cited(text)[-1] == "art. 6, par. 1, lett. f)"


# ─── A number that may be a quantity ─────────────────────────────────


@pytest.mark.parametrize(
    "words",
    [
        "72h dopo la scoperta",
        "72 h dopo la scoperta",
        "30 (trenta) giorni dopo",
        "15 gennaio 2027",
        "20 mln di euro",
        "3 miliardi",
        "4 punti percentuali",
    ],
)
@pytest.mark.parametrize("joint", ["o", "e"])
def test_more_ways_to_write_how_much(joint, words):
    text = f"Vale l'art. 5, par. 1, {joint} {words}, GDPR."
    assert _cited(text) == ["art. 5, par. 1"]
    assert _notes(text) == []


@pytest.mark.parametrize("joint", ["or", "and"])
def test_hours_after_an_article(joint):
    text = f"Under the GDPR, Article 6(1) {joint} 72h after the breach."
    assert _cited(text) == ["art. 6, par. 1"]
    assert _notes(text) == []
    assert _cited("See Article 72e or 72h of the CRR.") == ["art. 72e", "art. 72h"]


@pytest.mark.parametrize(
    ("text", "cited", "notes"),
    [
        (
            "Vale il GDPR, artt. 5 e 6 o 120 interessati informati.",
            ["art. 5", "art. 6"],
            ["o 120", "o 120"],
        ),
        (
            "Vale il GDPR, artt. 5 e 6 o 120 (centoventi) interessati.",
            ["art. 5", "art. 6"],
            ["o 120", "o 120"],
        ),
        ("Under the GDPR, Article 6(1) or 12 standard clauses.", ["art. 6, par. 1"], ["or 12"]),
        ("Under the GDPR, Article 6(1) or 100 at most.", ["art. 6, par. 1"], ["or 100"]),
        ("Under the GDPR, Article 6(1) or 120 to 150 clauses.", ["art. 6, par. 1"], ["or 120"]),
        ("Under the GDPR, Article 6(1) or 90 in complex cases.", ["art. 6, par. 1"], ["or 90"]),
        ("Per il GDPR l'art. 6, par. 1, o 120 al giorno.", ["art. 6, par. 1"], ["o 120"]),
        ("Per il GDPR l'art. 6 o 120 di essi.", ["art. 6"], ["o 120"]),
        ("Under the GDPR, Article 6(1) or 12-month periods.", ["art. 6, par. 1"], []),
    ],
)
def test_what_may_be_a_quantity_is_named_and_not_read(text, cited, notes):
    assert _cited(text) == cited
    assert _notes(text) == notes


@pytest.mark.parametrize(
    "text",
    [
        # after a plural and one item, the next number is an item
        "Per il GDPR gli artt. 5 o 140 tutelano i dati.",
        "Under the GDPR, Articles 5 or 140 protect the data.",
        # no quantity has these words after it
        "Per il GDPR l'art. 5 o 140 prevede altro.",
        "Under the GDPR, Article 5 or 140 may apply.",
        # whose it is
        "Per il GDPR l'art. 5 o 140 di tale regolamento tutela altro.",
        # its title, and the act
        "Valgono gli artt. 5 (principi) o 140 (altro) del GDPR.",
        "Vale l'art. 5 o 140 (altro) GDPR.",
    ],
)
def test_what_can_only_be_an_item_is_read(text):
    assert _cited(text) == ["art. 5", "art. 140"]


# ─── The next item of the document's own list ────────────────────────


@pytest.mark.parametrize(
    "text",
    [
        "Contratto.\nSi applica il GDPR, artt. 5, 6;\n23. Foro competente: Como.",
        "Contratto.\nSi applica il GDPR, artt. 5, 6;\n140. Foro competente: Como.",
        "Il GDPR prevede: 1. principi, artt. 5, 6; 2. registro.",
        "Il GDPR prevede i principi, artt. 5, 6; 150 interessati hanno risposto.",
        "La nota richiama il GDPR, artt. 5, 6; 3 allegati; 2 moduli.",
        "La nota richiama il GDPR, artt. 5, 6; 47 del personale è stato formato.",
    ],
)
def test_the_next_item_is_no_article(text):
    assert _outcomes(text) == [("art. 5", True), ("art. 6", True)]


@pytest.mark.parametrize(
    "text",
    [
        "Il GDPR: a) consenso, art. 6, par. 1, lett. f); g) altro.",
        "Il GDPR: a) consenso, art. 6, par. 1, lett. f); g) DPO nominato dal consiglio.",
        "Il GDPR: a) consenso, art. 6, par. 1, lett. f); g) del personale.",
        "Il GDPR: a) consenso, art. 6, par. 1, lett. f); g) IT e fornitori.",
        "The GDPR: (a) consent, Article 6(1)(f); (g) HR files.",
        "The GDPR: (a) consent, Article 6(1)(f); (g) of the staff files.",
        # a word that is also in the name of an act
        "Il GDPR: f) sicurezza, art. 6, par. 1, lett. f); g) codice etico e disciplinare.",
        "Il GDPR: f) sicurezza, art. 6, par. 1, lett. f); g) legge applicabile e foro.",
        "Il GDPR: f) sicurezza, art. 6, par. 1, lett. f); g) GDPR e formazione.",
        "Il GDPR: f) sicurezza, art. 6, par. 1, lett. f); g), h) e i) riservati.",
        "The GDPR: (f) security, Article 6(1)(f); (g) law enforcement requests.",
        "Il GDPR.\nf) sicurezza, art. 6, par. 1, lett. f);\ng) regolamento interno.",
        "Il GDPR.\nf) sicurezza, art. 6, par. 1, lett. f);\ng) del GDPR si parla sotto.",
        "Il GDPR: j) adotta le clausole dell'articolo 6, paragrafo 1, lettera f); k) redige altro.",
        "The GDPR: (g) under Article 6(1), point (f); (h) technical measures.",
        "The GDPR: (g) under Article 6(1)(f); (h) technical measures.",
    ],
)
def test_the_next_item_is_no_letter_of_the_article(text):
    assert _outcomes(text) == [("art. 6, par. 1, lett. f)", True)]


@pytest.mark.parametrize(
    "last",
    ["z), GDPR", "z) del GDPR", "z), del GDPR", "e z) del GDPR", "z) del medesimo GDPR"],
)
def test_letters_joined_by_a_semicolon(last):
    """Only right before their act, as the articles; and the act is theirs."""
    text = f"Vedi l'art. 6, par. 1, lett. a); {last}."
    assert _outcomes(text) == [("art. 6, par. 1, lett. a), z)", False)]
    assert _outcomes(text.replace("z)", "f)")) == [("art. 6, par. 1, lett. a), f)", True)]


def test_bracketed_letters_joined_by_a_semicolon():
    text = "See Article 6(1)(a); (z) of the GDPR."
    assert _outcomes(text) == [("art. 6, par. 1, lett. a), z)", False)]


def test_after_a_semicolon_the_act_may_have_its_kind_before_it():
    text = "Vedi gli artt. 20; 21; 23 della direttiva NIS2."
    assert _cited(text) == ["art. 20", "art. 21", "art. 23"]


def test_after_a_semicolon_a_number_of_something_else():
    """ "47 del personale" is how many they are, not an article."""
    assert _cited("Per la NIS2 valgono gli artt. 20, 21; 47 del personale lo sanno.") == [
        "art. 20",
        "art. 21",
    ]


def test_two_citations_joined_by_a_semicolon():
    """The act before is of the first two: the semicolon stands between two citations."""
    text = "Valgono il GDPR, artt. 5, 6; 20 e 21 NIS2."
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.label == "GDPR"
    assert _cited(text) == ["art. 5", "art. 6"]


@pytest.mark.parametrize(
    ("text", "there"),
    [
        # A slash, with spaces or without; also where the wrong one is the first.
        ("Vale l'art. 5, par. 1/9, GDPR.", [False]),
        ("Vale l'art. 5, par. 1 / 9, GDPR.", [False]),
        ("Vale l'art. 5, par. 9 / 1, GDPR.", [False]),
        ("Vale l'art. 5, par. 1 / par. 9, GDPR.", [False]),
        ("Valgono gli artt. 5 / 140 del GDPR.", [True, False]),
        ("Articles 140 / 5 of the GDPR apply.", [False, True]),
        # One more, with "anche" and "also".
        ("Valgono gli artt. 5 e anche 140 del GDPR.", [True, False]),
        ("Articles 5 and also 140 of the GDPR apply.", [True, False]),
        # The commi before their article, with a comma and a word.
        ("Valgono i paragrafi 1, e 9 dell'art. 5 del GDPR.", [False]),
        ("Valgono i paragrafi 1, oppure 9 dell'art. 5 del GDPR.", [False]),
        ("Paragraphs 1, and 9 of Article 5 GDPR apply.", [False]),
    ],
)
def test_joints_that_were_not_read(text: str, there: list[bool]):
    assert [found for _, found in _outcomes(text)] == there


@pytest.mark.parametrize(
    ("words", "items"),
    [
        ("i considerando 47 e 48", ["47", "48"]),
        ("i considerando da 47 a 49", ["47", "48", "49"]),
        ("i considerando 47-49", ["47", "48", "49"]),
        ("recitals (47) to (49)", ["47", "48", "49"]),
        ("recitals 47 – 247", ["47", "247"]),  # of a long range the two ends
        ("recitals 47 to 3", ["47", "3"]),
    ],
)
def test_a_range_of_recitals(words: str, items: list[str]):
    [ref] = extract_references(f"Vedi {words} del GDPR.")
    assert [p.key for p in ref.provisions] == [f"recital:{n}" for n in items]


@pytest.mark.parametrize(
    "text",
    [
        "Vale il GDPR, art. 5, par. 1 / 120 interessati.",
        "Vale l'art. 5, par. 1, 2016/679.",
        "Vale l'art. 5, par. 1, 24/2023.",
        "Vale il GDPR, art. 5, par. 1 / 20 giorni.",
    ],
)
def test_a_number_that_is_not_a_paragraph(text: str):
    [ref] = extract_references(text)
    assert [p.paragraphs for p in ref.provisions] == [("1",)]


@pytest.mark.parametrize("whose", ["del capitolato", "dell'accordo", "of the contract"])
def test_a_bracket_that_says_whose_the_letter_is(whose: str):
    """The letter is not of the article written before the bracket."""
    text = f"Vale l'art. 5 GDPR (lettera z) {whose})."
    assert _outcomes(text) == [("art. 5", True)]
    assert _outcomes("Vale l'art. 6 GDPR (par. 1, lett. z).") == [
        ("art. 6, par. 1, lett. z)", False)
    ]


@pytest.mark.parametrize(
    "text",
    [
        "Vale l'art. 6, par. 1, {} GDPR.",
        "Vale l'art. 6, par. 1, {} del GDPR.",
        "Vale l'art. 6, par. 1, {}, GDPR.",
        "Vale l'art. 6 (1) {} GDPR.",
        "Vale l'art. 6.1 {} GDPR.",
        "Vale l'art. 6.1, lett. {}, del GDPR.",
        "Article 6(1) {} GDPR applies.",
        "Vale il GDPR, art. 6, par. 1, {}.",
        "Vale il GDPR, art. 6, par. 1, {}, e l'art. 5.",
        "La base (GDPR, art. 6, par. 1, {}) è questa.",
        "Vale l'art. 6 GDPR, par. 1, {}.",
        "Vale il GDPR: l'art. 6, par. 1, {} del Regolamento.",
    ],
)
def test_a_letter_without_its_word(text: str):
    """The most common way to write it in a privacy notice: "art. 6, par. 1, b) GDPR"."""
    assert _outcomes(text.format("b)"))[0] == ("art. 6, par. 1, lett. b)", True)
    assert _outcomes(text.format("z)"))[0] == ("art. 6, par. 1, lett. z)", False)
    assert _outcomes(text.format("a), b) e z)"))[0] == ("art. 6, par. 1, lett. a), b), z)", False)


@pytest.mark.parametrize(
    "joint",
    [", ", " e ", " o ", " od ", " oppure ", " nonché ", " e/o ", " e anche ", " & ", " / "],
)
@pytest.mark.parametrize(
    "end", [" GDPR.", " del GDPR.", ", GDPR.", " del Regolamento (UE) 2016/679."]
)
def test_letters_without_their_word_whatever_joins_them(joint: str, end: str):
    text = f"Vale l'art. 6, par. 1, a){joint}z){end}"
    assert _outcomes(text) == [("art. 6, par. 1, lett. a), z)", False)]


@pytest.mark.parametrize(
    "text",
    [
        "Vale l'art. 6.1.{} GDPR.",
        "Vale l'art. 6.1.{}) del GDPR.",
        "Vale l'art. 6.1{} GDPR.",
        "Article 6.1.{} of the GDPR applies.",
        "Vale l'art. 6, par. 1, let. {}), GDPR.",
        "Vale l'art. 6, par. 1, l. {}), GDPR.",
        "Vale l'art. 6 c. 1, l. {}) GDPR.",
    ],
)
def test_short_ways_to_write_a_letter(text: str):
    par = "comma" if " c. " in text else "par."
    assert _outcomes(text.format("b")) == [(f"art. 6, {par} 1, lett. b)", True)]
    assert _outcomes(text.format("z")) == [(f"art. 6, {par} 1, lett. z)", False)]


@pytest.mark.parametrize(
    "then", [": consenso", " | 10 anni", " - 10 anni", " – 10 anni", " (legittimo interesse)", "»."]
)
def test_a_letter_without_its_word_before_a_sign(then: str):
    """As the bases are written in a register of processing."""
    assert _outcomes(f"GDPR, art. 6, par. 1, b){then}") == [("art. 6, par. 1, lett. b)", True)]
    assert _outcomes(f"GDPR, art. 6, par. 1, z){then}") == [("art. 6, par. 1, lett. z)", False)]


@pytest.mark.parametrize("joint", [" e ", ", e ", " o ", " nonché ", ", "])
def test_a_letter_without_its_word_before_another_article(joint: str):
    text = f"Valgono l'art. 6, par. 1, z){joint}l'art. 5, par. 1, a), del GDPR."
    assert _outcomes(text) == [
        ("art. 6, par. 1, lett. z)", False),
        ("art. 5, par. 1, lett. a)", True),
    ]


@pytest.mark.parametrize(
    "text",
    [
        "The basis is Article 6, paragraph 1, ({}), GDPR.",
        "The basis is Article 6(1), ({}) of the GDPR.",
        "La base è l'art. 6, par. 1, ({}) GDPR.",
        "La base è l'art. 6 GDPR, par. 1, ({}).",
    ],
)
def test_a_letter_between_brackets_after_a_comma(text: str):
    assert _outcomes(text.format("b")) == [("art. 6, par. 1, lett. b)", True)]
    assert _outcomes(text.format("z")) == [("art. 6, par. 1, lett. z)", False)]
    assert _outcomes(text.format("a) and (z")) == [("art. 6, par. 1, lett. a), z)", False)]


def test_the_union_between_brackets_is_no_letter():
    """ "Regolamento (UE) 2016/679" with its first word left out."""
    for sign in ("UE", "EU", "CE", "EC"):
        assert _cited(f"L'art. 6, par. 1, ({sign}) 2016/679, elenca le basi.") == ["art. 6, par. 1"]
        assert _cited(f"Le basi (GDPR, art. 6, par. 1, {sign}).") == ["art. 6, par. 1"]


@pytest.mark.parametrize(
    "note", ["IT", "HR", "DL", "SI", "NA", "CC", "it", "ok", "no", "cc", "X", "x", "S", "N"]
)
@pytest.mark.parametrize(
    "text",
    [
        "Misure: GDPR, art. 6, par. 1 ({}): fatto.",
        "Misure: GDPR, art. 6, par. 1, ({}) - fatto.",
        "Misure (GDPR, art. 6, par. 1 ({})).",
        "Vale l'art. 6, par. 1 ({}) del GDPR.",
        "Article 6(1) ({}) GDPR applies.",
        "Article 6(1), ({}), GDPR applies.",
    ],
)
def test_a_note_between_brackets_is_no_letter(text: str, note: str):
    """Whose task it is, or how it went: "la lettera it) non esiste" was said of a right one."""
    assert _outcomes(text.format(note)) == [("art. 6, par. 1", True)]
    assert _notes(text.format(note)) == []


@pytest.mark.parametrize("note", ["DL", "IT", "ok", "no"])
def test_a_note_at_the_end_of_a_bracket_is_no_letter(note: str):
    assert _outcomes(f"Vale (GDPR, art. 6, par. 1, {note}).") == [("art. 6, par. 1", True)]


@pytest.mark.parametrize("name", ["z", "aa", "ab", "ba", "zz"])
@pytest.mark.parametrize(
    "text",
    [
        "Vale il GDPR, art. 6, par. 1 ({}).",
        "Vale il GDPR, art. 6, par. 1, {}).",
        "Vale l'art. 6, par. 1, lett. {}), GDPR.",
        "Article 6(1)({}) GDPR applies.",
        "Article 6(1) ({}) GDPR applies.",
    ],
)
def test_names_like_those_of_the_official_texts_are_letters(text: str, name: str):
    assert _outcomes(text.format(name)) == [(f"art. 6, par. 1, lett. {name})", False)]


def test_a_capital_joined_to_its_paragraph_is_a_letter():
    assert _outcomes("ARTICLE 6(1)(Z) GDPR") == [("art. 6, par. 1, lett. z)", False)]


@pytest.mark.parametrize(
    ("text", "notes"),
    [
        ("GDPR, art. 6, par. 1, lett. f) e 2, lett. f).", ["e 2, lett. f)"]),
        ("GDPR, art. 6, par. 1, f) e 2, f).", ["e 2, f)"]),
        ("Art. 6, par. 1, lett. f) e 5, lett. b), GDPR.", ["e 5, lett. b)"]),
        ("Art. 6, par. 1, lett. f) e 7, lett. b), GDPR.", ["e 7, lett. b)"]),
        ("Vale il GDPR, art. 6, par. 1, lett. f) e 4.", ["e 4"]),
        ("GDPR, art. 6, parr. 1, lett. f) e 9.", ["e 9"]),
        ("Article 6(1)(f) and 2(f) GDPR applies.", ["and 2(f)"]),
        ("GDPR, art. 6, par. 1, lett. f) e 2-bis.", ["e 2-bis"]),
        ("GDPR, art. 6, par. 1, lett. f), 5, 6 e 2.", ["5", "6", "e 2"]),
        ("Article 6(1)(f), 5 and 2(f) GDPR applies.", ["5", "and 2(f)"]),
        ("Article 6(1)(f), 5(a) and (2) GDPR applies.", ["5(a)", "and (2)"]),
        ("GDPR, art. 6, par. 1, lett. f), 5-140.", ["5-140"]),
        ("Vale l'art. 6, par. 1, lett. f), 140, lett. a), GDPR.", ["140, lett. a)"]),
        ("GDPR, art. 6, par. 1, lett. f), 2 e par. 9.", ["2", "par. 9"]),
    ],
)
def test_a_number_after_a_letter_may_be_a_paragraph(text: str, notes: list[str]):
    """It is not read, and is named: "e 2, lett. f)" was article 2, with no letter f)."""
    assert _outcomes(text) == [("art. 6, par. 1, lett. f)", True)]
    assert _notes(text) == notes


@pytest.mark.parametrize(
    ("text", "outcomes", "notes"),
    [
        (
            "Under Article 6(1)(f), 5 and 140 GDPR, the processor assists.",
            [("art. 6, par. 1, lett. f)", True), ("art. 140", False)],
            ["5"],
        ),
        (
            "Ai sensi dell'art. 6, par. 1, lett. f), 5 e 140 del GDPR.",
            [("art. 6, par. 1, lett. f)", True), ("art. 140", False)],
            ["5"],
        ),
        (
            "GDPR, art. 6, par. 1, lett. f) e 5 e 44 e 2.",
            [("art. 6, par. 1, lett. f)", True), ("art. 44", True), ("art. 2", False)],
            ["e 5"],
        ),
        (
            "Article 6(1)(f), 2(f) and 5(9) GDPR",
            [("art. 6, par. 1, lett. f)", True), ("art. 5, par. 9", False)],
            ["2(f)"],
        ),
        (
            "GDPR, art. 6, par. 1, lett. f), 5, lett. b), 140.",
            [("art. 6, par. 1, lett. f)", True), ("art. 140", False)],
            ["5, lett. b)"],
        ),
    ],
)
def test_after_a_number_in_doubt_the_others_are_read(text, outcomes, notes):
    """The doubt is of one number: what comes after it was lost with it, and nobody said so."""
    assert _outcomes(text) == outcomes
    [ref] = extract_references(text)
    assert ref.unread == notes


@pytest.mark.parametrize(
    ("text", "notes"),
    [
        ("GDPR, art. 6, par. 1, lett. a) e f), 5 e 140.", ["5", "e 140"]),
        ("GDPR, art. 6, par. 1, lett. a), f), 140.", ["140"]),
        ("GDPR, Article 6(1), points (a) and (f), 5(1) and 140.", ["5(1)", "and 140"]),
        ("Article 6(1)(a) and (f), 5, 140 GDPR applies.", ["5", "140"]),
        ("Art. 6, par. 1, lett. a) e f), 5, lett. z), 140 del GDPR.", ["5", "lett. z)", "140"]),
        # Not what is counted, nor the first point of a list.
        ("GDPR, art. 6, par. 1, lett. a) e f), 10 anni.", []),
        ("GDPR, art. 6, par. 1, lett. a) e f), 30 giugno 2026.", []),
        ("GDPR, art. 6, par. 1, lett. a) e f), 1. nomina del responsabile", []),
    ],
)
def test_the_numbers_after_two_letters_are_named(text, notes):
    assert _outcomes(text) == [("art. 6, par. 1, lett. a), f)", True)]
    assert _notes(text) == notes


@pytest.mark.parametrize(
    "text",
    [
        "Vale l'art. 5, par. 1, lett. a) e 140 GDPR.",
        "Vale l'art. 5, par. 1, lett. a) e 140, par. 1, GDPR.",
        "Article 5(1)(a) and 140 GDPR applies.",
        "Article 5(1)(a) and 140(1)(a) GDPR applies.",
        "Article 5(1)(a) and 140(a) GDPR applies.",
        "Article 6(1)(f) and 5(9)(a) GDPR applies.",
        "Vale l'art. 6, par. 1, lett. f) e 5, par. 9, GDPR.",
        "Valgono gli artt. 5, par. 1, lett. a) e 140, lett. a), GDPR.",
    ],
)
def test_a_number_after_a_letter_that_is_an_article(text: str):
    assert [fine for _, fine in _outcomes(text)] == [True, False]


def test_a_lower_number_with_no_letter_before_it_is_an_article():
    assert _cited("Article 6(1) and 5 GDPR applies.") == ["art. 6, par. 1", "art. 5"]


def test_the_sign_for_the_word_left_out_is_only_put_by_the_reader():
    """A document may hold that character: it is a space."""
    assert _cited("Basi: a) GDPR, art. 6, par. 1,\x1fg) altro consenso.") == ["art. 6, par. 1"]


def test_a_letter_with_an_adverb_and_without_its_word():
    assert _cited("Art. 25-bis, comma 1, f-bis), del D.Lgs. 231/2001.") == [
        "art. 25 bis, comma 1, lett. f-bis)"
    ]
    assert _cited("Vale l'art. 80, comma 5, c ter), del D.Lgs. 50/2016.") == [
        "art. 80, comma 5, lett. c-ter)"
    ]


def test_a_letter_before_as_well_as():
    text = "The bases are Article 6(1) z) as well as Article 5(1) a) of the GDPR."
    assert _outcomes(text) == [
        ("art. 6, par. 1, lett. z)", False),
        ("art. 5, par. 1, lett. a)", True),
    ]


def test_a_letter_without_its_word_that_is_not_looked_for_is_named():
    """As it is with its word: "«lett. f)» non controllata"."""
    assert _notes("Vale l'art. 6, punto 1, f), del GDPR.") == ["f)"]
    assert _notes("Vale l'art. 5 GDPR, e in particolare il par. 1, z), dello stesso.")[-1] == "z)"
    assert _notes("Vale l'art. 6, par. 1, b), del GDPR.") == []


@pytest.mark.parametrize(
    "text",
    [
        "Vale l'art. 6, par. 1, lett. {}, e l'art. 5, par. 1, lett. a), del GDPR.",
        "Valgono gli artt. 6, par. 1, lett. {} e 5, par. 1, lett. a), del GDPR.",
        "Valgono gli artt. 6, par. 1, lett. {} e 5, GDPR.",
        "Vale il GDPR: art. 6, comma 1, lett. {} o art. 5.",
        "Ai sensi dell'art. 6, primo comma, lett. {}, e dell'art. 5 GDPR si trattano i dati.",
        "Vale l'art. 6 del GDPR, par. 1, lett. {}, che elenca le basi.",
        "Article 6(1), points {}, of the GDPR applies.",
    ],
)
@pytest.mark.parametrize("letters", ["b)", "z)", "a) e z)", "a), b) e z)"])
def test_the_same_with_the_word_and_without_it(text: str, letters: str):
    written = text.format(letters)
    without = re.sub(r"(?:lett\.|points?) (?=\w\))", "", written)
    assert without != written
    with_it, without_it = (
        [
            (f.status.code, f.provision.cited if f.provision else "")
            for f in check_text(t, _Source(), lang="IT", today="2026-12-29").findings
        ]
        for t in (written, without)
    )
    assert with_it == without_it


def test_articles_with_letters_without_their_word():
    text = "Ai sensi dell'art. 6, par. 1, b), dell'art. 5, par. 1, a), del GDPR si trattano i dati."
    assert _outcomes(text) == [
        ("art. 6, par. 1, lett. b)", True),
        ("art. 5, par. 1, lett. a)", True),
    ]


@pytest.mark.parametrize("comma", ["primo comma", "1° comma"])
def test_a_letter_without_its_word_after_a_comma_in_words(comma: str):
    assert _outcomes(f"Vale l'art. 6, {comma}, b) GDPR.") == [("art. 6, comma 1, lett. b)", True)]
    assert _outcomes(f"Vale l'art. 6, {comma}, z) GDPR.") == [("art. 6, comma 1, lett. z)", False)]


def test_two_letters_joined_are_of_the_paragraph_whatever_follows():
    assert _outcomes("Il GDPR, art. 6, par. 1, a) e z) prevede altro.") == [
        ("art. 6, par. 1, lett. a), z)", False)
    ]


def test_a_letter_without_its_word_at_the_end_of_a_line():
    wrapped = (
        "Il titolare tratta i dati dei clienti sulla base indicata dall'art. 6, par. 1, z)\n"
        "del GDPR, come scritto nel registro delle attività che tiene il suo ufficio, e li\n"
        "conserva per il tempo che serve a fornire il servizio richiesto dal cliente stesso."
    )
    missing = [("art. 6, par. 1, lett. z)", False)]
    assert _outcomes(wrapped) == missing
    assert _outcomes("Vale il GDPR, art. 6, par. 1, z)\nAltro.") == missing
    assert _cited("Basi: a) GDPR, art. 6, par. 1, g)\nconsenso dei clienti.") == ["art. 6, par. 1"]


@pytest.mark.parametrize(
    "text",
    [
        "Basi: a) GDPR, art. 6, par. 1, g) altro consenso.",
        "Basi: a) GDPR, art. 6, par. 1, g) del personale.",
        "Basi: a) GDPR, art. 6, par. 1; g) GDPR e formazione.",
        "Basi: f) GDPR, art. 6, par. 1, g) GDPR, art. 9, par. 2.",
        "Basi: f) GDPR, art. 6, par. 1 g) GDPR e formazione.",
        "Basi: f) GDPR, art. 6, par. 1, g) art. 5.",
        "Basi: f) GDPR, art. 6, par. 1 g) consenso dei clienti.",
    ],
)
def test_the_next_item_is_no_letter_without_its_word(text: str):
    assert _cited(text)[0] == "art. 6, par. 1"


@pytest.mark.parametrize("joint", ["e", "o"])
def test_a_number_and_the_letter_h(joint: str):
    """Not 140 hours."""
    assert _outcomes(f"Valgono gli artt. 5 {joint} 140 h) del GDPR.") == [
        ("art. 5", True),
        ("art. 140, lett. h)", False),
    ]


def test_a_letter_without_its_word_after_a_latin_adverb():
    assert _cited("Vale l'art. 6, par. 1-bis, z) GDPR.") == ["art. 6, par. 1-bis, lett. z)"]
    assert _cited("Vale l'art. 6, par. 1 ter z) GDPR.") == ["art. 6, par. 1-ter, lett. z)"]


def test_annexes_joined_by_a_slash():
    assert _cited("Vedi gli allegati III / XX dell'AI Act.") == ["allegato III", "allegato XX"]


def test_a_doubtful_number_after_the_parts_written_after_the_act():
    for text, note in [
        ("L'art. 5 GDPR, par. 1 o 9 tutela gli interessati.", "o 9"),
        ("Vale l'art. 5 GDPR, par. 1, e 9.", "e 9"),
        ("L'art. 5 GDPR, par. 1, oppure 9 si applica.", "oppure 9"),
        ("Article 5 GDPR, paragraph 1, as well as 9 shall apply.", "as well as 9"),
        ("Per il GDPR l'art. 5, nonché 140, si applica.", "nonché 140"),
        ("Vale l'art. 5 GDPR, par. 1 / 120 interessati.", "/ 120"),
    ]:
        [ref] = extract_references(text)
        assert ref.unread == [note], text
    [ref] = extract_references("Vale l'art. 5 GDPR e 9 allegati.")
    assert ref.unread == []


def test_letters_joined_by_a_slash():
    for last in ("a)/z)", "a) / z)", "a) e anche z)"):
        text = f"Vedi l'art. 6, par. 1, lett. {last}, GDPR."
        assert _cited(text) == ["art. 6, par. 1, lett. a), z)"], text


# ─── What is only named ──────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "notes"),
    [
        ("Informativa ai sensi dell'art. 5 GDPR e 140 GDPR.", ["e 140"]),
        ("Informativa ai sensi dell'art. 5 del GDPR e 140 del GDPR.", ["e 140"]),
        ("Vale l'art. 5, par. 1, lett. a), e 140 GDPR.", ["e 140"]),
        ("Vale l'art. 6, par. 1, lett. a o z del GDPR.", ["lett. a o z"]),
        ("Vale l'art. 6, par. 1, lett. a)/lett. z), GDPR.", ["lett. z)"]),
        ("I sistemi dell'allegato III, punto 5, o punto 9, dell'AI Act.", ["punto 9"]),
        ("Vale l'art. 5 GDPR o 140 GDPR.", ["o 140"]),
        ("Vale l'art. 5 GDPR, oppure 140 GDPR.", ["oppure 140"]),
        ("Vale l'art. 5 GDPR, 140 GDPR.", ["140"]),
        ("See Article 5 GDPR or 140 GDPR.", ["or 140"]),
        ("Vale l'art. 5, par. 1, in combinato disposto con il par. 9, GDPR.", ["par. 9"]),
        ("Vale l'art. 5, par. 1, come pure par. 9, GDPR.", ["par. 9"]),
        ("Vale l'art. 5, par. 1, ed eventualmente par. 9, GDPR.", ["par. 9"]),
        (
            "Valgono gli articoli 5, paragrafo 1; 6, paragrafo 9; 140 del GDPR.",
            ["6", "paragrafo 9", "140"],
        ),
        ("See Articles 5(1); 6(9) of the GDPR.", ["6(9)"]),
        ("Article 5(1), in conjunction with paragraph 9, GDPR.", ["paragraph 9"]),
        ("Article 5(1), read in conjunction with paragraph 9, GDPR.", ["paragraph 9"]),
        ("Vale l'art. 6, par. 1, lett. a), b e z, GDPR.", ["lett. a), b e z"]),
    ],
)
def test_an_item_that_no_rule_reads_is_named(text, notes):
    """As it is written: the joint of the list is read as "e", and never shown so."""
    assert _notes(text) == notes


@pytest.mark.parametrize(
    "text",
    [
        "Ai sensi dell'articolo 6, paragrafo 1, lettera c), e dell'articolo 5 del GDPR.",
        "Ai sensi dell'art. 6, par. 1, lett. c), e dell'art. 5, par. 1, lett. a), del GDPR.",
    ],
)
def test_the_word_e_is_no_letter(text):
    assert _notes(text) == []


@pytest.mark.parametrize("numbers", ["5 e/o 6", "5; 6"])
def test_the_articles_of_the_document_itself(numbers):
    cited = f"artt. {numbers} del presente Contratto"
    of_acts, own = split_references(f"Valgono gli {cited}.\n5. Oggetto\nTesto.\n6. Durata\nTesto.")
    assert of_acts == [] and [ref.raw for ref in own] == [cited]


# ─── The document's own lists ────────────────────────────────────────

LABELS = [
    ("(a)", "(b)", "(c)"),
    ("(f)", "(g)", "(h)"),
    ("(y)", "(z)", "(aa)"),
    ("(i)", "(ii)", "(iii)"),
    ("(8)", "(9)", "(10)"),
    ("f)", "g)", "h)"),
    ("8)", "9)", "10)"),
]
CITED = {
    "Article 5": "art. 5",
    "Article 5(1)": "art. 5, par. 1",
    "Article 6(1)(a)": "art. 6, par. 1, lett. a)",
    "Article 6(1), point (a)": "art. 6, par. 1, lett. a)",
}


@pytest.mark.parametrize("gap", ["\n", ",\n", " and\n", "\n- ", ",\n• ", ", ", " and ", ", and "])
@pytest.mark.parametrize("labels", LABELS)
def test_the_next_point_of_a_list_is_no_part_of_the_article(labels, gap):
    """The clause of a contract: "(i) act on instructions, Article 28(3)(a), (ii) keep ..."."""
    one, two, three = labels
    for cited, label in CITED.items():
        text = (
            f"Under the GDPR the processor shall {one} act on instructions, {cited}{gap}{two} keep"
            f" the data confidential, {cited}{gap}{three} delete them."
        )
        assert _outcomes(text) == [(label, True)] * 2, text


@pytest.mark.parametrize(
    "text",
    [
        "Basi del GDPR: f) consenso, art. 6, par. 1, lett. a), g) contratto, art. 6, par. 1, lett. a).",
        "Basi del GDPR: f) consenso, art. 6, par. 1, lett. a) e\ng) contratto, art. 6, par. 1, lett. a).",
        "Il GDPR prevede:\n8. le basi, art. 6, par. 1, lett. a) e\n9. le altre, art. 6, par. 1, lett. a).",
        "GDPR, art. 6, par. 1, lett. a)\n(g) le altre basi, GDPR, art. 6, par. 1, lett. a)\nFine.",
        "(f) GDPR, Article 6(1)(a)\n(g) GDPR, Article 6(1)(a)",
        "We rely on (i) GDPR, Article 6(1)(a), (ii) GDPR, Article 6(1)(a) and (iii) tax law.",
        "Basi del GDPR: i) consenso, art. 6, par. 1, lett. a), l) contratto, art. 6, par. 1, lett. a).",
        "Bases: (f) consent (ok), GDPR, Article 6(1)(a), (g) contract (ok), GDPR, Article 6(1)(a).",
    ],
)
def test_the_points_of_a_list_of_the_document(text):
    assert _outcomes(text) == [("art. 6, par. 1, lett. a)", True)] * 2


@pytest.mark.parametrize(
    "text",
    [
        "Bases: (y) marketing, Article 6(1)(a) and (z) GDPR.",
        "Bases: (y) marketing, Article 6(1)(a) and (z) of the GDPR.",
        "Bases: (y) marketing, Article 6(1)(a) and (z) of Regulation (EU) 2016/679.",
        "Basi: y) marketing, art. 6, par. 1, lett. a) e z), GDPR.",
        "Basi: y) marketing, art. 6, par. 1, lett. a) e z) del GDPR.",
        # The words after a letter do not give it to a list when no list comes before it.
        "Ai sensi del GDPR, art. 6, par. 1, lett. a) e z) per finalità di marketing.",
        # In a register: a sign, the end of the row, a note between brackets.
        "y) marketing | GDPR, art. 6, par. 1, a), z) | 10 anni",
        "y) marketing, GDPR, art. 6, par. 1, a), z); il consenso si revoca.",
        "y) marketing, GDPR, art. 6, par. 1, a), z). Il consenso si revoca.",
        "y) marketing, GDPR, art. 6, par. 1, a), z)\nz) altri trattamenti",
        "(y) marketing, GDPR, Article 6(1)(a)/(z) for marketing",
        "y) marketing, ai sensi della lett. a), z) dell'art. 6, par. 1, GDPR.",
        'y) il registro cita "GDPR, art. 6, par. 1, a), z)" per tutti.',
        # The list has "(y)", and not "y)"; or it is far away.
        "(y) marketing, GDPR, art. 6, par. 1, lett. a), z) per il marketing.",
        f"y) marketing. {'Altre parole. ' * 80}GDPR, art. 6, par. 1, lett. a), z) per tutti.",
    ],
)
def test_a_letter_of_the_article_in_a_list_of_the_document(text):
    assert _outcomes(text) == [("art. 6, par. 1, lett. a), z)", False)]


@pytest.mark.parametrize(
    ("text", "letters"),
    [
        # What comes after the last letter says whose all of them are: "(b)" is no point here.
        ("(a) consent, Article 6(1)(a), (b) or (z) of the GDPR;", "a), b), z)"),
        ("(a) consent, Article 6(1)(a), (b), (c) and (z), GDPR;", "a), b), c), z)"),
        ("(a) consent, Article 6(1)(a) - (b), (z) GDPR;", "a), b), z)"),
        ("(a) consent, GDPR, Article 6(1)(a), (b) and (z);", "a), b), z)"),
        ("a) consenso, art. 6, par. 1, lett. a), b) o z), GDPR, secondo i casi;", "a), b), z)"),
        ("a) consenso, art. 6, par. 1, lettere a), b) e z), del GDPR;", "a), b), z)"),
        # So does a plural before the first one,
        (
            "y) ai sensi del GDPR, art. 6, par. 1, lettere a) e z), compresa la profilazione.",
            "a), z)",
        ),
        ("(y) the GDPR, Article 6(1), points (a) and (z), is up to date.", "a), z)"),
        ("(y) the GDPR, Article 6(1), points (a), (z): all of them.", "a), z)"),
        # one more part, or one more article.
        ("(y) the GDPR, Article 6(1)(a) and (z), and paragraph 1, for us.", "a), z)"),
        ("(y) GDPR, Article 6(1)(a) and (z), Article 5(1) GDPR;", "a), z)"),
        ("(y) GDPR, Article 6(1)(a) and (z), and Article 5(1) GDPR;", "a), z)"),
        ("y) GDPR, art. 6, par. 1, lett. a) e z), e art. 5, par. 1, GDPR;", "a), z)"),
    ],
)
def test_all_the_letters_of_an_article_in_a_point_of_the_document(text, letters):
    """ "(a) ..., Article 6(1)(a), (b) or (z) of the GDPR" is a list like any other."""
    assert _outcomes(text)[0] == (f"art. 6, par. 1, lett. {letters}", False)
    assert extract_references(text)[0].unread == []


def test_the_points_of_an_act_in_a_point_of_the_document():
    text = "1) le acque, all'articolo 2, punti da 1), 2) e 3), della direttiva 91/271/CEE;"
    [ref] = extract_references(text)
    assert [p.point for p in ref.provisions] == ["1", "2", "3"]
    assert ref.act is not None and ref.act.label == "direttiva 91/271/CEE"


@pytest.mark.parametrize("gap", [", ", ",\n", "\n", "; ", " ", " e "])
@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("a)", "b) (ove previsto)"),
        ("(a)", "(b) (where required)"),
        ("(i)", "(ii) (where required)"),
        ("a)", 'b) "avviso"'),
        ("a)", "b) [ove previsto]"),
        ("f)", "g) (omissis)"),
        ("a)", "b) si applica la procedura, "),
        ("a)", "b) non si applica la procedura, "),
        ("(a)", "(b) apply the policy, "),
        ("(a)", "(b) shall apply the policy, "),
        ("(a)", "(b) to the point of contact, "),
        ("(a)", "(b) - il primo"),
        ("a)", "b), ove previsto,"),
        ("(a)", "(b), where required,"),
        ("a)", "b):"),
        ("a)", "b)..."),
        ("a)", "b) e c)"),
        ("(a)", "(b) and (c)"),
        ("(a)", "(b), (c) and (d)"),
        ("(a)", "(b) to (d)"),
        ("a)", "b), D.Lgs. 138/2024:"),
    ],
)
def test_how_the_next_point_may_start(first, second, gap):
    """As what follows a letter of the article: "(z) (consent)", "(z) shall apply"."""
    text = f"{first} avviso, GDPR, art. 44, par. 1{gap}{second} altro avviso, GDPR, art. 5"
    assert _outcomes(text) == [("art. 44, par. 1", True), ("art. 5", True)]


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("Under the GDPR (y) Article 6(1)(a) ", " apply to marketing."),
        ("(y) marketing, GDPR, Article 6(1)(a) ", " (consent)."),
    ],
)
def test_a_letter_that_may_be_the_next_point_is_named(before, after):
    text = f"{before}and (z){after}"
    assert _outcomes(text) == [("art. 6, par. 1, lett. a)", True)]
    assert _notes(text) == ["and (z)"]


@pytest.mark.parametrize(
    ("letters", "notes"),
    [
        ("lett. b-bis), 26 e 399", ["26", "e 399"]),
        ("lett. b bis) e 399", ["e 399"]),
        ("lett. a) e b), 26, z) e q)", ["26", "z) e q)"]),
    ],
)
def test_what_comes_after_a_letter_with_an_adverb_or_a_doubt_is_named(letters, notes):
    [ref] = extract_references(f"D.Lgs. 81/2008, art. 18, comma 1, {letters}.")
    assert ref.unread == notes


@pytest.mark.parametrize(
    ("text", "notes"),
    [
        ("Under the GDPR (y) Article 6(1)(a) and (z), as amended, on marketing.", ["and (z)"]),
        ("y) marketing, GDPR, art. 6, par. 1, a), z): consenso", ["z)"]),
        ("(y) all, GDPR, Article 6(1)(a), (z), as amended.", ["(z)"]),
        ("(y) all, GDPR, Article 6(1)(a), (z) (consent) for us.", ["(z)"]),
        ("(y) all, GDPR, Article 6(1)(a), (z) applies to us.", ["(z)"]),
        ("(y) all, GDPR, Article 6(1)(a), (z) and (b) for us.", ["(z)", "and (b)"]),
        ("(y) all, GDPR, Article 6(1)(a), (z) to (b) for us.", ["(z)", "to (b)"]),
        ("a) avviso, GDPR, art. 44, par. 1, b), ove previsto, registro", ["b)"]),
        ("a) avviso, GDPR, art. 44, par. 1, b) e c) registro", ["b)", "e c)"]),
        ("(8) all, GDPR, Article 5(1), (9), as amended.", ["(9)"]),
        # What follows says that it is a point, or that the list is another one's.
        ("a) avviso, GDPR, art. 44, par. 1, b) registro", []),
        ("(y) all, GDPR, Article 6(1)(a), (z) for us.", []),
        ("a) avviso, GDPR, art. 44, par. 1; b), ove previsto, registro", []),
    ],
)
def test_the_next_point_or_a_letter_of_the_article(text, notes):
    """The two are written in the same way: it is not called missing, it is named."""
    assert _notes(text) == notes


@pytest.mark.parametrize("gap", [", ", ",\n", "\n", " "])
@pytest.mark.parametrize("inner", [("(i)", "(ii)"), ("1)", "2)"), ("(1)", "(2)"), ("-", "-")])
@pytest.mark.parametrize(("first", "second"), [("(f)", "(g)"), ("a)", "b)"), ("8.", "9.")])
def test_a_list_in_a_list(first, second, inner, gap):
    """In "(f) ...: (i) ..., (ii) ..., (g) ..." the "(g)" comes after "(f)"."""
    one, two = inner
    text = (
        f"{first} we shall:{gap}{one} notify, GDPR, Article 44(1){gap}{two} tell all, GDPR, "
        f"Article 44(1){gap}{second} (where required) keep a record, GDPR, Article 44(1)"
    )
    assert _outcomes(text) == [("art. 44, par. 1", True)] * 3


def test_a_list_with_a_list_in_it_may_be_long():
    inner = f"(i) one. {'More words. ' * 60}(ii) two. {'More words. ' * 60}"
    for words, valid in ((1, True), (5, False)):  # 1,500 characters, and more than 5,000
        text = f"(y) all: {inner * words}GDPR, Article 6(1)(a), (z) (consent)"
        cited = "art. 6, par. 1, lett. a)" if valid else "art. 6, par. 1, lett. a), z)"
        assert _outcomes(text) == [(cited, valid)], words


def test_a_list_goes_on_from_its_last_point():
    """After "(y)" and "(z)" one more "(z)" is no point of the list: it is the article's."""
    text = "(x) one.\n(y) marketing, GDPR, Article 6(1)(a), (z) for all."
    assert _outcomes(text) == [("art. 6, par. 1, lett. a)", True)]
    text = "(y) one.\n(z) two.\n(aa) marketing, GDPR, Article 6(1)(a), (z) for all."
    assert _outcomes(text) == [("art. 6, par. 1, lett. a), z)", False)]


def test_a_letter_at_the_end_of_a_row_is_of_the_article():
    text = "(y) marketing, GDPR, art. 6, par. 1, (a), (z)\nArticolo 5: principi"
    assert _outcomes(text) == [("art. 6, par. 1, lett. a), z)", False), ("art. 5", True)]


@pytest.mark.parametrize("gap", [" ", "\n", ", ", ",\n", "; ", " and ", " and\n", ", or "])
@pytest.mark.parametrize("labels", [("(i)", "(ii)"), ("a)", "b)"), ("(8)", "(9)"), ("8.", "9.")])
def test_a_list_with_and_without_signs_between_its_points(labels, gap):
    first, second = labels
    text = f"{first} one thing, GDPR, Article 5, paragraph 1{gap}{second} another, GDPR, Article 44"
    assert _outcomes(text) == [("art. 5, par. 1", True), ("art. 44", True)]


def test_a_number_with_a_dot_before_a_capital_letter():
    text = "8. Registro, GDPR, art. 5, par. 1 e\n9. Formazione, GDPR, art. 44\n"
    assert _outcomes(text) == [("art. 5, par. 1", True), ("art. 44", True)]
    for one in ("paragrafi 1", "par. 1"):
        text = f"Si applica il GDPR, art. 5, {one} e\n9. Il titolare risponde."
        assert _outcomes(text) == [("art. 5, parr. 1, 9", False)]
    for gap in (" ", "\n"):
        for end in ("", " ", " Il titolare risponde.", "\nIl titolare risponde.", " \n9. Altro."):
            text = f"8. Registro, GDPR, art. 5, paragrafi 1 e{gap}9.{end}"
            assert _outcomes(text) == [("art. 5, parr. 1, 9", False)], text


def test_a_point_at_the_start_of_a_line_need_not_be_the_next_one():
    text = "Il registro, GDPR, art. 5, par. 1,\n9) la formazione, GDPR, art. 44\n"
    assert _outcomes(text) == [("art. 5, par. 1", True), ("art. 44", True)]


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("The rule is GDPR, Article 5\n(9) for all the processing.", "art. 5, par. 9"),
        ("La regola è GDPR, art. 5\n(9) per tutti i trattamenti.", "art. 5, par. 9"),
        ("(3) one thing.\n\nThe rule is GDPR, Article 5\n(9) for all.", "art. 5, par. 9"),
        ("(8) one.\n" + "More. " * 900 + "\nIt is GDPR, Article 5\n(9) for all.", "art. 5, par. 9"),
        ("Le regole sono GDPR, art. 5\n(9) per tutti i trattamenti.", "art. 5, par. 9"),
        ("(2) one.\nThe rule is GDPR, Article 6\n(1)(z) for all.", "art. 6, par. 1, lett. z)"),
        ("(2) one.\nThe rule is Article 6\n(1) (z) of the GDPR.", "art. 6, par. 1, lett. z)"),
    ],
)
def test_a_paragraph_at_the_start_of_a_line(text, cited):
    """A PDF breaks "Article 5(9)" in two lines."""
    assert _outcomes(text) == [(cited, False)]


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("The duties: (8) one thing, GDPR, Article 5\n(9) another thing.", "art. 5"),
        ("The duties, GDPR, Article 5\n(9) one thing;\n(10) another thing.", "art. 5"),
        (f"(8) one. {'More words. ' * 150}GDPR, Article 5\n(9) another thing.", "art. 5"),
        ("(8) one, with (a) two,\n(b) three, and GDPR, Article 5\n(9) another thing.", "art. 5"),
        ("Gli obblighi, GDPR, art. 5\n9) per tutti i trattamenti.", "art. 5"),
        ("Gli obblighi, GDPR, art. 5, par. 1\n(9) per tutti i trattamenti.", "art. 5, par. 1"),
    ],
)
def test_a_point_at_the_start_of_a_line(text, cited):
    """After "Article 5" a "(9)" that starts a line is a point only next to "(8)" or "(10)"."""
    assert _outcomes(text) == [(cited, True)]


def test_a_list_after_an_article_with_a_latin_number():
    text = (
        "(f) reati, D.Lgs. 231/2001, art. 6, comma 2-bis\n(g) altri, D.Lgs. 231/2001, art. 24-ter\n"
    )
    assert _cited(text) == ["art. 6, comma 2-bis", "art. 24 ter"]


@pytest.mark.parametrize(
    ("text", "note"),
    [
        ("g) marketing, GDPR, art. 6, par. 1, lett. f) e h) per finalità di marketing.", "e h)"),
        ("(y) marketing, GDPR, Article 6(1)(a) and (z) for marketing.", "and (z)"),
        ("(y) marketing, GDPR, Article 6(1), points (a), (b) and (z) for all.", "and (z)"),
        ("(8) lawful bases, GDPR, Article 6(1) and (9) for the others.", "and (9)"),
        ("Le basi, GDPR, art. 6, par. 1 e (9) per gli altri.", "e (9)"),
        ("(8) principles, GDPR, Article 5 (9) for all.", "(9)"),
        ("(f) marketing, GDPR, Article 6(1) (g) for all.", "(g)"),
        ("Le basi, GDPR, art. 6, par. 1 (IT) per tutti.", None),
        ("The bases, GDPR, Article 6(1) (x) for all.", None),
        ("Le basi, GDPR, art. 6, par. 1, lett. a) h) per tutti.", "h)"),
        ("Le basi, GDPR, art. 6, par. 1 9) per tutti.", "9)"),
        ("(a) consent, GDPR, Article 6(1)(a), (b) contract.", None),
        ("(a) consent, GDPR, Article 6(1)(a), and (b) contract.", None),
        ("(i) consent, GDPR, Article 6(1)(a) and (ii) contract.", None),
        ("(a) consent, GDPR, Article 6(1)(a)\nand (b) contract.", None),
        ("Valgono (4) l'art. 6, par. 1, GDPR e (5) l'art. 44 GDPR.", None),
    ],
)
def test_what_may_be_a_letter_or_the_next_point_is_named(text, note):
    """ "lett. f) e h)" in the point g): the outcome says that the "h)" was not checked."""
    assert _notes(text) == ([note] if note else [])


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("The basis is Article 6(1)\n(z) GDPR.", "art. 6, par. 1, lett. z)"),
        ("The basis is Article 6(1)\n(z) of the GDPR.", "art. 6, par. 1, lett. z)"),
        ("The basis is Article 6\n(1)(z) GDPR.", "art. 6, par. 1, lett. z)"),
        ("The basis is Article 6\n(1) (z) of the GDPR.", "art. 6, par. 1, lett. z)"),
        ("The basis is GDPR, Article 6(1)\n(z).", "art. 6, par. 1, lett. z)"),
        ("The basis is GDPR, Article 6\n(1)(z) for marketing.", "art. 6, par. 1, lett. z)"),
        ("(x) all, GDPR, Article 6(1)(a), (z) and (b) for us.", "art. 6, par. 1, lett. a), z), b)"),
        # The "(z)" of "6(1)(z)" is a letter, although the list comes to its "(z)".
        ("(y) marketing, GDPR, Article 6(1)(z) for all.", "art. 6, par. 1, lett. z)"),
        ("GDPR, art. 6, par. 1\n(z) si applica al marketing.", "art. 6, par. 1, lett. z)"),
        ("GDPR, art. 6, par. 1\n(z) prevede il consenso.", "art. 6, par. 1, lett. z)"),
        ("GDPR, Article 6(1)\n(z) applies to marketing.", "art. 6, par. 1, lett. z)"),
        ("GDPR, Article 6(1)\n(z) shall apply to all.", "art. 6, par. 1, lett. z)"),
        (
            "La base è: GDPR, art. 6, par. 1, lett.\nz) per il marketing.",
            "art. 6, par. 1, lett. z)",
        ),
        ("The principles are in Article 5\n(9) of the GDPR.", "art. 5, par. 9"),
        ("The basis is GDPR, Article 6(1)\n(z) (consent).", "art. 6, par. 1, lett. z)"),
    ],
)
def test_a_reference_that_goes_on_in_the_next_line(text, cited):
    assert _outcomes(text) == [(cited, False)]


@pytest.mark.parametrize(
    ("then", "outcome"),
    [("paragraph 9", ("art. 6, par. 9", False)), ("Article 5", ("art. 5", True))],
)
def test_the_next_letter_and_another_part_of_the_law(then, outcome):
    text = f"(y) marketing, GDPR, Article 6(1)(a), (z) and {then} for all."
    assert _outcomes(text) == [("art. 6, par. 1, lett. a), z)", False), outcome]


FIVE, SIX = ("art. 5", True), ("art. 6", True)
FAR = "secondo la politica interna approvata dal consiglio di amministrazione della società, "


@pytest.mark.parametrize(
    ("text", "outcomes"),
    [
        ("5. Dati\nI principi del GDPR (artt. 5 e 6) e il codice.", [FIVE, SIX]),
        ("7. Dati\nI principi del GDPR (artt. 5 e 8) e il codice.", [FIVE, ("art. 8", False)]),
        ("7) Dati: i principi (GDPR, artt. 5 e 8) e il codice.", [FIVE, ("art. 8", False)]),
        ("44. Data\nThe rules (GDPR, Articles 5 and 45) apply.", [FIVE, ("art. 45", False)]),
        (
            "7. Dati\nI principi (GDPR, artt. 5(1) e 8) e il codice.",
            [("art. 5, par. 1", True), ("art. 8", False)],
        ),
        (
            "8. Basi\nIl consenso (GDPR, art. 6, par. 1 e 9) è lecito.",
            [("art. 6, parr. 1, 9", False)],
        ),
        # A bracket opened far before, after a plural: the number is one of the articles.
        (f"5. Dati\nI principi (GDPR, {FAR}artt. 5 e 6) valgono.", [FIVE, SIX]),
        # The points of a list that is in a bracket, or after one that nobody closed.
        ("I doveri (GDPR: a) art. 5, b) registro, c) art. 6) sono due.", [FIVE, SIX]),
        ("I doveri (GDPR: (a) art. 5(1)(a), (b) registro).", [("art. 5, par. 1, lett. a)", True)]),
        ("I doveri (GDPR: 7. art. 5, 8. il registro) sono due.", [FIVE]),
        (f"I doveri (del GDPR, {FAR}sono: a) art. 5, b) registro, c) art. 6.", [FIVE, SIX]),
        (f"7. I doveri (del GDPR, {FAR}sono all'art. 5, 8) il registro.", [FIVE]),
    ],
)
def test_the_sign_that_closes_a_bracket_is_of_no_point(text, outcomes):
    """ "GDPR (artt. 5 e 6)" in the paragraph 5: the "6)" is not the next paragraph."""
    assert _outcomes(text) == outcomes


# ─── The names of the rules ──────────────────────────────────────────


def test_no_name_is_defined_twice():
    """A second definition replaces the first one everywhere, and no tool says it."""
    for file in Path(src.document_check.__path__[0]).glob("*.py"):
        names: Counter[str] = Counter()
        for node in ast.parse(file.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.Assign):
                names.update(target.id for target in node.targets if isinstance(target, ast.Name))
            elif isinstance(node, ast.FunctionDef | ast.ClassDef):
                names[node.name] += 1
        assert [name for name, times in names.items() if times > 1] == [], file.name
