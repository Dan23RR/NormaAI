"""Tests for repealed commi in the document check (src/document_check/normattiva.py, check.py).

Normattiva keeps a repealed comma in the text in force: its number stays, with a
note in place of its words ("8. COMMA ABROGATO DAL D. LGS. 3 AGOSTO 2009, N.
106"). The check read such a comma as a comma in force and called the reference
valid: in the customer test of 15 December 2026, art. 41, comma 8, of d.lgs.
81/2008 and art. 6, comma 2-ter, of d.lgs. 231/2001.

Offline. The texts are answers of the Normattiva open data API recorded whole on
15 December 2026 (tests/fixtures/normattiva: each file names the URN asked): art.
6 of d.lgs. 231/2001 in force and as in force from 30 March to 14 July 2023, art.
41 of d.lgs. 81/2008 in force and in its four wordings before (the last one with
the words of comma 8 ended on 19 August 2009), art. 6 of decree-law 11/2009 in
force and as first in force (its commi 3 to 6 were left out by the converting
law), art. 28 of the Statuto dei lavoratori in force and as in force from 29 June
1990 to 25 April 2000 (its commi have no numbers; commi 6 and 7 still had their
words). The other notes in
``TestTheNote`` are lines of answers in the check's cache, named where they are
used. Art. 18 of the Statuto, an answer recorded before, stands in for a wording
with fewer commi without numbers.
"""

from __future__ import annotations

import io
from typing import TYPE_CHECKING, Any

import pytest
from pypdf import PdfReader

from src.document_check.check import (
    MISSING,
    OUTDATED,
    VALID,
    VERIFIED,
    _all_in_words,
    _in_cited_commi,
    build_lock,
    check_text,
)
from src.document_check.extract import Act, Provision
from src.document_check.normattiva import (
    NormattivaTextSource,
    comma_repeal_note,
    parse_article_html,
)
from src.document_check.pdf import render_pdf
from src.document_check.report import render_html
from src.document_check.serialize import findings_to_json
from src.document_check.sources import OfficialSources
from src.reports.letterhead import Letterhead
from tests.test_document_check_normattiva import TODAY, NoEuSource, RecordedApi, _fixture, _html

if TYPE_CHECKING:
    from pathlib import Path

SAFETY = "urn:nir:stato:decreto.legislativo:2008;81"
# The sentence of the customer test (D05): comma 2-ter was repealed from 15 July 2023.
WHISTLEBLOWING = (
    "Ai sensi dell'art. 6, comma 2-ter, del D.Lgs. 231/2001, l'adozione di misure "
    "discriminatorie nei confronti dei segnalanti può essere denunciata all'Ispettorato "
    "nazionale del lavoro."
)
REPEALED_2TER = (
    "Il comma 2-ter dell'art. 6 risulta abrogato dal 15/07/2023. Normattiva riporta: «COMMA "
    "ABROGATO DAL D.LGS. 10 MARZO 2023, N. 24»."
)


@pytest.fixture
def source(tmp_path: Path) -> OfficialSources:
    return OfficialSources(NoEuSource(), NormattivaTextSource(tmp_path, RecordedApi()))  # type: ignore[arg-type]


def _one(text: str, source: OfficialSources, **kwargs: Any):
    check = check_text(text, source, today=TODAY, **kwargs)
    assert len(check.findings) == 1, [f.reference.raw for f in check.findings]
    return check.findings[0]


def _notes(name: str) -> dict[str, str]:
    """The commi of a recorded answer that hold only the note of their repeal."""
    texts = parse_article_html(_html(name)).comma_texts
    notes = {comma: comma_repeal_note(text) for comma, text in texts.items()}
    return {comma: note for comma, note in notes.items() if note}


# ─── Reading the note ────────────────────────────────────────────────


