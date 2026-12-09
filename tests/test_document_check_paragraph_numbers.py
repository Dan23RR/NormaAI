"""Paragraph numbers in the document check: read as the citation verifier reads them.

- A paragraph inserted by an amendment ("1 bis." alone on its line in Article 6
  of the AI Act in Italian) exists, and a quote of it is in it: before, "art. 6,
  par. 1-bis" was "Non esiste nel testo vigente", and the same quote cited as
  paragraph 1 was verified.
- Where the official text numbers a paragraph in a way the check does not read
  ("4" without the full stop in Article 6 of Directive 2013/34/EU in Italian),
  the number is not checked and the finding says so: before, "par. 4" was
  "Non esiste" and a quote of paragraph 4 cited as paragraph 3 was verified.
- An article without numbered paragraphs is its own paragraph 1: a quote of
  it cited as paragraph 1 is verified, as before.
- Numbers with a bracket in an article number the points of a list, not its
  paragraphs ("1)" to "7)" in Article 37 of Directive 2013/34/EU): "par. 3" is
  not checked, and a quote of point 3 cited as paragraph 1 is not said to be in
  it; "par. 9", neither its only paragraph nor one of its points, does not
  exist. Before: "Non esiste" for "par. 3" too, and verified.
- In an article of definitions the numbered lines are its points, "1." after
  "si intende per:" in Italian, "(1)" in English (Article 41 of Directive
  2013/34/EU): "par. 2" exists in both, and the messages call them points.
  Before: "Non esiste" in English.
- Elsewhere, numbered lines after a colon may be the items of a list (Article
  26 of Regulation (EU) No 910/2014): no cited paragraph is said to exist.
  Before: "esiste".

Offline: a stand-in for CELLAR with official wording read on CELLAR (AI Act
consolidated at 27 July 2026, Article 6, paragraphs 1 to 2; Directive 2013/34/EU
consolidated at 18 March 2026, Article 6, paragraphs 3 to 5, Articles 37 and 51,
the start of Article 41 and some lines of Article 35, and the same lines of
Articles 35 and 41 as they were on 28 May 2024;
Regulation (EU) No 910/2014 consolidated at 18 October 2024, Article 26), as
``assemble_articles`` gives it: without the consolidation marks.
"""

from __future__ import annotations

from typing import Any

from src.document_check.check import (
    CHANGED,
    MISSING,
    OTHER_PARAGRAPH,
    PARAGRAPH_UNCHECKED,
    VALID,
    VERIFIED,
    check_text,
)
from src.document_check.extract import paragraph_label
from src.document_check.official import ArticleText, TextUnavailableError, Version
from src.document_check.serialize import findings_to_json, summarize
from tests.test_document_check import _article

