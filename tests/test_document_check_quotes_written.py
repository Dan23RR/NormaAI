"""Quotes as documents write them, and the ones no official text was read for.

The same wrong quote ("entro 48 ore", where the GDPR says 72), written in fifteen ways: until
28 December 2026 the check saw it in four, and said "Riferimento valido" of the others. Now it
compares it, or it says that it did not. And a quote cut right after the "non" of the law is
word for word, and says the opposite.

The sentences of the law are those of 02016R0679-20160504, read on CELLAR on 28 December 2026.
"""

from __future__ import annotations

from io import BytesIO

import pytest
from pypdf import PdfReader

from src.document_check.check import (
    ALTERED,
    NEGATION,
    NEGATION_ADDED,
    VALID,
    VERIFIED,
    check_text,
)
from src.document_check.extract import Part, extract_references, loose_quotes
from src.document_check.official import ArticleText, Version
from src.document_check.pdf import render_pdf
from src.document_check.report import render_html, summary_lines
from src.reports.letterhead import Letterhead

ART_33 = (
    "Articolo 33\nNotifica di una violazione dei dati personali all'autorità di controllo\n"
    "1. In caso di violazione dei dati personali, il titolare del trattamento notifica la violazione "
    "all'autorità di controllo competente a norma dell'articolo 55 senza ingiustificato ritardo e, "
    "ove possibile, entro 72 ore dal momento in cui ne è venuto a conoscenza, a meno che sia "
    "improbabile che la violazione dei dati personali presenti un rischio per i diritti e le libertà "
    "delle persone fisiche. Qualora la notifica all'autorità di controllo non sia effettuata entro "
    "72 ore, è corredata dei motivi del ritardo.\n"
    "2. Il responsabile del trattamento informa il titolare del trattamento senza ingiustificato "
    "ritardo dopo essere venuto a conoscenza della violazione."
)
ART_34 = (
    "Articolo 34\nComunicazione di una violazione dei dati personali all'interessato\n"
    "1. Quando la violazione dei dati personali è suscettibile di presentare un rischio elevato per "
    "i diritti e le libertà delle persone fisiche, il titolare del trattamento comunica la "
    "violazione all'interessato senza ingiustificato ritardo.\n"
    "3. Non è richiesta la comunicazione all'interessato di cui al paragrafo 1 se è soddisfatta una "
    "delle seguenti condizioni:"
)
ART_22 = (
    "Articolo 22\nProcesso decisionale automatizzato relativo alle persone fisiche, compresa la "
    "profilazione\n"
    "1. L'interessato ha il diritto di non essere sottoposto a una decisione basata unicamente sul "
    "trattamento automatizzato, compresa la profilazione, che produca effetti giuridici che lo "
    "riguardano o che incida in modo analogo significativamente sulla sua persona."
)


class _Gdpr:
    """The three articles, in the only version there is."""

    def versions(self, celex: str) -> list[Version]:
        return [Version("02016R0679-20160504", "2016-05-04")]

    def articles(self, version: Version, lang: str) -> list[ArticleText]:
        return [
            ArticleText("art:22", "Art. 22", ART_22, ("1",)),
            ArticleText("art:33", "Art. 33", ART_33, ("1", "2")),
            ArticleText("art:34", "Art. 34", ART_34, ("1", "3")),
        ]


def _check(text: str):
    return check_text(text, _Gdpr(), lang="IT", today="2026-12-28")


RIGHT = "senza ingiustificato ritardo e, ove possibile, entro 72 ore dal momento in cui ne è venuto a conoscenza"
WRONG = RIGHT.replace("72", "48")
SAID = "A norma dell'articolo 33, paragrafo 1, del regolamento (UE) 2016/679"
BROKEN = WRONG.replace("possibile, entro", "possibile,\nentro")

