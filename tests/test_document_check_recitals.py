"""The recitals of an act that has a consolidated text (src/document_check/check.py).

A consolidated text on EUR-Lex leaves the recitals out. Until 29 November 2026
the check looked for a recital in the text in force only: "considerando 47 del
GDPR" was reported as "Non esiste nel testo vigente", to be corrected, with the
note that it had been repealed or renumbered. A recital is now read in the act
as adopted, whose recitals no later act amends.

Offline, with the stand-in for CELLAR of test_document_check. Recital 47 of
Regulation (EU) 2016/679 is quoted as EUR-Lex gives it (read on 29 November
2026).
"""

from __future__ import annotations

from src.document_check.check import (
    ELSEWHERE,
    MISSING,
    OUTDATED,
    UNAVAILABLE,
    VALID,
    VERIFIED,
    build_lock,
    check_text,
    recheck,
)
from src.document_check.official import Version
from tests.test_document_check import GDPR, FakeSource, _article

RECITAL_47 = (
    "I legittimi interessi di un titolare del trattamento, compresi quelli di un titolare del "
    "trattamento a cui i dati personali possono essere comunicati, o di terzi possono "
    "costituire una base giuridica del trattamento, a condizione che non prevalgano gli "
    "interessi o i diritti e le libertà fondamentali dell'interessato, tenuto conto delle "
    "ragionevoli aspettative nutrite dall'interessato in base alla sua relazione con il "
    "titolare del trattamento."
)
# The same passage in English.
RECITAL_47_EN = (
    "The legitimate interests of a controller, including those of a controller to which the "
    "personal data may be disclosed, or of a third party, may provide a legal basis for "
    "processing, provided that the interests or the fundamental rights and freedoms of the "
    "data subject are not overriding, taking into consideration the reasonable expectations of "
    "data subjects based on their relationship with the controller."
)
ORIGINAL = "32016R0679"
CONSOLIDATED = "02016R0679-20160504"


def _source() -> FakeSource:
    """The GDPR as CELLAR gives it: recitals in the act as adopted, none in the consolidated text."""
    source = FakeSource()
    source._articles = {
        **source._articles,
        ORIGINAL: [_article("Recital 47", RECITAL_47), *GDPR],
        CONSOLIDATED: GDPR,
    }
    return source


def test_a_recital_is_read_in_the_act_as_adopted():
    check = check_text(
        "Il trattamento si fonda sul legittimo interesse (considerando 47 del GDPR).",
        _source(),
        today="2026-11-29",
    )
    [finding] = check.findings
    assert finding.status is VALID and finding.status.group == "a_posto"
    assert finding.messages == [
        "Considerando 47 esiste nel testo originale: i testi consolidati non riportano i "
        "considerando."
    ]
    # The link and the lock file point at the text that has the recital.
    assert finding.version is not None and finding.version.celex == ORIGINAL
    assert finding.url is not None and ORIGINAL in finding.url
    [entry] = build_lock(check)["dipendenze"]
    assert (entry["versione"], entry["consolidato_al"], entry["chiave"]) == (
        ORIGINAL,
        None,
        "recital:47",
    )


def test_an_article_is_still_read_in_the_text_in_force():
    source = _source()
    [finding] = check_text("Si veda l'art. 13 del GDPR.", source, today="2026-11-29").findings
    assert finding.status is VALID and finding.version.celex == CONSOLIDATED
    # The act as adopted is read only when a recital is cited.
    assert ORIGINAL not in source.asked


def test_the_words_of_a_recital_are_checked_too():
    check = check_text(
        "Come dice il considerando 47 del GDPR, «possono costituire una base giuridica del "
        "trattamento, a condizione che non prevalgano gli interessi o i diritti e le libertà "
        "fondamentali dell'interessato».",
        _source(),
        today="2026-11-29",
    )
    [finding] = check.findings
    assert finding.status is VERIFIED


def test_when_the_act_as_adopted_cannot_be_read_nothing_is_called_missing():
    source = _source()
    source.unreadable.add(ORIGINAL)
    [finding] = check_text(
        "Si veda il considerando 47 del GDPR.", source, today="2026-11-29"
    ).findings
    assert finding.status is UNAVAILABLE and finding.status.group == "controllare"
    assert finding.messages == [
        "Il testo consolidato al 04/05/2016 non riporta i considerando, e il testo originale di "
        "GDPR non è leggibile su CELLAR: da controllare su EUR-Lex."
    ]


def test_a_recital_under_watch_is_not_reported_as_removed():
    source = _source()
    check = check_text("Si veda il considerando 47 del GDPR.", source, today="2026-11-29")
    [change] = recheck(build_lock(check), source, today="2026-11-30")
    assert change.code == "invariato"


def test_a_recital_the_act_does_not_have_is_missing_in_the_act_as_adopted():
    # The message names the text that was read: the consolidated one has no recitals.
    [finding] = check_text(
        "Si veda il considerando 999 del GDPR.", _source(), today="2026-11-29"
    ).findings
    assert finding.status is MISSING and finding.status.group == "correggere"
    assert finding.messages == [
        "Considerando 999 non esiste nel testo originale (GDPR): i testi consolidati non "
        "riportano i considerando."
    ]
    assert finding.version is not None and finding.version.celex == ORIGINAL