AI_ACT = "32024R1689"
ACCOUNTING = "32013L0034"
EIDAS = "32014R0910"
AI_ACT_6_IT = "\n".join(
    [
        "Articolo 6",
        "Regole di classificazione per i sistemi di IA ad alto rischio",
        "1. A prescindere dal fatto che sia immesso sul mercato o messo in servizio "
        "indipendentemente dai prodotti di cui alle lettere a) e b), un sistema di IA è "
        "considerato ad alto rischio se sono soddisfatte entrambe le condizioni seguenti:",
        "a) il sistema di IA è destinato a essere utilizzato come componente di sicurezza di "
        "un prodotto, o il sistema di IA è esso stesso un prodotto, disciplinato dalla "
        "normativa di armonizzazione dell'Unione elencata nell'allegato I;",
        "b) il prodotto, il cui componente di sicurezza a norma della lettera a) è il "
        "sistema di IA, o il sistema di IA stesso in quanto prodotto, è soggetto a una "
        "valutazione della conformità da parte di terzi ai fini dell'immissione sul mercato "
        "o della messa in servizio di tale prodotto ai sensi della normativa di "
        "armonizzazione dell'Unione elencata nell'allegato I.",
        "1 bis.",
        "Ai fini del presente regolamento, compreso il paragrafo 1 del presente articolo, i "
        "sistemi di IA utilizzati esclusivamente per aspetti non legati alla sicurezza come "
        "assistenza agli utenti, ottimizzazione delle prestazioni, efficienza dei servizi, "
        "automazione o praticità o controllo della qualità non sono considerati componenti "
        "di sicurezza.",
        "1 ter.",
        "In deroga al paragrafo 1 bis, i sistemi di IA il cui guasto o malfunzionamento "
        "metterebbe a rischio la salute e la sicurezza sono considerati componenti di "
        "sicurezza.",
        "1 quater.",
        "Un prodotto che deve essere sottoposto a una valutazione della conformità da parte "
        "di terzi esclusivamente a causa di rischi diversi da quelli per la salute e la "
        "sicurezza, in particolare i rischi relativi alla distribuzione dello spettro radio o "
        "alle interferenze elettromagnetiche che non incidono sulla salute e sulla sicurezza, "
        "non è considerato conforme alla condizione di cui al paragrafo 1, lettera b).",
        "2. Oltre ai sistemi di IA ad alto rischio di cui al paragrafo 1, sono considerati "
        "ad alto rischio anche i sistemi di IA di cui all'allegato III.",
    ]
)
ACCOUNTING_6_IT = "\n".join(
    [
        "Articolo 6",
        "Principi generali di bilancio",
        "3. Gli Stati membri possono esentare le imprese dagli obblighi di cui al paragrafo "
        "1, lettera h).",
        "4",
        "Gli Stati membri possono limitare l'ambito di applicazione del paragrafo 1, lettera "
        "j), alla presentazione e all\N{RIGHT SINGLE QUOTATION MARK}informativa.",
        "5. Oltre agli importi rilevati in conformità del paragrafo 1, lettera c), punto ii), "
        "gli Stati membri possono autorizzare o prescrivere che si tenga conto di tutte le "
        "passività prevedibili e delle potenziali perdite che hanno origine nel corso "
        "dell'esercizio in questione o nel corso di un esercizio precedente, anche se tali "
        "passività o perdite sono note solo tra la data di chiusura del bilancio e la data di "
        "formazione del bilancio stesso.",
    ]
)
ACCOUNTING_51_IT = (
    "Articolo 51\nSanzioni\nGli Stati membri prevedono sanzioni applicabili alle violazioni "
    "delle disposizioni nazionali adottate in conformità della presente direttiva e adottano "
    "tutte le misure necessarie per assicurarne l'applicazione. Le sanzioni previste sono "
    "efficaci, proporzionate e dissuasive."
)
# The start of Article 41 of Directive 2013/34/EU (text in force on 18 March 2026):
# definitions numbered with the full stop after "si intende per:".
ACCOUNTING_41_IT = "\n".join(
    [
        "Articolo 41",
        "Definizioni relative alle relazioni sui pagamenti a favore dei governi",
        "Ai fini del presente capo si intende per:",
        "1. «impresa attiva nell'industria estrattiva»: impresa la cui attività comporta "
        "la ricerca, la prospezione, la scoperta, la coltivazione e l'estrazione da "
        "giacimenti di minerali, petrolio, gas naturale o altri materiali nell'ambito "
        "delle attività economiche di cui alla sezione B - divisioni 05-08, dell'allegato "
        "I del regolamento (CE) n. 1893/2006 del Parlamento europeo e del Consiglio, del "
        "20 dicembre 2006, che definisce la classificazione statistica delle attività "
        "economiche NACE Revisione 2 (33);",
        "2. «impresa che utilizza aree forestali primarie»: impresa che svolge attività "
        "di cui alla sezione A - divisione 02, gruppo 02.2, dell'allegato I del "
        "regolamento (CE) n. 1893/2006, in foreste primarie;",
        "3. «governo»: qualsiasi autorità nazionale, regionale o locale di uno Stato "
        "membro o di un paese terzo. Comprende ministeri, organismi governativi o imprese "
        "figlie dalla suddetta autorità secondo le modalità di cui all'articolo 22, "
        "paragrafi da 1 a 6, della presente direttiva;",
    ]
)
QUOTE_1_BIS = (
    "i sistemi di IA utilizzati esclusivamente per aspetti non legati alla sicurezza come "
    "assistenza agli utenti"
)
QUOTE_4 = (
    "Gli Stati membri possono limitare l'ambito di applicazione del paragrafo 1, lettera j), "
    "alla presentazione"
)


