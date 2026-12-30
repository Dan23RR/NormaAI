"""Ways of citing that the check read wrong, or did not read: found on 28 December 2026.

By an evaluator who wrote ten documents with 215 references and their key before running the
check. The acts and their numbers were looked up on CELLAR on that day: 32024R1698 and
32016L0679 do not exist, 2022/2554 is DORA, and the titles name the other acts as here.
"""

from __future__ import annotations

import pytest

from src.document_check import letters
from src.document_check.check import (
    ACT_UNCLEAR,
    MISSING,
    PARAGRAPH_UNCHECKED,
    UNAVAILABLE,
    VALID,
    check_text,
)
from src.document_check.extract import extract_references
from src.document_check.official import ArticleText, TextUnavailableError, Version
from src.document_check.validity import ABSENT, Validity

AI_ACT, GDPR, NIS2 = "32024R1689", "32016R0679", "32022L2555"
# 02024R1689-20260727, article 113, cut short.
ART_113 = (
    "Articolo 113\nEntrata in vigore e applicazione\n"
    "Il presente regolamento entra in vigore il ventesimo giorno successivo alla pubblicazione "
    "nella Gazzetta ufficiale dell'Unione europea.\n"
    "Si applica a decorrere dal 2 agosto 2026.\n"
    "Tuttavia:\n"
    "a) I capi I e II si applicano a decorrere dal 2 febbraio 2025;\n"
    "b) Il capo III, sezione 4, il capo V, il capo VII, il capo XII e l’articolo 78 si applicano a "
    "decorrere dal 2 agosto 2025, ad eccezione dell'articolo 101;"
)


# The same text, annex III, cut short: eight points.
ANNEX_III = (
    "ALLEGATO III\nSistemi di IA ad alto rischio di cui all’articolo 6, paragrafo 2\n"
    "1. Biometria, nella misura in cui il pertinente diritto dell'Unione o nazionale ne permette "
    "l'uso:\n"
    "a) i sistemi di identificazione biometrica remota.\n"
    "2. Infrastrutture critiche:\n"
    "3. Istruzione e formazione professionale:\n"
    "4. Occupazione, gestione dei lavoratori e accesso al lavoro autonomo:\n"
    "a) i sistemi di IA destinati a essere utilizzati per l'assunzione o la selezione di persone "
    "fisiche;\n"
    "b) i sistemi di IA destinati a essere utilizzati per adottare decisioni riguardanti le "
    "condizioni dei rapporti di lavoro.\n"
    "5. Accesso a servizi privati essenziali e a prestazioni e servizi pubblici essenziali:\n"
    "6. Attività di contrasto:\n"
    "7. Migrazione, asilo e gestione del controllo delle frontiere:\n"
    "8. Amministrazione della giustizia e processi democratici:"
)


class _Acts:
    """Three acts with one article each; every other act is not on CELLAR."""

    def versions(self, celex: str) -> list[Version]:
        if celex not in (AI_ACT, GDPR, NIS2):
            raise TextUnavailableError(f"CELLAR non elenca versioni di {celex}")
        return [Version(f"0{celex[1:]}-20260727", "2026-07-27")]

    def articles(self, version: Version, lang: str) -> list[ArticleText]:
        return [
            ArticleText("art:113", "Art. 113", ART_113, ()),
            ArticleText("art:26", "Art. 26", "Articolo 26\nObblighi\n1. Testo.", ("1",)),
            ArticleText("annex:III", "Annex III", ANNEX_III, ()),
            ArticleText("annex:X", "Annex X", "ALLEGATO X\nParte A\n1. Uno\nParte B\n1. Due", ()),
        ]

    def validity(self, celex: str, today: str) -> Validity:
        return Validity() if celex in (AI_ACT, GDPR, NIS2) else Validity(ABSENT)


def _findings(text: str):
    return check_text(text, _Acts(), lang="IT", today="2026-12-28").findings


def _cited(text: str) -> list[tuple[str | None, str, tuple[str, ...], tuple[str, ...]]]:
    return [
        (ref.act.key if ref.act else None, p.key, p.paragraphs, p.letters)
        for ref in extract_references(text)
        for p in ref.provisions
    ]


# ─── The name of an act and the number of another ────────────────────


@pytest.mark.parametrize(
    "text",
    [
        "Article 26 of the AI Act (Regulation (EU) 2024/1698) binds deployers.",
        "L'art. 26 dell'AI Act (regolamento (UE) 2024/1698) riguarda chi usa il sistema.",
        "Article 26 of the NIS2 Directive (Directive (EU) 2022/2554) applies.",
    ],
)
def test_the_name_of_an_act_with_the_number_of_another(text):
    [found] = _findings(text)
    assert found.status is ACT_UNCLEAR
    assert "non è il suo numero" in found.messages[0]


@pytest.mark.parametrize(
    "text",
    [
        "Article 26 of the AI Act (Regulation (EU) 2024/1689) binds deployers.",
        "Article 26 of the AI Act (as amended by Regulation (EU) 2026/1744) binds deployers.",
    ],
)
def test_the_name_of_an_act_with_its_own_number_or_with_an_act_beside_it(text):
    assert _findings(text)[0].status is VALID


