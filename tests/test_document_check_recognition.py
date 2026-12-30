"""The ways an act is written that the check reads (src/document_check/extract.py).

Until 29 November 2026 an EU act was read only with its brackets ("Regolamento
(UE) 2016/679"): "Regolamento UE 2016/679", "Reg. UE 2016/679" and "EU
Regulation 2016/679", which is how most privacy notices write the GDPR, were no
act at all, and the article next to them went to another act of the sentence
("ai sensi dell'art. 13 del Regolamento UE 2016/679 e del D.Lgs. 196/2003" gave
art. 13 to the decree, where it was repealed). These tests fix the forms read
since then, and the ones left alone because they would have to be guessed.

Offline. The names were checked on the official sources on 29 November 2026:
the titles of Regulation (EU) 2016/679 ("regolamento generale sulla protezione
dei dati", "General Data Protection Regulation") and of Regulation (EU)
2024/1689 ("Artificial Intelligence Act") on EUR-Lex; article 1 of d.lgs.
285/1992 (road traffic), d.lgs. 81/2008 (safety at work), l. 633/1941
(copyright) and l. 241/1990 (administrative procedure) on Normattiva. Every
article the tests give to an act the check reads was looked up the same day
with the check itself (Normattiva and EUR-Lex), and article 6 of the Treaty on
European Union on CELLAR (OJ C 202 of 7 June 2016).
"""

from __future__ import annotations

import re
import time

import pytest

from src.document_check.extract import (
    _ARTICLES_RE,
    _OTHER_COUNTRY_RE,
    extract_references,
    mentioned_acts,
    quote_spans,
    split_references,
)

GDPR = "32016R0679"
AI_ACT = "32024R1689"
NIS2 = "32022L2555"
DORA = "32022R2554"
REACH = "32006R1907"


def _keys(text: str) -> list[str]:
    return [act.key for act in mentioned_acts(text)]


# ─── EU acts without brackets, cut short, with "n." ──────────────────


@pytest.mark.parametrize(
    ("written", "celex"),
    [
        ("Regolamento (UE) 2016/679", GDPR),
        ("Regolamento UE 2016/679", GDPR),
        ("regolamento ue 2016/679", GDPR),
        ("REGOLAMENTO UE 2016/679", GDPR),
        ("Reg. UE 2016/679", GDPR),
        ("Reg. (UE) 2016/679", GDPR),
        ("Regolamento UE n. 679/2016", GDPR),
        ("Regolamento UE 679/2016", GDPR),
        ("Regolamento europeo 2016/679", GDPR),
        ("Regolamento Europeo n. 679/2016", GDPR),
        ("Regolamento 2016/679/UE", GDPR),
        ("Regulation EU 2016/679", GDPR),
        ("EU Regulation 2016/679", GDPR),
        ("Regolamento UE 2024/1689", AI_ACT),
        ("Reg. UE 1689/2024", AI_ACT),
        ("Direttiva UE 2022/2555", NIS2),
        ("Dir. (UE) 2022/2555", NIS2),
        ("Directive EU 2022/2555", NIS2),
        ("EU Directive 2022/2555", NIS2),
        ("Regolamento CE n. 1907/2006", REACH),
        ("Regolamento CE 1907/2006", REACH),
        ("Regulation EC No 1907/2006", REACH),
        ("EC Regulation No 1907/2006", REACH),
    ],
)
def test_an_eu_act_is_read_with_or_without_brackets(written, celex):
    assert _keys(f"Il trattamento segue il {written}.") == [celex]
    if celex != REACH:  # no article of it is cited: CELLAR gives no text of it to check one on
        [ref] = extract_references(f"ai sensi dell'art. 13 del {written}")
        assert ref.act is not None and ref.act.key == celex and not ref.act_inferred


@pytest.mark.parametrize(
    ("written", "celex"),
    [
        # Since 2015 the year comes first, whatever stands before it.
        ("Regolamento (UE) n. 2016/679", GDPR),
        ("Regulation (EU) No 2016/679", GDPR),
        ("Regolamento (UE) n. 2019/2088", "32019R2088"),
        # Before 2015 the number came first.
        ("Regolamento (CE) n. 1907/2006", REACH),
        ("Regolamento (UE) n. 679/2016", GDPR),
    ],
)
def test_year_and_number_after_n(written, celex):
    assert _keys(written) == [celex]


@pytest.mark.parametrize(
    "written",
    [
        "il regolamento 5/2019 dell'Autorità",
        "Regolamento n. 12/2020 del Comune",
        "Regolamento IVASS n. 40/2018",
        "Dir. Gen. UE 2022",
    ],
)
def test_without_the_union_an_act_is_not_guessed(written):
    assert _keys(f"Si applica il {written}.") == []


@pytest.mark.parametrize(
    "written",
    [
        "Regolamento 2016/679",
        "Reg. 2016/679",
        "Regolamento n. 2016/679",
        "Regolamento n. 679/2016",
        "Regulation 2016/679",
    ],
)
def test_without_the_union_the_number_of_an_act_normaai_follows_is_enough(written):
    # Nobody else's regulation has this number: it is how many notices write the GDPR.
    assert _keys(f"Si applica il {written}.") == [GDPR]
    [ref] = extract_references(f"Informativa ai sensi dell'art. 13 del {written}.")
    assert ref.act is not None and ref.act.key == GDPR and not ref.act_inferred