class TestTheNote:
    @pytest.mark.parametrize(
        ("text", "note"),
        [
            (
                "8. COMMA ABROGATO DAL D. LGS. 3 AGOSTO 2009, N. 106.",
                "COMMA ABROGATO DAL D. LGS. 3 AGOSTO 2009, N. 106",
            ),
            (
                "2-ter. COMMA ABROGATO DAL D.LGS. 10 MARZO 2023, N. 24.",
                "COMMA ABROGATO DAL D.LGS. 10 MARZO 2023, N. 24",
            ),
            # A comma of a decree-law that the converting law left out.
            (
                "3. COMMA SOPPRESSO DALLA L. 23 APRILE 2009, N. 38.",
                "COMMA SOPPRESSO DALLA L. 23 APRILE 2009, N. 38",
            ),
            # Commi without numbers (art. 28 of the Statuto dei lavoratori).
            (
                "COMMA ABROGATO DALLA L. 11 APRILE 2000, N. 83.",
                "COMMA ABROGATO DALLA L. 11 APRILE 2000, N. 83",
            ),
            # A repeal confirmed by a later act: art. 1 of law 244/2007 as in force from
            # 1 January 2027, and art. 1 of the Codice civile, in the check's cache.
            (
                "96. IL DLGS. 19 GIUGNO 2026, N. 117 HA CONFERMATO L'ABROGAZIONE DEL PRESENTE "
                "COMMA.",
                "IL DLGS. 19 GIUGNO 2026, N. 117 HA CONFERMATO L'ABROGAZIONE DEL PRESENTE COMMA",
            ),
            (
                "IL D.LGS. LUOGOTENENZIALE 14 SETTEMBRE 1944, N. 287 HA CONFERMATO L'ABROGAZIONE "
                "DEL PRESENTE COMMA.",
                "IL D.LGS. LUOGOTENENZIALE 14 SETTEMBRE 1944, N. 287 HA CONFERMATO L'ABROGAZIONE "
                "DEL PRESENTE COMMA",
            ),
        ],
    )
    def test_a_comma_that_holds_only_the_note(self, text, note):
        assert comma_repeal_note(text) == note

    @pytest.mark.parametrize(
        "text",
        [
            "7. Per la tutela della sicurezza urbana, i comuni possono\nutilizzare sistemi di "
            "videosorveglianza in luoghi pubblici o aperti al pubblico.",
            # Capitals that are no note: the title of the Codice penale, which the
            # answer for its art. 1 gives as a line of the article (in the check's cache).
            "CODICE PENALE",
            "",
        ],
    )
    def test_a_comma_in_force(self, text):
        assert comma_repeal_note(text) is None

    def test_the_commi_of_recorded_answers(self):
        assert _notes("dlgs-81-2008_art41.json") == {
            "8": "COMMA ABROGATO DAL D. LGS. 3 AGOSTO 2009, N. 106"
        }
        # A letter left out among words of law does not empty its comma.
        comma_3 = parse_article_html(_html("dlgs-81-2008_art41.json")).comma_texts["3"]
        assert "a) LETTERA SOPPRESSA DAL D. LGS. 3 AGOSTO 2009, N. 106;" in comma_3
        assert _notes("dlgs-231-2001_art6.json") == {
            "2ter": "COMMA ABROGATO DAL D.LGS. 10 MARZO 2023, N. 24",
            "2quater": "COMMA ABROGATO DAL D.LGS. 10 MARZO 2023, N. 24",
        }
        assert _notes("dlgs-231-2001_art6_2023-03-30.json") == {}
        assert _notes("dl-11-2009_art6.json") == {
            comma: "COMMA SOPPRESSO DALLA L. 23 APRILE 2009, N. 38" for comma in "3456"
        }
        assert _notes("dl-11-2009_art6_2009-02-25.json") == {}
        assert _notes("legge-300-1970_art28.json") == {
            "6": "COMMA ABROGATO DALLA L. 11 APRILE 2000, N. 83",
            "7": "COMMA ABROGATO DALLA L. 11 APRILE 2000, N. 83",
        }
        # A period left out inside a comma ("PERIODO SOPPRESSO DAL ...") leaves it in force.
        assert "PERIODO SOPPRESSO" in _html("dlgs-196-2003_art2ter_2021-12-08.json")
        assert _notes("dlgs-196-2003_art2ter_2021-12-08.json") == {}

    def test_an_article_says_which_of_its_commi_are_repealed(self, tmp_path):
        italian = NormattivaTextSource(tmp_path, RecordedApi())  # type: ignore[arg-type]
        article = italian.article(SAFETY, "art:41", TODAY)
        assert article.repealed_commi == {"8": "COMMA ABROGATO DAL D. LGS. 3 AGOSTO 2009, N. 106"}
        assert "8" in article.commi  # still numbered in the text, as Normattiva gives it


