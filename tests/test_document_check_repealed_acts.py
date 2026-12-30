"""EU acts repealed, expired or declared void: their articles are not law any more.

Before, "art. 2 della direttiva 1999/44/CE" came out "Riferimento valido": the consolidated
text of the directive is still in CELLAR, and the directive was repealed from 1 January 2022.

- Whole acts out of force are "Non esiste nel testo vigente", with what CELLAR says.
- Acts repealed but still applied in part are "Abrogato, con regime transitorio", to check.
- When CELLAR's data do not agree, or do not say why an act is over, the outcome stays and the
  report says that it has to be looked at.
- A year of two digits is read: "direttiva 95/46/CE", "regolamento (CEE) n. 2913/92".

Offline. The rows are those CELLAR gave on 16 December 2026 (dates, codes, titles cut after
the number); each repeal was read in the act that repeals. The invented rows are marked.
"""

from __future__ import annotations

import html
import io
import json
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from pypdf import PdfReader

from src.crawler.eurlex.client import EurLexClient
from src.document_check import validity as v
from src.document_check.check import (
    MISSING,
    NO_ACT,
    TRANSITIONAL,
    VALID,
    build_lock,
    check_text,
    recheck,
)
from src.document_check.extract import mentioned_acts
from src.document_check.official import (
    ArticleText,
    CellarTextSource,
    TextUnavailableError,
    Version,
)
from src.document_check.pdf import render_pdf
from src.document_check.report import render_html, summary_lines
from src.document_check.sources import OfficialSources
from src.reports.letterhead import Letterhead
from tests.documents_support import FakeItalian, article

TODAY = "2026-12-28"
OPEN = "9999-12-31"
FD = "http://publications.europa.eu/resource/authority/fd_330/"


def _end(in_force: str, target: str | None = None, comment: str | None = None) -> dict[str, str]:
    row = {"inForce": in_force}
    if target:
        row["target"] = target
    if comment:
        row["comment"] = comment
    return row


def _act(celex: str, title: str, in_force: str = "1") -> dict[str, str]:
    return {"rel": "repeals", "otherCelex": celex, "otherInForce": in_force, "otherTitle": title}


def _code(code: str) -> str:
    return f"{{{code}|{FD}{code.replace('/', '%2F')}}}"


GOODS = "Direttiva (UE) 2019/771 del Parlamento europeo e del Consiglio, del 20 maggio 2019"
GDPR = "Regolamento (UE) 2016/679 del Parlamento europeo e del Consiglio, del 27 aprile 2016"
DEVICES = "Regolamento (UE) 2017/745 del Parlamento europeo e del Consiglio, del 5 aprile 2017"
PRODUCTS = "Direttiva (UE) 2024/2853 del Parlamento europeo e del Consiglio, del 23 ottobre 2024"
ROUTER = "Regolamento (UE) 2025/12 del Parlamento europeo e del Consiglio, del 19 dicembre 2024"
APPLIES = "Regolamento di esecuzione (UE) 2022/2530 della Commissione del 1o\xa0dicembre 2022"
BATTERIES = "Regolamento (UE) 2023/1542 del Parlamento europeo e del Consiglio, del 12 luglio 2023"
MACHINES = "Regolamento (UE) 2023/1230 del Parlamento europeo e del Consiglio, del 14 giugno 2023"