COMPARED = {
    "guillemets": f"{SAID}, il titolare notifica la violazione «{WRONG}».",
    "curly": f"{SAID}, il titolare notifica la violazione “{WRONG}”.",
    "straight": f'{SAID}, il titolare notifica la violazione "{WRONG}".',
    "the reference after it, in brackets": (
        f"Il titolare notifica la violazione «{WRONG}» (articolo 33, paragrafo 1, del regolamento "
        "(UE) 2016/679)."
    ),
    "broken over two lines": f"{SAID}, il\ntitolare notifica la violazione «{BROKEN}».",
    "broken over two lines, straight marks": (
        f'{SAID}, il\ntitolare notifica la violazione "{BROKEN}".'
    ),
    "on the line after a colon": f"{SAID} il titolare notifica la violazione:\n«{WRONG}».",
    "after a colon and an empty line": f"{SAID} il titolare notifica la violazione:\n\n«{WRONG}».",
    "above its reference": (
        f"Il titolare notifica la violazione\n«{WRONG}»\n(articolo 33, paragrafo 1, del regolamento "
        "(UE) 2016/679)"
    ),
    "single": f"{SAID}, il titolare notifica la violazione ‘{WRONG}’.",
    "low": f"{SAID}, il titolare notifica la violazione „{WRONG}“.",
    "two apostrophes": f"{SAID}, il titolare notifica la violazione ''{WRONG}''.",
}
SAID_SO = {
    "in the paragraph after the one that cites": (
        f"{SAID} regola la notifica della violazione.\n«{WRONG}».",
        "nessun riferimento accanto",
    ),
    "too short": (f"{SAID}, il titolare notifica la violazione entro «48 ore».", "troppo breve"),
    "too short, in letters": (
        f"{SAID}, il titolare notifica «dopo quarantacinque giorni».",
        "troppo breve",
    ),
    "far from the reference": (
        f"{SAID} regola la notifica"
        + ", secondo le procedure interne adottate dalla società e aggiornate ogni anno" * 5
        + f", «{WRONG}».",
        "lontana dal riferimento",
    ),
}


@pytest.mark.parametrize("text", COMPARED.values(), ids=COMPARED)
def test_a_wrong_quote_is_compared_however_it_is_written(text):
    [found] = _check(text).findings
    assert found.status is ALTERED
    assert not _check(text).loose_quotes


@pytest.mark.parametrize("text", COMPARED.values(), ids=COMPARED)
def test_a_right_quote_is_verified_however_it_is_written(text):
    [found] = _check(text.replace("48", "72")).findings
    assert found.status is VERIFIED


@pytest.mark.parametrize(("text", "why"), SAID_SO.values(), ids=SAID_SO)
def test_a_quote_that_is_not_compared_is_said_so(text, why):
    check = _check(text)
    assert [f.status for f in check.findings] == [VALID]
    [loose] = check.loose_quotes
    assert loose.why == why


def test_the_report_the_pdf_and_the_terminal_say_it():
    text, _ = SAID_SO["too short"]
    check = _check(text)
    html = render_html(check, "nota.norma-lock.json")
    assert "1 passo tra virgolette non giudicato: il motivo è nel rapporto." in html
    assert "Riga 1 (troppo breve): «48 ore»" in html
    assert summary_lines(check)[-1].startswith("1 passo tra virgolette non giudicato")
    whole = _check(COMPARED["guillemets"])
    assert "non giudicat" not in render_html(whole, "nota.norma-lock.json").lower()
    assert "non giudicat" not in "\n".join(summary_lines(whole))


def test_a_longer_quote_than_the_check_compares_is_said_so():
    long = " ".join(["il titolare del trattamento notifica la violazione"] * 40)
    [loose] = _check(f"{SAID}: «{long}».").loose_quotes
    assert loose.why == "più di 1500 caratteri"


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(f"{SAID} si applica al «Fornitore».", id="a name"),
        pytest.param(f"{SAID} vale per «i dati del cliente».", id="a few words with no number"),
        pytest.param(
            "Nella riunione si è detto «consegniamo tutto entro 48 ore, senza proroghe».",
            id="no reference",
        ),
    ],
)
def test_what_is_no_quote_of_a_law_is_not_listed(text):
    assert _check(text).loose_quotes == []


def test_the_place_of_a_quote_in_a_note_is_the_note():
    text = f"{SAID} si applica.\n\nEntro «48 ore» (art. 33 GDPR)."
    [loose] = loose_quotes(text, extract_references(text), [Part(3, 3, "nota 3")])
    assert loose.part is not None and loose.part.label == "nota 3"


# ─── Lines broken at a fixed width ───────────────────────────────────

MAIL = (
    "Gentile dottoressa,\n"
    "\n"
    "come ci siamo detti al telefono, il termine per la notifica al Garante\n"
    "corre dal momento in cui il titolare ne viene a conoscenza, come dice\n"
    "l'art. 33 del\n"
    "GDPR, e non da quando il fornitore ha finito le sue verifiche interne.\n"
)


def test_the_line_of_a_reference_is_the_one_of_the_document():
    text = MAIL.replace("l'art. 33 del\nGDPR, e non", "l'art. 33 del GDPR, e non")
    [ref] = extract_references(text)
    assert ref.line == 5
    assert ref.act is not None and ref.act.key == "32016R0679"


