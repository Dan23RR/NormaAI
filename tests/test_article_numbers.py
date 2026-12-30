"""Articles inserted between two others: "29ca", "29 quater bis", "45 undecies".

Before, the reader of the official texts knew one letter and the adverbs up to "decies", save
"nonies". The heading "Article 29ca" of the Accounting Directive (voluntary standards, added
in 2026) was lost, and its text ended up in Article 29b; so were "Articolo 45 undecies" of
Regulation (EU) No 910/2014 and "Articolo 48 nonies" of the directive. In a document "Article
29ca" was read as Article 29, which exists: "Riferimento valido" for another article.

The adverbs and letters are those of the headings of Regulation (EU) No 575/2013 in its two
languages (consolidated text of 1 January 2027), read on CELLAR on 28 December 2026.
"""

from __future__ import annotations

import pytest

from src.agents.citation_verifier import article_label, parse_article, same_article
from src.document_check.check import MISSING, VALID, check_text
from src.document_check.extract import extract_references
from src.document_check.official import ArticleText, Version, assemble_articles
from src.nlp.article_numbers import latin_letters, latin_words
from src.nlp.chunking.legal_chunker import EURLexHTMLChunker

ADVERBS = """a bis b ter c quater d quinquies e sexies f septies g octies h nonies i decies
j undecies k duodecies l terdecies m quaterdecies n quindecies o sexdecies p septdecies
q octodecies r novodecies s vicies t unvicies u duovicies v tervicies w quatervicies x quinvicies
y sexvicies z septvicies aa octovicies ab novovicies ac tricies ad untricies ae duotricies
af tertricies ag quatertricies ah quintricies ai sextricies aj septricies ak octotricies
al novotricies am quadragies an unquadragies ao duoquadragies ap triquadragies
aq quaterquadragies ar quinquadragies as sexquadragies at septquadragies au octoquadragies
av novoquadragies aw quinquagies ax unquinquagies ay duoquinquagies az terquinquagies
ba quaterquinquagies bb quinquinquagies bc sexquinquagies bd septquinquagies be octoquinquagies
bf novoquinquagies bg sexagies bh unsexagies bi duosexagies bj tersexagies bk quatersexagies
bl quinsexagies bm sexsexagies bn septsexagies bo octosexagies bp novosexagies""".split()
PAIRS = list(zip(ADVERBS[::2], ADVERBS[1::2], strict=True))


def test_each_adverb_is_one_letter():
    assert len(PAIRS) == 68
    assert [(latin_letters(latin), latin) for _, latin in PAIRS] == PAIRS
    for letters, latin in PAIRS:
        assert same_article(parse_article(f"Art. 325 {latin}"), f"art:325{letters}")


@pytest.mark.parametrize("written", ["quater bis", "quater-bis", "quaterbis", "Quater Bis"])
def test_an_article_inserted_after_an_inserted_one(written):
    assert (latin_words(written), latin_letters(written)) == (("quater", "bis"), "ca")


@pytest.mark.parametrize("word", ["", "ca", "a", "applies", "quaterbisbis", "semel", "comma"])
def test_what_is_no_adverb(word):
    assert (latin_words(word), latin_letters(word)) == ((), None)


@pytest.mark.parametrize(
    ("reference", "key", "label"),
    [
        ("Article 29ca", "art:29ca", "Art. 29ca"),
        ("Articolo 29 quater bis", "art:29quaterbis", "Art. 29 quater bis"),
        ("art. 29-quater bis, par. 1", "art:29quaterbis", "Art. 29 quater bis"),
        ("Art. 325bp", "art:325bp", "Art. 325bp"),
        ("Art. 45 undecies", "art:45undecies", "Art. 45 undecies"),
        # As before.
        ("Art. 29 quater", "art:29quater", "Art. 29 quater"),
        ("Article 19a(1)", "art:19a", "Art. 19a"),
        ("artt. 13ss.", "art:13", "Art. 13"),
        ("art. 5co. 2", "art:5", "Art. 5"),
        ("art. 6 del GDPR", "art:6", "Art. 6"),
        ("Art. 6del GDPR", "art:6", "Art. 6"),
    ],
)
def test_the_key_of_a_reference(reference, key, label):
    assert parse_article(reference) == key
    assert article_label(key) == label


def test_the_two_languages_name_the_same_article():
    assert same_article("art:29quaterbis", "art:29ca")
    assert not same_article("art:29quater", "art:29ca")
    assert not same_article("art:29", "art:29ca")


# ─── The reader of the official texts ────────────────────────────────