ROWS: dict[str, dict[str, list[dict[str, str]]]] = {
    "31999L0044": {
        "ends": [_end("0", "2021-12-31", f"{_code('A/PAR')} 32019L0771")],
        "acts": [_act("32019L0771", GOODS)],
    },
    "31995L0046": {
        "ends": [_end("0", "2018-05-24", f"{_code('A/PAR')} 32016R0679")],
        "acts": [_act("32016R0679", GDPR)],
    },
    "32021R0953": {"ends": [_end("0", "2023-06-30", f"{_code('P/PAR')} 32022R1034")], "acts": []},
    "32000D0520": {
        "ends": [_end("0", "2000-08-25", f"{_code('VOID')} 62014CJ0362")],
        "acts": [{"rel": "voids", "otherCelex": "62014CJ0362", "otherTitle": "Sentenza"}],
    },
    "31993L0042": {
        "ends": [
            _end(
                "0",
                "2021-05-25",
                f"{_code('FIN/VAL/PART')} {_code('V')} 32017R0745 {_code('ART')} 122 "
                f"{_code('ET')} 32020R0561 {_code('ART')} 1.7",
            )
        ],
        "acts": [_act("32017R0745", DEVICES)],
    },
    "31985L0374": {
        "ends": [
            _end(
                "1",
                "2026-12-08",
                f"{_code('FIN/VAL/PART')} {_code('V')} 32024L2853 {_code('ART')} 21",
            ),
            _end("1", OPEN, f"{_code('A/PAR')} 32024L2853"),
        ],
        "acts": [_act("32024L2853", PRODUCTS)],
    },
    "32019L0771": {"ends": [_end("1", OPEN)], "acts": []},
    "32004L0082": {
        "ends": [_end("1", OPEN, f"{_code('A/PAR')} 32025R0012")],
        "acts": [_act("32025R0012", ROUTER)],
    },
    "32014R0641": {
        "ends": [
            _end(
                "1",
                "2022-12-31",
                f"{_code('FIN/VAL/PART')} {_code('V')} 32022R2530 {_code('ART')} 1",
            ),
            _end("1", OPEN, f"{_code('A/PAR')} 32022R2530"),
        ],
        "acts": [_act("32022R2530", APPLIES, in_force="0")],
    },
    # Repealed from 18 August 2025, and three of its articles by steps until 30 June 2027.
    "32006L0066": {
        "ends": [
            *(
                _end("1", day, f"{_code('FIN/VAL/PART')} {_code('V')} 32023R1542 {_code('ART')} 95")
                for day in ("2025-08-17", "2025-12-31", "2026-08-18", "2027-02-18")
            ),
            _end("1", "2027-06-30", f"{_code('A/PAR')} 32023R1542"),
        ],
        "acts": [_act("32023R1542", BATTERIES)],
    },
    # In force until 19 January 2027: the end of 2016 is of one article, by another act.
    "32006L0042": {
        "ends": [
            _end(
                "1",
                "2016-04-20",
                f"{_code('FIN/VAL/PART')} {_code('ART')} 24 {_code('AI/PAR')} 32014L0033",
            ),
            _end("1", "2027-01-19", f"{_code('A/PAR')} 32023R1230"),
        ],
        "acts": [_act("32023R1230", MACHINES)],
    },
}


def _decided(celex: str, today: str = TODAY) -> v.Validity:
    return v.decide(ROWS[celex], celex, today)


# ─── The rule, on the rows CELLAR gives ──────────────────────────────


@pytest.mark.parametrize(
    ("celex", "state", "message"),
    [
        (
            "31999L0044",
            v.REPEALED,
            "L'atto risulta abrogato dalla direttiva (UE) 2019/771 a decorrere dal 01/01/2022 "
            "(dati CELLAR).",
        ),
        (
            "31995L0046",
            v.REPEALED,
            "L'atto risulta abrogato dal regolamento (UE) 2016/679 a decorrere dal 25/05/2018 "
            "(dati CELLAR).",
        ),
        ("32021R0953", v.EXPIRED, "L'atto non è più in vigore dal 01/07/2023 (dati CELLAR)."),
        (
            "32000D0520",
            v.VOID,
            "La Corte di giustizia ha dichiarato invalido l'atto con la sentenza nella causa "
            "C-362/14 (dati CELLAR).",
        ),
        (
            "31993L0042",
            v.EXCEPT,
            "L'atto non è più in vigore dal 26/05/2021, salvo alcune disposizioni (dati CELLAR): "
            "controlla nel regolamento (UE) 2017/745 se il riferimento è fra queste.",
        ),
        (
            "31985L0374",
            v.TRANSITIONAL,
            "L'atto risulta abrogato dalla direttiva (UE) 2024/2853; dal 09/12/2026 si applica "
            "solo come prevedono le disposizioni transitorie (dati CELLAR). Controlla nella "
            "direttiva (UE) 2024/2853 se il riferimento vale ancora per il caso del documento.",
        ),
        # The act that repeals is not in force for CELLAR: it is not named.
        (
            "32014R0641",
            v.TRANSITIONAL,
            "L'atto risulta abrogato; dal 01/01/2023 si applica solo come prevedono le "
            "disposizioni transitorie (dati CELLAR). Controlla nell'atto che lo abroga se il "
            "riferimento vale ancora per il caso del documento.",
        ),
        # The last end is a day to come, and the act is repealed already.
        (
            "32006L0066",
            v.TRANSITIONAL,
            "L'atto risulta abrogato dal regolamento (UE) 2023/1542; dal 18/08/2025 si applica "
            "solo come prevedono le disposizioni transitorie (dati CELLAR). Controlla nel "
            "regolamento (UE) 2023/1542 se il riferimento vale ancora per il caso del documento.",
        ),
        ("32006L0042", v.IN_FORCE, ""),
        ("32019L0771", v.IN_FORCE, ""),
        # Repealed from a day the Commission has not set yet: it applies today.
        ("32004L0082", v.IN_FORCE, ""),
    ],
)
def test_the_state_of_an_act_and_its_message(celex, state, message):
    found = _decided(celex)
    assert (found.state, found.message) == (state, message)