# ─── The check ───────────────────────────────────────────────────────


class TestRepealedCommi:
    def test_repealed_comma_is_to_be_corrected(self, source):
        # The reference of the customer test (D01): the rule is now in comma 6-bis.
        f = _one(
            "Il giudizio di idoneità è comunicato per iscritto al lavoratore e al datore di "
            "lavoro, come previsto dall'art. 41, comma 8, del D.Lgs. 81/2008.",
            source,
        )
        assert f.status is MISSING and f.status.group == "correggere"
        assert f.messages[0] == (
            "Il comma 8 dell'art. 41 risulta abrogato dal 20/08/2009. Normattiva riporta: «COMMA "
            "ABROGATO DAL D. LGS. 3 AGOSTO 2009, N. 106»."
        )
        assert not any("esiste" in m for m in f.messages)
        # Four wordings back (from 2025 to 2009), the last one in which comma 8 still had
        # its words: the day after it ended, and those words alone.
        assert f.before_version is not None
        assert f.before_version.label == "testo in vigore dal 01/03/2009 al 19/08/2009"
        assert f.before == (
            "8. Dei giudizi di cui al comma 6, il medico competente informa per iscritto il "
            "datore di lavoro e il lavoratore."
        )
        assert f.before_part == f.before and f.after_text is None

    def test_repealed_comma_with_its_day_and_last_wording(self, source):
        check = check_text(WHISTLEBLOWING, source, today=TODAY)
        f = check.findings[0]
        assert len(check.findings) == 1
        assert f.status is MISSING
        assert f.messages[0] == REPEALED_2TER
        # The day after the last wording that had the comma, and the words the comma had
        # then: shown alone, as the last text of a repealed article is.
        assert f.before_version is not None
        assert f.before_version.label == "testo in vigore dal 30/03/2023 al 14/07/2023"
        assert f.before is not None and f.before == f.before_part
        assert f.before.startswith(
            "2-ter. L'adozione di misure discriminatorie nei confronti dei soggetti"
        )
        assert "2-bis. I modelli" not in f.before and "2-quater." not in f.before
        assert f.after_text is None
        html = render_html(check, "whistleblowing.norma-lock.json")
        assert "Non esiste nel testo vigente" in html
        assert "risulta abrogato dal 15/07/2023" in html
        assert "Ultimo testo: testo in vigore dal 30/03/2023 al 14/07/2023" in html
        assert "Differenze tra il testo in vigore dal 30/03/2023" not in html
        # The same for the web page: the earlier words, and no text to compare them with.
        item = findings_to_json(check, build_lock(check))[0]
        assert item["before"]["text"] == f.before
        assert item["after_text"] is None
        # And for the PDF.
        pdf = render_pdf(check, Letterhead(name="Studio di prova", configured=True))
        text = " ".join(
            " ".join(page.extract_text().split()) for page in PdfReader(io.BytesIO(pdf)).pages
        )
        assert "Ultimo testo: testo in vigore dal 30/03/2023 al 14/07/2023" in text
        assert "Differenze tra" not in text

    def test_two_commi_repealed_together(self, source):
        f = _one("Si vedano l'art. 6, commi 2-ter e 2-quater, del D.Lgs. 231/2001.", source)
        assert f.status is MISSING
        assert [m for m in f.messages if "risulta" in m] == [
            REPEALED_2TER,
            "Il comma 2-quater dell'art. 6 risulta abrogato dal 15/07/2023. Normattiva riporta: "
            "«COMMA ABROGATO DAL D.LGS. 10 MARZO 2023, N. 24».",
        ]
        assert f.before is not None and f.before == f.before_part
        assert f.before.startswith("2-ter. L'adozione di misure discriminatorie")
        assert (
            "\n2-quater. Il licenziamento ritorsivo o discriminatorio del soggetto segnalante è "
            "nullo." in f.before
        )

    def test_comma_left_out_by_the_converting_law(self, source):
        f = _one(
            "Il sindaco si avvale delle associazioni di cittadini (art. 6, comma 3, del "
            "decreto-legge 23 febbraio 2009, n. 11).",
            source,
        )
        assert f.status is MISSING
        assert f.messages[0] == (
            "Il comma 3 dell'art. 6 risulta soppresso dal 25/04/2009. Normattiva riporta: «COMMA "
            "SOPPRESSO DALLA L. 23 APRILE 2009, N. 38»."
        )
        in_force = _one(
            "I comuni possono usare la videosorveglianza (art. 6, comma 7, del decreto-legge 23 "
            "febbraio 2009, n. 11).",
            source,
        )
        assert in_force.status is VALID

    def test_comma_without_a_number(self, source):
        # Counted by its place: the wording before today's has as many commi.
        f = _one("Si veda l'art. 28, sesto comma, della legge 20 maggio 1970, n. 300.", source)
        assert f.status is MISSING
        assert f.messages[0] == (
            "Il comma 6 dell'art. 28 risulta abrogato dal 26/04/2000. Normattiva riporta: «COMMA "
            "ABROGATO DALLA L. 11 APRILE 2000, N. 83»."
        )
        assert f.before_version is not None
        assert f.before_version.label == "testo in vigore dal 29/06/1990 al 25/04/2000"
        assert f.before == f.before_part
        assert f.before == (
            "Se il comportamento di cui al primo comma è posto in essere da una amministrazione "
            "statale o da un altro ente pubblico non economico, l'azione è proposta con ricorso "
            "davanti al pretore competente per territorio."
        )

    def test_no_day_without_the_wording_before(self, tmp_path):
        # Normattiva does not give the wording before today's: the day of the repeal is
        # not known, and none is made up (the note gives the date of the repealing act).
        api = RecordedApi()
        key = ("urn:nir:stato:legge:1970;300", "art28")
        api.wordings[key] = [
            w for w in api.wordings[key] if w["articoloDataFineVigenza"] == "99999999"
        ]
        source = OfficialSources(NoEuSource(), NormattivaTextSource(tmp_path, api))  # type: ignore[arg-type]
        f = _one("Si veda l'art. 28, sesto comma, della legge 20 maggio 1970, n. 300.", source)
        assert f.status is MISSING
        assert f.messages[0] == (
            "Il comma 6 dell'art. 28 risulta abrogato. Normattiva riporta: «COMMA ABROGATO DALLA "
            "L. 11 APRILE 2000, N. 83»."
        )
        assert f.before is None and f.before_version is None

    def test_comma_in_force_next_to_repealed_ones(self, source):
        f = _one("Si veda l'art. 6, comma 2-bis, del D.Lgs. 231/2001.", source)
        assert f.status is VALID
        both = _one("Si vedano l'art. 6, commi 2-bis e 2-ter, del D.Lgs. 231/2001.", source)
        assert both.status is MISSING
        assert [m for m in both.messages if "risulta" in m] == [REPEALED_2TER]
        assert not any("esiste" in m for m in both.messages)