# The headings as the consolidated text of 18 March 2026 has them; the text is cut.
DIRECTIVE_IT = """<html><body>
<p class="title-article-norm">Articolo\xa029 <span class="norm">ter</span></p>
<p class="stitle-article-norm">Principi di rendicontazione di sostenibilità</p>
<div class="norm"><span class="no-parag">1.\xa0\xa0</span><div class="norm inline-element">La
Commissione adotta atti delegati che stabiliscono i principi.</div></div>
<p class="title-article-norm">Articolo\xa029 <span class="norm">quater</span>
 <span class="norm">bis</span></p>
<p class="norm">Principi di rendicontazione di sostenibilità ad uso volontario</p>
<div class="norm"><span class="no-parag">1.\xa0\xa0</span><div class="norm inline-element">Al
fine di agevolare la comunicazione volontaria di informazioni sulla sostenibilità.</div></div>
<p class="title-article-norm">Articolo\xa048 <span class="norm">nonies</span></p>
<p class="norm">Data di inizio della comunicazione</p>
<p class="norm">Gli Stati membri provvedono affinché le disposizioni si applichino.</p>
<p class="title-article-norm">Articolo\xa049</p>
<p class="stitle-article-norm">Esercizio della delega</p>
<p class="norm">Il potere di adottare atti delegati è conferito alla Commissione.</p>
</body></html>"""
DIRECTIVE_EN = """<html><body>
<p class="title-article-norm">Article\xa029b</p>
<p class="stitle-article-norm">Sustainability reporting standards</p>
<p class="norm">1. The Commission shall adopt delegated acts providing for standards.</p>
<p class="title-article-norm">Article\xa029ca</p>
<p class="stitle-article-norm">Sustainability reporting standards for voluntary use</p>
<p class="norm">1. In order to facilitate voluntary reporting of sustainability information.</p>
<p class="norm">Article 29 of that Directive applies from that date.</p>
</body></html>"""


def _articles(html: str, lang: str) -> list[ArticleText]:
    return assemble_articles(EURLexHTMLChunker("32013L0034", "CSRD", lang).chunk_html(html))


def test_the_headings_open_their_articles():
    italian = {a.label: a.text for a in _articles(DIRECTIVE_IT, "IT")}
    assert list(italian) == ["Art. 29 ter", "Art. 29 quater bis", "Art. 48 nonies", "Art. 49"]
    assert "uso volontario" in italian["Art. 29 quater bis"]
    assert "volontari" not in italian["Art. 29 ter"]
    english = {a.label: a.text for a in _articles(DIRECTIVE_EN, "EN")}
    assert list(english) == ["Art. 29b", "Art. 29ca"]
    assert "voluntary" not in english["Art. 29b"]
    assert "applies from that date" in english["Art. 29ca"]


# ─── In a document ───────────────────────────────────────────────────


class Cellar:
    """CELLAR stand-in with the texts above."""

    def __init__(self) -> None:
        self.texts = {"IT": _articles(DIRECTIVE_IT, "IT"), "EN": _articles(DIRECTIVE_EN, "EN")}
        plain = ArticleText("art:29", "Art. 29", "Article 29\nConsolidated report", ())
        self.texts["EN"].append(plain)

    def versions(self, celex: str) -> list[Version]:
        return [Version(celex, None), Version("02013L0034-20260318", "2026-03-18")]

    def articles(self, version: Version, lang: str) -> list[ArticleText]:
        return self.texts[lang]


def _one(text: str):
    [finding] = check_text(text, Cellar(), today="2026-12-28").findings
    assert finding.provision is not None
    return finding.provision.label, finding.status, finding.article and finding.article.label


@pytest.mark.parametrize("written", ["29 quater bis", "29-quater bis", "29-quater-bis"])
def test_the_article_is_found_in_italian(written):
    text = f"I principi volontari sono previsti dall'art. {written} della direttiva 2013/34/UE."
    assert _one(text) == ("art. 29 quater bis", VALID, "Art. 29 quater bis")


def test_the_article_is_found_in_english():
    text = "The voluntary standards are those of Article 29ca of Directive 2013/34/EU."
    assert _one(text) == ("art. 29ca", VALID, "Art. 29ca")


def test_an_article_that_is_not_there_is_not_another_one():
    label, status, article = _one("As set out in Article 29zz of Directive 2013/34/EU, it is due.")
    assert (label, status, article) == ("art. 29zz", MISSING, None)


@pytest.mark.parametrize(
    ("text", "keys"),
    [
        ("Si vedano gli artt. 13ss. del GDPR.", ["art:13"]),
        ("Si veda l'art. 5co. 2 del GDPR.", ["art:5"]),
        ("Si vedano gli artt. 13ed 14 del GDPR.", ["art:13"]),
        ("Si veda l'art. 6del GDPR.", ["art:6"]),
        ("Articles 325az and 325bp of Regulation (EU) No 575/2013.", ["art:325az", "art:325bp"]),
        ("Articles 29b, 29ca and 29d of Directive 2013/34/EU.", ["art:29b", "art:29ca", "art:29d"]),
        ("Artt. 29 quater, 29 quater bis e 30.", ["art:29quater", "art:29quaterbis", "art:30"]),
    ],
)
def test_what_a_document_writes(text, keys):
    [ref] = extract_references(text)
    assert [p.key for p in ref.provisions] == keys