# The start of Article 41 of Directive 2013/34/EU in English (18 March 2026):
# the same definitions numbered with a bracket.
ACCOUNTING_41_EN = "\n".join(
    [
        "Article 41",
        "Definitions relating to reporting on payments to governments",
        "For the purpose of this Chapter, the following definitions shall apply:",
        "(1) \N{LEFT SINGLE QUOTATION MARK}undertaking active in the extractive industry\N{RIGHT SINGLE QUOTATION MARK} means an undertaking with "
        "any activity involving the exploration, prospection, discovery, development, and "
        "extraction of minerals, oil, natural gas deposits or other materials, within the "
        "economic activities listed in Section B, Divisions 05 to 08 of Annex I to "
        "Regulation (EC) No 1893/2006 of the European Parliament and of the Council of 20 "
        "December 2006 establishing the statistical classification of economic activities "
        "NACE Revision 2 (33);",
        "(2) \N{LEFT SINGLE QUOTATION MARK}undertaking active in the logging of primary forests\N{RIGHT SINGLE QUOTATION MARK} means an undertaking "
        "with activities as referred to in Section A, Division 02, Group 02.2 of Annex I "
        "to Regulation (EC) No 1893/2006, in primary forests;",
        "(3) \N{LEFT SINGLE QUOTATION MARK}government\N{RIGHT SINGLE QUOTATION MARK} means any national, regional or local authority of a Member "
        "State or of a third country. It includes a department, agency or undertaking "
        "controlled by that authority as laid down in Article 22(1) to (6) of this "
        "Directive;",
    ]
)

# The same start in the text in force on 28 May 2024: only a footnote number
# differs ("(32)", now "(33)").
ACCOUNTING_41_IT_THEN = "\n".join(
    [
        "Articolo 41",
        "Definizioni relative alle relazioni sui pagamenti a favore dei governi",
        "Ai fini del presente capo si intende per:",
        "1. «impresa attiva nell'industria estrattiva»: impresa la cui attività comporta "
        "la ricerca, la prospezione, la scoperta, la coltivazione e l'estrazione da "
        "giacimenti di minerali, petrolio, gas naturale o altri materiali nell'ambito "
        "delle attività economiche di cui alla sezione B - divisioni 05-08, dell'allegato "
        "I del regolamento (CE) n. 1893/2006 del Parlamento europeo e del Consiglio, del "
        "20 dicembre 2006, che definisce la classificazione statistica delle attività "
        "economiche NACE Revisione 2 (32);",
        "2. «impresa che utilizza aree forestali primarie»: impresa che svolge attività "
        "di cui alla sezione A - divisione 02, gruppo 02.2, dell'allegato I del "
        "regolamento (CE) n. 1893/2006, in foreste primarie;",
        "3. «governo»: qualsiasi autorità nazionale, regionale o locale di uno Stato "
        "membro o di un paese terzo. Comprende ministeri, organismi governativi o imprese "
        "figlie dalla suddetta autorità secondo le modalità di cui all'articolo 22, "
        "paragrafi da 1 a 6, della presente direttiva;",
    ]
)


