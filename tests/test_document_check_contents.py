"""An official text that opens with its table of contents, and what the reader does not take.

The consolidated customs code begins "TITOLO I ... ALLEGATO TAVOLA DI CONCORDANZA", and then come
its articles: the reader took "ALLEGATO" for the annex and all the articles for its text. Until
28 December 2026 "art. 5 del regolamento (UE) n. 952/2013" was "Non esiste nel testo vigente";
so were the articles of REACH, of the VAT directive, of Solvency II, of the UCITS and of the
concessions directive, and 89 of the 94 of the public procurement directive.

Structure, titles and sentences are those of the official texts on CELLAR, cut short, read on 28
December 2026: 02013R0952-20221212, 32014L0024, 02009L0065-20270416, 02012R1215-20150226,
02003L0087-20240301 and 02013L0036-20270111.
"""

from __future__ import annotations

import pytest

from src.document_check.check import MISSING, UNAVAILABLE, VALID, check_text
from src.document_check.extract import extract_references
from src.document_check.official import CellarTextSource, find_article

CUSTOMS = "32013R0952"
CUSTOMS_ARTICLE_1 = (
    'Il presente regolamento istituisce il codice doganale dell\'Unione ("il codice") che '
    "stabilisce le norme e le procedure di carattere generale applicabili alle merci che entrano "
    "nel territorio doganale dell'Unione o ne escono."
)
CUSTOMS_ARTICLE_2 = (
    "Alla Commissione è conferito il potere di adottare atti delegati conformemente all'articolo "
    "284 che specifichino le disposizioni della normativa doganale e le relative semplificazioni"
)


def _toc(*rows: tuple[str, str]) -> str:
    """The table of contents of a consolidated text."""
    cells = "".join(
        f'<tr><td><p class="toc-item">{a}</p></td><td><p class="toc-item">{b}</p></td></tr>'
        for a, b in rows
    )
    return f'<table><tr><td colspan="2"><p class="title-toc">INDICE</p></td></tr>{cells}</table>'


def _article(title: str, heading: str, *paragraphs: str) -> str:
    text = "".join(f'<div class="norm">{p}</div>' for p in paragraphs)
    return f'<p class="title-article-norm">{title}</p><p class="stitle-article-norm">{heading}</p>{text}'


def _annex(title: str, heading: str, text: str) -> str:
    return (
        f'<p class="title-annex-1">{title}</p><p class="title-annex-2">{heading}</p>'
        f'<p class="norm">{text}</p>'
    )


CONSOLIDATED = (
    "<html><body>"
    + _toc(
        ("TITOLO I", "DISPOSIZIONI GENERALI"),
        ("CAPO 1", "Ambito di applicazione della normativa doganale, ruolo delle dogane"),
        ("ALLEGATO", "TAVOLA DI CONCORDANZA"),
    )
    + '<p class="title-division-1">TITOLO I</p>'
    + '<p class="title-division-2">DISPOSIZIONI GENERALI</p>'
    + _article("Articolo 1", "Oggetto e ambito di applicazione", f"1. {CUSTOMS_ARTICLE_1}")
    + _article("Articolo 2", "Delega di potere", CUSTOMS_ARTICLE_2)
    + _annex(
        "ALLEGATO", "TAVOLA DI CONCORDANZA", "Regolamento (CE) n. 450/2008 Presente regolamento"
    )
    + "</body></html>"
)


class _Cellar:
    """A CELLAR client that has one text of one act."""

    def __init__(self, act: str, html: str) -> None:
        self.act, self.html = act, html

    def list_consolidated_celex(self, celex: str) -> list[str]:
        return []

    def fetch_regulation_metadata(self, celex: str) -> None:
        raise RuntimeError("no metadata")

    def fetch_validity(self, celex: str) -> None:
        raise RuntimeError("not asked")

    def download_full_text_html(self, celex: str, lang: str) -> str:
        return self.html if celex == self.act and lang == "IT" else ""


def _source(tmp_path, act: str, html: str) -> CellarTextSource:
    return CellarTextSource(tmp_path, client=_Cellar(act, html))


def _articles(tmp_path, act: str, html: str) -> dict[str, str]:
    source = _source(tmp_path, act, html)
    return {a.key: a.text for a in source.articles(source.versions(act)[-1], "IT")}


def _statuses(tmp_path, act: str, html: str, text: str) -> list[str]:
    report = check_text(text, _source(tmp_path, act, html), today="2026-12-28")
    return [f.status for f in report.findings]


def test_the_articles_after_the_contents_of_a_consolidated_text_are_read(tmp_path):
    read = _articles(tmp_path, CUSTOMS, CONSOLIDATED)
    assert [k for k in read if k.startswith("art:")] == ["art:1", "art:2"]
    assert CUSTOMS_ARTICLE_1 in read["art:1"]


def test_an_article_of_the_customs_code_exists(tmp_path):
    text = (
        "L'art. 2 del regolamento (UE) n. 952/2013 c'è.\n"
        "L'art. 9 del regolamento (UE) n. 952/2013 non c'è."
    )
    assert _statuses(tmp_path, CUSTOMS, CONSOLIDATED, text) == [VALID, MISSING]


