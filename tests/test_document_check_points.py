"""Points, commi and letters written in the short ways of the offices.

The review of 29 December 2026 found references that came out as fine because a part of them
was not read, or not looked at: "art. 4, punto 27" (the definitions of the GDPR are 26),
"comma 1180" read as comma 118, "c. 99", "§ 9", "lett. h GDPR", "Art. 44ff".
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from src.document_check.check import MISSING, VALID, Finding, build_lock, check_text
from src.document_check.extract import extract_references
from src.document_check.official import ArticleText, Version
from src.document_check.report import outcome
from src.document_check.serialize import check_from_json, findings_to_json
from tests.documents_support import FakeItalian, article
from tests.test_document_check_letters import GDPR_6_EN, GDPR_6_IT

# Invented wording, as many definitions as the GDPR has.
DEFINITIONS = (
    "Articolo 4\nDefinizioni\nAi fini del presente regolamento s'intende per:\n"
    + "\n".join(f"{n}) «termine {n}»: la definizione numero {n};" for n in range(1, 27))
)
PRINCIPLES = "Articolo 5\nPrincipi\n1. I dati personali sono:\na) trattati in modo lecito.\n2. Il titolare risponde."
TRANSFERS = "Articolo 44\nPrincipio generale per il trasferimento\nQualunque trasferimento di dati è ammesso."
# Art. 113 of the AI Act: three paragraphs without a number (shortened).
APPLICATION = (
    "Articolo 113\nEntrata in vigore e applicazione\nIl presente regolamento entra in vigore.\n"
    "Si applica a decorrere dal 2 agosto 2026.\nTuttavia:\na) i capi I e II si applicano prima."
)
# Art. 640 of the criminal code, read on Normattiva on 29 December 2026 (shortened).
FRAUD = """Art. 640
(Truffa)
Chiunque, con artifizi o raggiri, inducendo taluno in errore, procura a sè o ad altri un ingiusto profitto con altrui danno, è punito con la reclusione da sei mesi a tre anni.
La pena è della reclusione da uno a cinque anni e della multa da lire tremila a quindicimila:
1° se il fatto è commesso a danno dello Stato o di un altro ente pubblico o dell'Unione europea;
2° se il fatto è commesso ingenerando nella persona offesa il timore di un pericolo immaginario;
2-bis) NUMERO ABROGATO DAL D.L. 11 APRILE 2025, N. 48.
2-ter) se il fatto è commesso a distanza attraverso strumenti informatici o telematici.
Il delitto è punibile a querela della persona offesa."""  # noqa: E501
# Invented wording, with the numbers of a budget law.
BUDGET = "Art. 1\n" + "\n".join(f"{n}. Il comma numero {n}." for n in range(1, 1365))
NIS2_IT = "Art. 24\nObblighi in materia di misure\n1. I soggetti adottano misure.\n2. Le misure comprendono:\na) politiche."

GDPR, AI_ACT, BUDGET_LAW = "32016R0679", "32024R1689", "urn:nir:stato:legge:2006;296"


class _Source:
    def __init__(self) -> None:
        self.italian = FakeItalian()
        code = "urn:nir:stato:regio.decreto:1930-10-19;1398:1"
        self.italian.add(code, "art:640", "Art. 640", FRAUD, "2025-06-10")
        self.italian.add(BUDGET_LAW, "art:1", "Art. 1", BUDGET, "2007-01-01")
        # As Normattiva gives them: the commi of the code have no number, and those of a
        # budget law are more than a thousand.
        self._set(code, "art:640", commi=("1", "2", "3"), numbered=False)
        self._set(BUDGET_LAW, "art:1", commi=tuple(str(n) for n in range(1, 1365)))
        decree = "urn:nir:stato:decreto.legislativo:2024;138"
        self.italian.add(decree, "art:24", "Art. 24", NIS2_IT, "2024-10-16")

    def _set(self, urn: str, key: str, **fields: Any) -> None:
        wordings = self.italian.wordings
        wordings[(urn, key)] = [replace(w, **fields) for w in wordings[(urn, key)]]

    def versions(self, celex: str) -> list[Version]:
        return [Version(f"0{celex[1:]}-20260727", "2026-07-27")]

    def articles(self, version: Version, lang: str) -> list[ArticleText]:
        if version.celex[1:10] == AI_ACT[1:]:
            return [article("Art. 113", APPLICATION)]
        six = GDPR_6_IT if lang == "IT" else GDPR_6_EN
        return [
            article("Art. 4", DEFINITIONS),
            article("Art. 5", PRINCIPLES),
            article("Art. 6", six),
            article("Art. 44", TRANSFERS),
        ]


def _one(text: str, lang: str = "IT") -> Finding:
    findings = check_text(text, _Source(), lang=lang, today="2026-12-29").findings
    assert len(findings) == 1, [f.reference.raw for f in findings]
    return findings[0]


# ─── Points ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "text",
    [
        "La definizione è all'art. 4, punto 27, del GDPR.",
        "La definizione è all'art. 4, n. 27, GDPR.",
        "La definizione è all'art. 4, par. 1, n. 27), GDPR.",
        "La definizione è al punto 27 dell'articolo 4 del GDPR.",
        "Si applica l'art. 640, secondo comma, n. 9, c.p.",
    ],
)
def test_a_point_past_the_end_of_the_list_does_not_exist(text):
    found = _one(text)
    assert found.status is MISSING
    assert "arriva al punto" in " ".join(found.messages)


@pytest.mark.parametrize(
    "text",
    [
        "La definizione è all'art. 4, punto 26, del GDPR.",
        "La definizione è all'art. 4, n. 7, GDPR.",
        "Si applica l'art. 640, secondo comma, n. 1, c.p.",
        "Si applica l'art. 640, secondo comma, n. 2-ter), c.p.",
    ],
)
def test_a_point_of_the_list_is_fine(text):
    found = _one(text)
    assert found.status is VALID and outcome(found) == "Riferimento valido"


def test_a_point_repealed_is_said():
    found = _one("Si applica l'art. 640, secondo comma, n. 2-bis, c.p.")
    assert found.status is MISSING
    assert "Il punto 2-bis dell'art. 640 risulta abrogato" in " ".join(found.messages)


def test_a_point_that_cannot_be_checked_is_said_next_to_the_outcome():
    """Article 5 has no list of points: "Riferimento valido" alone would vouch for point 9."""
    found = _one("Vale l'art. 5, punto 9, del GDPR.")
    assert found.status is VALID
    assert outcome(found) == "Riferimento valido (punto 9 non controllato)"


def test_a_stored_check_keeps_the_note():
    check = check_text("Vale l'art. 5, punto 9, del GDPR.", _Source(), today="2026-12-29")
    stored = findings_to_json(check, build_lock(check))
    again = check_from_json(
        stored, document="nota.txt", checked_on="2026-12-29", document_date=None, lang="IT"
    )
    assert [outcome(f) for f in again.findings] == [outcome(f) for f in check.findings]


# ─── Commi and paragraphs ────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "status"),
    [
        ("Vale l'art. 1, comma 1180, della legge 27 dicembre 2006, n. 296.", VALID),
        ("Vale il comma 1180 dell'art. 1 della legge 27 dicembre 2006, n. 296.", VALID),
        ("Vale l'art. 1, comma 1999, della legge 27 dicembre 2006, n. 296.", MISSING),
        ("Si applica l'art. 24, c. 2, del D.Lgs. 138/2024.", VALID),
        ("Si applica l'art. 24, c. 99, del D.Lgs. 138/2024.", MISSING),
        ("Si applica l'art. 24, cc. 1 e 99, del D.Lgs. 138/2024.", MISSING),
        ("Si applica l'art. 6 § 1 GDPR.", VALID),
        ("Si applica l'art. 6 § 9 GDPR.", MISSING),
        ("Vale l'art. 113, comma 9, dell'AI Act.", MISSING),
    ],
)
def test_the_number_of_a_paragraph_is_read_whole(text, status):
    assert _one(text).status is status


def test_a_second_paragraph_after_a_letter_is_read_too():
    text = "Si applica l'art. 6, par. 1, lett. a), e par. 9, del GDPR."
    found = check_text(text, _Source(), lang="IT", today="2026-12-29").findings
    assert [f.status for f in found] == [VALID, MISSING]


def test_the_year_of_an_act_is_no_paragraph():
    """ "par. 1, 2016/679": the 2016 is not one more paragraph."""
    found = _one("Vale l'art. 5, par. 1, regolamento 2016/679.")
    assert found.status is VALID and found.provision and found.provision.paragraphs == ("1",)


def test_a_paragraph_without_number_past_the_last_one_is_not_said_to_exist():
    found = _one("Vale l'art. 113, comma 9, dell'AI Act.")
    assert not any("comma 9 esiste" in message for message in found.messages)


# ─── Letters ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "lang", "status"),
    [
        ("La base giuridica è l'art. 6, par. 1, lett. f GDPR.", "IT", VALID),
        ("La base giuridica è l'art. 6, par. 1, lett. h GDPR.", "IT", MISSING),
        ("The legal basis is Art. 6(1) lit. f GDPR.", "EN", VALID),
        ("The legal basis is Art. 6(1) lit. h GDPR.", "EN", MISSING),
    ],
)
def test_a_letter_without_its_bracket_before_the_name_of_the_act(text, lang, status):
    assert _one(text, lang).status is status


@pytest.mark.parametrize("written", ["Art. 44ff GDPR", "Art. 44ff. GDPR", "Art. 44 ff. GDPR"])
def test_an_article_and_the_following_ones(written):
    found = _one(f"Transfers are governed by {written}.", "EN")
    assert found.status is VALID and found.provision and found.provision.key == "art:44"


@pytest.mark.parametrize(
    "written",
    ["Articles 44ff and 6 of the GDPR", "Artt. 44 ss. e 6 del GDPR", "Artt. 44 e segg., 6 GDPR"],
)
def test_the_list_goes_on_after_the_following_ones(written):
    [ref] = extract_references(f"Si vedano: {written}.")
    assert [provision.key for provision in ref.provisions] == ["art:44", "art:6"]
