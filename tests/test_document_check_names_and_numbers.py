"""The name of an act next to the number of another, and names that are not of an act.

Found by the review of 29 December 2026: "AI Act (Regulation (EU) 2024/1698 of 13 June 2024)" was
fine because of the date, "GDPR (Regolamento (UE) 2018/1725)" was read as the other regulation,
and the article 5 of a "DSA (Data Sharing Agreement)" was looked for in the Digital Services Act.
"""

from __future__ import annotations

import pytest

from src.document_check.check import ACT_UNCLEAR, check_text
from src.document_check.extract import extract_references
from src.document_check.official import ArticleText, Version
from tests.documents_support import article

NAMES = {
    "32016R0679": ("Art. 5", "Art. 33", "Art. 49"),
    "32024R1689": ("Art. 26", "Art. 50"),
    "32022L2555": ("Art. 21",),
    "32022R2554": ("Art. 28",),
    "32022R2065": ("Art. 5", "Art. 34"),
    "32022L2557": ("Art. 13",),
    "32016L0680": ("Art. 33",),
}


class _Source:
    def versions(self, celex: str) -> list[Version]:
        return [Version(celex, None)]

    def articles(self, version: Version, lang: str) -> list[ArticleText]:
        return [article(label, f"{label}\n1. Testo.") for label in NAMES.get(version.celex, ())]


def _acts(text: str) -> list[str | None]:
    return [ref.act.key if ref.act else None for ref in extract_references(text)]


@pytest.mark.parametrize(
    "text",
    [
        "Article 26 of the AI Act (Regulation (EU) 2024/1698 of 13 June 2024) applies.",
        "Article 26 of the AI Act (Regulation (EU) 2024/1698 of the European Parliament and of the "
        "Council of 13 June 2024) applies.",
        "Si applica l'art. 26 dell'AI Act, regolamento (UE) 2024/1698, dal 2027.",
        "Si applica l'art. 33 del GDPR (Regolamento (UE) 2018/1725).",
        "Si applica l'art. 33 del GDPR, regolamento (UE) 2018/679, dal 2018.",
        "Si applica l'art. 21 della direttiva NIS2 (direttiva (UE) 2022/2557).",
        "Si applica l'art. 28 del DORA (Regolamento (UE) 2022/2065).",
        "Si applica l'art. 13 della direttiva CER (direttiva (UE) 2022/2555).",
        # The number right beside the name, with no bracket.
        "Si applica l'art. 21 della direttiva NIS2 (UE) 2022/2554.",
        "Si applica l'art. 33 del GDPR 2018/1725.",
        "Si applica l'art. 33 del regolamento generale sulla protezione dei dati (UE) 2018/1725.",
        "Article 21 of the NIS2 Directive (EU) 2022/2554 applies.",
    ],
)
def test_a_name_with_the_number_of_another_act_is_to_be_checked(text):
    [found] = check_text(text, _Source(), today="2026-12-29").findings
    assert found.status is ACT_UNCLEAR


@pytest.mark.parametrize(
    ("text", "act"),
    [
        ("Article 26 of the AI Act (Regulation (EU) 2024/1689 of 13 June 2024).", "32024R1689"),
        ("Si applica l'art. 33 del GDPR (Regolamento (UE) 2016/679).", "32016R0679"),
        ("Article 5 of the GDPR (Directive 95/46/EC until 2018) applies.", "32016R0679"),
        ("L'art. 5 del GDPR (che ha abrogato la direttiva 95/46/CE) vale dal 2018.", "32016R0679"),
        ("Si applica l'art. 13 della direttiva CER (direttiva (UE) 2022/2557).", "32022L2557"),
        ("Si applica l'art. 21 della direttiva NIS2 (UE) 2022/2555.", "32022L2555"),
        ("Article 21 of the NIS2 Directive (EU) 2022/2555 applies.", "32022L2555"),
        ("L'art. 5 del GDPR 2016/679 vale dal 2018.", "32016R0679"),
        ("Nel corso GDPR 2025/2026 si spiega l'art. 5 del GDPR.", "32016R0679"),
        # After a comma, the number of another act is the next of a list, when it is no slip.
        ("Contano l'art. 5 del GDPR, il regolamento (UE) 2022/2065, il resto.", "32016R0679"),
        (
            "Vale l'art. 28 del regolamento DORA, Regolamento (UE) 2022/2554, dal 2025.",
            "32022R2554",
        ),
    ],
)
def test_a_name_with_its_number_or_with_the_act_it_replaced(text, act):
    [found] = check_text(text, _Source(), today="2026-12-29").findings
    assert found.act is not None and found.act.key == act
    assert found.status.group == "a_posto"


@pytest.mark.parametrize(
    "text",
    [
        "L'art. 5 del DSA (Data Sharing Agreement) stabilisce i corrispettivi.",
        "Il Data Sharing Agreement (DSA) vale tra le parti. L'art. 5 del DSA fissa i prezzi.",
        "L'art. 5 del DMA (Direct Marketing Agreement) stabilisce i corrispettivi.",
        "L'accordo sui dati (DSA) è firmato oggi. L'art. 5 del DSA fissa il prezzo.",
    ],
)
def test_initials_that_the_document_spells_as_a_contract(text):
    assert "32022R2065" not in _acts(text) and "32022R1925" not in _acts(text)


@pytest.mark.parametrize(
    "text",
    [
        "L'art. 34 del DSA impone la valutazione dei rischi sistemici.",
        "L'art. 34 del Digital Services Act (DSA) impone la valutazione dei rischi sistemici.",
        "L'art. 34 del regolamento sui servizi digitali (DSA) impone la valutazione dei rischi.",
        "Il DSA (accordo politico del 23 aprile 2022) si applica. L'art. 34 del DSA vale dal 2023.",
        "Il contratto con le piattaforme (DSA) cita l'art. 34 del DSA.",
        "Il regolamento sull'accordo per i dati (DSA) è nuovo. L'art. 34 del DSA vale dal 2023.",
    ],
)
def test_the_digital_services_act_by_its_initials(text):
    assert _acts(text) == ["32022R2065"]


def test_the_rows_of_a_list_are_not_one_sentence():
    """Each row ends with its article: the next one is of the act of its own row."""
    rows = (
        "Trasferimenti di dati verso paesi terzi secondo il GDPR, base giuridica art. 49\n"
        "misure di sicurezza e gestione dei rischi secondo la direttiva NIS2, art. 21\n"
        "trasparenza dei sistemi di intelligenza artificiale, AI Act, art. 50"
    )
    assert _acts(rows) == ["32016R0679", "32022L2555", "32024R1689"]


def test_a_row_that_the_next_line_completes_is_a_sentence():
    """The act is named after the line ends: the row is not a whole one."""
    text = (
        "Come per le violazioni dei dati secondo il GDPR, per gli incidenti conta l'art. 21\n"
        "della direttiva NIS2, che elenca dieci misure minime di gestione del rischio."
    )
    assert _acts(text) == ["32022L2555"]


def test_a_quote_between_doubled_angle_brackets():
    [ref] = extract_references(
        "Il titolare agisce <<entro 48 ore dal momento della scoperta>> (art. 33, par. 1, GDPR)."
    )
    assert ref.quotes == ["entro 48 ore dal momento della scoperta"]