def test_an_act_is_in_force_until_the_day_it_ends():
    assert _decided("31999L0044", "2021-12-31").state == v.IN_FORCE
    assert _decided("31999L0044", "2022-01-01").state == v.REPEALED
    assert _decided("31985L0374", "2026-12-08").state == v.IN_FORCE
    assert _decided("31985L0374", "2026-12-09").state == v.TRANSITIONAL
    assert _decided("32006L0066", "2025-08-17").state == v.IN_FORCE
    assert _decided("32006L0066", "2025-08-18").state == v.TRANSITIONAL


@pytest.mark.parametrize(
    "ends",
    [
        pytest.param([{"target": "2021-12-31"}], id="in force or not, not said"),
        pytest.param([_end("0", "2021-12-31"), _end("1", OPEN)], id="said both ways"),
        pytest.param([_end("forse", "2021-12-31")], id="a value not known"),
        pytest.param([_end("0")], id="no day"),
        pytest.param([_end("0", OPEN)], id="not in force, with an open end"),
        pytest.param([_end("0", "2021-02-30")], id="a day that does not exist"),
        pytest.param(
            [_end("0", "2021-12-31", f"{_code('VOID')} 62014CJ0362")], id="void, and no judgment"
        ),
    ],
)
def test_when_the_data_do_not_agree_it_is_said_that_they_are_not_clear(ends):
    """Invented rows."""
    found = v.decide({"ends": ends, "acts": []}, "31999L0044", TODAY)
    assert found.state == v.UNCLEAR and found.not_said
    assert not found.ended and not found.limited
    assert found.message == (
        "Dai dati di CELLAR non si capisce se l'atto è ancora in vigore: da controllare su EUR-Lex."
    )


def test_an_act_that_cellar_does_not_have():
    """No row at all: no act has this number ("Regulation (EU) 2024/1698")."""
    found = v.decide({"ends": [], "acts": []}, "32024R1698", TODAY)
    assert found.state == v.ABSENT and not found.ended and not found.limited
    assert "nessun atto" in found.message


def test_a_decision_whose_end_is_not_explained_is_to_be_looked_at():
    """Invented rows: a decision may end because it did what it was for."""
    ends = [_end("0", "2021-12-31")]
    assert v.decide({"ends": ends, "acts": []}, "32010D0999", TODAY).state == v.UNCLEAR
    assert v.decide({"ends": ends, "acts": []}, "32010L0999", TODAY).state == v.EXPIRED


