"""Letters of a list in the document check: "lett. k)" where the paragraph has a) to j).

Before, letters were read and thrown away: "art. 21, par. 2, lett. k)" of NIS2 came out
"Riferimento valido", and so did a letter Normattiva gives as repealed.

- A letter that is not in the paragraph cited is "Non esiste nel testo vigente", and the
  message says which letters the paragraph has, or that it has no list.
- A letter that is there is named in the message: "Art. 6, par. 1, lett. f) esiste".
- What cannot be told is "Lettera da controllare", never "a posto": the roman numerals of
  an inner list, a letter the text only mentions.

Offline: a stand-in for CELLAR with official wording read on CELLAR (NIS2, Article 21(2);
GDPR, Articles 6(1) and 7(1), in Italian and in English) and, for Italian law, the
wording of Article 34 of D.Lgs. 196/2003 in force until 2018, read on Normattiva.
"""

from __future__ import annotations

import time

import pytest

from src.document_check import letters
from src.document_check.check import (
    LETTER_UNCHECKED,
    MISSING,
    VALID,
    DocumentCheck,
    Finding,
    check_text,
)
from src.document_check.extract import extract_references
from src.document_check.official import ArticleText, TextUnavailableError, Version
from src.document_check.serialize import findings_to_json
from tests.documents_support import PRIVACY, FakeItalian, article

NIS2_21_IT = """Articolo 21
Misure di gestione dei rischi di cibersicurezza
2. Le misure di cui al paragrafo 1 sono basate su un approccio multirischio mirante a proteggere i sistemi informativi e di rete e il loro ambiente fisico da incidenti e comprendono almeno gli elementi seguenti:
a) politiche di analisi dei rischi e di sicurezza dei sistemi informativi;
b) gestione degli incidenti;
c) continuità operativa, come la gestione del backup e il ripristino in caso di disastro, e gestione delle crisi;
d) sicurezza della catena di approvvigionamento, compresi aspetti relativi alla sicurezza riguardanti i rapporti tra ciascun soggetto e i suoi diretti fornitori o fornitori di servizi;
e) sicurezza dell'acquisizione, dello sviluppo e della manutenzione dei sistemi informativi e di rete, compresa la gestione e la divulgazione delle vulnerabilità;
f) strategie e procedure per valutare l'efficacia delle misure di gestione dei rischi di cibersicurezza;
g) pratiche di igiene informatica di base e formazione in materia di cibersicurezza;
h) politiche e procedure relative all'uso della crittografia e, se del caso, della cifratura;
i) sicurezza delle risorse umane, strategie di controllo dell'accesso e gestione degli attivi;
j) uso di soluzioni di autenticazione a più fattori o di autenticazione continua, di comunicazioni vocali, video e testuali protette e di sistemi di comunicazione di emergenza protetti da parte del soggetto al proprio interno, se del caso."""  # noqa: E501
GDPR_6_IT = """Articolo 6
Liceità del trattamento
1. Il trattamento è lecito solo se e nella misura in cui ricorre almeno una delle seguenti condizioni:
a) l'interessato ha espresso il consenso al trattamento dei propri dati personali per una o più specifiche finalità;
b) il trattamento è necessario all'esecuzione di un contratto di cui l'interessato è parte o all'esecuzione di misure precontrattuali adottate su richiesta dello stesso;
c) il trattamento è necessario per adempiere un obbligo legale al quale è soggetto il titolare del trattamento;
d) il trattamento è necessario per la salvaguardia degli interessi vitali dell'interessato o di un'altra persona fisica;
e) il trattamento è necessario per l'esecuzione di un compito di interesse pubblico o connesso all'esercizio di pubblici poteri di cui è investito il titolare del trattamento;
f) il trattamento è necessario per il perseguimento del legittimo interesse del titolare del trattamento o di terzi, a condizione che non prevalgano gli interessi o i diritti e le libertà fondamentali dell'interessato che richiedono la protezione dei dati personali, in particolare se l'interessato è un minore.
La lettera f) del primo comma non si applica al trattamento di dati effettuato dalle autorità pubbliche nell'esecuzione dei loro compiti."""  # noqa: E501
GDPR_7_IT = """Articolo 7
Condizioni per il consenso
1. Qualora il trattamento sia basato sul consenso, il titolare del trattamento deve essere in grado di dimostrare che l'interessato ha prestato il proprio consenso al trattamento dei propri dati personali."""  # noqa: E501
GDPR_6_EN = """Article 6
Lawfulness of processing
1. Processing shall be lawful only if and to the extent that at least one of the following applies:
(a) the data subject has given consent to the processing of his or her personal data for one or more specific purposes;
(b) processing is necessary for the performance of a contract to which the data subject is party or in order to take steps at the request of the data subject prior to entering into a contract;
(c) processing is necessary for compliance with a legal obligation to which the controller is subject;
(d) processing is necessary in order to protect the vital interests of the data subject or of another natural person;
(e) processing is necessary for the performance of a task carried out in the public interest or in the exercise of official authority vested in the controller;
(f) processing is necessary for the purposes of the legitimate interests pursued by the controller or by a third party, except where such interests are overridden by the interests or fundamental rights and freedoms of the data subject which require protection of personal data, in particular where the data subject is a child."""  # noqa: E501
PRIVACY_34 = """Art. 34
Trattamenti con strumenti elettronici
1. Il trattamento di dati personali effettuato con strumenti elettronici è consentito solo se sono adottate, nei modi previsti dal disciplinare tecnico contenuto nell'allegato B), le seguenti misure minime:
a) autenticazione informatica;
b) adozione di procedure di gestione delle credenziali di autenticazione;
c) utilizzazione di un sistema di autorizzazione;
d) aggiornamento periodico dell'individuazione dell'ambito del trattamento consentito ai singoli incaricati e addetti alla gestione o alla manutenzione degli strumenti elettronici;
e) protezione degli strumenti elettronici e dei dati rispetto a trattamenti illeciti di dati, ad accessi non consentiti e a determinati programmi informatici;
f) adozione di procedure per la custodia di copie di sicurezza, il ripristino della disponibilità dei dati e dei sistemi;
g) LETTERA SOPPRESSA DAL D.L. 9 FEBBRAIO 2012, N. 5, CONVERTITO CON MODIFICAZIONI DALLA L. 4 APRILE 2012, N. 35;"""  # noqa: E501
# Invented wording: what matters is how the list is read.
INNER_LIST = (
    "Articolo 5\nPratiche vietate\n1. Sono vietate le pratiche seguenti:\na) la prima;\n"
    "b) la seconda, nei casi seguenti:\ni) il primo caso;\nii) il secondo caso;\n"
    "b bis) la terza, di cui alla lettera m) dell'allegato;\nc) la quarta."
)