def test_without_the_union_the_number_of_an_act_named_in_full_is_enough():
    text = "Si applica il Regolamento (CE) n. 1907/2006. Il Regolamento 1907/2006 riguarda le sostanze."
    assert _keys(text) == [REACH]
    assert _keys("Il Regolamento 1907/2006 riguarda le sostanze.") == []


def test_the_sentence_most_notices_open_with():
    [ref] = extract_references(
        "La presente informativa è resa ai sensi dell'art. 13 del Regolamento UE 2016/679 e "
        "del D.Lgs. 196/2003."
    )
    assert ref.act is not None and ref.act.key == GDPR
    assert ref.raw == "art. 13 del Regolamento UE 2016/679"
    refs = extract_references(
        "L'interessato esercita i diritti ex artt. 15 e 16 Reg. UE 2016/679 e Codice privacy."
    )
    assert [r.act.key for r in refs if r.act] == [GDPR]


@pytest.mark.parametrize(
    "written",
    [
        "Regolamento U.E. 2016/679",
        "Regolamento UE n. 679 del 2016",
        "Regolamento (UE) 27 aprile 2016, n. 679",
        "Regolamento (UE) n° 2016/679",
        "Reg. UE 679/16",
        "Regolamento Privacy UE 2016/679",
        "G.D.P.R.",
    ],
)
def test_more_ways_the_gdpr_is_written(written):
    # Found by the review of 29 November 2026: with these the article next to the act
    # was given to an act the check does not know, under the name "Regolamento UE n. 679
    # del 2016".
    [ref] = extract_references(f"Informativa ai sensi dell'art. 13 del {written}.")
    assert ref.act is not None and ref.act.key == GDPR and not ref.act_inferred


def test_a_year_cut_short_is_read_only_for_the_acts_normaai_follows():
    assert _keys("Si veda il Reg. UE 679/16.") == [GDPR]
    assert _keys("Si veda il Reg. UE 45/16.") == []


def test_the_gdpr_of_another_country_is_not_the_regulation_of_the_union():
    text = "We rely on Article 6(1)(f) of the UK GDPR and on Article 6(1)(f) of the GDPR."
    first, second = extract_references(text)
    assert first.act is None and first.other == "UK GDPR"
    assert second.act is not None and second.act.key == GDPR
    [ref] = extract_references("The GDPR applies in the Union. We rely on Article 6(1)(f) UK GDPR.")
    assert ref.act is None and ref.other == "UK GDPR"


# ─── Names in full ───────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("written", "celex"),
    [
        ("Regolamento generale sulla protezione dei dati", GDPR),
        ("REGOLAMENTO GENERALE SULLA PROTEZIONE DEI DATI", GDPR),
        ("General Data Protection Regulation", GDPR),
        ("Regolamento europeo in materia di protezione dei dati personali", GDPR),
        ("Regolamento UE sulla protezione dei dati", GDPR),
        ("Artificial Intelligence Act", AI_ACT),
        ("Regolamento sull'intelligenza artificiale", AI_ACT),
        ("Digital Operational Resilience Act", DORA),
        ("Regolamento DORA", DORA),
        ("Regolamento GDPR", GDPR),
        ("EU AI Act", AI_ACT),
    ],
)
def test_names_in_full_of_acts_the_check_knows(written, celex):
    assert _keys(f"Si applica il {written}.") == [celex]
    [ref] = extract_references(f"Si veda l'art. 5 del {written}.")
    assert ref.act is not None and ref.act.key == celex and not ref.act_inferred


def test_a_name_in_full_with_its_number_is_one_act():
    assert _keys(
        "Regolamento generale sulla protezione dei dati (Regolamento (UE) 2016/679), di seguito "
        "GDPR; General Data Protection Regulation (EU) 2016/679."
    ) == [GDPR]