def test_two_acts_and_two_judgments():
    """Invented rows."""
    ends = [_end("0", "2021-12-31", f"{_code('A/PAR')} 32016R0679 32019L0771")]
    acts = [_act("32016R0679", GDPR), _act("32019L0771", GOODS)]
    assert v.decide({"ends": ends, "acts": acts}, "31999L0044", TODAY).message == (
        "L'atto risulta abrogato dal regolamento (UE) 2016/679 e dalla direttiva (UE) 2019/771 "
        "a decorrere dal 01/01/2022 (dati CELLAR)."
    )
    ends = [_end("0", "2000-08-25", f"{_code('VOID')} 62014CJ0362 61983CJ0063")]
    voids = [{"rel": "voids", "otherCelex": c} for c in ("62014CJ0362", "61983CJ0063")]
    assert v.decide({"ends": ends, "acts": voids}, "32000D0520", TODAY).message == (
        "La Corte di giustizia ha dichiarato invalido l'atto con le sentenze nelle cause 63/83 "
        "e C-362/14 (dati CELLAR)."
    )


@pytest.mark.parametrize(
    ("title", "celex", "label"),
    [
        (GOODS, "32019L0771", "direttiva (UE) 2019/771"),
        (APPLIES, "32022R2530", "regolamento di esecuzione (UE) 2022/2530"),
        ("Regolamento(UE) 2021/2116 del Parlamento", "32021R2116", "regolamento (UE) 2021/2116"),
        (
            "Regolamento (UE) n. 952/2013 del Parlamento",
            "32013R0952",
            "regolamento (UE) n. 952/2013",
        ),
        ("2010/87/: Decisione della Commissione", "32010D0087", "decisione 2010/87"),
        ("Direttiva 2014/24/UE del Parlamento", "32014L0024", "direttiva 2014/24/UE"),
        (None, "32014L0024", "atto 32014L0024"),
        ("Un titolo senza numero", "32014L0024", "atto 32014L0024"),
    ],
)
def test_the_short_name_of_an_act(title, celex, label):
    assert v.short_label(title, celex) == label


# ─── In a document ───────────────────────────────────────────────────

SALES = "31999L0044"
SALES_ART_2 = (
    "Articolo 2\nConformità al contratto\n"
    "1. Il venditore deve consegnare al consumatore beni conformi al contratto di vendita.\n"
    "2. Si presume che i beni di consumo siano conformi al contratto."
)
SALES_TEXT = Version("01999L0044-20111212", "2011-12-12")


class Cellar:
    """CELLAR stand-in: the acts of ``ROWS``, and one article for each."""

    def __init__(self, today: str = TODAY) -> None:
        self.asked: list[str] = []
        self.unread: set[str] = set()

    def versions(self, celex: str) -> list[Version]:
        if celex in self.unread:
            raise TextUnavailableError(f"elenco delle versioni di {celex} non disponibile")
        return [Version(celex, None), *([SALES_TEXT] if celex == SALES else [])]

    def articles(self, version: Version, lang: str) -> list[ArticleText]:
        if version.celex in self.unread:
            raise TextUnavailableError(f"CELLAR non ha il testo di {version.celex}")
        return [article("Art. 2", SALES_ART_2)]

    def validity(self, celex: str, today: str) -> v.Validity:
        self.asked.append(celex)
        return v.decide(ROWS[celex], celex, today) if celex in ROWS else v.Validity()


def _one(text: str, source: Cellar | None = None, today: str = TODAY):
    [finding] = check_text(text, source or Cellar(), today=today).findings
    return finding


REPEALED = _decided(SALES).message


def test_an_article_of_a_repealed_act_is_not_in_force():
    f = _one("Il venditore risponde secondo l'art. 2 della direttiva 1999/44/CE.")
    assert f.status is MISSING
    assert f.messages == [REPEALED]
    # The last text is given as the wording before, with its link.
    assert f.article is None and f.version is None
    assert f.before == SALES_ART_2 and f.before_version == SALES_TEXT
    assert f.url is not None and "01999L0044-20111212" in f.url
    assert (
        build_lock(check_text("Art. 2 della direttiva 1999/44/CE.", Cellar()))["dipendenze"] == []
    )