def test_contents_that_name_the_articles_too(tmp_path):
    """The Official Journal's, a table: "Articolo 1:" there is no article either."""
    row = '<table><tr><td><p class="oj-tbl-num">{}</p></td><td>{}</td><td class="oj-normal"/></tr></table>'
    html = (
        "<html><body>"
        + row.format("TITOLO I:", "AMBITO DI APPLICAZIONE, DEFINIZIONI E PRINCIPI GENERALI")
        + row.format("Articolo 1:", "Oggetto e ambito di applicazione")
        + row.format("ALLEGATO I", "AUTORITÀ GOVERNATIVE CENTRALI")
        + '<p class="oj-ti-section-1">TITOLO I</p>'
        + '<p class="oj-ti-art">Articolo 1</p><p class="oj-sti-art">Oggetto e ambito di applicazione</p>'
        + '<p class="oj-normal">3. L’applicazione della presente direttiva è soggetta all’articolo '
        + "346 TFUE.</p>"
        + '<p class="oj-doc-ti">ALLEGATO I</p><p class="oj-doc-ti">AUTORITÀ GOVERNATIVE CENTRALI</p>'
        + '<p class="oj-normal">Belgio Services publics fédéraux Federale Overheidsdiensten</p>'
        + "</body></html>"
    )
    read = _articles(tmp_path, "32014L0024", html)
    assert list(read) == ["art:1", "annex:I"]
    assert "soggetta all’articolo 346 TFUE" in read["art:1"]
    assert "Belgio" in read["annex:I"]


@pytest.mark.parametrize(
    ("title", "key"),
    [
        ("ALLEGATO II bis", "annex:IIbis"),
        ("ALLEGATO IV QUATER", "annex:IVquater"),
        ("— ALLEGATO IV", "annex:IV"),
        ("ANNEX IIa", "annex:IIa"),
    ],
)
def test_the_title_of_an_annex(tmp_path, title, key):
    annex = _annex(title, "FUNZIONI", "Funzioni comprese nell’attività di gestione collettiva")
    html = CONSOLIDATED.replace("</body>", f"{annex}</body>")
    assert key in _articles(tmp_path, CUSTOMS, html)


@pytest.mark.parametrize(
    ("title", "key"), [("Articoli 28 quater", "art:28c"), ("Articolo 91 BIS", "art:91a")]
)
def test_two_titles_of_articles_with_a_slip(tmp_path, title, key):
    """Directive 2003/87/EC and directive 2013/36/EU, in Italian."""
    article = _article(title, "Clausola di revisione", CUSTOMS_ARTICLE_2)
    html = CONSOLIDATED.replace('<p class="title-annex-1">', f'{article}<p class="title-annex-1">')
    source = _source(tmp_path, CUSTOMS, html)
    assert find_article(source.articles(source.versions(CUSTOMS)[-1], "IT"), key) is not None


@pytest.mark.parametrize(
    ("text", "key", "label"),
    [
        ("allegato II bis della direttiva 2009/65/CE", "annex:IIbis", "allegato II bis"),
        ("allegato IV-quater della direttiva 2008/98/CE", "annex:IVquater", "allegato IV quater"),
        ("Annex IIa to Directive 2009/65/EC", "annex:IIa", "allegato IIa"),
        ("allegato VII, parte A, della direttiva 2009/65/CE", "annex:VII", "allegato VII"),
    ],
)
def test_an_inserted_annex_in_a_document(text, key, label):
    (reference,) = extract_references(text)
    (provision,) = reference.provisions
    assert (provision.key, provision.label) == (key, label)


@pytest.mark.parametrize("text", ["Allegato Informativa del GDPR", "Allegato Istruzioni"])
def test_a_word_that_begins_as_a_roman_number_is_no_annex(text):
    """The empty number of "Informativa" was "Allegato  non esiste"."""
    assert extract_references(text) == []


# ─── What the reader does not take is not called missing ─────────────


def test_an_annex_that_is_a_picture_is_to_be_checked(tmp_path):
    """The certificate of regulation (EU) No 1215/2012: on CELLAR annexes I and II are images."""
    html = CONSOLIDATED.replace(
        "</body>", '<p class="title-annex-1">ALLEGATO I</p><p><img src="x.jpg"/></p></body>'
    )
    text = "Vedi l'allegato I e l'allegato V del regolamento (UE) n. 952/2013."
    report = check_text(text, _source(tmp_path, CUSTOMS, html), today="2026-12-28")
    found = {f.provision.label: f for f in report.findings}
    assert found["allegato I"].status == UNAVAILABLE
    assert "da controllare su EUR-Lex" in " ".join(found["allegato I"].messages)
    # Kept with the parsed articles: the second reading says the same.
    assert _statuses(tmp_path, CUSTOMS, html, text)[0] == UNAVAILABLE


def test_a_text_without_articles_says_nothing_of_an_article(tmp_path):
    html = f'<html><body><p class="norm">{CUSTOMS_ARTICLE_2}</p></body></html>'
    text = "Si applica l'art. 5 del regolamento (UE) n. 952/2013."
    assert _statuses(tmp_path, CUSTOMS, html, text) == [UNAVAILABLE]


def test_a_quote_of_an_article_not_read_is_not_called_wrong(tmp_path):
    html = f'<html><body><p class="norm">{CUSTOMS_ARTICLE_2}</p></body></html>'
    text = (
        "L'art. 5 del regolamento (UE) n. 952/2013 dispone che «le autorità doganali sono "
        "responsabili della vigilanza sugli scambi internazionali»."
    )
    report = check_text(text, _source(tmp_path, CUSTOMS, html), today="2026-12-28")
    (finding,) = report.findings
    assert finding.status == UNAVAILABLE
    assert "non è stata cercata" in " ".join(finding.messages)