# ─── Italian names ───────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("written", "key"),
    [
        ("art. 51 del Tuir", "IT:dpr:1986:917"),
        ("art. 21 Tuf", "IT:dlgs:1998:58"),
        ("art. 10 del Tub", "IT:dlgs:1993:385"),
        # The titles the two decrees are cited with, before their number or without it.
        (
            "art. 21 del testo unico delle disposizioni in materia di intermediazione finanziaria",
            "IT:dlgs:1998:58",
        ),
        (
            "art. 10 del testo unico delle leggi in materia bancaria e creditizia",
            "IT:dlgs:1993:385",
        ),
        (
            "art. 146, comma 2, lettera b), numero 2), del testo unico delle leggi in materia "
            "bancaria e creditizia, di cui al decreto legislativo 1° settembre 1993, n. 385",
            "IT:dlgs:1993:385",
        ),
        ("art. 107 Tuel", "IT:dlgs:2000:267"),
        ("art. 2 CCII", "IT:dlgs:2019:14"),
        ("art. 4 St. lav.", "IT:legge:1970:300"),
        ("art. 4 st. lav.", "IT:legge:1970:300"),
        ("art. 33 cod. cons.", "IT:dlgs:2005:206"),
        ("art. 33 Cod. Cons.", "IT:dlgs:2005:206"),
        ("art. 67 l. fall.", "IT:rd:1942:267"),
        ("art. 67 l.f.", "IT:rd:1942:267"),
        ("art. 186 del Codice della strada", "IT:dlgs:1992:285"),
        ("art. 186 del Codice della Strada", "IT:dlgs:1992:285"),
        ("art. 186 C.d.S.", "IT:dlgs:1992:285"),
        ("art. 18 del Testo unico sulla sicurezza", "IT:dlgs:2008:81"),
        ("art. 18 del Testo Unico in materia di salute e sicurezza sul lavoro", "IT:dlgs:2008:81"),
        ("art. 18 del T.U. sicurezza", "IT:dlgs:2008:81"),
        ("art. 70 della legge sul diritto d'autore", "IT:legge:1941:633"),
        ("art. 70 l.d.a.", "IT:legge:1941:633"),
        ("art. 70 l. aut.", "IT:legge:1941:633"),
        ("art. 2 della legge sul procedimento amministrativo", "IT:legge:1990:241"),
        ("art. 1 DL 127/2021", "IT:dl:2021:127"),
        ("art. 46 del D.P.R. n. 445 del 28/12/2000", "IT:dpr:2000:445"),
    ],
)
def test_italian_names_and_short_forms(written, key):
    [ref] = extract_references(f"Si applica il GDPR. Si veda anche l'{written}.")
    assert ref.act is not None and ref.act.key == key and not ref.act_inferred, written


@pytest.mark.parametrize(
    "text",
    [
        "Art. 12 - Hot tub rules",
        "art. 5: il prezzo è di 5 euro cad.",
        "art. 9 del tub di scarico",
    ],
)
def test_initials_with_another_meaning_stay_what_they_are(text):
    assert mentioned_acts(text) == []


@pytest.mark.parametrize(
    ("written", "key"),
    [
        ("art. 130 D.Lgs. n° 196/2003", "IT:dlgs:2003:196"),
        ("art. 4 L. 300 del 1970", "IT:legge:1970:300"),
        ("art. 4 Statuto Lavoratori", "IT:legge:1970:300"),
        ("art. 24 della Carta costituzionale", "IT:cost"),
        ("art. 2043 cc", "IT:cc"),
        ("art. 2087 cod civ", "IT:cc"),
        ("art. 640 cp", "IT:cp"),
        ("art. 163 cpc", "IT:cpc"),
        ("art. 335 cpp", "IT:cpp"),
    ],
)
def test_more_ways_italian_acts_are_written(written, key):
    [ref] = extract_references(f"Il GDPR si applica. Resta fermo l'{written}.")
    assert ref.act is not None and ref.act.key == key and not ref.act_inferred


def test_initials_without_full_stops_count_right_after_an_article_only():
    assert (
        _keys("Inviare la risposta in cc al responsabile, come dice l'art. 5 della procedura.")
        == []
    )
    assert _keys("La cp di riferimento è la numero 3.") == []


def test_the_number_alone_of_a_law_named_with_its_year_in_words():
    text = (
        "Il d.lgs. 81/2008 tutela la sicurezza. La legge 81 del 2017 regola il lavoro agile: "
        "si veda l'art. 18 della legge 81."
    )
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == "IT:legge:2017:81"


def test_decree_231_and_the_other_decree_231():
    # "Il Decreto 231" is the name in use of the decree of 2001: alone, and before any
    # other decree 231 is named.
    for text in (
        "Il Modello segue l'art. 6 del Decreto 231.",
        "Il Modello segue l'art. 6 del Decreto 231. L'adeguata verifica segue il d.lgs. 21 "
        "novembre 2007, n. 231.",
        "Valgono il d.lgs. 231/2001 e il d.lgs. 231/2007. Il Modello segue l'art. 6 del Decreto "
        "231.",
    ):
        ref = extract_references(text)[0 if text.startswith("Il Modello") else -1]
        assert ref.act is not None and ref.act.key == "IT:dlgs:2001:231", text
    # After the decree of 2007 alone, in a note of a bank, it may be either: no act, and
    # not the name of something the check does not know.
    text = "Il d.lgs. 231/2007 vale per la banca. La segnalazione segue l'art. 35 del Decreto 231."
    [ref] = extract_references(text)
    assert ref.act is None and not ref.other and not ref.maybe_other
    # "Il D.Lgs. 231" is a number cut short: the legislative decree 231 the document names.
    text = (
        "Il d.lgs. 231/2007 impone l'adeguata verifica. Ai sensi dell'art. 3 del D.Lgs. 231 il "
        "cliente è identificato."
    )
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == "IT:dlgs:2007:231"
    # With both named in full, nobody says which: no act, and not the name of something
    # the check does not know (the outcome was "Atto che il controllo non legge").
    text = "Il d.lgs. 231/2001 e il d.lgs. 231/2007. Si veda l'art. 3 del D.Lgs. 231."
    [ref] = extract_references(text)
    assert ref.act is None and not ref.other and not ref.maybe_other
    # The same for a number that no act named in full gives a year to.
    [ref] = extract_references("Si applica il GDPR. Si veda l'art. 18 del Decreto 81.")
    assert ref.act is None and not ref.other


