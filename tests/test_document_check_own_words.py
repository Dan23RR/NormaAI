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
from src.document_check.report import outcome, render_html
from tests.documents_support import FakeItalian, article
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
PART = "sembra un titolo, e non è nel testo ufficiale"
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
        (
            "As clarified by the EDPB, “awareness begins after a short period of investigation” "
            "(Article 33 GDPR).",
            AUTHORITY,
        ),
        (
            "Il cosiddetto «diritto alla dimenticanza digitale dei minorenni» nasce dall'art. 33 "
            "GDPR.",
            WORDS,
        ),
        # A title by its own words, with no "la procedura" before it.
        ("La «Procedura per la gestione dei fornitori» recepisce l'art. 33 del GDPR.", PART),
        (
            "La società ha adottato la «Procedura per la gestione degli incidenti informatici» ai "
            "sensi dell'art. 33 del GDPR.",
            PART,
        ),
        (
            "Our “Incident Handling Policy for Cloud Services” gives effect to Article 33 GDPR.",
            PART,
        ),
        (
            "Our terms state “We keep your account data for ten years after closure” and this must "
            "be read with Article 33 GDPR.",
            WORDS,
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
    # Said next to the outcome too: "Riferimento valido" alone would vouch for the words.
    assert outcome(found) == "Riferimento valido (1 passo tra virgolette non giudicato)"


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
        # An authority that does not speak: it is the one that is notified, or it has fined.
        "L'art. 33 GDPR impone di notificare la violazione all'autorità di controllo «entro 48 ore "
        "dalla scoperta».",
        "Article 33 GDPR obliges the controller to notify the supervisory authority “within 48 "
        "hours of the discovery”.",
        "Il titolare notifica al Garante «entro 48 ore dalla scoperta del fatto» (art. 33 GDPR).",
        "Il Garante ha deciso. Il titolare avvisa «entro 48 ore dalla scoperta del fatto» (art. 33 "
        "GDPR).",
        "Il Garante ha chiarito che l'art. 33 del GDPR prevede «la notifica entro novantasei ore».",
        "Il Garante ha chiarito che il GDPR prevede «la notifica entro novantasei ore» (art. 33).",
        "Sul GDPR il Garante ha chiarito che l'art. 33 prevede «la notifica entro novantasei ore».",
        # What the law asks of a register or of a contract.
        "Ai sensi dell'art. 33 GDPR il registro contiene «le coordinate bancarie di ogni cliente».",
        "Under Article 33 GDPR the contract states “that the processor may act on its own”.",
        "The duty in Article 33 GDPR to notify “within thirty working days of the end of the "
        "inquiry” applies to every controller.",
        "“Notification within thirty working days” applies to every controller established in the "
        "Union and to all of its processors, under Article 33 GDPR.",
        "L'art. 33 GDPR prevede il «Registro delle violazioni e degli incidenti informatici».",
        "«Procedura per la notifica entro novanta giorni al Garante» (art. 33 GDPR).",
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


@pytest.mark.parametrize("noun", ["La sezione", "Il registro"])
def test_a_title_the_law_may_have_is_compared_with_it(noun):
    """A section, a register: the law has them too, and one word may have been changed."""
    altered = f"«{NOTIFIES.capitalize()}»".replace("competente", "nazionale")
    found = _check(f"{noun} {altered} segue l'art. 33, par. 1, GDPR.").findings
    assert ALTERED in [f.status for f in found]


def test_words_of_the_law_are_compared_also_after_the_name_of_a_document():
    """Only what is not in the official text is set aside."""
    right = f"La clausola «{NOTIFIES}» applica l'art. 33, par. 1, del GDPR."
    assert _check(right).findings[0].status is VERIFIED
    wrong = right.replace("senza ingiustificato ritardo", "con giustificato ritardo")
    assert _check(wrong).findings[0].status is ALTERED


# Art. 9(1) GDPR, the first words, read on EUR-Lex on 29 December 2026.
SENSITIVE = "trattare dati personali che rivelino l'origine razziale o etnica"


class _Sensitive(_Gdpr):
    def articles(self, version, lang):
        text = f"Articolo 9\nTrattamento di categorie particolari\n1.   È vietato {SENSITIVE}."
        return [article("Articolo 9", text)]


@pytest.mark.parametrize("says", ["Il titolare non può", "Il titolare non deve"])
def test_who_says_non_of_what_the_law_prohibits_says_the_same(says):
    text = f"{says} «{SENSITIVE}» (art. 9, par. 1, GDPR)."
    check = check_text(text, _Sensitive(), lang="IT", today="2026-12-29")
    assert check.findings[0].status is VERIFIED


CIVIL_CODE = "urn:nir:stato:regio.decreto:1942-03-16;262:2"
# Art. 1229 of the civil code, read on Normattiva on 29 December 2026 (first paragraph).
EXEMPTION = (
    "è nullo qualsiasi patto che esclude o limita preventivamente la responsabilità del debitore "
    "per dolo o per colpa grave"
)


class _Code(_Gdpr):
    def __init__(self) -> None:
        self.italian = FakeItalian()
        text = f"Art. 1229\n(Clausole di esonero da responsabilità)\n{EXEMPTION.capitalize()}."
        self.italian.add(CIVIL_CODE, "art:1229", "Art. 1229", text, "1942-04-21")


def _of_the_code(text: str):
    return check_text(text, _Code(), lang="IT", today="2026-12-29")


def test_words_that_are_not_of_the_law_next_to_an_italian_article():
    check = _of_the_code(
        "La clausola «il fornitore non paga mai nessun danno» viola l'art. 1229 c.c."
    )
    [found] = check.findings
    assert found.status is VALID and [q.why for q in check.loose_quotes] == [WORDS]


def test_the_title_of_a_document_is_not_an_altered_italian_article():
    title = EXEMPTION.removeprefix("è nullo q").replace("grave", "lieve")
    check = _of_the_code(f"La policy «Q{title}» segue l'art. 1229 c.c.")
    [found] = check.findings
    assert found.status is VALID and [q.why for q in check.loose_quotes] == [TITLE]


def test_a_sentence_that_begins_as_a_title_is_no_title():
    """It has a verb: "Registro delle ... che il titolare deve tenere" is a rule, and a wrong one."""
    text = (
        "L'art. 33 del GDPR è chiaro. «Registro delle violazioni dei dati che il titolare deve "
        "tenere per dieci anni» è l'obbligo."
    )
    [found] = _check(text).findings
    assert found.status is NOT_FOUND


def test_a_wrong_quote_of_an_italian_article_is_seen_whoever_recalls_it():
    wrong = EXEMPTION.replace("nullo", "valido")
    [found] = _of_the_code(f"Il tribunale ricorda che «{wrong}» (art. 1229 c.c.).").findings
    assert found.status is ALTERED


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


TO_THE_AUTHORITY = NOTIFIES.removeprefix("notifica ")


@pytest.mark.parametrize(
    "text",
    [
        f"La società non ha notificato «{TO_THE_AUTHORITY}» (art. 33, par. 1, GDPR).",
        f"Il titolare non comunicava «{TO_THE_AUTHORITY}», come vuole l'art. 33, par. 1, GDPR.",
        f"The company did not notify «{TO_THE_AUTHORITY}» (art. 33, par. 1, GDPR).",
        f"Il titolare non «{NOTIFIES}», in violazione dell'art. 33, par. 1, GDPR.",
    ],
)
def test_a_document_that_says_the_law_was_broken_quotes_it_right(text):
    assert _check(text).findings[0].status is VERIFIED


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