# Article 37 of Directive 2013/34/EU (18 March 2026): one paragraph, and a list
# of points "1)" to "7)".
ACCOUNTING_37_IT = "\n".join(
    [
        "Articolo 37",
        "Esenzioni a favore delle imprese figlie",
        "In deroga alle disposizioni delle direttive 2009/101/CE e 2012/30/UE, gli Stati "
        "membri non sono obbligati ad applicare alle imprese figlie soggette alla loro "
        "legislazione nazionale le disposizioni della presente direttiva concernenti il "
        "contenuto, la revisione legale e la pubblicità dei bilanci d\N{RIGHT SINGLE QUOTATION MARK}esercizio e la "
        "relazione sulla gestione, se sono soddisfatte le seguenti condizioni:",
        "1)",
        "l'impresa madre è soggetta alla legislazione di uno Stato membro;",
        "2)",
        "tutti gli azionisti o i soci dell'impresa figlia si sono dichiarati d'accordo "
        "sull'esenzione di cui sopra per ciascun esercizio finanziario in cui essa si "
        "applica;",
        "3)",
        "l'impresa madre si è dichiarata garante degli impegni assunti dall'impresa figlia;",
        "4)",
        "le dichiarazioni di cui ai punti 2 e 3 del presente articolo sono oggetto di una "
        "pubblicità da parte dell'impresa figlia secondo le modalità previste dalla "
        "legislazione dello Stato membro conformemente al capo 2 della direttiva "
        "2009/101/CE;",
        "5)",
        "l'impresa figlia è inclusa nel bilancio consolidato redatto dall'impresa madre "
        "conformemente alla presente direttiva;",
        "6)",
        "l'esenzione è menzionata nella nota integrativa consolidata redatta dall'impresa madre; e",
        "7)",
        "il bilancio consolidato di cui al punto 5 del presente articolo, la relazione "
        "sulla gestione consolidata e la relazione di revisione sono oggetto di "
        "pubblicità da parte dell'impresa figlia secondo le modalità previste dalla "
        "legislazione dello Stato membro conformemente al capo 2 della direttiva "
        "2009/101/CE.",
    ]
)


# Article 35 of Directive 2013/34/EU (18 March 2026), which quotes Article 28 of
# another directive with its paragraphs: its first lines, and the one that
# changed after 28 May 2024.
ACCOUNTING_35_IT = "\n".join(
    [
        "Articolo 35",
        "Modifica della direttiva 2006/43/CE relativamente alla relazione di revisione",
        "L'articolo 28 della direttiva 2006/48/CE è così modificato:",
        "«Articolo 28",
        "Relazioni di revisione",
        "1. La relazione di revisione contiene:",
        "e) il giudizio e la dichiarazione di cui all'articolo 34, paragrafo 1, secondo "
        "comma, della direttiva 2013/34/UE del Parlamento Europeo e del consiglio del 26 "
        "giugno 2013 relativa ai bilanci d\N{RIGHT SINGLE QUOTATION MARK}esercizio, ai bilanci consolidati e alle "
        "relative relazioni di talune tipologie di imprese, recante modifica della "
        "direttiva 2006/43/CE del Parlamento europeo e del Consiglio e abrogazione delle "
        "direttive 78/660/CEE e 83/349/CEE del Consiglio (31).",
    ]
)


# The same lines in the text in force on 28 May 2024.
ACCOUNTING_35_IT_THEN = "\n".join(
    [
        "Articolo 35",
        "Modifica della direttiva 2006/43/CE relativamente alla relazione di revisione",
        "L'articolo 28 della direttiva 2006/48/CE è così modificato:",
        "«Articolo 28",
        "Relazioni di revisione",
        "1. La relazione di revisione contiene:",
        "e) il giudizio e la dichiarazione di cui all'articolo 34, paragrafo 1, secondo "
        "comma, della direttiva 2013/34/UE del Parlamento Europeo e del consiglio del 26 "
        "giugno 2013 relativa ai bilanci d\N{RIGHT SINGLE QUOTATION MARK}esercizio, ai bilanci consolidati e alle "
        "relative relazioni di talune tipologie di imprese, recante modifica della "
        "direttiva 2006/43/CE del Parlamento europeo e del Consiglio e abrogazione delle "
        "direttive 78/660/CEE e 83/349/CEE del Consiglio (30).",
    ]
)


# Article 26 of Regulation (EU) No 910/2014 (eIDAS) in Italian (18 October
# 2024): a list after "requisiti:", then paragraph "2.".
EIDAS_26_IT = "\n".join(
    [
        "Articolo 26",
        "Requisiti di una firma elettronica avanzata",
        "Una firma elettronica avanzata soddisfa i seguenti requisiti:",
        "a) è connessa unicamente al firmatario;",
        "b) è idonea a identificare il firmatario;",
        "c) è creata mediante dati per la creazione di una firma elettronica che il "
        "firmatario può, con un elevato livello di sicurezza, utilizzare sotto il proprio "
        "esclusivo controllo; e",
        "d) è collegata ai dati sottoscritti in modo da consentire l\N{RIGHT SINGLE QUOTATION MARK}identificazione di "
        "ogni successiva modifica di tali dati.",
        "2. Entro il 21 maggio 2026 la Commissione valuta la necessità di adottare atti "
        "di esecuzione per stabilire un elenco di norme di riferimento e, se necessario, "
        "stabilire specifiche e procedure applicabili alle firme elettroniche avanzate. "
        "Sulla base di tale valutazione, la Commissione può adottare tali atti di "
        "esecuzione. Si presume che i requisiti delle firme elettroniche avanzate siano "
        "stati rispettati ove una firma elettronica avanzata sia conforme a tali norme, "
        "specifiche e procedure. Tali atti di esecuzione sono adottati secondo la "
        "procedura d\N{RIGHT SINGLE QUOTATION MARK}esame di cui all\N{RIGHT SINGLE QUOTATION MARK}articolo 48, paragrafo 2.",
    ]
)