# ─── Italian acts in a document in English ───────────────────────────


@pytest.mark.parametrize(
    ("written", "key"),
    [
        ("Articles 1341 and 1342 of the Italian Civil Code", "IT:cc"),
        ("Article 640 of the Italian Criminal Code", "IT:cp"),
        ("Article 640 of the Italian Penal Code", "IT:cp"),
        ("Article 163 of the Italian Code of Civil Procedure", "IT:cpc"),
        ("Article 335 of the Italian Code of Criminal Procedure", "IT:cpp"),
        ("Article 41 of the Italian Constitution", "IT:cost"),
        ("Article 52 of the Italian Consumer Code", "IT:dlgs:2005:206"),
        ("Article 130 of the Italian Privacy Code", "IT:dlgs:2003:196"),
        ("Article 130 of the Italian Data Protection Code", "IT:dlgs:2003:196"),
        ("Article 4 of the Italian Workers' Statute", "IT:legge:1970:300"),
        ("Article 6 of Italian Legislative Decree No. 231/2001", "IT:dlgs:2001:231"),
        ("Article 6 of Italian Legislative Decree 231/2001", "IT:dlgs:2001:231"),
        ("Article 4 of Italian Law No. 300/1970", "IT:legge:1970:300"),
        ("Article 46 of Italian Presidential Decree No. 445/2000", "IT:dpr:2000:445"),
        ("Article 1 of Italian Decree-Law No. 127/2021", "IT:dl:2021:127"),
    ],
)
def test_italian_acts_as_english_writes_them(written, key):
    [ref] = extract_references(f"The GDPR applies. See also {written}.")
    assert ref.act is not None and ref.act.key == key and not ref.act_inferred, written


def test_a_law_cited_in_english_is_italian_where_the_document_says_so():
    # The document names Italy, on the line of the act or elsewhere.
    [ref] = extract_references(
        "The GDPR applies. In Italy this is done within the limits of Article 4 of Law No. "
        "300/1970 (the Workers' Statute)."
    )
    assert ref.act is not None and ref.act.key == "IT:legge:1970:300"
    [ref] = extract_references(
        "The tool is used by an Italian employer.\nIn that case Article 4 of Law No. 300/1970 "
        '(the "Workers\' Statute") requires a prior agreement.'
    )
    assert ref.act is not None and ref.act.key == "IT:legge:1970:300"
    # Another country before the act says whose law it is.
    assert _OTHER_COUNTRY_RE.search("as required by Spanish ")
    assert _OTHER_COUNTRY_RE.search("under French ")
    assert not _OTHER_COUNTRY_RE.search("Under ")
    assert not _OTHER_COUNTRY_RE.search("pursuant to ")
    # With its date, as the law is cited in full.
    [act] = mentioned_acts("Italian Law No. 300 of 20 May 1970 protects workers.")
    assert act.key == "IT:legge:1970:300" and act.date == "1970-05-20"
    # A legislative decree is Italian when the document names Italy anywhere.
    [ref] = extract_references(
        "Provider is an Italian company.\nMarketing e-mails follow Article 130(4) of "
        "Legislative Decree No. 196/2003."
    )
    assert ref.act is not None and ref.act.key == "IT:dlgs:2003:196"
    assert ref.provisions[0].paragraphs == ("4",)


@pytest.mark.parametrize(
    "written",
    [
        "Law No. 300/1970",
        "Legislative Decree No. 196/2003",
        "Presidential Decree No. 445/2000",
    ],
)
def test_a_law_cited_in_english_may_be_any_countrys(written):
    # Nothing says Italy: the act is not read as Italian, and the article stays its own.
    text = f"The GDPR applies. See also Article 4 of {written}."
    assert _keys(text) == [GDPR]
    [ref] = extract_references(text)
    assert ref.act is None and ref.other == written


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # The country named last before the act, on its line.
        (
            "Applicable laws: Italy: Legislative Decree No. 196/2003; Portugal: Law No. 58/2019. "
            "Under Article 5 of Law No. 58/2019, consent is required.",
            [None],
        ),
        (
            "Our Italian branch complies with Legislative Decree No. 196/2003. In Spain, "
            "Article 5 of Royal Decree 1720/2007 applied.",
            [None],
        ),
        (
            "The Company is based in Italy. In Poland, Article 4 of Law No. 1000/2018 applies.",
            [None],
        ),
        # An act with its number in a document that names Italy, and another country
        # elsewhere, is still Italian.
        (
            "The Company is based in Italy.\nFrench law adds a duty to inform candidates.\n"
            "Article 4 of Law No. 300/1970 requires an agreement with the works council.",
            ["IT:legge:1970:300"],
        ),
    ],
)
def test_the_country_of_a_law_cited_in_english(text, expected):
    # Until the review of 29 November 2026 "Italy" anywhere in the document made every
    # "Law No." an Italian law: Portugal's Law No. 58/2019 was checked on Normattiva.
    assert [r.act.key if r.act else None for r in extract_references(text)] == expected


