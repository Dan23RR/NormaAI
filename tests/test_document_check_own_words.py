"""Words between quotation marks that are not of the law, and quotes that turn it round.

The review of 29 December 2026 found that the title of a procedure, next to the article it puts
into practice, was a false "Citazione non trovata", and that a "non" of the document, or one said
between two commas, hid a quote that says the opposite of the law.

The sentences of the law are those of 02016R0679-20160504, read on CELLAR on 28 December 2026.
"""

from __future__ import annotations

import pytest

from src.document_check.check import (
    ALTERED,
    NEGATION,
    NEGATION_ADDED,
    NOT_FOUND,
    VALID,
    VERIFIED,
    check_text,
)
from src.document_check.report import render_html
from tests.test_document_check_quotes_written import _Gdpr

NOTIFIES = (
    "notifica la violazione all'autorità di controllo competente a norma dell'articolo 55 senza "
    "ingiustificato ritardo"
)
NOT_REQUIRED = (
    "è richiesta la comunicazione all'interessato di cui al paragrafo 1 se è soddisfatta una delle "
    "seguenti condizioni"
)
DECIDED = "essere sottoposto a una decisione basata unicamente sul trattamento automatizzato"


def _check(text: str):
    return check_text(text, _Gdpr(), lang="IT", today="2026-12-29")


# ─── Not of the law ──────────────────────────────────────────────────

TITLE = "sembra il titolo di un documento, e non è nel testo ufficiale"
WORDS = "sembrano parole del documento, e non sono nel testo ufficiale"
AUTHORITY = "sembrano parole di un'autorità o di una sentenza, e non sono nel testo ufficiale"


@pytest.mark.parametrize(
    ("text", "why"),
    [
        (
            "La procedura «Registro delle violazioni dei dati aziendali» attua l'art. 33 GDPR.",
            TITLE,
        ),
        ("La policy «Gestione delle violazioni dei dati personali» attua l'art. 33 GDPR.", TITLE),
        (
            "La procedura «Notifica della violazione dei dati personali all'autorità» (art. 33 GDPR) "
            "è in vigore.",
            TITLE,
        ),
        (
            "Il documento, intitolato «Valutazione dei rischi per i dati dei dipendenti», segue "
            "l'art. 33 del GDPR.",
            TITLE,
        ),
        (
            "The policy “Personal Data Breach Handling and Escalation” implements Article 33 GDPR.",
            TITLE,
        ),
        (
            "In base all'art. 33 del GDPR il modulo chiede la data con queste parole: «Indicare il "
            "giorno e l'ora della scoperta».",
            WORDS,
        ),
        (
            "Ai sensi dell'art. 34 del GDPR il cliente ha scritto: «chiedo di sapere che cosa è "
            "successo ai miei dati».",
            WORDS,
        ),
        (
            "La clausola «il fornitore avvisa il cliente dopo dieci giorni» viola l'art. 33 GDPR.",
            WORDS,
        ),
        (
            "Il Garante ha scritto che «la segnalazione va fatta prima di partire con le indagini» "
            "commentando l'art. 33 GDPR.",
            AUTHORITY,
        ),
        (
            "Secondo la Cassazione «il danno alla reputazione va sempre provato per iscritto» "
            "(art. 33 GDPR).",
            AUTHORITY,
        ),
    ],
)
def test_words_that_are_not_of_the_law_are_listed_apart(text, why):
    check = _check(text)
    [found] = check.findings
    assert found.status is VALID and found.reference.quotes == []
    assert "non è stato giudicato" in found.messages[-1]
    [loose] = check.loose_quotes
    assert loose.why == why
    assert "1 passo tra virgolette non giudicato" in render_html(check)