NIS2, GDPR, AI_ACT = "32022L2555", "32016R0679", "32024R1689"


class Source:
    """One consolidated text for each act, and Normattiva behind it."""

    def __init__(self) -> None:
        self.italian = FakeItalian()
        self.italian.add(PRIVACY, "art:34", "Art. 34", PRIVACY_34, "2012-02-10")
        self.texts: dict[tuple[str, str], list[ArticleText]] = {
            (NIS2, "IT"): [article("Art. 21", NIS2_21_IT)],
            (GDPR, "IT"): [article("Art. 6", GDPR_6_IT), article("Art. 7", GDPR_7_IT)],
            (GDPR, "EN"): [article("Art. 6", GDPR_6_EN)],
            (AI_ACT, "IT"): [article("Art. 5", INNER_LIST)],
        }

    def versions(self, celex: str) -> list[Version]:
        if not any(act == celex for act, _ in self.texts):
            raise TextUnavailableError(f"elenco delle versioni di {celex} non disponibile")
        return [Version(f"0{celex[1:]}-20260727", "2026-07-27")]

    def articles(self, version: Version, lang: str) -> list[ArticleText]:
        return self.texts[(f"3{version.celex[1:10]}", lang)]


def check(text: str, lang: str = "IT") -> DocumentCheck:
    return check_text(text, Source(), lang=lang, today="2026-12-28")


def one(text: str, lang: str = "IT") -> Finding:
    findings = check(text, lang).findings
    assert len(findings) == 1, [f.reference.raw for f in findings]
    return findings[0]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("art. 21, par. 2, lett. k), della direttiva (UE) 2022/2555", ("k",)),
        ("art. 21, paragrafo 2, lettera k, della direttiva (UE) 2022/2555", ("k",)),
        ("art. 6, par. 1, lettere b) e f), del GDPR", ("b", "f")),
        ("art. 6, par. 1, lettere a), b), e f), del GDPR", ("a", "b", "f")),
        ("art. 6, par. 1, lett. da a) a f), del GDPR", ("a", "f")),
        ("art. 6, par. 1, primo comma, lettera f), del GDPR", ("f",)),
        ("art. 9(2)(z) del GDPR", ("z",)),
        ("Article 6(1)(b) and (f) of the GDPR", ("b", "f")),
        ("Article 6(1), points (a) to (f), of the GDPR", ("a", "f")),
        ("Article 6(1), first subparagraph, point (f), of the GDPR", ("f",)),
        ("point (g) of Article 6(1) of the GDPR", ("g",)),
        ("point (g) of the first subparagraph of Article 6(1) of the GDPR", ("g",)),
        ("la lettera g) del paragrafo 1 dell'articolo 6 del GDPR", ("g",)),
        ("le lettere b) e g) dell'art. 6 del GDPR", ("b", "g")),
        ("art. 2, comma 1, lett. b-bis), del d.lgs. 196/2003", ("bbis",)),
        ("art. 6, par. 1, del GDPR", ()),
        # A date, a number of days, a word: not a letter.
        ("art. 6 del GDPR, a pena di nullità", ()),
        ("art. 6, par. 1, del GDPR (lettera di contestazione)", ()),
    ],
)
def test_the_letters_written_with_a_reference(text: str, expected: tuple[str, ...]) -> None:
    (reference,) = extract_references(f"Si veda {text}.")
    assert reference.provisions[0].letters == expected
    # A letter does not make another provision: what is compared is the paragraph.
    assert "lett" not in reference.provisions[0].label