def test_the_link_of_a_repealed_act_does_not_say_that_the_text_is_in_force():
    repealed = check_text("Art. 2 della direttiva 1999/44/CE.", Cellar(), today=TODAY)
    page = render_html(repealed)
    assert ">Ultimo testo su EUR-Lex</a>" in page and "Testo vigente su EUR-Lex" not in page
    pdf = PdfReader(io.BytesIO(render_pdf(repealed, Letterhead(name="Studio Rossi"))))
    words = " ".join(" ".join(p.extract_text() for p in pdf.pages).split())
    assert "Ultimo testo su EUR-Lex" in words and "Testo vigente su EUR-Lex" not in words
    # An article that the act in force does not have opens the text in force.
    wrong = check_text("Art. 99 della direttiva (UE) 2019/771.", Cellar(), today=TODAY)
    assert ">Testo vigente su EUR-Lex</a>" in render_html(wrong)


def test_the_same_article_before_the_repeal():
    f = _one("Art. 2 della direttiva 1999/44/CE.", today="2021-12-31")
    assert f.status is VALID and f.article is not None


def test_a_repealed_act_whose_text_cannot_be_read():
    source = Cellar()
    source.unread = {SALES, SALES_TEXT.celex}
    f = _one("Art. 2 della direttiva 1999/44/CE.", source)
    assert (f.status, f.messages, f.before) == (MISSING, [REPEALED], None)


def test_an_expired_act_and_a_void_one():
    assert _one("Art. 2 del regolamento (UE) 2021/953.").status is MISSING
    void = _one("Art. 2 della decisione 2000/520/CE.")
    assert void.status is MISSING and "C-362/14" in void.messages[0]
    assert void.before is None  # a void act never was law: it has no last wording


@pytest.mark.parametrize(
    ("quote", "message"),
    [
        (
            "Il venditore deve consegnare al consumatore beni conformi al contratto di vendita",
            "La citazione corrisponde al testo consolidato al 12/12/2011, l'ultimo in vigore.",
        ),
        (
            "Il venditore deve consegnare al consumatore beni nuovi e senza alcun difetto",
            "La citazione non corrisponde all'ultimo testo in vigore dell'atto.",
        ),
        (
            "consegnare beni conformi",
            "Citazione troppo breve per una verifica parola per parola.",
        ),
    ],
)
def test_a_quote_of_a_repealed_act(quote, message):
    f = _one(f"L'art. 2 della direttiva 1999/44/CE: «{quote}».")
    assert f.status is MISSING
    assert f.messages == [REPEALED, message]


def test_an_act_still_applied_in_part_is_to_be_checked():
    f = _one("La responsabilità del produttore è regolata dall'art. 2 della direttiva 85/374/CEE.")
    assert f.status is TRANSITIONAL and f.status.group == "controllare"
    assert f.messages[0] == _decided("31985L0374").message
    assert f.article is not None  # some of it applies: it is read as today
    # What is wrong whatever the act's end stays to be corrected.
    wrong = _one("Si veda l'art. 99 della direttiva 85/374/CEE.")
    assert wrong.status is MISSING and wrong.messages[0] == f.messages[0]
    source = Cellar()
    source.unread = {"31985L0374"}
    assert _one("Art. 2 della direttiva 85/374/CEE.", source).status is TRANSITIONAL


def test_an_act_in_force_is_checked_as_before():
    f = _one("Art. 2 della direttiva (UE) 2019/771.")
    assert (f.status, f.messages) == (VALID, ["Art. 2 esiste nel testo originale."])


def test_a_source_that_cannot_tell_changes_nothing():
    class Old:
        versions = Cellar.versions
        articles = Cellar.articles
        unread: set[str] = set()

    assert check_text("Art. 2 della direttiva 1999/44/CE.", Old()).findings[0].status is VALID
    both = OfficialSources(Old(), FakeItalian())
    assert both.validity(SALES, TODAY) == v.Validity()
    assert OfficialSources(Cellar()).validity(SALES, TODAY).state == v.REPEALED


def test_an_act_deduced_and_repealed():
    """The document never said whose article it is: it may be another act's."""
    text = "La vendita segue la direttiva 1999/44/CE. I beni sono conformi secondo l'art. 2."
    f = _one(text)
    assert f.status is NO_ACT
    assert "e lì non è più in vigore: può essere di un altro atto." in f.messages[0]
    assert "lì non c'è" not in " ".join(f.messages)
    assert f.messages[1] == REPEALED