def test_an_act_of_the_union_beside_the_italian_one():
    """The decree that transposes a directive is written like that, and is no mistake."""
    [ref] = extract_references("L'art. 26 della NIS2 (d.lgs. 138/2024) riguarda la giurisdizione.")
    assert ref.act is not None and ref.two_acts is None


def test_the_civil_code_is_the_royal_decree_that_approves_it():
    for text in (
        "L'art. 2043 del codice civile (R.D. 262/1942) si applica.",
        "L'art. 2-ter del Codice privacy (d.lgs. 196/2003) si applica.",
    ):
        [ref] = extract_references(text)
        assert ref.two_acts is None
    [ref] = extract_references("L'art. 2-ter del Codice privacy (d.lgs. 169/2003) si applica.")
    assert ref.two_acts == ("Codice privacy", "d.lgs. 169/2003")


def test_an_act_that_does_not_exist_is_not_a_text_out_of_reach():
    [found] = _findings("L'art. 26 del regolamento (UE) 2024/1698 si applica.")
    assert found.status is ACT_UNCLEAR
    assert "nessun atto" in found.messages[0]

    class _Silent(_Acts):
        def validity(self, celex: str, today: str) -> Validity:
            return Validity()

    text = "L'art. 26 del regolamento (UE) 2024/1698 si applica."
    [found] = check_text(text, _Silent(), lang="IT", today="2026-12-28").findings
    assert found.status is UNAVAILABLE


# ─── Lists, ranges, and the paragraph written first ──────────────────


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("i commi 1 e 20 dell'articolo 6 del GDPR", "art. 6, commi 1, 20"),
        ("i paragrafi da 1 a 3 dell'art. 33 del GDPR", "art. 33, parr. 1, 2, 3"),
        ("il primo e il terzo comma dell'art. 18 della Costituzione", "art. 18, commi 1, 3"),
        ("l'art. 7, commi da 1 a 3 e 12, GDPR", "art. 7, commi 1, 2, 3, 12"),
        ("l'art. 1, commi da 1 a 50, della legge 197/2022", "art. 1, commi 1, 50"),
        ("l'art. 33, par. 1 e par. 9, del GDPR", "art. 33, parr. 1, 9"),
        ("paragraph 9 of Article 33 of the GDPR", "art. 33, par. 9"),
        ("point (f) of paragraph 1 of Article 6 of the GDPR", "art. 6, par. 1, lett. f)"),
        ("paragraphs 1 to 3 of Article 33 of the GDPR", "art. 33, parr. 1, 2, 3"),
        ("Article 33, paras 1 to 3, of the GDPR", "art. 33, parr. 1, 2, 3"),
        ("Article 33(1) to (3) of the GDPR", "art. 33, parr. 1, 2, 3"),
        ("Article 13(1), (2) and (3) GDPR", "art. 13, parr. 1, 2, 3"),
        ("Article 6(1)(a) and (b) of the GDPR", "art. 6, par. 1, lett. a), b)"),
        ("Articles 13(1) and 14(2) of the GDPR", "art. 13, par. 1; art. 14, par. 2"),
        # What looks like a list or a range, and is not.
        ("l'art. 28, par. 3 a 5 giorni dalla firma, GDPR", "art. 28, par. 3"),
        ("Article 5, paragraph 1 to be read alone", "art. 5, par. 1"),
        ("paragraph 1 of Article 6(4) of the GDPR", "art. 6, par. 4"),
        (
            "l'art. 5, comma 1, e commi 2 e 3 dell'art. 6 del GDPR",
            "art. 5, comma 1; art. 6, commi 2, 3",
        ),
    ],
)
def test_the_paragraphs_of_a_reference_are_all_read(text, cited):
    found = [p.cited for ref in extract_references(f"Vedi {text}.") for p in ref.provisions]
    assert "; ".join(found) == cited


@pytest.mark.parametrize(
    "text",
    [
        "Si vedano i commi da 1 a 9 dell'articolo 113 dell'AI Act.",
        "Si veda l'articolo 113, commi da 1 a 9, dell'AI Act.",
        "See paragraph 9 of Article 26 of the AI Act.",
        "See Article 26(1) and (9) of the AI Act.",
    ],
)
def test_a_paragraph_that_does_not_exist_is_found_in_a_list(text):
    """ "Riferimento valido" until 28 December 2026: the article alone was looked at."""
    [found] = _findings(text)
    assert found.status is MISSING


# ─── Paragraphs without a number ─────────────────────────────────────


@pytest.mark.parametrize(
    ("cited", "status"),
    [
        ("art. 113, primo comma", VALID),
        ("art. 113, terzo comma, lett. b)", VALID),
        ("art. 113, quinto comma", PARAGRAPH_UNCHECKED),
        ("art. 113, nono comma", MISSING),
        ("art. 113, par. 3", MISSING),
    ],
)
def test_the_paragraphs_of_an_article_that_does_not_number_them(cited, status):
    """Regulation 2026/1744 itself says "all'articolo 113, il terzo comma": it was "Non esiste"."""
    [found] = _findings(f"Si veda l'{cited}, dell'AI Act.")
    assert found.status is status