def test_a_code_named_in_english_without_its_country():
    text = "Italian law applies. Liability is governed by Article 1218 of the Civil Code."
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == "IT:cc"
    # No country at all, or another one as well: whose civil code is not said.
    for text in (
        "Liability is governed by Article 1218 of the Civil Code.",
        "The parties are in Italy and in France. Liability is governed by Article 1218 of the "
        "Civil Code.",
    ):
        [ref] = extract_references(text)
        assert ref.act is None and ref.other == "Civil Code"


# ─── Initials followed by "svizzero" or "militare" ───────────────────


@pytest.mark.parametrize(
    "written",
    ["c.c. svizzero", "Cod. Civ. svizzero", "c.p. militare di pace", "cod. pen. militare di pace"],
)
def test_initials_of_a_code_of_switzerland_or_of_the_armed_forces(written):
    # Article 1 of the Swiss civil code (RS 210) and article 1 of the military criminal
    # code of peace (r.d. 303/1941) were read on Fedlex and on Normattiva on 29 November
    # 2026.
    assert mentioned_acts(f"Si veda l'art. 1 {written}.") == [], written


@pytest.mark.parametrize(
    ("text", "key"),
    [
        # A capital begins the next sentence: the code before it is the Italian one.
        ("Si procede per l'art. 640 c.p. Militare in servizio, l'imputato era solo.", "IT:cp"),
        ("L'attore agisce ex art. 2043 c.c. Svizzero è anche il convenuto.", "IT:cc"),
    ],
)
def test_a_sentence_that_begins_after_the_initials(text, key):
    assert extract_references(text)[0].act.key == key


@pytest.mark.parametrize(
    "name",
    [
        "Codice civile francese",
        "Codice Civile tedesco",
        "Codice penale spagnolo",
        "Codice civile elvetico",
    ],
)
def test_a_code_of_another_country_is_not_the_italian_one(name):
    assert mentioned_acts(f"Il contratto è retto dal {name}.") == []


# ─── Names a document defines ────────────────────────────────────────


def test_a_name_defined_without_quotation_marks():
    refs = extract_references(
        "Il d.lgs. 231/2001 (di seguito: Decreto) e il Regolamento (UE) 2016/679 (nel seguito, "
        "il Regolamento) si applicano alla Società.\n"
        "Si vedano l'art. 6 del Decreto e l'art. 32 del Regolamento."
    )
    assert [(r.act.key, r.act_inferred) for r in refs] == [
        ("IT:dlgs:2001:231", False),
        (GDPR, False),
    ]


def test_a_defined_name_with_another_word_is_another_name():
    refs = extract_references(
        "Il Regolamento (UE) 2016/679 (di seguito «Regolamento») si applica.\n"
        "Si vedano l'art. 32 del Regolamento, l'art. 28 del Regolamento DORA e l'art. 9 del "
        "Regolamento interno."
    )
    acts = [r.act.key if r.act else None for r in refs]
    assert acts == [GDPR, DORA, None]
    assert refs[2].other == "Regolamento interno"


def test_a_name_defined_after_the_title_of_the_act():
    # The titles are the official ones, read on EUR-Lex on 29 November 2026.
    refs = extract_references(
        "The Policy implements Regulation (EU) 2024/1689 laying down harmonised rules on "
        'artificial intelligence (the "AI Act" or the "Regulation"). The GDPR applies too.\n'
        "Nobody may use AI for a practice prohibited by Article 5 of the Regulation."
    )
    assert [(r.act.key, r.act_inferred) for r in refs] == [(AI_ACT, False)]
    refs = extract_references(
        "Il Regolamento (UE) 2016/679 del Parlamento europeo e del Consiglio, del 27 aprile "
        "2016, relativo alla protezione delle persone fisiche con riguardo al trattamento dei "
        "dati personali, nonché alla libera circolazione di tali dati e che abroga la direttiva "
        "95/46/CE (regolamento generale sulla protezione dei dati) (di seguito «Regolamento») si "
        "applica con il Regolamento (UE) 2024/1689.\n"
        "Si veda l'art. 5 del Regolamento."
    )
    assert [(r.act.key, r.act_inferred) for r in refs] == [(GDPR, False)]


def test_a_name_defined_after_other_words_is_not_the_acts():
    # "Fornitore" is the supplier, not a name of the regulation named before it.
    [ref] = extract_references(
        "Il Regolamento (UE) 2016/679 si applica al fornitore dei servizi (di seguito "
        "«Fornitore»), con il Codice privacy.\n"
        "Risponde il Fornitore, art. 28."
    )
    assert ref.act is None