class Source:
    """CELLAR stand-in: the articles above, in Italian."""

    VERSIONS = {
        AI_ACT: [Version(AI_ACT, None), Version("02024R1689-20260727", "2026-07-27")],
        EIDAS: [Version(EIDAS, None), Version("02014R0910-20241018", "2024-10-18")],
        ACCOUNTING: [Version(ACCOUNTING, None), Version("02013L0034-20260318", "2026-03-18")],
    }

    def versions(self, celex: str) -> list[Version]:
        if celex not in self.VERSIONS:
            raise TextUnavailableError(f"elenco delle versioni di {celex} non disponibile")
        return self.VERSIONS[celex]

    def articles(self, version: Version, lang: str) -> list[ArticleText]:
        if lang.upper() != "IT":
            raise TextUnavailableError(f"CELLAR non ha il testo di {version.celex} in {lang}")
        if version.celex.startswith("02024R1689") or version.celex == AI_ACT:
            return [_article("Art. 6", AI_ACT_6_IT)]
        if version.celex.startswith("02014R0910") or version.celex == EIDAS:
            return [_article("Art. 26", EIDAS_26_IT)]
        return [
            _article("Art. 6", ACCOUNTING_6_IT),
            _article("Art. 35", ACCOUNTING_35_IT),
            _article("Art. 37", ACCOUNTING_37_IT),
            _article("Art. 41", ACCOUNTING_41_IT),
            _article("Art. 51", ACCOUNTING_51_IT),
        ]


def _one(text: str) -> Any:
    check = check_text(text, Source(), today="2026-12-09")
    assert len(check.findings) == 1, [f.reference.raw for f in check.findings]
    return check.findings[0]


def test_an_inserted_paragraph_exists_and_holds_its_quote():
    f = _one(
        f"L'art. 6, par. 1-bis, del Regolamento (UE) 2024/1689 stabilisce che «{QUOTE_1_BIS}»."
    )
    assert f.status is VERIFIED, f.messages
    assert "La citazione è nel testo vigente, parola per parola." in f.messages


def test_a_quote_of_an_inserted_paragraph_cited_as_paragraph_1():
    f = _one(f"L'art. 6, par. 1, del Regolamento (UE) 2024/1689 stabilisce che «{QUOTE_1_BIS}».")
    assert f.status is OTHER_PARAGRAPH, f.messages
    assert any("ma nel par. 1-bis, non nel par. 1 citato" in m for m in f.messages)


def test_a_paragraph_numbered_without_the_full_stop_is_not_called_missing():
    f = _one("Vedi l'art. 6, par. 4, della direttiva 2013/34/UE.")
    assert f.status is PARAGRAPH_UNCHECKED, f.messages
    assert f.status.group == "controllare"
    assert any(
        "L'esistenza del paragrafo 4 non si può controllare" in m
        and "il testo ufficiale scrive il numero 4 senza il punto" in m
        for m in f.messages
    )
    [item] = findings_to_json(
        check_text("Art. 6, par. 4, direttiva 2013/34/UE.", Source(), today="2026-12-09"), {}
    )
    assert item["status"] == {
        "code": "paragrafo_da_controllare",
        "label": "Numero del paragrafo da controllare",
    }
    assert summarize([item])[0] == "controllare"


