"""Documents built to make the check slow: the work must grow with the text, not faster.

A document may have up to 400,000 characters (``document_check_max_chars``).
Before 18 November 2026 the extraction grew with the square of the text (a
name defined for an act was looked for in the rest of the text once per
definition, every reference was compared with every act and quote): 13 KB
took 1.6 s, and the 400 KB texts below took from 40 s to several minutes.
Each quote not in the provision it cites was then looked for in the whole act
and its versions, a few tenths of a second each, without limit; and a .docx
could unpack to 200 MB. Offline, with the stand-in for CELLAR of
test_document_check.
"""

from __future__ import annotations

import io
import os
import time
import zipfile

import pytest

from src.document_check import check as check_module
from src.document_check import service
from src.document_check.check import ALTERED, NOT_FOUND, VERIFIED, check_text
from src.document_check.extract import _act_mentions, extract_references
from src.document_check.official import TextUnavailableError
from src.document_check.service import DocumentCheckError
from tests.test_document_check import FakeSource

SIZE = 400_000
# Seconds for one 400 KB document. The extraction takes from one to three seconds on a
# laptop: two or three times what it took before the rules of 29 November 2026 that say
# whose an article is, which read more around each reference. Before 18 November the
# texts below took 40 s to several minutes.
BUDGET = 15.0