def test_the_number_alone_of_an_act_named_in_full():
    text = "La Società applica il d.lgs. 81/2008. Il D.Lgs. 81 e il Decreto 81."
    assert _keys(text) == ["IT:dlgs:2008:81"]
    # Not when the document does not name it in full, or names it in full only later.
    assert _keys("La Società applica il D.Lgs. 81 e la legge 300.") == []
    assert [
        m.label for m in mentioned_acts("Il D.Lgs. 81 vale. Si applica il d.lgs. 81/2008.")
    ] == ["D.Lgs. 81/2008 (Testo unico sulla sicurezza)"]
    # "Decreto 231" is the name in use of d.lgs. 231/2001, with no other word.
    assert _keys("Il Modello è adottato ai sensi del Decreto 231.") == ["IT:dlgs:2001:231"]
    assert _keys("Il Modello è adottato ai sensi del D.Lgs. 231.") == ["IT:dlgs:2001:231"]


def test_initials_between_brackets_after_an_act_are_its_name():
    # "TUE" is the Treaty on European Union, unless the document says what it stands for.
    text = "Il Comune applica il d.P.R. 380/2001 (TUE). Il permesso segue l'art. 31 TUE."
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == "IT:dpr:2001:380"
    text = "Il permesso di costruire è regolato dall'art. 10 TUE (d.P.R. 380/2001)."
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == "IT:dpr:2001:380"
    # Without that, it is the treaty.
    [ref] = extract_references("Si applica il GDPR. Si veda l'art. 6 TUE.")
    assert ref.act is not None and ref.act.key == "INT:tue"


def test_initials_defined_for_an_act_and_used_after():
    text = (
        "Ai sensi dell'art. 2, comma 1, del Decreto Legislativo 9 aprile 2008 n. 81 (di seguito "
        "TUSL), si vedano l'art. 18 TUSL e l'art. 1 del TUSL."
    )
    assert [r.act.key for r in extract_references(text) if r.act] == ["IT:dlgs:2008:81"] * 3


# ─── Articles in a row ───────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "numbers"),
    [
        ("i diritti di cui agli artt. da 15 a 18, 20 e 21 del GDPR", [15, 16, 17, 18, 20, 21]),
        ("i diritti di cui agli articoli da 15 a 22 del GDPR", list(range(15, 23))),
        ("the rights in Articles 15 to 18 and 20 to 22 of the GDPR", [15, 16, 17, 18, 20, 21, 22]),
        ("i diritti di cui agli artt. 15-18 e 20-22 del GDPR", [15, 16, 17, 18, 20, 21, 22]),
        # Not a range: "a" and "to" are words of the sentence.
        ("ai sensi dell'art. 12 a 30 giorni dalla richiesta, come vuole il GDPR", [12]),
        ("under Articles 6 to the extent the GDPR allows", [6]),
    ],
)
def test_articles_from_one_to_another_in_words(text, numbers):
    [ref] = extract_references(text)
    assert [p.key for p in ref.provisions] == [f"art:{n}" for n in numbers]
    assert ref.act is not None and ref.act.key == GDPR


@pytest.mark.parametrize(
    ("text", "numbers"),
    [
        ("Il fornitore rispetta gli artt. 5, 26, par. 7, e 50 dell'AI Act.", ["5", "26", "50"]),
        ("Articles 5, 6, and 9 of the GDPR apply.", ["5", "6", "9"]),
        (
            "Si applicano gli artt. 13 (informativa), 14 (dati non raccolti presso l'interessato) "
            "e 15 (accesso) del GDPR.",
            ["13", "14", "15"],
        ),
        # A hyphen or an "a" in a title is no range of articles.
        (
            "Si vedano gli artt. 5 (Limitazione a fini determinati), 9 (Sub-responsabili) e 28 "
            "del GDPR.",
            ["5", "9", "28"],
        ),
    ],
)
def test_a_list_of_articles_is_read_to_its_end(text, numbers):
    # Until the review of 29 November 2026 the list stopped at ", e" and at the first
    # title between brackets: the articles after it were lost without a word.
    [ref] = extract_references(text)
    assert [p.key for p in ref.provisions] == [f"art:{n}" for n in numbers]
    assert ref.act is not None and not ref.act_inferred


def test_a_single_article_is_not_read_as_a_list():
    text = "Ai sensi dell'art. 5 del GDPR, e 30 giorni dopo la firma, il contratto decorre."
    [ref] = extract_references(text)
    assert [p.key for p in ref.provisions] == ["art:5"]
    # A bracket that may hold an act ends the list: the act is not swallowed by it.
    text = "Si applicano il GDPR e l'AI Act. Si vedano gli artt. 13 (GDPR) e 14."
    assert [r.act.key for r in extract_references(text) if r.act][0] == GDPR


def test_two_names_between_straight_marks_do_not_make_a_quote_of_what_stands_between():
    # 'the "GDPR") and Article 28 of the Regulation (the "DPA"': read as a quote, the
    # reference in it was the law's own wording and was dropped.
    text = (
        'Regulation (EU) 2016/679 (the "GDPR") applies to this Data Processing Agreement (the '
        '"DPA"). Article 28 of the GDPR and Article 7 of the DPA apply.'
    )
    refs, own = split_references(text)
    assert [r.act.key for r in refs if r.act] == [GDPR]
    assert [r.raw for r in own] == ["Article 7 of the DPA"]
    assert quote_spans(text) == []