def test_a_quote_where_the_numbers_cannot_be_checked_is_not_verified():
    f = _one(f"Secondo l'art. 6, par. 3, della direttiva 2013/34/UE, «{QUOTE_4}».")
    assert f.status is PARAGRAPH_UNCHECKED, f.messages
    assert any(
        "ma non si può controllare che sia nel par. 3 citato: il testo ufficiale scrive il "
        "numero 4 senza il punto" in m
        for m in f.messages
    )


def test_an_article_without_numbered_paragraphs_is_its_own_paragraph_1():
    quote = "Gli Stati membri prevedono sanzioni applicabili alle violazioni delle disposizioni"
    f = _one(f"L'art. 51, par. 1, della direttiva 2013/34/UE dispone che «{quote}».")
    assert f.status is VERIFIED, f.messages
    assert "La citazione è nel testo vigente, parola per parola." in f.messages
    other = _one(f"L'art. 51, par. 2, della direttiva 2013/34/UE dispone che «{quote}».")
    assert other.status is MISSING, other.messages
    # The existence check says why; not "but in par. 1" of an article without
    # numbered paragraphs.
    assert "La citazione è nel testo vigente, parola per parola." in other.messages
    assert not any("par. 1" in m for m in other.messages), other.messages


def test_paragraph_labels():
    assert paragraph_label("1bis") == "1-bis"
    assert paragraph_label("1 bis") == "1-bis"
    assert paragraph_label("2quater") == "2-quater"
    assert paragraph_label("1a") == "1a"
    assert paragraph_label("12") == "12"


def test_numbered_lines_after_a_colon_do_not_say_a_paragraph_exists():
    # Article 26 of eIDAS: a list after "requisiti:", then "2.", here a paragraph,
    # which the check cannot tell from an item of a list. Before (main): "esiste".
    f = _one("Vedi l'art. 26, par. 2, del regolamento (UE) n. 910/2014.")
    assert f.status is PARAGRAPH_UNCHECKED, f.messages
    assert any(
        "L'esistenza del paragrafo 2 non si può controllare" in m
        and "possono essere le voci di un elenco" in m
        for m in f.messages
    ), f.messages


def test_a_quote_across_two_paragraphs_cited_with_one():
    quote = (
        "il cui guasto o malfunzionamento metterebbe a rischio la salute e la sicurezza sono "
        "considerati componenti di sicurezza. [...] Un prodotto che deve essere sottoposto a "
        "una valutazione della conformità da parte di terzi"
    )
    f = _one(f"L'art. 6, par. 1-ter, del Regolamento (UE) 2024/1689 dice «{quote}».")
    assert f.status is OTHER_PARAGRAPH, f.messages
    assert any(
        "ma in più paragrafi (parr. da 1-ter a 1-quater), non solo nel par. 1-ter citato." in m
        for m in f.messages
    ), f.messages


EARLIER = Version("02013L0034-20240528", "2024-05-28")


class EarlierSource(Source):
    """The same, with an earlier version of Article 6 of Directive 2013/34/EU."""

    def __init__(self, earlier_6: str) -> None:
        self.earlier_6 = earlier_6

    def versions(self, celex: str) -> list[Version]:
        versions = super().versions(celex)
        return [versions[0], EARLIER, *versions[1:]] if celex == ACCOUNTING else versions

    def articles(self, version: Version, lang: str) -> list[ArticleText]:
        if version == EARLIER:
            return [
                _article("Art. 6", self.earlier_6),
                _article("Art. 35", ACCOUNTING_35_IT_THEN),
                _article("Art. 41", ACCOUNTING_41_IT_THEN),
                _article("Art. 51", ACCOUNTING_51_IT),
            ]
        return super().articles(version, lang)