def test_the_end_of_an_act_is_asked_once():
    source = Cellar()
    check_text("\n".join(f"art. {n} della direttiva 1999/44/CE" for n in range(1, 40)), source)
    assert source.asked == [SALES]


class Silent(Cellar):
    """CELLAR gives the texts, and does not answer about the end of the acts."""

    def validity(self, celex: str, today: str) -> v.Validity:
        return v.Validity(v.UNREACHABLE)


def test_when_cellar_does_not_say_if_an_act_is_in_force_the_report_does():
    """A repealed act keeps its last text: without the answer, its article looks valid."""
    text = "Art. 2 della direttiva 1999/44/CE. Art. 99 della direttiva 85/374/CEE."
    check = check_text(text, Silent(), today=TODAY)
    fine, wrong = check.findings
    assert (fine.status, wrong.status) == (VALID, MISSING)
    line = (
        "Per 1 riferimento a posto EUR-Lex non ha detto se l'atto è ancora in vigore: l'articolo "
        "di un atto abrogato può sembrare valido. Rilancia il controllo, oppure guarda l'atto su "
        "EUR-Lex."
    )
    assert line in summary_lines(check)
    page = html.unescape(render_html(check))
    assert page.count(line) == 1
    assert "Riferimento valido (non so se l'atto è ancora in vigore)" in page
    # The card of the wrong one says it with its other sentences.
    assert "CELLAR non ha detto se l'atto è ancora in vigore: da controllare su EUR-Lex." in page
    # With an answer nothing is added.
    answered = check_text("Art. 2 della direttiva (UE) 2019/771.", Cellar(), today=TODAY)
    assert not any("EUR-Lex non ha detto" in text for text in summary_lines(answered))


class Unclear(Cellar):
    """CELLAR says that an act is over, and not since when."""

    def validity(self, celex: str, today: str) -> v.Validity:
        return v.decide({"ends": [_end("0")], "acts": []}, celex, today)


class Empty(Cellar):
    """CELLAR gives the text of an act, and to the question on its end answers with no row."""

    def validity(self, celex: str, today: str) -> v.Validity:
        return v.decide({"ends": [], "acts": []}, celex, today)


@pytest.mark.parametrize(
    ("source", "state"),
    [(Unclear(), v.UNCLEAR), (Empty(), v.UNREACHABLE)],
    ids=["unclear", "empty"],
)
def test_an_answer_that_does_not_say_is_written_next_to_the_outcome(source, state):
    """Before, the article of an act that is over could look valid, without a word."""
    check = check_text("Art. 2 della direttiva 1999/44/CE.", source, today=TODAY)
    [f] = check.findings
    assert (f.status, f.messages[0]) == (VALID, v.Validity(state).message)
    page = html.unescape(render_html(check))
    assert "Riferimento valido (non so se l'atto è ancora in vigore)" in page
    assert "nessun atto" not in page
    assert any("se l'atto è ancora in vigore" in line for line in summary_lines(check))
    [change] = recheck(build_lock(check), source, today=TODAY)
    assert change.code == "invariato" and change.message.endswith(v.Validity(state).message)


def test_the_recheck_without_that_answer_says_so():
    lock = build_lock(check_text("Art. 2 della direttiva (UE) 2019/771.", Cellar(), today=TODAY))
    [change] = recheck(lock, Silent(), today=TODAY)
    assert change.code == "invariato"
    assert change.message.endswith(v.Validity(v.UNREACHABLE).message)


def test_the_recheck_says_that_the_act_was_repealed():
    text = "Art. 2 della direttiva 1999/44/CE. Art. 2 della direttiva 85/374/CEE."
    lock = build_lock(check_text(text, Cellar(), today="2021-12-31"))
    assert len(lock["dipendenze"]) == 2
    source = Cellar()
    sales, products = recheck(lock, source, today=TODAY)
    assert (sales.code, sales.message, sales.before) == ("soppresso", REPEALED, SALES_ART_2)
    # Its text has not changed: the end of the act is said after what was found.
    assert products.code == "invariato"
    assert products.message.endswith(_decided("31985L0374").message)
    assert source.asked == [SALES, "31985L0374"]
    again = recheck(lock, Cellar(), today="2021-12-31")
    assert [c.code for c in again] == ["invariato", "invariato"]