@pytest.mark.parametrize(
    "text",
    [
        "L'art. 33 del GDPR prevede «la notifica della violazione entro novantasei ore».",
        "«Il titolare avvisa sempre tutti gli interessati con una raccomandata» (art. 33 GDPR).",
        "Il titolare manda «una lettera raccomandata firmata dal direttore» come chiede l'art. 33 GDPR.",
        "Il contratto deve dire che «il responsabile tiene i dati per dieci anni» (art. 33 GDPR).",
        "Il Garante ha ricordato che l'art. 33 del GDPR prevede «la notifica entro novantasei ore».",
        "Vale il registro: «Il titolare tiene un registro segreto degli incidenti» (art. 33 GDPR).",
        "La sezione «Il titolare avvisa la polizia entro un'ora dal fatto» (art. 33 GDPR).",
        "L'art. 33 del GDPR impone un registro «da mandare ogni settimana a un notaio di fiducia».",
        "L'art. 33 GDPR prevede che il registro contiene «il nome del notaio che lo ha firmato».",
    ],
)
def test_a_wrong_quote_of_the_law_stays_a_mistake(text):
    [found] = _check(text).findings
    assert found.status is NOT_FOUND


@pytest.mark.parametrize(
    "lead", ["Vale il registro: ", "La clausola ", "Il registro, all'art. 33, par. 1, dice: "]
)
def test_an_altered_quote_after_the_name_of_a_document_is_seen(lead):
    """After a colon, or when it begins as a sentence does, a quote is no title."""
    altered = f"«Il titolare del trattamento {NOTIFIES}»".replace("competente", "nazionale")
    found = _check(f"{lead}{altered} (art. 33, par. 1, GDPR).").findings
    assert ALTERED in [f.status for f in found]


def test_words_of_the_law_are_compared_also_after_the_name_of_a_document():
    """Only what is not in the official text is set aside."""
    right = f"La clausola «{NOTIFIES}» applica l'art. 33, par. 1, del GDPR."
    assert _check(right).findings[0].status is VERIFIED
    wrong = right.replace("senza ingiustificato ritardo", "con giustificato ritardo")
    assert _check(wrong).findings[0].status is ALTERED


# ─── What comes before the quote ─────────────────────────────────────


@pytest.mark.parametrize(
    "text",
    [
        f"L'art. 34, par. 3, del GDPR prevede, senza eccezioni, che «{NOT_REQUIRED}».",
        f"La regola non vale per le PMI e l'art. 34, par. 3, del GDPR prevede che «{NOT_REQUIRED}».",
        f"L'art. 22, par. 1, GDPR dà il diritto di «{DECIDED}».",
    ],
)
def test_a_negation_said_of_something_else_does_not_hide_the_one_of_the_law(text):
    assert _check(text).findings[0].status is NEGATION


@pytest.mark.parametrize(
    "text",
    [
        f"L'art. 34, par. 3, del GDPR dice che non «{NOT_REQUIRED}».",
        f"L'art. 22, par. 1, GDPR dà il diritto di opporsi a «{DECIDED}».",
        f"L'interessato ha il diritto di rifiutare di «{DECIDED}» (art. 22, par. 1, GDPR).",
    ],
)
def test_a_document_that_denies_in_its_own_words_is_fine(text):
    assert _check(text).findings[0].status is VERIFIED


@pytest.mark.parametrize(
    "text",
    [
        f"Il titolare non «{NOTIFIES}» (art. 33, par. 1, GDPR).",
        f"Il titolare non deve «{NOTIFIES}» (art. 33, par. 1, GDPR).",
        f"Nelle piccole imprese il titolare mai «{NOTIFIES}» (art. 33, par. 1, GDPR).",
    ],
)
def test_a_negation_of_the_document_that_the_law_does_not_have(text):
    [found] = _check(text).findings
    assert found.status is NEGATION_ADDED and found.status.group == "controllare"
    assert "che nel testo ufficiale non c'è" in found.messages[-1]


@pytest.mark.parametrize(
    "text",
    [
        f"Il titolare «{NOTIFIES}» (art. 33, par. 1, GDPR).",
        f"Se il titolare non «{NOTIFIES}» rischia una sanzione (art. 33, par. 1, GDPR).",
        f"Il titolare che non «{NOTIFIES}» rischia una sanzione (art. 33, par. 1, GDPR).",
        f"Il titolare non solo «{NOTIFIES}», ma avvisa il cliente (art. 33, par. 1, GDPR).",
        f"L'interessato «ha il diritto di non {DECIDED}» (art. 22, par. 1, GDPR).",
    ],
)
def test_a_negation_that_denies_nothing_is_fine(text):
    assert _check(text).findings[0].status is VERIFIED