def test_a_change_after_the_document_date_where_the_numbers_cannot_be_read():
    # Article 6 writes "4" without the full stop: paragraph 3 as read runs on to
    # paragraph 5. An earlier version with another paragraph 5, or 3, made for the
    # test as in test_document_check: paragraph 3 as it was, or not to be told.
    lines = ACCOUNTING_6_IT.split("\n")
    assert lines[2].startswith("3. ") and lines[-1].startswith("5. ")
    text = "Vedi l'art. 6, par. 3, della direttiva 2013/34/UE."
    earlier_5 = "\n".join([*lines[:-1], "5. Testo del paragrafo cinque, prima."])
    earlier_3 = "\n".join([*lines[:2], "3. Testo del paragrafo tre, prima.", *lines[3:]])

    f = check_text(text, EarlierSource(earlier_5), today="2026-12-09", document_date="2025-06-01")
    (finding,) = f.findings
    assert finding.status is VALID, finding.messages
    assert (
        "Art. 6 è cambiato dopo la data del documento (01/06/2025), ma non nella parte citata."
        in (finding.messages)
    )
    f = check_text(text, EarlierSource(earlier_3), today="2026-12-09", document_date="2025-06-01")
    (finding,) = f.findings
    assert finding.status is CHANGED, finding.messages
    assert any(
        "Non si può controllare se è cambiata la parte citata: il testo ufficiale scrive il "
        "numero 4 senza il punto." in m
        for m in finding.messages
    ), finding.messages


class EarlierArticleSource(Source):
    """The same, with an earlier version of one article of Directive 2013/34/EU."""

    def __init__(self, label: str, earlier: str) -> None:
        self.label, self.earlier = label, earlier

    def versions(self, celex: str) -> list[Version]:
        versions = super().versions(celex)
        return [versions[0], EARLIER, *versions[1:]] if celex == ACCOUNTING else versions

    def articles(self, version: Version, lang: str) -> list[ArticleText]:
        if version == EARLIER:
            return [_article(self.label, self.earlier)]
        return super().articles(version, lang)


class EnglishSource(Source):
    """The same, with Article 41 of Directive 2013/34/EU in English."""

    def articles(self, version: Version, lang: str) -> list[ArticleText]:
        if lang.upper() == "EN" and version.celex.startswith("02013L0034"):
            return [_article("Art. 41", ACCOUNTING_41_EN)]
        return super().articles(version, lang)


def test_the_definitions_of_an_article_in_italian_and_in_english():
    # Article 41 numbers its definitions "1." after "si intende per:" in Italian,
    # "(1)" in English: its points, which "par. 2" names, in both. Before (main):
    # "par. 2" existed in Italian and did not in English.
    english = "See Article 41, paragraph {}, of Directive 2013/34/EU."
    italian = "Vedi l'art. 41, par. {}, della direttiva 2013/34/UE."
    for number, status in (("2", VALID), ("9", MISSING)):
        (en,) = check_text(english.format(number), EnglishSource(), today="2026-12-09").findings
        it = _one(italian.format(number))
        assert en.status is status and it.status is status, (en.messages, it.messages)
    missing = (
        "Il punto 9 non esiste nel testo consolidato al 18/03/2026: l'art. 41 ha i punti da 1 a 3."
    )
    assert missing in it.messages and missing in en.messages, (it.messages, en.messages)
    quote = (
        "qualsiasi autorità nazionale, regionale o locale di uno Stato membro o di un paese terzo"
    )
    f = _one(f"L'art. 41, par. 2, della direttiva 2013/34/UE definisce il governo come «{quote}».")
    assert f.status is OTHER_PARAGRAPH, f.messages
    assert any("ma nel punto 3, non nel par. 2 citato." in m for m in f.messages), f.messages
    # An inserted number as it is written: "4-bis".
    g = _one("Vedi l'art. 41, par. 4-bis, della direttiva 2013/34/UE.")
    assert (
        "Il punto 4-bis non esiste nel testo consolidato al 18/03/2026: l'art. 41 ha i punti "
        "da 1 a 3." in g.messages
    ), g.messages


def test_a_change_after_the_document_date_in_another_point():
    # Article 41 changed after 28 May 2024 in its point 1 only (a footnote number).
    source = EarlierSource(ACCOUNTING_6_IT)
    text = "Vedi l'art. 41, par. 2, della direttiva 2013/34/UE."
    (f,) = check_text(text, source, today="2026-12-09", document_date="2025-06-01").findings
    assert f.status is VALID, f.messages
    assert (
        "Art. 41 è cambiato dopo la data del documento (01/06/2025), ma non nella parte citata."
        in f.messages
    )