# ─── Years of two digits, and one word before the number ─────────────


@pytest.mark.parametrize(
    ("written", "celex"),
    [
        ("direttiva 95/46/CE", "31995L0046"),
        ("Dir. 95/46/CE", "31995L0046"),
        ("Directive 95/46/EC", "31995L0046"),
        ("direttiva 95/46/Ce", "31995L0046"),
        ("direttiva 93/13/CEE", "31993L0013"),  # not number 93 of 2013
        ("direttiva 85/374/CEE", "31985L0374"),
        ("decisione 94/800/CE", "31994D0800"),
        ("regolamento (CEE) n. 2913/92", "31992R2913"),
        ("Regulation (EEC) No 1408/71", "31971R1408"),
        ("regolamento (CEE) 2092/91", "31991R2092"),  # 2092 is no year
        ("direttiva quadro 2002/21/CE", "32002L0021"),
        ("direttiva-quadro 2002/21/CE", "32002L0021"),
        ("direttiva quadro 89/391/CEE", "31989L0391"),
        # As before.
        ("Reg. UE 679/16", "32016R0679"),
        ("regolamento (CE) n. 45/2001", "32001R0045"),
        ("direttiva 2013/34/UE", "32013L0034"),
        ("Regolamento (UE) 2019/2088", "32019R2088"),
        ("Regolamento (UE) n. 2019/2088", "32019R2088"),
    ],
)
def test_the_number_of_an_act(written, celex):
    assert [a.key for a in mentioned_acts(f"Ai sensi dell'art. 7 della {written}, si veda.")] == [
        celex
    ]


@pytest.mark.parametrize(
    "written",
    [
        "direttiva 13/93/CE",  # no year in it
        "direttiva 95/46/UE",  # the Union signs so since 2009
        "Reg. CE 1907/06",
        "direttiva quadro sulle acque 2000/60/CE",  # known limit: three words
    ],
)
def test_what_is_still_not_read(written):
    assert mentioned_acts(f"Ai sensi dell'art. 7 della {written}, si veda.") == []


# ─── What is asked of CELLAR, and kept ───────────────────────────────


class Client:
    def __init__(self, rows: dict[str, list[dict[str, str]]] | None) -> None:
        self.rows, self.asked = rows, 0

    def fetch_validity(self, celex: str) -> dict[str, list[dict[str, str]]]:
        self.asked += 1
        if self.rows is None:
            raise RuntimeError("offline")
        return self.rows


def test_the_answer_is_kept_for_a_day(tmp_path):
    client = Client(ROWS[SALES])
    assert CellarTextSource(tmp_path, client).validity(SALES, TODAY).message == REPEALED
    assert CellarTextSource(tmp_path, client).validity("01999L0044-20111212", TODAY).ended
    assert client.asked == 1
    # After a day it is asked again; offline, the answer of the day before is used.
    path = tmp_path / f"{SALES}.validity.json"
    old = json.loads(path.read_text(encoding="utf-8"))
    old["asked_at"] = (datetime.now(UTC) - timedelta(days=2)).isoformat()
    path.write_text(json.dumps(old), encoding="utf-8")
    offline = Client(None)
    assert CellarTextSource(tmp_path, offline).validity(SALES, TODAY).message == REPEALED
    assert offline.asked == 1


@pytest.mark.parametrize("broken", ["", "{", "[]", '{"asked_at": "ieri"}', '{"asked_at": 3}'])
def test_a_broken_file_is_asked_again(tmp_path, broken):
    (tmp_path / f"{SALES}.validity.json").write_text(broken, encoding="utf-8")
    client = Client(ROWS[SALES])
    assert CellarTextSource(tmp_path, client).validity(SALES, TODAY).ended and client.asked == 1