def test_each_article_of_a_list_has_its_own_letters() -> None:
    (reference,) = extract_references(
        "Valgono gli artt. 6, par. 1, lett. a), e 9, par. 2, lettere g) e h), del GDPR."
    )
    assert [p.letters for p in reference.provisions] == [("a",), ("g", "h")]


def test_the_letter_of_the_next_article_is_not_of_the_one_before() -> None:
    text = "See Article 12(11), point (c) of Article 24(3) of Directive 2013/34/EU."
    letters_of = {p.key: p.letters for r in extract_references(text) for p in r.provisions}
    assert letters_of == {"art:12": (), "art:24": ("c",)}


def test_a_letter_the_paragraph_does_not_have_does_not_exist() -> None:
    done = check("Le misure sono nell'art. 21, par. 2, lettera k), della direttiva (UE) 2022/2555.")
    (f,) = done.findings
    assert f.status is MISSING
    assert f.messages == [
        "Art. 21, par. 2 esiste nel testo consolidato al 27/07/2026.",
        "La lettera k) non esiste nel testo consolidato al 27/07/2026: l'art. 21, par. 2 ha le "
        "lettere da a) a j).",
    ]
    assert findings_to_json(done, {})[0]["provision"]["label"] == "art. 21, par. 2, lett. k)"


@pytest.mark.parametrize("letter", "abcdefghij")
def test_the_letters_it_has_exist(letter: str) -> None:
    f = one(f"Si veda l'art. 21, par. 2, lett. {letter}), della direttiva (UE) 2022/2555.")
    assert f.status is VALID, f.messages
    assert f.messages == [
        f"Art. 21, par. 2, lett. {letter}) esiste nel testo consolidato al 27/07/2026."
    ]


def test_one_letter_right_and_one_wrong() -> None:
    f = one("La base giuridica è l'art. 6, par. 1, lettere b) e g), del GDPR.")
    assert f.status is MISSING
    assert f.messages == [
        "Art. 6, par. 1, lett. b) esiste nel testo consolidato al 27/07/2026.",
        "La lettera g) non esiste nel testo consolidato al 27/07/2026: l'art. 6, par. 1 ha le "
        "lettere da a) a f).",
    ]


@pytest.mark.parametrize(
    ("text", "status"),
    [
        ("Processing is lawful under Article 6(1)(f) of the GDPR.", VALID),
        ("Processing is lawful under Article 6(1)(g) of the GDPR.", MISSING),
        ("Processing is lawful under point (g) of Article 6(1) of the GDPR.", MISSING),
        ("Processing is lawful under Article 6(1), points (a) and (f), of the GDPR.", VALID),
    ],
)
def test_english_forms(text: str, status: object) -> None:
    assert one(text, "EN").status is status


def test_a_letter_where_there_is_no_list() -> None:
    f = one("Il consenso segue l'art. 7, par. 1, lett. a), del GDPR.")
    assert f.status is MISSING
    assert f.messages[-1].endswith("l'art. 7, par. 1 non ha un elenco con lettere.")


def test_a_letter_repealed_on_normattiva() -> None:
    f = one("Le misure minime sono nell'art. 34, comma 1, lett. g), del d.lgs. 196/2003.")
    assert f.status is MISSING
    assert (
        "La lettera g) dell'art. 34, comma 1 risulta abrogata. Normattiva riporta: «LETTERA "
        "SOPPRESSA DAL D.L. 9 FEBBRAIO 2012, N. 5, CONVERTITO CON MODIFICAZIONI DALLA L. 4 "
        "APRILE 2012, N. 35»."
    ) in f.messages


@pytest.mark.parametrize(
    ("letter", "status"),
    [
        ("b-bis)", VALID),
        ("c)", VALID),
        ("d)", MISSING),
        # A roman numeral of the inner list, a letter of the annex the text mentions.
        ("i)", LETTER_UNCHECKED),
        ("m)", LETTER_UNCHECKED),
    ],
)
def test_what_cannot_be_told_is_said_to_be_so(letter: str, status: object) -> None:
    f = one(f"Si veda l'art. 5, par. 1, lett. {letter}, del regolamento (UE) 2024/1689.")
    assert f.status is status, f.messages


def test_letters_skipped_in_an_italian_list_are_named() -> None:
    read = letters.official("1. Elenco:\na) uno;\nh) due;\ni) tre;\nl) quattro;\nz) cinque.")
    assert read.has("k") is False
    assert read.it_has(["k"]) == "ha le lettere da a) a z), senza k)"


def test_a_list_cut_by_a_page_is_not_read_as_a_whole_one() -> None:
    """A list that does not begin with a) may have lost its first letters."""
    assert letters.official("1. ...\nc) terzo;\nd) quarto.").has("a") is None


def test_a_long_run_of_spaces_takes_no_time() -> None:
    text = "Si veda l'art. 6, par. 1, lett. a)," + " " * 60_000 + "x del GDPR."
    started = time.perf_counter()
    extract_references(text)
    letters.cited(text, 8, 24)
    assert time.perf_counter() - started < 5