def test_a_change_after_the_document_date_where_no_cited_paragraph_is_sure():
    # Article 35 quotes Article 28 of another directive with its paragraphs, and
    # changed after 28 May 2024 in one line: whether the cited part changed cannot be
    # told, but the change is said.
    source = EarlierSource(ACCOUNTING_6_IT)
    text = "Vedi l'art. 35, par. 1, della direttiva 2013/34/UE."
    (f,) = check_text(text, source, today="2026-12-09", document_date="2025-06-01").findings
    assert f.status is CHANGED, f.messages
    assert any("L'esistenza del paragrafo 1 non si può controllare" in m for m in f.messages)
    assert any(
        "Art. 35 è cambiato dopo la data del documento (01/06/2025)" in m
        and "Non si può controllare se è cambiata la parte citata: l'articolo riporta il "
        "testo di un altro atto, con i suoi paragrafi."
        in m
        for m in f.messages
    ), f.messages


def test_an_article_that_numbers_the_points_of_a_list():
    # One paragraph, and the points "1)" to "7)". "par. 3" may be its point 3, or
    # nothing; a quote cited with "par. 1" is in its only paragraph, but maybe not in
    # its point 1; "par. 9" is neither, and does not exist. Before (main):
    # "inesistente" for "par. 3" too, and "verificata".
    f = _one("Vedi l'art. 37, par. 3, della direttiva 2013/34/UE.")
    assert f.status is PARAGRAPH_UNCHECKED, f.messages
    assert any(
        "L'esistenza del paragrafo 3 non si può controllare" in m
        and "l'articolo numera i punti di un elenco, non i paragrafi" in m
        for m in f.messages
    ), f.messages
    quote = "l'impresa madre si è dichiarata garante degli impegni assunti dall'impresa figlia"
    g = _one(f"L'art. 37, par. 1, della direttiva 2013/34/UE richiede che «{quote}».")
    assert g.status is PARAGRAPH_UNCHECKED, g.messages
    assert any(
        "ma non si può controllare che sia nel par. 1 citato: l'articolo numera i punti di un "
        "elenco, non i paragrafi." in m
        for m in g.messages
    ), g.messages
    assert _one("Vedi l'art. 37, par. 1, della direttiva 2013/34/UE.").status is VALID
    missing = (
        "Il paragrafo 9 non esiste nel testo consolidato al 18/03/2026: l'art. 37 non ha "
        "paragrafi numerati, e il suo elenco ha i punti da 1 a 7."
    )
    h = _one("Vedi l'art. 37, par. 9, della direttiva 2013/34/UE.")
    assert h.status is MISSING and missing in h.messages, h.messages
    k = _one(f"L'art. 37, par. 9, della direttiva 2013/34/UE richiede che «{quote}».")
    assert k.status is MISSING and missing in k.messages, k.messages
    assert "La citazione è nel testo vigente, parola per parola." in k.messages, k.messages
    both = _one("Vedi l'art. 37, parr. 3 e 9, della direttiva 2013/34/UE.")
    assert both.status is MISSING and missing in both.messages, both.messages
    assert any("L'esistenza del paragrafo 3 non si può controllare" in m for m in both.messages)
    m = _one(f"L'art. 37, parr. 3 e 9, della direttiva 2013/34/UE richiede che «{quote}».")
    assert m.status is MISSING and missing in m.messages, m.messages
    assert any(
        "ma non si può controllare che sia nel par. 3 citato" in text for text in m.messages
    ), m.messages


def test_a_change_after_the_document_date_in_an_article_of_points():
    # An earlier version with another point 3, made for the test as in
    # test_document_check: whether "par. 3" changed cannot be told.
    lines = ACCOUNTING_37_IT.split("\n")
    assert lines[7] == "3)"
    earlier = "\n".join([*lines[:8], "Testo del punto tre, prima.", *lines[9:]])
    source = EarlierArticleSource("Art. 37", earlier)
    text = "Vedi l'art. 37, par. 3, della direttiva 2013/34/UE."
    (f,) = check_text(text, source, today="2026-12-09", document_date="2025-06-01").findings
    assert f.status is CHANGED, f.messages
    assert any(
        "Art. 37 è cambiato dopo la data del documento (01/06/2025)" in m
        and "Non si può controllare se è cambiata la parte citata: l'articolo numera i punti "
        "di un elenco, non i paragrafi."
        in m
        for m in f.messages
    ), f.messages