def test_offline_and_never_asked_the_check_says_so(tmp_path):
    source = CellarTextSource(tmp_path, Client(None))
    found = source.validity(SALES, TODAY)
    assert found.state == v.UNREACHABLE and not found.ended and not found.limited
    assert found.message == (
        "CELLAR non ha detto se l'atto è ancora in vigore: da controllare su EUR-Lex."
    )
    # The next act is asked all the same. After two questions in a row without an answer
    # CELLAR is taken as down: each one that fails takes seconds.
    source.validity("31995L0046", TODAY)
    source.validity("32000D0520", TODAY)
    assert source._client.asked == 2


def test_an_act_without_an_answer_does_not_stop_the_others(tmp_path):
    client = Client(None)
    source = CellarTextSource(tmp_path, client)
    for celex in ("31995L0046", "32000D0520", "32021R0953"):
        client.rows = None
        assert source.validity(celex, TODAY).state == v.UNREACHABLE
        client.rows = ROWS[SALES]
        assert source.validity(f"{celex[:-1]}9", TODAY).ended  # an answer starts the count again
    assert client.asked == 6


def test_an_older_answer_does_not_say_that_an_act_is_still_in_force(tmp_path):
    goods = "32019L0771"
    assert CellarTextSource(tmp_path, Client(ROWS[goods])).validity(goods, TODAY).state == (
        v.IN_FORCE
    )
    assert CellarTextSource(tmp_path, Client(None)).validity(goods, TODAY).state == v.IN_FORCE
    path = tmp_path / f"{goods}.validity.json"
    old = json.loads(path.read_text(encoding="utf-8"))
    old["asked_at"] = (datetime.now(UTC) - timedelta(days=2)).isoformat()
    path.write_text(json.dumps(old), encoding="utf-8")
    assert CellarTextSource(tmp_path, Client(None)).validity(goods, TODAY).state == v.UNREACHABLE


@pytest.mark.parametrize(
    "ends", [[], [_end("0")], [_end("1", OPEN)]], ids=["no act", "not clear", "in force"]
)
def test_an_older_answer_is_believed_only_for_an_act_that_is_over(tmp_path, ends):
    """An empty answer of some days ago is not "CELLAR non ha nessun atto con questo numero"."""
    gdpr = "32016R0679"
    data = {
        "asked_at": (datetime.now(UTC) - timedelta(days=2)).isoformat(),
        "ends": ends,
        "acts": [],
    }
    path = tmp_path / f"{gdpr}.validity.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert CellarTextSource(tmp_path, Client(None)).validity(gdpr, TODAY).state == v.UNREACHABLE


def test_an_older_answer_is_believed_for_an_act_that_applies_in_part(tmp_path):
    liability = "31985L0374"
    data = {
        "asked_at": (datetime.now(UTC) - timedelta(days=2)).isoformat(),
        **ROWS[liability],
    }
    path = tmp_path / f"{liability}.validity.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    source = CellarTextSource(tmp_path, Client(None))
    assert source.validity(liability, TODAY).state == v.TRANSITIONAL


def test_the_two_questions():
    asked: list[str] = []

    def answer(query: str) -> dict[str, object]:
        asked.append(query)
        cells = {"inForce": {"value": "0", "type": "literal"}, "target": {"value": "2021-12-31"}}
        return {"results": {"bindings": [cells] if len(asked) == 1 else []}}

    client = EurLexClient(request_delay=0)
    with patch.object(client, "_execute_sparql", side_effect=answer):
        rows = client.fetch_validity("01999L0044-20111212")
    assert rows == {"ends": [{"inForce": "0", "target": "2021-12-31"}], "acts": []}
    ends, acts = asked
    assert all('"31999L0044"^^xsd:string' in query for query in asked)
    assert "resource_legal_date_end-of-validity" in ends and "comment_on_date" in ends
    assert "resource_legal_repeals_resource_legal" in acts and "declares_void" in acts
    with (
        patch.object(client, "_execute_sparql", side_effect=RuntimeError("offline")),
        pytest.raises(RuntimeError),
    ):
        client.fetch_validity("31999L0044")