def test_a_quote_next_to_a_recital_that_cannot_be_read_is_not_called_not_found():
    # Until the review of 29 November 2026 the quote was looked for in the articles,
    # where no recital is, and the reference came out "Citazione non trovata".
    source = _source()
    source.unreadable.add(ORIGINAL)
    [finding] = check_text(
        "Come dice il considerando 47 del GDPR, «possono costituire una base giuridica del "
        "trattamento, a condizione che non prevalgano gli interessi o i diritti e le libertà "
        "fondamentali dell'interessato».",
        source,
        today="2026-11-29",
    ).findings
    assert finding.status is UNAVAILABLE
    assert finding.messages[-1] == (
        "La citazione non è stata cercata: i considerando non sono leggibili."
    )


def test_the_words_of_a_recital_next_to_an_article_are_in_the_recital():
    # They are in the act as adopted and not in the consolidated article: until the
    # review of 29 November 2026 that read as "Citazione superata: la disposizione è
    # cambiata", which is false.
    [finding] = check_text(
        "Come dice l'art. 13 del GDPR, «possono costituire una base giuridica del "
        "trattamento, a condizione che non prevalgano gli interessi o i diritti e le libertà "
        "fondamentali dell'interessato».",
        _source(),
        today="2026-11-29",
    ).findings
    assert finding.status is ELSEWHERE and finding.status.group == "controllare"
    assert finding.messages[-1] == (
        "La citazione è nel considerando 47 dell'atto, non nella disposizione citata."
    )
    assert finding.before is None


def test_a_recital_quoted_in_the_other_language():
    class TwoLanguages(FakeSource):
        def articles(self, version, lang):
            if version.celex == ORIGINAL:
                words = RECITAL_47_EN if lang.upper() == "EN" else RECITAL_47
                return [_article("Recital 47", words), *GDPR]
            return super().articles(version, lang)

    [finding] = check_text(
        "Secondo il considerando 47 del GDPR, «may provide a legal basis for processing, "
        "provided that the interests or the fundamental rights and freedoms of the data "
        "subject are not overriding».",
        TwoLanguages(),
        today="2026-11-29",
    ).findings
    assert finding.status is VERIFIED
    assert finding.messages[-1] == "La citazione è nel testo vigente in inglese, parola per parola."


def test_the_lock_file_names_a_recital_in_italian():
    check = check_text("Si veda il considerando 47 del GDPR.", _source(), today="2026-11-29")
    [entry] = build_lock(check)["dipendenze"]
    assert entry["articolo"] == "Considerando 47"


def test_the_recheck_of_a_recital_reads_the_act_as_adopted():
    source = _source()
    check = check_text(
        "Si vedano il considerando 47 del GDPR e l'art. 13 del GDPR.", source, today="2026-11-29"
    )
    lock = build_lock(check)
    recital, article = recheck(lock, source, today="2026-11-30")
    assert (recital.code, recital.message) == (
        "invariato",
        "Considerando 47 è uguale nel testo originale: i testi consolidati non riportano i "
        "considerando.",
    )
    assert article.code == "invariato"
    # A new consolidated text is no news for a recital.
    source._versions[ORIGINAL] = [
        *source._versions[ORIGINAL],
        Version("02016R0679-20261201", "2026-12-01"),
    ]
    source._articles["02016R0679-20261201"] = GDPR
    recital, article = recheck(lock, source, today="2026-12-02")
    assert recital.code == "invariato" and "testo originale" in recital.message
    assert article.message == "C'è il testo consolidato al 01/12/2026, ma Art. 13 è uguale."


def test_a_recital_that_cannot_be_read_today_was_not_removed():
    # Until the review of 29 November 2026 the re-check answered "soppresso": for the
    # surveillance, a false alarm on every document that cites a recital.
    source = _source()
    check = check_text("Si veda il considerando 47 del GDPR.", source, today="2026-11-29")
    lock = build_lock(check)
    source.unreadable.add(ORIGINAL)
    [change] = recheck(lock, source, today="2026-11-30")
    assert change.code == "non_disponibile"
    assert change.message == (
        "Il testo originale dell'atto, dove si leggono i considerando, oggi non è leggibile su "
        "CELLAR."
    )


def test_a_recital_whose_words_changed_is_reported():
    source = _source()
    check = check_text("Si veda il considerando 47 del GDPR.", source, today="2026-11-29")
    lock = build_lock(check)
    source._articles[ORIGINAL] = [_article("Recital 47", RECITAL_47 + " Rettifica."), *GDPR]
    [change] = recheck(lock, source, today="2026-11-30")
    assert change.code == "cambiato"
    assert change.message == "Considerando 47 è cambiato nel testo originale."


def test_words_only_in_the_act_as_adopted_are_outdated_not_missing():
    """The act as adopted is read twice: for its recitals, then for its articles.

    From 29 November to 28 December 2026 the second search took the answer of the first,
    and the words that Article 4 of the AI Act had until July 2026, the case the home page
    shows, were "Citazione non trovata": never in the act.
    """
    source = FakeSource()
    # CELLAR lists the consolidated text of 12 July 2024 but does not have it.
    source.unreadable = {"02024R1689-20240712"}
    adopted, _, in_force = source.versions("32024R1689")
    recital = _article("Recital 20", "L'alfabetizzazione in materia di IA riguarda tutti.")
    source._articles = {
        **source._articles,
        adopted.celex: [recital, *source._articles[adopted.celex]],
    }
    text = (
        "L'art. 4 dell'AI Act: «garantire nella misura del possibile un livello sufficiente di "
        "alfabetizzazione in materia di IA»."
    )
    [finding] = check_text(text, source, today="2026-12-28").findings
    assert finding.status is OUTDATED
    assert finding.before_version == adopted and finding.version == in_force