class TestWithTheDocumentDate:
    """A repealed comma is reported as a repealed article is, whatever the document's date."""

    def test_repealed_after_the_document_date(self, source):
        f = _one(WHISTLEBLOWING, source, document_date="2023-05-02")
        assert f.status is MISSING  # not "changed after the document's date"
        assert f.messages[0] == REPEALED_2TER
        assert not any("data del documento" in m for m in f.messages)
        assert f.before_version is not None
        assert f.before_version.label == "testo in vigore dal 30/03/2023 al 14/07/2023"

    def test_repealed_before_the_document_date(self, source):
        f = _one(WHISTLEBLOWING, source, document_date="2024-01-10")
        assert f.status is MISSING
        assert f.messages[0] == REPEALED_2TER
        assert not any("data del documento" in m for m in f.messages)

    def test_comma_in_force_next_to_a_repealed_one(self, source):
        # Alone, comma 2-bis did not change after the document's date, and the check says so.
        alone = _one(
            "Si veda l'art. 6, comma 2-bis, del D.Lgs. 231/2001.",
            source,
            document_date="2023-05-02",
        )
        assert alone.status is VALID
        assert (
            "Art. 6 è cambiato dopo la data del documento (02/05/2023), ma non nei commi citati."
        ) in alone.messages
        # With comma 2-ter, repealed after that date, "not in the commi cited" would be wrong.
        both = _one(
            "Si vedano l'art. 6, commi 2-bis e 2-ter, del D.Lgs. 231/2001.",
            source,
            document_date="2023-05-02",
        )
        assert both.status is MISSING
        assert both.messages[0] == REPEALED_2TER
        assert not any("ma non nei commi citati" in m for m in both.messages)

    def test_as_for_a_repealed_article(self, source):
        article = _one(
            "L'informativa è resa ai sensi dell'art. 13 del d.lgs. 196/2003.",
            source,
            document_date="2015-01-01",
        )
        assert article.status is MISSING
        assert not any("data del documento" in m for m in article.messages)