# ─── "Costituzione" ──────────────────────────────────────────────────


@pytest.mark.parametrize(
    "text",
    [
        "Si veda l'art. 3 della Costituzione.",
        "È un diritto garantito dalla Costituzione (art. 41).",
        "Il principio è sancito in Costituzione all'art. 3.",
        "ex art. 3 Costituzione",
        "ex artt. 3 e 41 Costituzione",
        "ex artt. 3, 41 Costituzione",
        "Costituzione, artt. 3 e 41",
        "Si veda l'art. 3 della Costituzione italiana.",
        "Si veda l'art. 3 della Costituzione della Repubblica.",
        "AI SENSI DELL'ART. 41 DELLA COSTITUZIONE",
        "Si veda l'art. 41 Cost.",
    ],
)
def test_the_constitution(text):
    assert _keys(text) == ["IT:cost"], text
    assert extract_references(text)[0].act.key == "IT:cost"


@pytest.mark.parametrize(
    "text",
    [
        "Art. 1 - Costituzione e denominazione",
        "Art. 1 (Costituzione)",
        "Art. 1 Costituzione e sede",
        "ARTICOLO 1 - COSTITUZIONE",
        "Art. 12 - Costituzione dell'Assemblea",
        "Art. 8 - Costituzione in mora",
        "La Costituzione della Società è avvenuta con atto notarile.",
        "Costituzione e denominazione",
        "art. 3 dell'atto di costituzione della società",
    ],
)
def test_the_setting_up_of_a_company_is_not_the_constitution(text):
    assert _keys(text) == [], text


@pytest.mark.parametrize("after", ["Costituzione e sede", "cc"])
def test_a_number_written_with_many_e_does_not_stop_the_check(after):
    # "1e0e0e0..." is one number. Read also as 1, 0, 0... joined by "e", each "e0" nearly
    # doubled the time spent looking for an article before "Costituzione" (CodeQL, 30
    # November 2026) or before bare initials like "cc" (the review, 1 December 2026). 26
    # fit in both windows: without the rule this test fails within minutes, not hours.
    text = "art. 1" + "e0" * 26 + "! " + after
    started = time.perf_counter()
    assert _keys(text) == []
    assert all(r.act is None for r in extract_references(text))
    assert time.perf_counter() - started < 2.0


@pytest.mark.parametrize("between", [", ", ", e "])
def test_the_spaces_in_a_list_of_articles_are_read_in_one_way_only(between):
    # Until 5 December 2026 the spaces after the comma, or after the "e", could be shared
    # between two "\s*" of the separator. The search for references stops at the end of the
    # list, so it cost nothing; with "\s+$" after the list every way was tried, and each
    # article more doubled the time: these 22 took more than ten seconds. Now one way.
    pattern = re.compile(_ARTICLES_RE.pattern + r"\s+$", _ARTICLES_RE.flags)
    text = "artt. " + ("1" + between) * 22 + "x"
    started = time.perf_counter()
    assert pattern.search(text) is None
    assert time.perf_counter() - started < 2.0


# ─── Annexes ─────────────────────────────────────────────────────────


def test_an_annex_named_by_a_letter_is_not_a_roman_number():
    assert extract_references("I corrispettivi sono nell'Allegato C e nell'Allegato L.") == []
    [ref] = extract_references("Il sistema rientra nell'ALLEGATO III dell'AI Act.")
    assert ref.provisions[0].key == "annex:III" and ref.act.key == AI_ACT


# ─── Found by the second review (29 November 2026) ───────────────────


@pytest.mark.parametrize(
    ("written", "key"),
    [
        ("art. 615 ter cp", "IT:cp"),
        ("art. 640-ter cp", "IT:cp"),
        ("art. 18 Stat. Lav.", "IT:legge:1970:300"),
        ("art. 3 Cost", "IT:cost"),
        ("art. 18 del D.Lgs.vo 9 aprile 2008 n. 81", "IT:dlgs:2008:81"),
        ("art. 5 del Reg.to UE 2016/679", GDPR),
    ],
)
def test_more_ways_an_act_is_cut_short(written, key):
    # Each of them left the article to the act named before: the AI Act here.
    [ref] = extract_references(f"Si applica l'AI Act. Resta fermo l'{written}, come noto.")
    assert ref.act is not None and ref.act.key == key and not ref.act_inferred


def test_cost_and_costituzione_that_are_not_the_constitution():
    assert _keys("Under Article 7. Cost overruns are borne by the Supplier.") == []
    text = "La Società in Costituzione è iscritta nel registro delle imprese. Si veda l'art. 5."
    assert "IT:cost" not in _keys(text)
    assert _keys("Il diritto alla difesa è in Costituzione (art. 24).") == ["IT:cost"]