def test_the_lines_of_a_list_are_not_joined():
    """Paragraphs of different lengths, no full stop at the end: a list of Word."""
    text = (
        "Il fornitore si impegna a rispettare le regole seguenti:\n"
        "comunicare al titolare le violazioni, come chiede l'art. 33\n"
        "conservare i dati per il tempo necessario, e non oltre, come dice la nostra procedura "
        "interna\n"
        "rispettare l'art. 22 del GDPR"
    )
    first, second = extract_references(text)
    assert first.line == 2 and second.line == 4
    assert first.act_inferred and not second.act_inferred


# ─── A quote cut after a "non" ───────────────────────────────────────


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(
            "Per l'articolo 34, paragrafo 3, del regolamento (UE) 2016/679 «è richiesta la "
            "comunicazione all'interessato di cui al paragrafo 1».",
            id="the first word of the sentence",
        ),
        pytest.param(
            "L'interessato ha il diritto di «essere sottoposto a una decisione basata unicamente "
            "sul trattamento automatizzato» (art. 22 del GDPR).",
            id="in the middle",
        ),
        pytest.param(
            "«L'interessato ha il diritto di [...] essere sottoposto a una decisione basata "
            "unicamente sul trattamento automatizzato» (art. 22 del GDPR).",
            id="under the mark of an omission",
        ),
    ],
)
def test_a_quote_cut_after_a_negation_is_not_in_order(text):
    [found] = _check(text).findings
    assert found.status is NEGATION and found.status.group == "controllare"
    assert "«Non»" in found.messages[-1] or "«non»" in found.messages[-1]


# Article 33(1) of the English text, read on CELLAR on 29 December 2026 (shortened).
ART_33_EN = (
    "Article 33\nNotification of a personal data breach to the supervisory authority\n"
    "1. In the case of a personal data breach, the controller shall without undue delay and, where "
    "feasible, not later than 72 hours after having become aware of it, notify the personal data "
    "breach to the supervisory authority competent in accordance with Article 55."
)


@pytest.mark.parametrize(
    ("text", "status"),
    [
        (
            "L'art. 33 del GDPR vuole la notifica “72 hours after having become aware of it”.",
            NEGATION,
        ),
        (
            "L'art. 33 del GDPR vuole la notifica “not later than 72 hours after having become aware "
            "of it”.",
            VERIFIED,
        ),
        (
            "Il titolare non deve “notify the personal data breach to the supervisory authority” "
            "(art. 33 GDPR).",
            NEGATION_ADDED,
        ),
    ],
)
def test_a_negation_is_looked_for_in_the_language_of_the_quote(text, status):
    """A quote in English in an Italian document: the "not" was looked for in the Italian text."""

    class _Both(_Gdpr):
        def articles(self, version: Version, lang: str) -> list[ArticleText]:
            if lang == "EN":
                return [ArticleText("art:33", "Art. 33", ART_33_EN, ("1",))]
            return super().articles(version, lang)

    [found] = check_text(text, _Both(), lang="IT", today="2026-12-29").findings
    assert found.status is status


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(
            "Per l'articolo 34, paragrafo 3, del GDPR non «è richiesta la comunicazione "
            "all'interessato di cui al paragrafo 1».",
            id="said by the document before the quote",
        ),
        pytest.param(
            "L'art. 22 del GDPR vieta di «essere sottoposto a una decisione basata unicamente sul "
            "trattamento automatizzato».",
            id="said with a verb",
        ),
        pytest.param(
            "L'art. 34, par. 3, GDPR: «Non è richiesta la comunicazione all'interessato di cui al "
            "paragrafo 1».",
            id="in the quote",
        ),
        pytest.param(
            "«L'interessato ha il diritto di non essere sottoposto a una decisione [...] che "
            "produca effetti giuridici che lo riguardano» (art. 22 del GDPR).",
            id="in the quote, before an omission",
        ),
        pytest.param(
            "L'art. 33, par. 1, GDPR dice che la notifica «è corredata dei motivi del ritardo».",
            id="a negation of another sentence",
        ),
    ],
)
def test_a_quote_that_keeps_its_negation_is_verified(text):
    [found] = _check(text).findings
    assert found.status is VERIFIED


def test_the_pdf_lists_the_quotes_not_compared():
    data = render_pdf(_check(SAID_SO["too short"][0]), Letterhead(name="Studio Rossi"))
    words = " ".join(" ".join(p.extract_text() for p in PdfReader(BytesIO(data)).pages).split())
    assert "Passi tra virgolette non giudicati" in words
    assert "Riga 1 (troppo breve): «48 ore»" in words