# ─── The points of an annex ──────────────────────────────────────────


@pytest.mark.parametrize(
    ("cited", "status"),
    [
        ("allegato III", VALID),
        ("allegato III, punto 4", VALID),
        ("allegato III, punto 4, lettera b)", VALID),
        ("allegato III, punto 9", MISSING),
        ("allegato III, punto 4, lettera d)", MISSING),
        ("punto 4 dell'allegato III", VALID),
        ("punto 9 dell'allegato III", MISSING),
        ("allegato X, punto 1", VALID),
        ("allegato X, punto 4", PARAGRAPH_UNCHECKED),
    ],
)
def test_the_point_of_an_annex(cited, status):
    """Annex III has eight points; one in parts, each with its point 1, is not counted."""
    [found] = _findings(f"Si veda {cited}, dell'AI Act.")
    assert found.status is status


@pytest.mark.parametrize(
    "cited", ["Annex III, point 9,", "Annex III(9)", "point 9 of Annex III", "Annex III, point (9)"]
)
def test_the_point_of_an_annex_in_english(cited):
    [found] = _findings(f"See {cited} of the AI Act.")
    assert found.status is MISSING
    assert "ha i punti da 1 a 8" in found.messages[-1]


# ─── Forms not read ──────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Arts. 5, 6 and 100 GDPR apply.", ["art:5", "art:6", "art:100"]),
        ("Arts 98 to 100 of the GDPR apply.", ["art:98", "art:99", "art:100"]),
        ("See Recital (300) of the AI Act.", ["recital:300"]),
        ("See Recitals (12) and (13) of the AI Act.", ["recital:12", "recital:13"]),
        ("Si veda il considerando (12) dell'AI Act.", ["recital:12"]),
    ],
)
def test_english_forms(text, expected):
    found = _cited(text)
    assert [key for _, key, _, _ in found] == expected
    assert {act for act, _, _, _ in found} <= {GDPR, AI_ACT}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Consent is required by Article 6.1(a) GDPR.", (GDPR, "art:6", ("1",), ("a",))),
        ("Consent is required by Article 6.1 of the GDPR.", (GDPR, "art:6", ("1",), ())),
        ("Serve il consenso: art. 9.2 del GDPR.", (GDPR, "art:9", ("2",), ())),
        ("Si veda l'art. 4, n. 8), GDPR.", (GDPR, "art:4", (), ())),
    ],
)
def test_a_paragraph_after_a_full_stop_when_the_act_follows(text, expected):
    assert _cited(text) == [expected]


def test_a_number_with_a_full_stop_and_no_act_is_still_the_documents():
    text = "Il GDPR si applica. Il canone è regolato dall'art. 6.1 e dall'art. 7.2.3."
    assert _cited(text) == []


# ─── Acts by name ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "celex"),
    [
        ("Article 16(1) of the DSA applies.", "32022R2065"),
        ("Article 16 of the Digital Services Act applies.", "32022R2065"),
        ("L'art. 5 del DMA si applica.", "32022R1925"),
        ("Article 5 of the Digital Markets Act applies.", "32022R1925"),
        ("Article 4 of the Data Act applies.", "32023R2854"),
        ("Article 5 of the Data Governance Act applies.", "32022R0868"),
        ("L'art. 3 del regolamento MiCA si applica.", "32023R1114"),
        ("L'art. 25 del regolamento eIDAS si applica.", "32014R0910"),
        ("Article 29a(1) of the Accounting Directive applies.", "32013L0034"),
        ("L'art. 5 della direttiva ePrivacy si applica.", "32002L0058"),
        ("Article 57 of the Cybersecurity Act applies.", "32019R0881"),
    ],
)
def test_an_act_of_the_union_by_its_name(text, celex):
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == celex


def test_initials_that_mean_something_else():
    """In an Italian school DSA are the specific learning disorders (law 170/2010)."""
    text = (
        "Il piano per gli alunni con DSA segue la scuola. L'art. 5 della legge 170/2010 si applica."
    )
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == "IT:legge:2010:170"


# ─── Letters inserted in an English text ─────────────────────────────


def test_letters_inserted_after_another_one():
    """Article 5(1) of the AI Act in English: "(b)", "(ba)", "(bb)", "(c)", to "(h)"."""
    text = "1. The following AI practices shall be prohibited:\n" + "\n".join(
        f"({x}) the placing on the market;"
        for x in ("a", "b", "ba", "bb", "c", "d", "e", "f", "g", "h")
    )
    read = letters.official(text)
    assert read.letters == ("a", "b", "ba", "bb", "c", "d", "e", "f", "g", "h")
    assert read.has("f") and read.has("bb") and read.has("j") is False


def test_letters_that_go_on_after_z():
    text = "\n".join(f"{x}) punto" for x in [*"abcdefghilmnopqrstuvz", "aa", "bb", "cc"])
    assert letters.official(text).letters[-3:] == ("aa", "bb", "cc")