def _repeat(unit: str, size: int = SIZE) -> str:
    return (unit * (size // len(unit) + 1))[:size]


def _numbered(make, size: int = SIZE) -> str:
    """Units that differ by a number (``make(0)``, ``make(1)``, ...), up to ``size`` characters."""
    parts: list[str] = []
    n = total = 0
    while total < size:
        parts.append(make(n))
        total += len(parts[-1])
        n += 1
    return "".join(parts)[:size]


def _word(n: int) -> str:
    """A name made of letters, different for each ``n``: "Aa", "Ab", ..., "Ba"."""
    letters = ""
    n += 26
    while n:
        n, last = divmod(n, 26)
        letters = chr(97 + last) + letters
    return letters.capitalize()


def _amended_far_back(size: int = SIZE) -> str:
    """An amending act, then thousands of other acts, then articles cited as amended by it."""
    head = "Il Regolamento (UE) 2024/1689 e il Regolamento (UE) 2026/1744 " + "GDPR " * (size // 10)
    return head + _repeat(
        "l'articolo 50, come modificato dal Regolamento (UE) 2026/1744, ", size - len(head)
    )


def _definitions(size: int = SIZE) -> str:
    """Thousands of acts, each with names defined for it and used right after."""
    parts: list[str] = []
    n = total = 0
    while total < size:
        part = (
            f"Il Regolamento (UE) 2016/{600 + n % 300} (di seguito «Regolamento{n}» o «R{n}») "
            f"e il Regolamento{n} all'art. {n % 99 + 1} del Regolamento{n}, "
        )
        parts.append(part)
        total += len(part)
        n += 1
    return "".join(parts)[:size]


def _long_blanks(size: int = SIZE) -> str:
    """Words that start a reference, an act or a quote, each followed by a long run of blanks.

    Patterns with two runs of spaces around an optional comma, or spaces inside
    quotation marks, could split such a run in as many ways as it is long: 8,000
    spaces after "art. 5" took 23 s, 4,000 after "«" took 50 s.
    """
    starts = [
        "art. 5",
        "Article 5(1)",
        "«",
        "d.lgs. 30 giugno 2003",
        "legge 20.5.1970",
        "GDPR",
        "Art. 5 - Durata",
        "art. 12 del presente",
    ]
    blank = (size - sum(len(s) + 1 for s in starts)) // len(starts)
    runs = [" " * blank, "\n \t" * (blank // 3), " " * blank, " ,  " * (blank // 4)]
    text = "".join(f"{s}{runs[i % len(runs)]}x" for i, s in enumerate(starts))
    return text + " " * (size - len(text))


def _new_words_and_blanks(size: int = SIZE) -> str:
    """The words read since 15 December 2026, each before a long run of blanks."""
    unit = (
        "art. 5 d.lg. Dir. 2013/34/UE ESRS conv. convertito, con modificazioni, dalla "
        '(v., altresì, (di seguito «Codice n. 285, "Nuovo codice della strada" Codice '
    )
    return _repeat(unit + " ,  " * 400, size)


# The rules of 15 December 2026 that say whose a bare «Codice» is, which act an article
# after a converting law is, and what is a title or a see-also. Each new loop was run with
# a version that reads the whole text, or the whole line, at each reference or quote: it
# went over the budget.
VISTO = (
    "VISTO il Codice in materia di protezione dei dati personali (d.lg. 30 giugno 2003, n. 196);\n"
)

ADVERSARIAL = {
    "long runs of blanks": _long_blanks,
    "many definitions": _definitions,
    "one name defined again and again": lambda: _repeat(
        "Il Regolamento (UE) 2016/679 (di seguito «Regolamento») vale; art. 5 del Regolamento. "
    ),
    "references, acts and quotes on one line": lambda: _repeat(
        "art. 13, par. 1, del GDPR e l'art. 6(1)(f) GDPR, Regolamento (UE) 2024/1689, "
        "«il titolare del trattamento fornisce all'interessato le seguenti informazioni» "
        "come modificato dal Regolamento (UE) 2026/1744; d.lgs. 196/2003, art. 2-ter; "
    ),
    "an amending act far back on the line": _amended_far_back,
    "paragraphs first, one per line": lambda: _repeat(
        "Il paragrafo 9 dell'articolo 50 e il comma 1-bis dell'art. 13 del GDPR.\n"
    ),
    # The rules of 29 November 2026 that say whose an article is read more around each
    # reference: the name after "del", the words before it, the names and the headings of
    # the document, the line that opens a list. On one long line two of them took 80 and
    # 215 seconds before they were bounded.
    "names the check does not know": lambda: _repeat(
        "Vale l'art. 5 della Carta dei servizi di Alfa, "
    ),
    "names the document defines": lambda: _numbered(
        lambda n: f"Il documento (di seguito «Nome{n}») e l'art. 3 del Nome{n} valgono. "
    ),
    "names the document gives itself": lambda: _numbered(
        lambda n: f"il presente Contratto{n}, l'art. 4 del Contratto{n} e l'art. 9 GDPR; "
    ),
    "bare kinds of act": lambda: _numbered(
        lambda n: f"Il GDPR, l'art. 5 del Regolamento e il Regolamento aziendale{n}.\n"
    ),
    "laws in English on one line": lambda: _repeat("Article 4 of Law No. 1/2000 and "),
    "the article of what stands before, on one line": lambda: _repeat(
        "Si veda il Regolamento aziendale, il cui art. 12 vale. "
    ),
    "a list after a colon": lambda: (
        "Con il GDPR e l'art. 6 dell'AI Act puoi:\n" + _repeat("- accedere ai dati (art. 15);\n")
    )[:SIZE],
    "articles joined one after the other": lambda: _repeat("l'art. 5 e l'art. 6 e "),
    "headings and clauses of the document": lambda: _numbered(
        lambda n: (
            f"Art. {n % 900 + 1} Durata\nIl Cliente approva specificamente gli artt. 5 e 7; "
            "vale l'art. 13 del GDPR.\n"
        )
    ),
    "blanks after del and between articles": lambda: _repeat(
        "art. 5 del" + " " * 3000 + "x art. 5" + " " * 3000 + "e art. 6 del GDPR "
    ),
    # Found by the review of 29 November 2026, from 10 seconds to 10 minutes each: the
    # names above end with a number, and were all read as one name.
    "names the document gives itself, each its own": lambda: _numbered(
        lambda n: (
            f"il presente Contratto {_word(n)}, l'art. 4 del Contratto {_word(n)} e l'art. 9 GDPR; "
        )
    ),
    "names defined before their act, each its own": lambda: _numbered(
        lambda n: (
            f'"Law {_word(n)}" means Regulation (EU) 2016/679. Article 5 of the Law {_word(n)}. '
        )
    ),
    "headings that name an act": lambda: ("this Agreement\n" + _repeat("Art. 5 - GDPR\n"))[:SIZE],
    "recitals of the regulation, with many acts": lambda: _repeat(
        "il GDPR e il considerando 47 del Regolamento; "
    ),
    "paragraphs of the regulation, with many acts": lambda: _repeat(
        "il GDPR e l'art. 6, par. 1, del Regolamento; "
    ),
    "a list of short lines that nothing opens": lambda: _repeat("- art. 15\n"),
    "words of approval again and again on one line": lambda: _repeat(
        "approva specificamente gli artt. 5, 7 e 12 e l'art. 1341 c.c.; "
    ),
    "laws in English and a country, on one line": lambda: (
        "Italy\n" + _repeat("Law No. 241/1990 and Article 4 of Law No. 300 of 1970; ")
    )[:SIZE],
    "a code introduced, then its articles and another code cited": lambda: (
        VISTO + _repeat("L'art. 13 del Codice e l'art. 615-ter del codice penale.\n")
    )[:SIZE],
    "codes introduced again and again": lambda: _numbered(
        lambda n: (
            "Il Codice privacy (d.lgs. 196/2003) e il Codice del consumo (d.lgs. 206/2005); "
            f"art. {n % 99 + 1} del Codice. "
        )
    ),
    "codes the check does not know, after the introduction": lambda: (
        VISTO + _numbered(lambda n: f"Il Codice Etico {_word(n)} e l'art. 5 del Codice.\n")
    )[:SIZE],
    "definitions with the act's own name in brackets": lambda: _numbered(
        lambda n: (
            f"«Nome {_word(n)}» indica il D.Lgs. 196/2003 (Codice privacy), come modificato; "
            f"art. 13 del Nome {_word(n)}. "
        )
    ),
    "decree-laws and the laws that convert them, on one line": lambda: _repeat(
        "D.L. n. 18/2020, convertito dalla L. n. 27/2020, art. 1; "
    ),
    "titles of acts in quotes": lambda: _numbered(
        lambda n: f'd.lgs. 30 aprile 1992, n. 285, "Nuovo codice della strada", art. {n % 99 + 1}; '
    ),
    # A quote right after an act, that begins like a title but does not name that act again,
    # stays a quote: a rule that looked for the acts a title names among all the acts after
    # the quote, not only those inside it, would read them all again at each quote. Half the
    # text is such quotes, the other half acts after them.
    "titles in quotes that do not name the act before them": lambda: (
        "art. 2 del GDPR.\n"
        + _repeat('GDPR, "Codice dei contratti"; ', SIZE // 2)
        + _repeat("GDPR; ", SIZE // 2)
    )[:SIZE],
    "see-also after quotes, on one line": lambda: _numbered(
        lambda n: (
            "art. 4 della l. n. 300/1970, «dai quali può derivare anche la possibilità di "
            f"controllo» (v., altresì, art. {n % 99 + 1} del d.lgs. 196/2003); "
        )
    ),
    "standards after the regulation that replaces them, on one line": lambda: (
        "Regolamento delegato (UE) 2026/1563: " + _repeat("ESRS 1, punto 2; ESRS E1, art. 3; ")
    )[:SIZE],
    # Every standard is kept: a rule that looked back along the line for the regulation
    # would walk back over all of them, at each one.
    "standards after another act, on one line": lambda: (
        "Direttiva (UE) 2022/2464: " + _repeat("ESRS 1, punto 2; ESRS E1, art. 3; ")
    )[:SIZE],
    # An act of the Union cut short, with a number the check does not read ("Dir.
    # 13/93/CE"), is a document it does not know: a rule that looked for it among all the
    # acts the check reads would read them all again at each one.
    "short acts of the Union it does not read, among those it reads": lambda: (
        "art. 6 della Dir. 13/93/CE.\n" + _repeat("Dir. 13/93/CE; dir. 2002/21/CE; ")
    )[:SIZE],
    "acts whose year has two digits": lambda: _repeat(
        "art. 6 della Dir. 89/391/CEE; direttiva 95/46/CE, art. 7; "
    ),
    # The name after a title is that of the act with the title: it is looked for backwards,
    # over the acts named in it, and a title may have no end.
    "titles that name another act, each with its name": lambda: _repeat(
        "il Regolamento (UE) 2016/679 del Parlamento europeo e che abroga la direttiva 95/46/CE "
        "(di seguito «Regolamento») e l'art. 6 del Regolamento, "
    ),
    "titles that never end": lambda: (
        "art. 6 del GDPR. "
        + _repeat(
            "il Regolamento (UE) 2016/679 del Parlamento europeo e che abroga la direttiva "
            "95/46/CE, "
        )
    )[:SIZE],
    "new words with long runs of blanks": _new_words_and_blanks,
    # The ways of writing read since 28 December 2026: letters, points, other quotation marks,
    # quotes on more lines.
    "lists of letters after an article": lambda: _repeat(
        "art. 21, par. 2, lett. a), b), c), d), e), f) e k), della direttiva NIS2; "
    ),
    "one list of letters that never ends": lambda: (
        "art. 6, par. 1, lett. " + _repeat("a), b) e ")
    )[:SIZE],
    "points of an annex": lambda: _repeat("allegato III, punto 9, dell'AI Act; Annex III(9); "),
    "marks that open and never close": lambda: (
        "art. 5 del GDPR: " + _repeat("„parola ‘parola «parola ")
    )[:SIZE],
    "apostrophes that look like marks": lambda: _repeat(
        "dell'art. 5 e l'art. 6 dell'atto '' e ''; "
    ),
    "a quote on the line after the colon, again and again": lambda: _repeat(
        "L'art. 33 del GDPR dispone:\n\n«il titolare notifica la violazione entro 48 ore»\n"
    ),
    "a reference under its quote, again and again": lambda: _repeat(
        "«il titolare notifica la violazione entro 48 ore»\n(art. 33 del GDPR)\n"
    ),
    "lines broken in the middle of a sentence": lambda: _repeat(
        "il titolare del trattamento notifica «la violazione dei dati\n"
        "personali all'autorità di controllo competente entro 72 ore» (art. 33 GDPR) e\n"
    ),
    "an act with another number in brackets": lambda: _repeat(
        "art. 26 dell'AI Act (Regolamento (UE) 2024/1698), "
    ),
    "paragraphs before their article": lambda: _repeat("paragraphs 1 to 9 of Article 5, "),
    "a list of paragraphs that goes on and on": lambda: ("Article 5(1)" + _repeat(", (2) and (3)"))[
        :SIZE
    ],
    "commi, each with its word": lambda: ("art. 5, comma 1" + _repeat(" e comma 2"))[:SIZE],
    "ordinals that name no comma": lambda: ("art. 5; " + _repeat("primo, secondo e "))[:SIZE],
    "a paragraph and a run of spaces": lambda: _repeat(
        "art. 5, commi da 1" + " " * 5000 + "a, paragraph 2" + " " * 5000 + "of "
    ),
    # The word that joins the items of a list, read before all the rules since 29 December 2026.
    "articles joined by every word and sign": lambda: _repeat(
        "artt. 5 o 6 nonché 7 oppure 8 e/o 9, artt. 10; 11; 12, art. 13/14 & 15 del GDPR, "
    ),
    "one list of articles that never ends": lambda: ("artt. 5" + _repeat(" o 6 oppure 7"))[:SIZE],
    "a joint between two runs of spaces": lambda: _repeat(
        "artt. 5" + " " * 3000 + "o" + " " * 3000 + "6 del GDPR, "
    ),
    "one list of letters with semicolons": lambda: ("art. 6, par. 1, lett. a)" + _repeat("; b)"))[
        :SIZE
    ],
    "articles of a list, each with its parts": lambda: _repeat(
        "dell'articolo 6, paragrafo 1, lettera a), punto 2), "
    ),
    "one list of annexes that never ends": lambda: ("Annexes I" + _repeat(", II and III"))[:SIZE],
    "numbers that may be quantities": lambda: _repeat(
        "art. 5 o 6 (dati non raccolti; art. 5 o 120 interessati e 72h dopo; artt. 5, par. 1; 6, par. 2, "
    ),
    "a number and a run of spaces": lambda: _repeat("artt. 5 o 6" + " " * 5000 + "x "),
    # Another code named in the sentence of a bare «Codice», before it, leaves it without act:
    # a rule that read the sentence back to that code at each reference would read the whole
    # line again at each one.
    "another code far back in the sentence of each bare Codice": lambda: (
        VISTO
        + "L'art. 13 del Codice regola l'informativa.\n"
        + "Per le infrazioni previste dal Codice della strada"
        + _repeat(" e l'art. 142 del Codice")
    )[:SIZE],
}


@pytest.mark.parametrize("kind", list(ADVERSARIAL))
def test_a_long_crafted_document_is_read_in_seconds(kind):
    text = ADVERSARIAL[kind]()
    assert len(text) == SIZE
    started = time.perf_counter()
    refs = extract_references(text)
    elapsed = time.perf_counter() - started
    assert refs
    assert elapsed < BUDGET, f"{kind}: {elapsed:.1f} s for {SIZE:,} characters"


def test_a_name_means_the_act_of_its_latest_definition():
    refs = extract_references(
        "Il Regolamento (UE) 2016/679 (di seguito «Regolamento») si applica; vedi l'art. 13 del "
        "Regolamento.\nIl Regolamento (UE) 2024/1689 (di seguito «Regolamento») vale per l'IA; "
        "vedi l'art. 50 del Regolamento."
    )
    assert [(r.provisions[0].key, r.act.key if r.act else None) for r in refs] == [
        ("art:13", "32016R0679"),
        ("art:50", "32024R1689"),
    ]


def test_a_name_is_not_read_before_its_definition_or_inside_a_word():
    text = (
        "Il Codice vale. Il Regolamento (UE) 2016/679 (di seguito «Codice» o «Reg. UE») e il "
        "Codicetto: art. 6 del Codice, art. 7 del Reg. UE."
    )
    mentions = [(text[m.start : m.end], m.act.key) for m in _act_mentions(text)]
    assert mentions == [
        ("Regolamento (UE) 2016/679", "32016R0679"),
        ("Codice", "32016R0679"),
        ("Reg. UE", "32016R0679"),
    ]
    assert _act_mentions(text)[1].start == text.index("Codice, art. 7")


# ─── Quotes: the cited provision first, the whole act within a budget ─


def _chunks_read(monkeypatch) -> list[int]:
    """How many official units the verifier is given at each call."""
    sizes: list[int] = []
    real = check_module.verify_citation

    def spy(citation, chunks):
        sizes.append(len(chunks))
        return real(citation, chunks)

    monkeypatch.setattr(check_module, "verify_citation", spy)
    return sizes


class ItalianOnly(FakeSource):
    """The stand-in for CELLAR without English texts: a quote is searched in Italian only."""

    def articles(self, version, lang):
        if lang.upper() != "IT":
            raise TextUnavailableError(f"CELLAR non ha il testo di {version.celex} in {lang}")
        return super().articles(version, lang)


def test_a_quote_in_the_cited_provision_is_verified_on_that_provision_alone(monkeypatch):
    sizes = _chunks_read(monkeypatch)
    text = (
        "Ai sensi dell'art. 13 del GDPR, il titolare «fornisce all'interessato, nel momento in cui "
        "i dati personali sono ottenuti, le seguenti informazioni»."
    )
    [finding] = check_text(text, FakeSource()).findings
    assert finding.status is VERIFIED
    assert sizes == [1]


def test_quotes_not_in_the_cited_provision_stop_at_the_budget(monkeypatch):
    monkeypatch.setattr(check_module, "WIDE_SEARCHES", 4)
    sizes = _chunks_read(monkeypatch)
    lines = [
        f"L'art. 4 dell'AI Act dice che «ogni dipendente deve superare l'esame numero {n} ogni anno»."
        for n in range(4)
    ]
    findings = check_text("\n".join(lines), ItalianOnly()).findings
    assert [f.status for f in findings] == [NOT_FOUND] * 4
    # The AI Act of the stand-in has a text in force and two earlier versions:
    # three searches of the whole act for the first quote, the fourth and last
    # one for the second quote, none for the other two.
    assert sum(1 for size in sizes if size > 1) == 4
    unsearched = [any("dividilo in parti" in m for m in f.messages) for f in findings]
    assert unsearched == [False, True, True, True]
    assert any("Le versioni precedenti non sono state cercate" in m for m in findings[1].messages)
    assert "La citazione non è nel testo vigente." in findings[1].messages
    for finding in findings[2:]:
        assert "La citazione non è nella disposizione citata." in finding.messages
        assert any("Il resto dell'atto e le versioni precedenti" in m for m in finding.messages)


def test_the_same_quote_twice_is_searched_once(monkeypatch):
    sizes = _chunks_read(monkeypatch)
    line = "L'art. 4 dell'AI Act dice che «ogni dipendente deve superare un esame annuale»."
    findings = check_text(f"{line}\n{line}", FakeSource()).findings
    assert [f.status for f in findings] == [NOT_FOUND, NOT_FOUND]
    # The text in force and two earlier versions, in Italian and then in English.
    assert sum(1 for size in sizes if size > 1) == 6


def test_an_altered_quote_past_the_budget_is_still_reported_as_altered(monkeypatch):
    monkeypatch.setattr(check_module, "WIDE_SEARCHES", 0)
    text = (
        "L'art. 13 del GDPR dispone: «il responsabile del trattamento fornisce all'interessato, nel "
        "momento in cui i dati personali sono ottenuti, le seguenti informazioni»."
    )
    [finding] = check_text(text, FakeSource()).findings
    assert finding.status is ALTERED
    assert finding.differences == [{"quoted": "responsabile", "official": "titolare"}]
    assert any("non sono stati cercati" in m for m in finding.messages)


def test_a_document_full_of_invented_quotes_makes_a_bounded_number_of_searches(monkeypatch):
    sizes = _chunks_read(monkeypatch)
    lines = [
        f"L'art. {4 if n % 2 else 50} dell'AI Act prevede "
        + " ".join(f"«ogni dipendente supera l'esame numero {n}-{k} ogni anno»" for k in range(12))
        for n in range(150)
    ]
    started = time.perf_counter()
    findings = check_text("\n".join(lines), FakeSource()).findings
    elapsed = time.perf_counter() - started
    assert len(findings) == 150 and all(f.status is NOT_FOUND for f in findings)
    assert sum(1 for size in sizes if size > 1) == check_module.WIDE_SEARCHES
    assert elapsed < BUDGET


# ─── Uploaded files: what a .docx may unpack to ──────────────────────


def _docx_with(parts: dict[str, bytes], compression: int = zipfile.ZIP_DEFLATED) -> bytes:
    docx = pytest.importorskip("docx")
    buffer = io.BytesIO()
    document = docx.Document()
    document.add_paragraph("Ai sensi dell'art. 13 del GDPR il titolare informa.")
    document.save(buffer)
    out = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(buffer.getvalue())) as source,
        zipfile.ZipFile(out, "w", compression) as target,
    ):
        for info in source.infolist():
            target.writestr(info.filename, source.read(info.filename))
        for name, data in parts.items():
            target.writestr(name, data)
    return out.getvalue()


def test_a_docx_that_unpacks_to_more_than_20_mb_is_refused():
    bomb = _docx_with({"word/media/vuoto.bin": b"\0" * (21 * 1024 * 1024)})
    assert len(bomb) < 100 * 1024  # a few tens of kilobytes on the wire
    with pytest.raises(DocumentCheckError) as error:
        service.text_from_bytes("bomba.docx", bomb)
    assert error.value.code == "unreadable_file"


def test_a_docx_with_a_part_packed_a_thousand_times_is_refused():
    packed = _docx_with({"word/media/vuoto.bin": b"\0" * (5 * 1024 * 1024)})
    with pytest.raises(DocumentCheckError) as error:
        service.text_from_bytes("compresso.docx", packed)
    assert error.value.code == "unreadable_file"


def test_a_docx_with_a_large_image_is_read():
    image = os.urandom(3 * 1024 * 1024)  # does not pack: like a photo
    text = service.text_from_bytes("foto.docx", _docx_with({"word/media/foto.jpg": image}))
    assert "art. 13 del GDPR" in text