class TestQuotes:
    def test_quote_in_force_cited_to_a_repealed_comma_is_not_verified(self, source):
        # The words are in commi 1 and 3: the check cannot say which, only that the
        # repealed comma does not have them.
        f = _one(
            "Ai sensi dell'art. 6, comma 2-ter, del D.Lgs. 231/2001, l'ente adotta «modelli di "
            "organizzazione e di gestione» idonei.",
            source,
        )
        assert f.status is MISSING and f.status is not VERIFIED
        assert f.messages[:2] == [
            REPEALED_2TER,
            "La citazione è nel testo vigente, parola per parola, ma non nel comma 2-ter citato, "
            "che non è più in vigore.",
        ]
        assert f.official_quote == "modelli di organizzazione e di gestione"

    def test_quote_of_another_comma(self, source):
        f = _one(
            "Ai sensi dell'art. 6, comma 2-ter, del D.Lgs. 231/2001, i modelli prevedono «i "
            "canali di segnalazione interna, il divieto di ritorsione e il sistema "
            "disciplinare».",
            source,
        )
        assert f.status is MISSING
        assert f.messages[:2] == [
            REPEALED_2TER,
            "La citazione è nel testo vigente, parola per parola, ma nel comma 2-bis, non nel "
            "comma 2-ter citato.",
        ]

    def test_quote_of_the_comma_in_force_next_to_a_repealed_one(self, source):
        # The quote is right; the reference still names a comma that is gone.
        f = _one(
            "Ai sensi dell'art. 6, commi 2-bis e 2-ter, del D.Lgs. 231/2001, i modelli "
            "prevedono «i canali di segnalazione interna, il divieto di ritorsione e il sistema "
            "disciplinare».",
            source,
        )
        assert f.status is MISSING
        assert f.messages[:2] == [
            REPEALED_2TER,
            "La citazione è nel testo vigente, parola per parola.",
        ]

    def test_quote_of_the_repealed_words(self, source):
        f = _one(
            "Ai sensi dell'art. 6, comma 2-ter, del D.Lgs. 231/2001, «l'adozione di misure "
            "discriminatorie nei confronti dei soggetti che effettuano le segnalazioni di cui al "
            "comma 2-bis può essere denunciata all'Ispettorato nazionale del lavoro».",
            source,
        )
        # As for a repealed article: not in force, and the quote is of the text before.
        assert f.status is MISSING and f.status.group == "correggere"
        assert f.messages[:2] == [
            REPEALED_2TER,
            "La citazione corrisponde al testo in vigore dal 30/03/2023 al 14/07/2023, quando il "
            "comma 2-ter era ancora in vigore.",
        ]
        assert f.before is not None and f.before == f.before_part
        assert f.before.startswith("2-ter. L'adozione di misure discriminatorie")
        assert f.after_text is None

    def test_quote_of_another_comma_of_an_earlier_wording(self, source):
        # The words of comma 3 as in force until 19 August 2009 (letter a) was then left
        # out), cited to comma 8: not the words comma 8 had before its repeal. The quote
        # is outdated, as any quote of an earlier wording.
        f = _one(
            "Come dice l'art. 41, comma 8, del D.Lgs. 81/2008, «le visite mediche di cui al "
            "comma 2 non possono essere effettuate: a) in fase preassuntiva».",
            source,
        )
        assert f.status is OUTDATED
        assert f.messages[0].startswith("Il comma 8 dell'art. 41 risulta abrogato dal 20/08/2009.")
        assert (
            "La citazione corrisponde al testo in vigore dal 01/03/2009 al 19/08/2009, non al "
            "testo vigente: la disposizione è cambiata."
        ) in f.messages
        assert not any("ancora in vigore" in m for m in f.messages)
        assert f.before is not None and f.before.startswith("Art. 41\n")
        assert f.after_text is not None

    @pytest.mark.parametrize(
        "text",
        [
            # The words of comma 3 as in force until 19 August 2009, after words that are
            # in commi 3, 4, 6 and 8 alike.
            "Come dice l'art. 41, comma 8, del D.Lgs. 81/2008, «di cui al comma [...] non possono "
            "essere effettuate: a) in fase preassuntiva».",
            # Comma 5 of decree-law 11/2009 as first in force, after words that open comma 4
            # too.
            "Ai sensi dell'art. 6, comma 4, del decreto-legge 23 febbraio 2009, n. 11, «Le "
            "associazioni [...] sono iscritte negli elenchi solo se non siano destinatarie».",
            # From comma 8 to comma 9 of art. 41 as in force until 19 August 2009.
            "Come dice l'art. 41, comma 8, del D.Lgs. 81/2008, «il medico competente informa per "
            "iscritto [...] è ammesso ricorso, entro trenta giorni».",
            # Commi without numbers: from comma 6 to comma 7 of art. 28 of the Statuto as in
            # force until 25 April 2000, and the words of comma 7 alone.
            "Ai sensi dell'art. 28, sesto comma, della legge 20 maggio 1970, n. 300, «Se il "
            "comportamento di cui al primo comma [...] propongono il ricorso davanti al "
            "tribunale amministrativo regionale».",
            "Ai sensi dell'art. 28, sesto comma, della legge 20 maggio 1970, n. 300, «propongono "
            "il ricorso davanti al tribunale amministrativo regionale competente per territorio».",
        ],
    )
    def test_quote_not_all_in_the_cited_commi_of_an_earlier_wording(self, source, text):
        # The words of the cited commi alone, as that wording had them, do not hold the
        # whole quote: it is outdated, not the words those commi had before they went.
        f = _one(text, source)
        assert f.status is OUTDATED
        assert any(
            m.endswith(", non al testo vigente: la disposizione è cambiata.") for m in f.messages
        )
        assert not any("ancora in vigore" in m for m in f.messages)

    @pytest.mark.parametrize(
        ("cited", "quote", "message"),
        [
            (
                "settimo comma",
                "propongono il ricorso davanti al tribunale amministrativo regionale competente "
                "per territorio",
                "quando il comma 7 era ancora in vigore.",
            ),
            # The first words are in commi 3 and 7 alike.
            (
                "settimo comma",
                "Contro il decreto che decide sul ricorso è ammessa, entro [...] davanti allo "
                "stesso tribunale",
                "quando il comma 7 era ancora in vigore.",
            ),
            (
                "commi 6 e 7",
                "Se il comportamento di cui al primo comma [...] propongono il ricorso davanti al "
                "tribunale amministrativo regionale",
                "quando i commi 6 e 7 erano ancora in vigore.",
            ),
        ],
    )
    def test_quote_of_the_repealed_words_of_commi_without_numbers(
        self, source, cited, quote, message
    ):
        # Art. 28 of the Statuto as in force until 25 April 2000: its commi have no
        # numbers, and the verifier reads such an article as one paragraph.
        f = _one(
            f"Ai sensi dell'art. 28, {cited}, della legge 20 maggio 1970, n. 300, «{quote}».",
            source,
        )
        assert f.status is MISSING
        assert (
            f"La citazione corrisponde al testo in vigore dal 29/06/1990 al 25/04/2000, {message}"
        ) in f.messages
        assert f.before is not None and f.before == f.before_part

    def test_the_words_of_the_cited_commi_alone(self, tmp_path):
        # The verifier reads art. 28 as one paragraph ("1"): the words of comma 7 would
        # pass for those of comma 1. The words of the cited commi alone tell them apart.
        italian = NormattivaTextSource(tmp_path, RecordedApi())  # type: ignore[arg-type]
        old = italian.article("urn:nir:stato:legge:1970;300", "art:28", "2000-04-25")
        statute = Act("IT:legge:1970:300", "Legge 300/1970")
        quote = "propongono il ricorso davanti al tribunale amministrativo regionale"

        def cited(*commi: str) -> bool:
            return _in_cited_commi(quote, statute, Provision("art:28", commi, commi=True), old)

        assert not cited("1")
        assert not cited("6")
        assert cited("7")
        assert cited("6", "7")

    def test_quote_of_the_repealed_words_after_words_found_in_many(self, source):
        # The first words are in commi 2-bis, 2-ter, 3 and 4-bis; comma 2-ter holds the
        # whole quote.
        f = _one(
            "Ai sensi dell'art. 6, comma 2-ter, del D.Lgs. 231/2001, «di cui al comma [...] può "
            "essere denunciata all'Ispettorato nazionale del lavoro».",
            source,
        )
        assert f.status is MISSING
        assert f.messages[:2] == [
            REPEALED_2TER,
            "La citazione corrisponde al testo in vigore dal 30/03/2023 al 14/07/2023, quando il "
            "comma 2-ter era ancora in vigore.",
        ]

    def test_quote_of_the_repealed_words_cited_with_a_comma_in_force(self, source):
        # The reference also names a comma in force: the quote is outdated, as any quote
        # of an earlier wording, and the whole article is compared with today's.
        f = _one(
            "Ai sensi dell'art. 6, commi 2-bis e 2-ter, del D.Lgs. 231/2001, «l'adozione di "
            "misure discriminatorie nei confronti dei soggetti che effettuano le segnalazioni "
            "di cui al comma 2-bis può essere denunciata all'Ispettorato nazionale del lavoro».",
            source,
        )
        assert f.status is OUTDATED and f.status.group == "correggere"
        assert f.messages[0] == REPEALED_2TER
        assert (
            "La citazione corrisponde al testo in vigore dal 30/03/2023 al 14/07/2023, non al "
            "testo vigente: la disposizione è cambiata."
        ) in f.messages
        assert f.before is not None and f.before != f.before_part
        assert f.before.startswith(
            "Art. 6\nSoggetti in posizione apicale e modelli di organizzazione dell'ente\n1. Se "
        )
        assert f.after_text is not None

    def test_commi_without_numbers_of_two_wordings_alike_only(self, tmp_path):
        # Commi without numbers are counted by their place: an earlier wording is read
        # comma by comma only if it numbers its commi as today's does and has as many.
        # Real articles stand in for wordings of one article.
        italian = NormattivaTextSource(tmp_path, RecordedApi())  # type: ignore[arg-type]
        statute = "urn:nir:stato:legge:1970;300"
        seven = italian.article(statute, "art:28", TODAY)
        two = italian.article(statute, "art:18", TODAY)
        numbered = italian.article("urn:nir:stato:decreto.legislativo:2001;231", "art:6", TODAY)
        assert (len(seven.commi), len(two.commi), seven.numbered, numbered.numbered) == (
            7,
            2,
            False,
            True,
        )
        second = Provision("art:28", ("2",), commi=True)
        assert "2" in two.comma_texts and "2" not in two.repealed_commi
        assert _all_in_words(second, seven, seven)
        assert not _all_in_words(second, two, seven)  # not as many commi
        assert not _all_in_words(second, seven, numbered)  # numbered in one only


def test_fixtures_name_what_they_are():
    for name in (
        "dlgs-231-2001_art6.json",
        "dlgs-231-2001_art6_2023-03-30.json",
        "dlgs-81-2008_art41.json",
        "dlgs-81-2008_art41_2025-10-31.json",
        "dlgs-81-2008_art41_2025-01-12.json",
        "dlgs-81-2008_art41_2009-08-20.json",
        "dlgs-81-2008_art41_2009-03-01.json",
        "dl-11-2009_art6.json",
        "dl-11-2009_art6_2009-02-25.json",
        "legge-300-1970_art28.json",
        "legge-300-1970_art28_1990-06-29.json",
    ):
        fixture = _fixture(name)
        assert fixture["status"] == 200
        assert fixture["_source"]["retrieved"] == "2026-12-15"
        assert "~art" in fixture["_source"]["urn"]