@pytest.mark.parametrize(
    ("written", "celex"),
    [
        ("Article 2 of Commission Implementing Regulation (EU) 2024/2690", "32024R2690"),
        ("Article 4 of Commission Delegated Regulation (EU) 2024/1774", "32024R1774"),
        ("Article 1 of Delegated Regulation (EU) 2024/1774", "32024R1774"),
        ("Article 1 of Commission Implementing Decision (EU) 2021/914", "32021D0914"),
        ("Article 7 of Council Regulation (EC) No 1/2003", "32003R0001"),
    ],
)
def test_acts_of_the_commission_and_of_the_council_in_english(written, celex):
    # The words before "Regulation" were read as the name of something unknown, and the
    # article was not checked.
    [ref] = extract_references(f"The GDPR applies. See {written}.")
    assert ref.act is not None and ref.act.key == celex and not ref.act_inferred


def test_initials_in_brackets_after_an_article_and_its_act():
    # With an article before them, the initials in the brackets were read as the treaty,
    # and so was every "TUE" after.
    text = (
        "Il permesso è rilasciato ai sensi dell'art. 10 del d.P.R. 380/2001 (TUE).\n"
        "La SCIA è regolata dall'art. 22 TUE e l'agibilità dall'art. 24 del TUE."
    )
    assert [r.act.key for r in extract_references(text) if r.act] == ["IT:dpr:2001:380"] * 3
    # The treaty in full with its initials is the treaty.
    text = "Si applica il GDPR. Si veda l'art. 6 del Trattato sull'Unione europea (TUE)."
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == "INT:tue"


def test_a_name_in_words_before_the_brackets_of_its_act():
    text = (
        "Il Codice dei contratti pubblici (d.lgs. 36/2023) si applica alla gara.\n"
        "Sono esclusi gli operatori di cui all'art. 94 del Codice dei contratti pubblici e "
        "valgono i limiti dell'art. 119 del Codice in materia di subappalto."
    )
    first, second = extract_references(text)
    assert first.act is not None and first.act.key == "IT:dlgs:2023:36" and not first.act_inferred
    assert second.act is not None and second.act.key == "IT:dlgs:2023:36"
    assert second.inferred_by == "kind"
    for text in (
        "La segnalazione segue l'art. 4 del Decreto Whistleblowing (d.lgs. 24/2023); la "
        "riservatezza è tutelata dall'art. 12 del Decreto Whistleblowing.",
        "The report follows Article 4 of the Whistleblowing Decree (Legislative Decree No. "
        "24/2023), an Italian law; confidentiality is protected by Article 12 of the "
        "Whistleblowing Decree.",
    ):
        refs = extract_references(text)
        assert [r.act.key for r in refs if r.act] == ["IT:dlgs:2023:24"] * 2, text
    # Not when the words are the name of another act the check knows.
    text = "Il Codice civile (r.d. 262/1942) si applica. Il danno è risarcito ex art. 2043 del Codice civile."
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == "IT:cc"


def test_initials_of_a_role_defined_after_an_act_are_not_its_name():
    # Every "DPIA" of the document was the GDPR, and the article after it on the line too.
    text = (
        'The Controller has carried out an assessment under Article 35 of the GDPR (the "DPIA"). '
        "The AI Act also applies.\n"
        "The DPIA is updated yearly; high-risk systems are registered under Article 49."
    )
    assert [r.act.key if r.act else None for r in extract_references(text)] == [GDPR, None]


def test_the_same_law_with_words_that_say_what_the_article_is_about():
    text = (
        "Le parti richiamano l'art. 1 della Legge n. 192 del 18 giugno 1998 sulla subfornitura e "
        "l'art. 9 della stessa legge sull'abuso di dipendenza economica."
    )
    first, second = extract_references(text)
    assert first.act is not None and second.act is not None
    assert first.act.key == second.act.key == "IT:legge:1998:192"
    assert second.inferred_by == "kind"


def test_a_name_in_words_cut_short():
    text = (
        "Il Codice delle assicurazioni private (d.lgs. 209/2005) regola la distribuzione.\n"
        "L'intermediario è iscritto al registro di cui all'art. 109 del Codice delle "
        "assicurazioni private e rispetta l'art. 120 del Codice delle assicurazioni."
    )
    refs = extract_references(text)
    assert [r.act.key for r in refs if r.act] == ["IT:dlgs:2005:209"] * 2
    assert refs[1].raw == "art. 120 del Codice delle assicurazioni"


def test_decree_231_cut_short_after_one_of_two_on_its_line():
    # Both decrees are named in the document: on a line that names one of them in full,
    # "D.Lgs. 231" is that one.
    text = (
        "Il Modello richiama il D.Lgs. 231/2001; per l'antiriciclaggio vale il D.Lgs. 231/2007.\n"
        "I reati presupposto sono elencati dagli artt. 24 e seguenti del D.Lgs. 231/2001; il "
        "riciclaggio è richiamato dall'art. 25-octies del D.Lgs. 231."
    )
    refs = extract_references(text)
    assert [r.act.key for r in refs if r.act] == ["IT:dlgs:2001:231"] * 2
