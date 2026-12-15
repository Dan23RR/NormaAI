"""What the check reads in a document: a Word file beyond its body, and what it does not read.

Until December 2026 python-docx gave the paragraphs of the body and then its tables:
footnotes, headers, text boxes, content controls, simple fields and tracked insertions were
lost without a word, a table came after the text it stands in, a merged cell twice. The
Word documents here are written in the XML Word saves, as small as each case needs: what
Word shows is read, in Word's order; a reference outside the body says where it is in
Word's words; what is not text is counted, for the report to say it was not read. The
command lost the letters of a plain text file in UTF-16 or Windows-1252, and an empty
file, a scan and a PDF with a password ended in a report with no references.

Each test is one case. The few marked "as before" guard what python-docx already read
well.
"""

from __future__ import annotations

import io
import time
import zipfile
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

pytest.importorskip("docx")

from src.document_check import extract  # noqa: E402
from src.document_check.extract import load_text, split_references  # noqa: E402
from tests.test_document_check import FakeSource  # noqa: E402

if TYPE_CHECKING:
    from pathlib import Path

_NAMESPACES = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
    "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
    "v": "urn:schemas-microsoft-com:vml",
    "o": "urn:schemas-microsoft-com:office:office",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
}
_NS = " ".join(f'xmlns:{prefix}="{uri}"' for prefix, uri in _NAMESPACES.items())
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml."
# A part of the package: where it goes, its root element, its relationship, its type.
_PARTS = {
    "footnotes": ("word/footnotes.xml", "w:footnotes", "footnotes", "footnotes+xml"),
    "endnotes": ("word/endnotes.xml", "w:endnotes", "endnotes", "endnotes+xml"),
    "settings": ("word/settings.xml", "w:settings", "settings", "settings+xml"),
    "comments": ("word/comments.xml", "w:comments", "comments", "comments+xml"),
    "glossary": (
        "word/glossary/document.xml",
        "w:glossaryDocument",
        "glossaryDocument",
        "document.glossary+xml",
    ),
}
DELETED = "il testo cancellato con le revisioni (il documento è letto con le revisioni accettate)"
TODAY = "2026-12-15"


def _docx(path: Path, body: str, *, sect: str = "", **parts: str) -> Path:
    """A Word document: ``body`` is what w:body holds before its last w:sectPr, ``sect``
    what that w:sectPr holds; ``parts`` the XML inside the root of each other part
    ("footnotes", "settings", "header1", "footer1"...), related as rIdheader1..."""
    files: dict[str, str] = {}
    relationships = []
    overrides = [("/word/document.xml", _TYPE + "document.main+xml")]
    for name, xml in parts.items():
        if name.startswith(("header", "footer")):
            kind = name.rstrip("0123456789")
            where, rel, content = f"word/{name}.xml", kind, f"{kind}+xml"
            root = "w:hdr" if kind == "header" else "w:ftr"
        else:
            where, root, rel, content = _PARTS[name]
        files[where] = f"<{root} {_NS}>{xml}</{root}>"
        relationships.append((f"rId{name}", _REL + rel, where.removeprefix("word/")))
        overrides.append(("/" + where, _TYPE + content))
    files["word/document.xml"] = (
        f"<w:document {_NS}><w:body>{body}<w:sectPr>{sect}</w:sectPr></w:body></w:document>"
    )
    files["word/_rels/document.xml.rels"] = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(
            f'<Relationship Id="{i}" Type="{t}" Target="{target}"/>'
            for i, t, target in relationships
        )
        + "</Relationships>"
    )
    files["_rels/.rels"] = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'<Relationship Id="rId1" Type="{_REL}officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    files["[Content_Types].xml"] = (
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        + "".join(f'<Override PartName="{n}" ContentType="{c}"/>' for n, c in overrides)
        + "</Types>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as package:
        for name, xml in files.items():
            package.writestr(name, '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + xml)
    return path


def _p(text: str) -> str:
    return f'<w:p><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'


def _tc(text: str, properties: str = "") -> str:
    return f'<w:tc>{properties}<w:p><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p></w:tc>'


def _table(*rows: str, columns: int = 2) -> str:
    grid = "<w:gridCol/>" * columns
    return f"<w:tbl><w:tblGrid>{grid}</w:tblGrid>{''.join(rows)}</w:tbl>"


def _row(*cells: str) -> str:
    return f"<w:tr>{''.join(cells)}</w:tr>"


# The two notes that are not notes, at the start of every notes part Word saves.
_SEPARATORS = (
    '<w:{0} w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:{0}>'
    '<w:{0} w:type="continuationSeparator" w:id="0"><w:p><w:r>'
    "<w:continuationSeparator/></w:r></w:p></w:{0}>"
)


def _notes(kind: str, *notes: tuple[int, str]) -> str:
    """A notes part: Word writes the note's own mark first, then a space, then the text."""
    mark = "footnoteRef" if kind == "footnote" else "endnoteRef"
    return _SEPARATORS.format(kind) + "".join(
        f'<w:{kind} w:id="{n}"><w:p><w:r><w:{mark}/></w:r><w:r><w:t xml:space="preserve"> '
        f"{text}</w:t></w:r></w:p></w:{kind}>"
        for n, text in notes
    )


def _mark(n: int, kind: str = "footnote") -> str:
    return f'<w:r><w:{kind}Reference w:id="{n}"/></w:r>'


def _said(text: str, *marks: str) -> str:
    """A paragraph with ``text``, then the marks of notes."""
    return f'<w:p><w:r><w:t xml:space="preserve">{text}</w:t></w:r>{"".join(marks)}</w:p>'


def _uses(kind: str, page: str, rid: str) -> str:
    """The reference of a section to a header or a footer."""
    return f'<w:{kind}Reference w:type="{page}" r:id="rId{rid}"/>'


def _read(path: Path) -> extract.DocumentText:
    return extract.load_document(path)


def _where(document: extract.DocumentText) -> list[tuple[int, int, str]]:
    return [(part.first_line, part.last_line, part.label) for part in document.parts]


# ─── The body, in Word's order ───────────────────────────────────────


def test_a_table_is_read_where_it_stands(tmp_path):
    body = (
        _p("Prima: art. 5 GDPR.")
        + _table(_row(_tc("Base"), _tc("art. 6 GDPR")))
        + _p("Dopo: art. 7 GDPR.")
    )
    assert load_text(_docx(tmp_path / "tabella.docx", body)).split("\n") == [
        "Prima: art. 5 GDPR.",
        "Base | art. 6 GDPR",
        "Dopo: art. 7 GDPR.",
    ]


def test_a_merged_cell_is_read_once(tmp_path):
    body = _table(
        _row(
            _tc("Unita in verticale: art. 18 GDPR", '<w:tcPr><w:vMerge w:val="restart"/></w:tcPr>'),
            _tc("art. 15 GDPR"),
        ),
        _row(_tc("", "<w:tcPr><w:vMerge/></w:tcPr>"), _tc("art. 16 GDPR")),
        _row(_tc("Unita in orizzontale: art. 17 GDPR", '<w:tcPr><w:gridSpan w:val="2"/></w:tcPr>')),
    )
    assert load_text(_docx(tmp_path / "unite.docx", body)).split("\n") == [
        "Unita in verticale: art. 18 GDPR | art. 15 GDPR",
        " | art. 16 GDPR",
        "Unita in orizzontale: art. 17 GDPR",
    ]


def test_a_table_in_a_cell_is_read_in_the_cell(tmp_path):
    inner = _table(_row(_tc("Annidata: art. 19 GDPR"), _tc("art. 20 GDPR")))
    # Word ends a cell with a paragraph: after a table in it, an empty one.
    cell = f"<w:tc><w:p><w:r><w:t>Cella</w:t></w:r></w:p>{inner}<w:p/></w:tc>"
    path = _docx(tmp_path / "annidata.docx", _table(_row(cell, _tc("Semplice"))))
    assert load_text(path).split("\n") == [
        "Cella",
        "Annidata: art. 19 GDPR | art. 20 GDPR",
        " | Semplice",
    ]


_CONTROL = "<w:sdt><w:sdtPr/><w:sdtContent>{}</w:sdtContent></w:sdt>"


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        pytest.param(
            _CONTROL.format(_p("Blocco: art. 24 GDPR.")), "Blocco: art. 24 GDPR.", id="blocco"
        ),
        pytest.param(
            '<w:p><w:r><w:t xml:space="preserve">In linea: </w:t></w:r>'
            + _CONTROL.format("<w:r><w:t>art. 25 GDPR</w:t></w:r>")
            + "</w:p>",
            "In linea: art. 25 GDPR",
            id="in-linea",
        ),
        pytest.param(
            _table(_CONTROL.format(_row(_tc("Riga in un controllo: art. 7 GDPR")))),
            "Riga in un controllo: art. 7 GDPR",
            id="riga",
        ),
        pytest.param(
            _table(
                _row(
                    _tc("Cella: art. 8 GDPR"),
                    _CONTROL.format(_tc("Cella in un controllo: art. 9 GDPR")),
                )
            ),
            "Cella: art. 8 GDPR | Cella in un controllo: art. 9 GDPR",
            id="cella",
        ),
        pytest.param(
            '<w:customXml w:element="clausola">'
            + _p("Dentro customXml: art. 10 GDPR.")
            + "</w:customXml>",
            "Dentro customXml: art. 10 GDPR.",
            id="customxml-blocco",
        ),
        pytest.param(
            '<w:p><w:customXml w:element="frase"><w:r><w:t>In linea: art. 11 GDPR.</w:t>'
            "</w:r></w:customXml></w:p>",
            "In linea: art. 11 GDPR.",
            id="customxml-in-linea",
        ),
    ],
)
def test_the_text_of_content_controls_is_read(tmp_path, body, expected):
    assert load_text(_docx(tmp_path / "controlli.docx", body)) == expected


def test_text_inserted_with_tracked_changes_is_read(tmp_path):
    body = (
        '<w:p><w:r><w:t xml:space="preserve">Modifiche: </w:t></w:r><w:ins w:id="1" '
        'w:author="Revisore"><w:r><w:t>inserito art. 38 GDPR.</w:t></w:r></w:ins></w:p>'
    )
    assert load_text(_docx(tmp_path / "inserito.docx", body)) == "Modifiche: inserito art. 38 GDPR."


def test_text_deleted_with_tracked_changes_is_not_read_and_the_report_says_so(tmp_path):
    body = (
        '<w:p><w:r><w:t xml:space="preserve">Modifiche: resta l\'art. 5 GDPR.</w:t></w:r>'
        '<w:del w:id="2" w:author="Revisore"><w:r><w:delText xml:space="preserve"> Tolto '
        "l'art. 39 GDPR.</w:delText></w:r></w:del></w:p>"
    )
    path = _docx(tmp_path / "cancellato.docx", body)
    assert load_text(path) == "Modifiche: resta l'art. 5 GDPR."  # as before
    assert _read(path).unread == [DELETED]


def test_text_moved_with_tracked_changes_is_read_once_in_its_new_place(tmp_path):
    # Word keeps the words in both places, as text: struck through in the old one.
    moved = "<w:r><w:t>Spostato: art. 44 GDPR.</w:t></w:r>"
    body = (
        _p("Primo: art. 5 GDPR.")
        + f'<w:p><w:moveFrom w:id="1" w:author="Revisore">{moved}</w:moveFrom></w:p>'
        + _p("Secondo: art. 6 GDPR.")
        + f'<w:p><w:moveTo w:id="2" w:author="Revisore">{moved}</w:moveTo></w:p>'
    )
    assert load_text(_docx(tmp_path / "spostato.docx", body)).split("\n") == [
        "Primo: art. 5 GDPR.",
        "",
        "Secondo: art. 6 GDPR.",
        "Spostato: art. 44 GDPR.",
    ]


def test_the_result_of_a_simple_field_is_read(tmp_path):
    body = (
        '<w:p><w:r><w:t xml:space="preserve">Campo semplice: </w:t></w:r>'
        '<w:fldSimple w:instr=" REF Norma "><w:r><w:t>art. 31 GDPR</w:t></w:r></w:fldSimple></w:p>'
    )
    assert load_text(_docx(tmp_path / "campo.docx", body)) == "Campo semplice: art. 31 GDPR"


def _field(code: str, result: str) -> str:
    return (
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        f'<w:r><w:instrText xml:space="preserve">{code}</w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        f"<w:r><w:t>{result}</w:t></w:r>"
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
    )


def test_only_the_result_of_a_field_is_read_never_its_code(tmp_path):
    # An IF field with a DOCPROPERTY field in its code: what the inner field gives is
    # part of the code, and Word shows only the result of the IF.
    code = (
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText xml:space="preserve"> IF </w:instrText></w:r>'
        + _field(" DOCPROPERTY Norma ", "art. 99 GDPR")
        + '<w:r><w:instrText xml:space="preserve"> = "x" "a" "b" </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>art. 13 GDPR</w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
    )
    body = f'<w:p><w:r><w:t xml:space="preserve">Campo: </w:t></w:r>{code}</w:p>'
    assert load_text(_docx(tmp_path / "campi.docx", body)) == "Campo: art. 13 GDPR"


def test_a_field_never_closed_loses_no_text(tmp_path):
    # As before. A damaged document: the field starts and never ends.
    body = (
        '<w:p><w:r><w:t xml:space="preserve">Prima: art. 5 GDPR. </w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:t>Dopo: art. 6 GDPR.</w:t>'
        "</w:r></w:p>" + _p("Ancora: art. 7 GDPR.")
    )
    assert load_text(_docx(tmp_path / "rotto.docx", body)).split("\n") == [
        "Prima: art. 5 GDPR. Dopo: art. 6 GDPR.",
        "Ancora: art. 7 GDPR.",
    ]


def test_a_field_whose_end_is_deleted_loses_no_text(tmp_path):
    # As before. The end of an index entry deleted with tracked changes: what follows is
    # text all the same.
    body = (
        '<w:p><w:r><w:t xml:space="preserve">Prima: art. 5 GDPR. </w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText xml:space="preserve"> XE "voce" </w:instrText></w:r>'
        '<w:del w:id="1" w:author="Revisore"><w:r><w:fldChar w:fldCharType="end"/></w:r></w:del>'
        '<w:r><w:t xml:space="preserve"> dopo: art. 7 GDPR.</w:t></w:r></w:p>'
        + _p("Paragrafo seguente: art. 8 GDPR.")
    )
    assert load_text(_docx(tmp_path / "fine_cancellata.docx", body)).split("\n") == [
        "Prima: art. 5 GDPR.  dopo: art. 7 GDPR.",
        "Paragrafo seguente: art. 8 GDPR.",
    ]


def test_the_text_of_a_smart_tag_is_read(tmp_path):
    body = (
        '<w:p><w:r><w:t xml:space="preserve">Caso: </w:t></w:r>'
        '<w:smartTag w:uri="urn:schemas-microsoft-com:office:smarttags" w:element="place">'
        "<w:r><w:t>art. 27 GDPR</w:t></w:r></w:smartTag></w:p>"
    )
    assert load_text(_docx(tmp_path / "smarttag.docx", body)) == "Caso: art. 27 GDPR"


def test_a_page_break_between_two_words_is_a_space(tmp_path):
    # Glued together, "art. 8 GDPRart. 9 GDPR" was one reference: article 9 was not checked.
    body = (
        '<w:p><w:r><w:t>art. 8 GDPR</w:t><w:br w:type="page"/><w:t>art. 9 GDPR</w:t>'
        '<w:br w:type="column"/><w:t>art. 10 GDPR</w:t></w:r></w:p>'
        '<w:p><w:r><w:br w:type="page"/><w:t>Titolo dopo il salto</w:t></w:r></w:p>'
    )
    text = load_text(_docx(tmp_path / "salto.docx", body))
    assert text.split("\n") == ["art. 8 GDPR art. 9 GDPR art. 10 GDPR", "Titolo dopo il salto"]
    references, _ = split_references(text)
    assert [r.raw for r in references] == ["art. 8 GDPR", "art. 9 GDPR", "art. 10 GDPR"]


def test_links_hidden_text_breaks_and_hyphens_are_read_as_before(tmp_path):
    # As before: hidden text too (Word does not show it), a non-breaking hyphen as "-",
    # an optional one and a symbol as nothing, a line break as a new line.
    body = (
        '<w:p><w:hyperlink w:anchor="norma"><w:r><w:t>art. 36 GDPR</w:t></w:r></w:hyperlink>'
        '<w:r><w:rPr><w:vanish/></w:rPr><w:t xml:space="preserve"> nascosto art. 46 GDPR</w:t>'
        '</w:r></w:p><w:p><w:r><w:t xml:space="preserve">art. 2</w:t><w:noBreakHyphen/><w:t '
        'xml:space="preserve">ter; art.</w:t><w:softHyphen/><w:t xml:space="preserve"> 6 GDPR'
        '</w:t><w:sym w:font="Wingdings" w:char="F0E0"/><w:tab/><w:t>art. 8 riga</w:t><w:br/>'
        "<w:t>a capo</w:t></w:r></w:p>"
    )
    assert load_text(_docx(tmp_path / "come_prima.docx", body)).split("\n") == [
        "art. 36 GDPR nascosto art. 46 GDPR",
        "art. 2-ter; art. 6 GDPR\tart. 8 riga",
        "a capo",
    ]


# ─── Text boxes ──────────────────────────────────────────────────────


def _text_box(text: str) -> str:
    """A text box as Word 2010 and later saves it: the shape, and the same text again in
    the old form (VML) for programs that do not read the new one."""
    content = f"<w:txbxContent>{_p(text)}</w:txbxContent>"
    return (
        "<w:r><mc:AlternateContent>"
        '<mc:Choice Requires="wps"><w:drawing><wp:anchor><wp:docPr id="1" name="Casella 1"/>'
        '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/'
        f'wordprocessingShape"><wps:wsp><wps:txbx>{content}</wps:txbx></wps:wsp>'
        "</a:graphicData></a:graphic></wp:anchor></w:drawing></mc:Choice>"
        f'<mc:Fallback><w:pict><v:shape id="casella"><v:textbox>{content}</v:textbox>'
        "</v:shape></w:pict></mc:Fallback></mc:AlternateContent></w:r>"
    )


def test_a_text_box_is_read_once_after_the_body_and_says_so(tmp_path):
    body = (
        '<w:p><w:r><w:t xml:space="preserve">Vedi il riquadro.</w:t></w:r>'
        f"{_text_box('Riquadro: art. 35 GDPR.')}</w:p>"
        + _p("Dopo: art. 32 GDPR.")
        + '<w:p><w:r><w:pict><v:shape id="vecchia"><v:textbox><w:txbxContent>'
        + _p("Solo VML: art. 34 GDPR.")
        + "</w:txbxContent></v:textbox></v:shape></w:pict></w:r></w:p>"
    )
    path = _docx(tmp_path / "casella.docx", body)
    assert load_text(path).split("\n") == [
        "Vedi il riquadro.",
        "Dopo: art. 32 GDPR.",
        "",
        "",
        "Riquadro: art. 35 GDPR.",
        "",
        "Solo VML: art. 34 GDPR.",
    ]
    document = _read(path)
    assert _where(document) == [(5, 5, "casella di testo"), (7, 7, "casella di testo")]
    assert [part.anchor for part in document.parts] == [1, 3]


# ─── Footnotes and endnotes ──────────────────────────────────────────


def test_a_footnote_is_read_after_the_body_and_says_its_number(tmp_path):
    body = _said("Le violazioni si notificano.", _mark(1)) + _p("Fine del corpo.")
    footnotes = _notes("footnote", (1, "Ai sensi dell'art. 33 GDPR."))
    path = _docx(tmp_path / "nota.docx", body, footnotes=footnotes)
    assert load_text(path).split("\n") == [
        "Le violazioni si notificano.",
        "Fine del corpo.",
        "",
        " Ai sensi dell'art. 33 GDPR.",
    ]
    document = _read(path)
    assert _where(document) == [(4, 4, "nota a piè di pagina 1")]
    assert document.parts[0].anchor == 1 and document.parts[0].mark == "1"


def test_notes_are_numbered_in_the_order_of_their_marks(tmp_path):
    # Word numbers notes where their marks stand, not by the number it stores them with.
    in_cell = "<w:tc>" + _said("In cella.", _mark(1)) + "</w:tc>"
    body = _said("Prima frase.", _mark(2)) + _table(_row(_tc("Cella"), in_cell))
    footnotes = _notes("footnote", (1, "Seconda: art. 34 GDPR."), (2, "Prima: art. 33 GDPR."))
    path = _docx(tmp_path / "ordine.docx", body, footnotes=footnotes)
    assert load_text(path).split("\n")[3:] == [
        " Prima: art. 33 GDPR.",
        "",
        " Seconda: art. 34 GDPR.",
    ]
    labels = [part.label for part in _read(path).parts]
    assert labels == ["nota a piè di pagina 1", "nota a piè di pagina 2"]


_TWO_NOTES = _notes("footnote", (1, "Una: art. 33 GDPR."), (2, "Due: art. 34 GDPR."))


@pytest.mark.parametrize(
    ("settings", "expected"),
    [
        pytest.param(
            '<w:footnotePr><w:numFmt w:val="lowerRoman"/><w:numStart w:val="3"/></w:footnotePr>',
            ["nota a piè di pagina iii", "nota a piè di pagina iv"],
            id="romani-da-3",
        ),
        pytest.param(
            '<w:footnotePr><w:numFmt w:val="lowerLetter"/></w:footnotePr>',
            ["nota a piè di pagina a", "nota a piè di pagina b"],
            id="lettere",
        ),
        pytest.param(
            '<w:footnotePr><w:numRestart w:val="eachPage"/></w:footnotePr>',
            ["nota a piè di pagina", "nota a piè di pagina"],
            id="ogni-pagina",
        ),
        pytest.param(
            '<w:footnotePr><w:numFmt w:val="chicago"/><w:numStart w:val="40"/></w:footnotePr>',
            ["nota a piè di pagina §§§§§§§§§§", "nota a piè di pagina 41"],
            id="segni-poi-numeri",
        ),
        # A file that would make labels of millions of characters: a number, or no start.
        pytest.param(
            '<w:footnotePr><w:numFmt w:val="chicago"/><w:numStart w:val="999999"/></w:footnotePr>',
            ["nota a piè di pagina 999999", "nota a piè di pagina 1000000"],
            id="segni-da-un-milione",
        ),
        pytest.param(
            f'<w:footnotePr><w:numFmt w:val="upperRoman"/><w:numStart w:val="{"9" * 5000}"/>'
            "</w:footnotePr>",
            ["nota a piè di pagina I", "nota a piè di pagina II"],
            id="cinquemila-cifre",
        ),
    ],
)
def test_a_note_says_the_number_word_gives_it(tmp_path, settings, expected):
    body = _said("Una.", _mark(1)) + _said("Due.", _mark(2))
    path = _docx(tmp_path / "numeri.docx", body, footnotes=_TWO_NOTES, settings=settings)
    assert "Due: art. 34 GDPR." in load_text(path)
    assert [part.label for part in _read(path).parts] == expected


def test_a_note_with_a_sign_of_its_own_takes_no_number(tmp_path):
    signed = '<w:r><w:footnoteReference w:customMarkFollows="1" w:id="1"/><w:t>*</w:t></w:r>'
    body = _said("Col segno.", signed) + _said("Col numero.", _mark(2))
    path = _docx(tmp_path / "segno.docx", body, footnotes=_TWO_NOTES)
    # The sign stands in the text, as Word shows it.
    assert load_text(path).split("\n")[:2] == ["Col segno.*", "Col numero."]
    labels = [part.label for part in _read(path).parts]
    assert labels == ["nota a piè di pagina *", "nota a piè di pagina 1"]


def test_a_long_sign_of_its_own_is_cut_in_the_label(tmp_path):
    # A file built to fill the report: every finding of the note repeats its label.
    signed = (
        '<w:r><w:footnoteReference w:customMarkFollows="1" w:id="1"/>'
        f"<w:t>{'x' * 200_000}</w:t></w:r>"
    )
    notes = _notes("footnote", (1, "art. 5 GDPR"), (2, "art. 6 GDPR"))
    path = _docx(tmp_path / "segno_lungo.docx", _said("Col segno.", signed), footnotes=notes)
    assert [part.label for part in _read(path).parts] == [f"nota a piè di pagina {'x' * 10}…"]


def test_each_sign_of_its_own_is_the_text_right_after_its_mark(tmp_path):
    # Three notes called in one run: each mark took its sign and the signs after it.
    signed = "".join(
        f'<w:footnoteReference w:customMarkFollows="1" w:id="{n}"/><w:t>{sign}</w:t>'
        for n, sign in ((1, "*"), (2, "†"), (3, "‡"))
    )
    notes = _notes("footnote", (1, "Una."), (2, "Due."), (3, "Tre."))
    body = _said("Tre segni.", f"<w:r>{signed}</w:r>")
    path = _docx(tmp_path / "segni.docx", body, footnotes=notes)
    assert [part.label for part in _read(path).parts] == [
        "nota a piè di pagina *",
        "nota a piè di pagina †",
        "nota a piè di pagina ‡",
    ]


def test_many_notes_are_read_in_a_time_that_grows_with_them(tmp_path):
    # Each mark was compared with every note met before it: 40,000 notes took 98 seconds.
    many = 40_000
    body = _said("Testo.", "".join(_mark(n) for n in range(1, many + 1)))
    notes = _notes("footnote", *((n, "a") for n in range(1, many + 1)))
    path = _docx(tmp_path / "molte_note.docx", body, footnotes=notes)
    started = time.perf_counter()
    document = _read(path)
    assert len(document.parts) == many
    assert time.perf_counter() - started < 10  # about 1 second


def test_notes_with_a_field_never_closed_are_read_in_a_time_that_grows_with_them(tmp_path):
    # Such a note is read again without fields, and each time the notes already called
    # were gathered again from the first: 16,000 notes took 55 seconds.
    many = 16_000
    never_closed = '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:t>a</w:t></w:r>'
    notes = _SEPARATORS.format("footnote") + "".join(
        f'<w:footnote w:id="{n}"><w:p>{never_closed}</w:p></w:footnote>' for n in range(1, many + 1)
    )
    body = _said("Testo.", "".join(_mark(n) for n in range(1, many + 1)))
    path = _docx(tmp_path / "campi_aperti.docx", body, footnotes=notes)
    started = time.perf_counter()
    document = _read(path)
    assert len(document.parts) == many
    assert time.perf_counter() - started < 10  # half a second


def test_signs_of_their_own_in_one_run_are_read_in_a_time_that_grows_with_them(tmp_path):
    # Each mark read every sign after it in the run: 8,000 notes took 35 seconds.
    many = 8_000
    signed = "".join(
        f'<w:footnoteReference w:customMarkFollows="1" w:id="{n}"/><w:t>*</w:t>'
        for n in range(1, many + 1)
    )
    notes = _notes("footnote", *((n, "a") for n in range(1, many + 1)))
    body = _said("Testo.", f"<w:r>{signed}</w:r>")
    path = _docx(tmp_path / "molti_segni.docx", body, footnotes=notes)
    started = time.perf_counter()
    document = _read(path)
    assert {part.label for part in document.parts} == {"nota a piè di pagina *"}
    assert time.perf_counter() - started < 10  # a fifth of a second


def test_the_part_of_a_line_is_found_in_a_time_that_grows_with_the_parts():
    # Each call made a list of all the parts: 20,000 notes, each with a reference, took
    # 11 seconds to place their references, and the time grew with the square.
    parts = [extract.Part(3 * n + 3, 3 * n + 4, f"nota {n}") for n in range(20_000)]
    started = time.perf_counter()
    found = [extract.part_at(parts, line) for line in range(1, 60_003)]
    assert time.perf_counter() - started < 5  # a tenth of a second
    assert found[:6] == [None, None, parts[0], parts[0], None, parts[1]]


def test_notes_numbered_again_in_each_section_say_the_section(tmp_path):
    end_of_first = (
        "<w:p><w:pPr><w:sectPr/></w:pPr><w:r><w:t>Fine della sezione 1.</w:t></w:r></w:p>"
    )
    body = _said("Una.", _mark(1)) + end_of_first + _said("Due.", _mark(2))
    settings = '<w:footnotePr><w:numRestart w:val="eachSect"/></w:footnotePr>'
    path = _docx(tmp_path / "sezioni.docx", body, footnotes=_TWO_NOTES, settings=settings)
    assert "Una: art. 33 GDPR." in load_text(path)
    assert [part.label for part in _read(path).parts] == [
        "nota a piè di pagina 1, sezione 1",
        "nota a piè di pagina 1, sezione 2",
    ]


def test_endnotes_are_read_after_the_footnotes(tmp_path):
    body = _said("Testo.", _mark(1, "endnote"), _mark(1))
    path = _docx(
        tmp_path / "chiusura.docx",
        body,
        footnotes=_notes("footnote", (1, "A piè di pagina: art. 33 GDPR.")),
        endnotes=_notes("endnote", (1, "Di chiusura: art. 35 GDPR.")),
    )
    assert load_text(path).endswith(" Di chiusura: art. 35 GDPR.")
    labels = [part.label for part in _read(path).parts]
    assert labels == ["nota a piè di pagina 1", "nota di chiusura i"]


def test_a_note_word_does_not_show_is_not_read(tmp_path):
    # Note 2 is called only in text deleted with tracked changes, note 3 by no mark; the
    # notice that a note goes on in the next page is Word's, not the document's.
    body = (
        '<w:p><w:r><w:t xml:space="preserve">Corpo.</w:t></w:r>'
        + _mark(1)
        + '<w:del w:id="9" w:author="Revisore"><w:r><w:delText>Tolto.</w:delText></w:r>'
        + '<w:r><w:footnoteReference w:id="2"/></w:r></w:del></w:p>'
    )
    footnotes = _notes(
        "footnote",
        (1, "Vista: art. 33 GDPR."),
        (2, "Cancellata: art. 34 GDPR."),
        (3, "Orfana: art. 36 GDPR."),
    ) + (
        '<w:footnote w:type="continuationNotice" w:id="4"><w:p><w:r>'
        "<w:t>(segue) art. 37 GDPR</w:t></w:r></w:p></w:footnote>"
    )
    path = _docx(tmp_path / "nascoste.docx", body, footnotes=footnotes)
    assert load_text(path).split("\n") == ["Corpo.", "", " Vista: art. 33 GDPR."]
    assert [part.label for part in _read(path).parts] == ["nota a piè di pagina 1"]


def test_a_note_whose_mark_is_deleted_is_not_read_and_the_report_says_so(tmp_path):
    body = (
        '<w:p><w:r><w:t xml:space="preserve">Corpo: art. 5 GDPR.</w:t></w:r>'
        '<w:del w:id="3" w:author="Revisore"><w:r><w:footnoteReference w:id="1"/></w:r>'
        "</w:del></w:p>"
    )
    footnotes = _notes("footnote", (1, "Nota tolta: art. 33 GDPR."))
    document = _read(_docx(tmp_path / "richiamo_tolto.docx", body, footnotes=footnotes))
    assert document.text == "Corpo: art. 5 GDPR."
    assert document.unread == [DELETED]


def test_a_note_is_read_next_to_the_line_that_calls_it(tmp_path):
    # "Del medesimo regolamento" in a note is the regulation of the line that calls it,
    # not the last one the document names.
    body = _said("Il trattamento dei dati segue il Regolamento (UE) 2016/679.", _mark(1)) + _p(
        "I sistemi di IA seguono il Regolamento (UE) 2024/1689, art. 4."
    )
    footnotes = _notes(
        "footnote", (1, "Si veda l'art. 6 del medesimo regolamento; v. anche l'art. 9 reg. cit.")
    )
    document = _read(_docx(tmp_path / "medesimo.docx", body, footnotes=footnotes))
    references, _ = extract.part_references(document.text, document.parts)
    assert [(r.line, r.act.key if r.act else None) for r in references] == [
        (4, "32016R0679"),
        (4, "32016R0679"),
    ]
    # Their positions are those of the document's text, where the note is after the body.
    assert [document.text[r.start : r.end] for r in references] == ["art. 6", "art. 9"]
    assert all(ref.part is document.parts[0] for ref in references)


def test_a_note_is_read_where_the_line_calls_it(tmp_path):
    # Two regulations in one line, a note after each: "del medesimo regolamento" is the
    # one right before its mark, not the last one the line names.
    body = (
        '<w:p><w:r><w:t xml:space="preserve">Il Regolamento (UE) 2016/679</w:t></w:r>'
        + _mark(1)
        + '<w:r><w:t xml:space="preserve"> e il Regolamento (UE) 2024/1689</w:t></w:r>'
        + _mark(2)
        + '<w:r><w:t xml:space="preserve"> si applicano insieme.</w:t></w:r></w:p>'
    )
    footnotes = _notes(
        "footnote",
        (1, "V. art. 13 del medesimo regolamento."),
        (2, "V. art. 50 del medesimo regolamento."),
    )
    document = _read(_docx(tmp_path / "due_note.docx", body, footnotes=footnotes))
    assert [(part.anchor, part.column) for part in document.parts] == [(1, 28), (1, 60)]
    references, _ = extract.part_references(document.text, document.parts)
    assert [(r.raw, r.act.key if r.act else None, r.part.mark) for r in references] == [
        ("art. 13 del medesimo regolamento", "32016R0679", "1"),
        ("art. 50 del medesimo regolamento", "32024R1689", "2"),
    ]


def test_a_note_called_inside_a_citation_is_read_after_it(tmp_path):
    # The mark stands after "art. 6", before its act: the note is about the whole
    # citation, so "del medesimo regolamento" is the act that follows the mark, not the
    # one of the paragraph before.
    body = _p("I sistemi di IA seguono il Regolamento (UE) 2024/1689.") + (
        "<w:p><w:r><w:t>L'art. 6</w:t></w:r>"
        + _mark(1)
        + '<w:r><w:t xml:space="preserve"> del Regolamento (UE) 2016/679 disciplina la '
        "liceità del trattamento.</w:t></w:r></w:p>"
    )
    footnotes = _notes("footnote", (1, "V. anche l'art. 9 del medesimo regolamento."))
    document = _read(_docx(tmp_path / "segno_nella_citazione.docx", body, footnotes=footnotes))
    assert [(part.anchor, part.column) for part in document.parts] == [(2, 8)]
    references, _ = extract.part_references(document.text, document.parts)
    assert [(r.raw, r.act.key if r.act else None) for r in references] == [
        ("art. 9 del medesimo regolamento", "32016R0679")
    ]


def test_a_text_box_is_read_where_the_line_holds_it(tmp_path):
    body = (
        '<w:p><w:r><w:t xml:space="preserve">Il Regolamento (UE) 2016/679 </w:t></w:r>'
        + _text_box("Riquadro: art. 13 del medesimo regolamento.")
        + '<w:r><w:t xml:space="preserve">e il Regolamento (UE) 2024/1689.</w:t></w:r></w:p>'
    )
    document = _read(_docx(tmp_path / "casella_in_riga.docx", body))
    assert [(part.anchor, part.column) for part in document.parts] == [(1, 29)]
    references, _ = extract.part_references(document.text, document.parts)
    assert [(r.raw, r.act.key if r.act else None) for r in references] == [
        ("art. 13 del medesimo regolamento", "32016R0679")
    ]


# ─── Headers and footers ─────────────────────────────────────────────


def test_headers_and_footers_are_read_after_the_notes(tmp_path):
    path = _docx(
        tmp_path / "intestazione.docx",
        _said("Corpo.", _mark(1)),
        sect=_uses("header", "default", "header1") + _uses("footer", "default", "footer1"),
        footnotes=_notes("footnote", (1, "Nota: art. 33 GDPR.")),
        header1=_p("Registro ai sensi dell'art. 30 GDPR"),
        footer1=_p("DPO designato ai sensi dell'art. 37 GDPR"),
    )
    assert load_text(path).split("\n") == [
        "Corpo.",
        "",
        " Nota: art. 33 GDPR.",
        "",
        "Registro ai sensi dell'art. 30 GDPR",
        "",
        "DPO designato ai sensi dell'art. 37 GDPR",
    ]
    assert _where(_read(path)) == [
        (3, 3, "nota a piè di pagina 1"),
        (5, 5, "intestazione"),
        (7, 7, "piè di pagina"),
    ]


def test_the_first_page_and_the_even_pages_say_so(tmp_path):
    path = _docx(
        tmp_path / "pagine.docx",
        _p("Corpo."),
        sect=(
            _uses("header", "default", "header1")
            + _uses("header", "first", "header2")
            + _uses("header", "even", "header3")
            + "<w:titlePg/>"
        ),
        settings="<w:evenAndOddHeaders/>",
        header1=_p("Dispari: art. 30 GDPR"),
        header2=_p("Prima pagina: art. 31 GDPR"),
        header3=_p("Pari: art. 36 GDPR"),
    )
    assert "Pari: art. 36 GDPR" in load_text(path)
    assert [part.label for part in _read(path).parts] == [
        "intestazione della prima pagina",
        "intestazione delle pagine dispari",
        "intestazione delle pagine pari",
    ]


def test_a_header_the_document_does_not_show_is_not_read(tmp_path):
    # A first-page header without "different first page", an even-page one without
    # "different odd and even pages": Word keeps them and shows neither. An empty footer
    # has nothing to read.
    path = _docx(
        tmp_path / "non_mostrate.docx",
        _p("Corpo."),
        sect=(
            _uses("header", "default", "header1")
            + _uses("header", "first", "header2")
            + _uses("header", "even", "header3")
            + _uses("footer", "default", "footer1")
        ),
        header1=_p("Mostrata: art. 30 GDPR"),
        header2=_p("Prima pagina: art. 31 GDPR"),
        header3=_p("Pari: art. 36 GDPR"),
        footer1="<w:p/>",
    )
    assert load_text(path).split("\n") == ["Corpo.", "", "Mostrata: art. 30 GDPR"]
    assert [part.label for part in _read(path).parts] == ["intestazione"]


def test_a_section_without_a_header_of_its_own_shows_the_one_before(tmp_path):
    def section(text: str, sect: str = "") -> str:
        return f"<w:p><w:pPr><w:sectPr>{sect}</w:sectPr></w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>"

    body = section("Sezione 1.", _uses("header", "default", "header1")) + section("Sezione 2.")
    path = _docx(
        tmp_path / "sezioni.docx",
        body + _p("Sezione 3."),
        sect=_uses("header", "default", "header2"),
        header1=_p("Prima e seconda: art. 30 GDPR"),
        header2=_p("Terza: art. 38 GDPR"),
    )
    assert "Prima e seconda: art. 30 GDPR" in load_text(path)
    assert [part.label for part in _read(path).parts] == [
        "intestazione, sezioni 1 e 2",
        "intestazione, sezione 3",
    ]


def _sections(*headers: str) -> tuple[str, str]:
    """A body of sections, each with the header named or, with "", the one before;
    and what the last section, the body's own, holds."""
    *before, last = (_uses("header", "default", rid) if rid else "" for rid in headers)
    return "".join(f"<w:p><w:pPr><w:sectPr>{s}</w:sectPr></w:pPr></w:p>" for s in before), last


@pytest.mark.parametrize(
    "headers, expected",
    [
        pytest.param(
            ["header1", "header2"] + [""] * 38,
            ["intestazione, sezione 1", "intestazione, sezioni 2-40"],
            id="di-seguito",
        ),
        pytest.param(
            ["header1", "header2", "", "", "header1", "header2"],
            ["intestazione, sezioni 1 e 5", "intestazione, sezioni 2-4 e 6"],
            id="a-gruppi",
        ),
        pytest.param(
            ["header1", "header2"] * 10 + ["header1"],
            [
                "intestazione, sezioni 1, 3, 5, 7, 9 e altre 6",
                "intestazione, sezioni 2, 4, 6, 8, 10 e altre 5",
            ],
            id="alterne",
        ),
    ],
)
def test_a_header_shown_in_many_sections_names_them_in_a_short_label(tmp_path, headers, expected):
    # The label named every section: a file of 8,000 sections made one of 47,000
    # characters, repeated in every finding of the header.
    body, sect = _sections(*headers)
    path = _docx(
        tmp_path / "sezioni.docx",
        body,
        sect=sect,
        header1=_p("Una: art. 30 GDPR"),
        header2=_p("Altra: art. 38 GDPR"),
    )
    assert [part.label for part in _read(path).parts] == expected


def test_a_header_in_thousands_of_sections_makes_a_small_report(tmp_path):
    # 8,000 sections and a header with twenty references: the label named every section,
    # each finding of the header repeated it, and the PDF report the site makes from the
    # stored findings stopped with an error.
    import json

    from src.document_check.check import build_lock
    from src.document_check.pdf import render_pdf
    from src.document_check.serialize import check_from_json, findings_to_json
    from src.reports.letterhead import Letterhead

    body, sect = _sections("header1", "header2", *[""] * 7_998)
    references = "".join(_p(f"Si veda l'art. {n} GDPR.") for n in range(5, 25))
    path = _docx(
        tmp_path / "sezioni.docx",
        _p("Corpo: art. 5 GDPR.") + body,
        sect=sect,
        header1=_p("Prima."),
        header2=references,
    )
    document = _read(path)
    assert [part.label for part in document.parts][-1] == "intestazione, sezioni 2-8000"
    check = _checked(document)
    stored = findings_to_json(check, build_lock(check))
    assert len(stored) == 21
    assert len(json.dumps(stored, ensure_ascii=False)) < 100_000
    again = check_from_json(
        stored, document="sezioni.docx", checked_on=TODAY, document_date=None, lang="IT"
    )
    assert "Intestazione, sezioni 2-8000: " in _pdf_words(render_pdf(again, Letterhead(name="S")))


def test_the_building_blocks_of_the_glossary_are_not_read(tmp_path):
    # As before: blocks saved for later use, which Word does not show in the document.
    glossary = (
        '<w:docParts><w:docPart><w:docPartPr><w:name w:val="Blocco"/></w:docPartPr>'
        f"<w:docPartBody>{_p('Blocco salvato: art. 99 GDPR.')}</w:docPartBody></w:docPart>"
        "</w:docParts>"
    )
    path = _docx(tmp_path / "glossario.docx", _p("Corpo."), glossary=glossary)
    assert load_text(path) == "Corpo."


# ─── What is not text ────────────────────────────────────────────────


def _drawing(uri: str, inside: str = "") -> str:
    return (
        '<w:r><w:drawing><wp:inline><wp:docPr id="2" name="Oggetto"/><a:graphic>'
        f'<a:graphicData uri="{uri}">{inside}</a:graphicData></a:graphic></wp:inline>'
        "</w:drawing></w:r>"
    )


_PICTURE = _drawing("http://schemas.openxmlformats.org/drawingml/2006/picture", "<pic:pic/>")


def test_what_is_not_text_is_counted_for_the_report(tmp_path):
    body = (
        _p("Testo: art. 5 GDPR.")
        + f"<w:p>{_PICTURE}</w:p>"
        + '<w:p><w:r><w:pict><v:shape id="vecchia"><v:imagedata r:id="rIdX"/></v:shape>'
        "</w:pict></w:r></w:p>"
        + f"<w:p>{_drawing('http://schemas.openxmlformats.org/drawingml/2006/chart')}</w:p>"
        + f"<w:p>{_drawing('http://schemas.openxmlformats.org/drawingml/2006/diagram')}</w:p>"
        + '<w:p><w:r><w:object><v:shape id="foglio"><v:imagedata r:id="rIdY"/></v:shape>'
        '<o:OLEObject Type="Embed" ProgID="Excel.Sheet.12" ShapeID="foglio" r:id="rIdZ"/>'
        "</w:object></w:r></w:p>"
        + "<w:p><m:oMath><m:r><m:t>x=1</m:t></m:r></m:oMath></w:p>"
        + '<w:altChunk r:id="rIdW"/>'
        + '<w:p><w:subDoc r:id="rIdS"/></w:p>'
    )
    comments = (
        '<w:comment w:id="0" w:author="Revisore"><w:p><w:r><w:t>Vedi art. 50 GDPR.</w:t>'
        '</w:r></w:p></w:comment><w:comment w:id="1" w:author="Revisore"><w:p><w:r>'
        "<w:t>Ok.</w:t></w:r></w:p></w:comment>"
    )
    watermark = (
        '<w:p><w:r><w:pict><v:shape id="filigrana" type="#_x0000_t136">'
        '<v:textpath string="BOZZA"/></v:shape></w:pict></w:r></w:p>'
    )
    path = _docx(
        tmp_path / "non_testo.docx",
        body,
        sect=_uses("header", "default", "header1"),
        comments=comments,
        header1=f"<w:p>{_PICTURE}</w:p>" + watermark,
    )
    assert load_text(path) == "Testo: art. 5 GDPR." + "\n" * 7
    assert _read(path).unread == [
        "2 commenti",
        "3 immagini",
        "1 grafico",
        "1 elemento SmartArt",
        "1 scritta WordArt o filigrana",
        "1 oggetto incorporato",
        "1 equazione",
        "1 parte importata da un altro file",
        "1 documento secondario collegato",
    ]


def test_a_damaged_part_is_said_and_the_rest_is_read(tmp_path):
    footnotes = _notes("footnote", (1, "Nota: art. 33 GDPR."))
    path = _docx(
        tmp_path / "intero.docx", _said("Corpo: art. 5 GDPR.", _mark(1)), footnotes=footnotes
    )
    damaged = tmp_path / "danneggiato.docx"
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(damaged, "w") as target:
        for info in source.infolist():
            data = source.read(info.filename)
            if info.filename == "word/footnotes.xml":
                data = data[: len(data) // 2]  # cut short
            target.writestr(info.filename, data)
    document = _read(damaged)
    assert document.text == "Corpo: art. 5 GDPR."
    assert document.unread == ["le note a piè di pagina: la parte del file è danneggiata"]


# ─── Plain text files ────────────────────────────────────────────────

_ACCENTED = "Così è: l'art. 13 del GDPR.\nPiù avanti: l'art. 6."


@pytest.mark.parametrize(
    ("name", "data"),
    [
        pytest.param("nota.txt", _ACCENTED.encode("utf-16"), id="utf-16-con-bom"),
        pytest.param("nota.txt", b"\xef\xbb\xbf" + _ACCENTED.encode("utf-8"), id="utf-8-con-bom"),
        pytest.param("nota.md", _ACCENTED.encode("cp1252"), id="windows-1252"),
        pytest.param(
            "nota.html",
            f"<html><body><p>{_ACCENTED}</p></body></html>".encode("cp1252"),
            id="html-windows-1252",
        ),
        pytest.param("nota.txt", _ACCENTED.replace("\n", "\r\n").encode(), id="a-capo-windows"),
    ],
)
def test_a_text_file_is_read_in_its_encoding(tmp_path, name, data):
    path = tmp_path / name
    path.write_bytes(data)
    assert load_text(path).strip() == _ACCENTED
    assert _read(path).unread == []


def test_characters_in_an_encoding_the_check_does_not_know_are_said(tmp_path):
    # Neither UTF-8 nor Windows-1252: byte 0x81 is a character of neither.
    path = tmp_path / "nota.txt"
    path.write_bytes("Così è: l'art. 13 del GDPR.".encode("cp1252") + b" \x81")
    assert load_text(path).startswith("Così è: l'art. 13 del GDPR.")
    assert _read(path).unread == ["alcuni caratteri, scritti in una codifica che non riconosco"]


def test_a_utf8_text_with_a_stray_byte_stays_utf8_and_says_so(tmp_path):
    # One byte of an older program (0x92, an apostrophe in Windows-1252) in a UTF-8 text:
    # read as Windows-1252, every accented letter of the text would be wrong.
    path = tmp_path / "nota.txt"
    path.write_bytes(b"Secondo l\x92" + "art. 77 GDPR può proporre reclamo all'autorità.".encode())
    assert load_text(path) == "Secondo l\ufffdart. 77 GDPR può proporre reclamo all'autorità."
    assert _read(path).unread == ["alcuni caratteri, scritti in una codifica che non riconosco"]
    # As many letters of UTF-8 as bytes lost: still UTF-8.
    path.write_bytes(b"L\x92art. 13 " + "è chiaro.".encode())
    assert load_text(path) == "L\ufffdart. 13 è chiaro."


# ─── PDF ─────────────────────────────────────────────────────────────


def _pdf(pages: list[list[str]], encrypt=None) -> bytes:
    canvas_module = pytest.importorskip("reportlab.pdfgen.canvas")
    buffer = io.BytesIO()
    canvas = canvas_module.Canvas(buffer, encrypt=encrypt)
    for lines in pages:
        y = 800
        for line in lines:
            canvas.drawString(40, y, line)
            y -= 18
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def test_the_pages_of_a_pdf_without_text_are_said(tmp_path):
    path = tmp_path / "nota.pdf"
    path.write_bytes(_pdf([["Vale l'art. 13 del GDPR."], []]))
    assert "art. 13 del GDPR" in load_text(path)
    assert _read(path).unread == ["1 pagina senza testo, forse un'immagine"]


def test_a_pdf_that_only_forbids_printing_is_read(tmp_path):
    # As before: no password to open it, a password only to change what it allows.
    from reportlab.lib.pdfencrypt import StandardEncryption

    locked = StandardEncryption("", ownerPassword="proprietario", canPrint=0, canCopy=0)
    path = tmp_path / "permessi.pdf"
    path.write_bytes(_pdf([["Vale l'art. 13 del GDPR."]], encrypt=locked))
    assert "art. 13 del GDPR" in load_text(path)


# ─── What the command line says when there is nothing to read ────────


def _command():
    from tests.test_document_check_output import _command as command

    return command()


def _stopped(path: Path, capsys) -> str:
    with pytest.raises(SystemExit) as stopped:
        _command().main([str(path)])
    assert stopped.value.code == 2
    error = capsys.readouterr().err
    assert error.count("\n") == 1, error
    return error.strip().removeprefix("check_document.py: ")


@pytest.mark.parametrize("name", ["vuoto.txt", "vuoto.docx", "vuoto.pdf"])
def test_an_empty_file_is_said_in_words(tmp_path, capsys, name):
    path = tmp_path / name
    path.write_bytes(b"")
    assert _stopped(path, capsys) == f"il documento {path} è vuoto"


def test_a_file_of_spaces_has_no_text_to_read(tmp_path, capsys):
    path = tmp_path / "spazi.txt"
    path.write_text("  \n\t\n   ", encoding="utf-8")
    assert _stopped(path, capsys) == f"nel documento {path} non c'è testo da leggere"


def test_a_scan_has_no_text_to_read(tmp_path, capsys):
    path = tmp_path / "scansione.pdf"
    path.write_bytes(_pdf([[], []]))
    assert _stopped(path, capsys) == (
        f"nel documento {path} non c'è testo da leggere: se è fatto di immagini, "
        "come una scansione, va prima convertito in testo"
    )


def test_a_word_file_of_images_says_what_it_holds(tmp_path, capsys):
    path = _docx(tmp_path / "foto.docx", f"<w:p>{_PICTURE}</w:p>")
    assert _stopped(path, capsys) == (
        f"nel documento {path} non c'è testo da leggere: se è fatto di immagini, "
        "come una scansione, va prima convertito in testo (non ho letto: 1 immagine)"
    )


def test_an_empty_word_file_is_said_empty(tmp_path, capsys):
    path = _docx(tmp_path / "vuoto.docx", "<w:p/><w:tbl><w:tr><w:tc><w:p/></w:tc></w:tr></w:tbl>")
    assert _stopped(path, capsys) == f"il documento {path} è vuoto"


def test_a_word_file_of_a_comment_says_what_it_holds_and_no_more(tmp_path, capsys):
    path = _docx(
        tmp_path / "commento.docx",
        "<w:p/>",
        comments='<w:comment w:id="0"><w:p><w:r><w:t>art. 34 GDPR</w:t></w:r></w:p></w:comment>',
    )
    assert _stopped(path, capsys) == (
        f"nel documento {path} non c'è testo da leggere (non ho letto: 1 commento)"
    )


def test_a_pdf_with_a_password_is_said_in_words(tmp_path, capsys):
    from reportlab.lib.pdfencrypt import StandardEncryption

    path = tmp_path / "protetto.pdf"
    path.write_bytes(_pdf([["Vale l'art. 13 del GDPR."]], encrypt=StandardEncryption("segreto")))
    assert _stopped(path, capsys) == (
        f"non riesco a leggere {path}: è protetto da password. "
        "Per controllarlo serve una copia senza protezione"
    )


# ─── What the check says of them ─────────────────────────────────────


def _footnoted(tmp_path: Path) -> Path:
    """The GDPR in the body; in a footnote, an article the GDPR does not have."""
    body = _said("Informativa ai sensi dell'art. 13 del GDPR.", _mark(1))
    footnotes = _notes("footnote", (1, "Si veda anche l'art. 99 del GDPR."))
    return _docx(tmp_path / "nota.docx", body, footnotes=footnotes)


def _checked(document: extract.DocumentText):
    from src.document_check.check import check_text

    return check_text(
        document.text,
        FakeSource(),
        document="nota.docx",
        today=TODAY,
        parts=document.parts,
        unread=document.unread,
    )


def _finding(check, raw: str):
    found = [f for f in check.findings if f.reference.raw == raw]
    assert len(found) == 1, [f.reference.raw for f in check.findings]
    return found[0]


def _pdf_words(data: bytes) -> str:
    from pypdf import PdfReader

    return " ".join(
        " ".join(page.extract_text().split()) for page in PdfReader(io.BytesIO(data)).pages
    )


def test_a_reference_in_a_note_says_where_it_is_in_every_report(tmp_path):
    from src.document_check.pdf import render_pdf
    from src.document_check.report import render_html, summary_lines
    from src.reports.letterhead import Letterhead

    check = _checked(_read(_footnoted(tmp_path)))
    note, body = _finding(check, "art. 99 del GDPR"), _finding(check, "art. 13 del GDPR")
    assert note.reference.part is not None
    assert note.reference.part.label == "nota a piè di pagina 1"
    assert body.reference.part is None
    assert note.status.group == "correggere" and body.status.group == "a_posto"
    html = render_html(check)
    assert '<p class="where">Nota a piè di pagina 1: ' in html
    # The table holds only the body's reference: its line, as before.
    assert "<th>Riga</th>" in html and "<td>1</td>" in html
    assert summary_lines(check)[2].startswith("- nota a piè di pagina 1, GDPR, art. 99: ")
    assert "Nota a piè di pagina 1: " in _pdf_words(render_pdf(check, Letterhead(name="Studio")))


def test_a_table_with_a_reference_outside_the_body_says_where_in_words(tmp_path):
    from src.document_check.report import render_html

    body = _said("Informativa: art. 13 del GDPR.", _mark(1))
    footnotes = _notes("footnote", (1, "Vale anche l'art. 13 del GDPR."))
    check = _checked(_read(_docx(tmp_path / "nota.docx", body, footnotes=footnotes)))
    html = render_html(check)
    assert "<th>Dove</th>" in html and "<th>Riga</th>" not in html
    assert "<td>riga 1</td>" in html and "<td>nota a piè di pagina 1</td>" in html


def test_the_report_says_what_was_not_read():
    from src.document_check.pdf import render_pdf
    from src.document_check.report import render_html, summary_lines
    from src.reports.letterhead import Letterhead

    document = extract.DocumentText("Vale l'art. 13 del GDPR.", unread=["1 commento", "2 immagini"])
    check = _checked(document)
    said = "Non ho letto: 1 commento, 2 immagini."
    assert f"{said} I riferimenti di legge scritti lì non sono controllati." in render_html(check)
    assert summary_lines(check)[-1] == said
    assert said in _pdf_words(render_pdf(check, Letterhead(name="Studio")))


def test_the_stored_check_keeps_where_a_reference_is(tmp_path):
    from src.document_check.check import build_lock
    from src.document_check.report import render_html
    from src.document_check.serialize import check_from_json, findings_to_json

    check = _checked(_read(_footnoted(tmp_path)))
    stored = findings_to_json(check, build_lock(check))
    by_raw = {item["raw"]: item for item in stored}
    assert by_raw["art. 13 del GDPR"]["part"] is None and by_raw["art. 13 del GDPR"]["line"] == 1
    # The website shows "riga N" for a line: a note has none in Word.
    assert by_raw["art. 99 del GDPR"]["line"] == 0
    assert by_raw["art. 99 del GDPR"]["part"] == {
        "label": "nota a piè di pagina 1",
        "kind": "footnote",
        "mark": "1",
        "page": "",
    }
    again = check_from_json(
        stored, document="nota.docx", checked_on=TODAY, document_date=None, lang="IT"
    )
    assert '<p class="where">Nota a piè di pagina 1: ' in render_html(again)


def test_what_a_note_names_does_not_change_the_articles_of_the_body(tmp_path):
    # The body names one act: its "art. 13" alone is that act's. A note that names another
    # act is read as well, and the body stays as it is without it.
    body = _p("Informativa ai sensi del GDPR.") + _said("Si veda l'art. 13.", _mark(1))
    footnotes = _notes("footnote", (1, "Resta fermo il D.Lgs. 196/2003."))
    check = _checked(_read(_docx(tmp_path / "nota.docx", body, footnotes=footnotes)))
    article = _finding(check, "art. 13")
    assert article.act is not None and article.act.key == "32016R0679"
    assert article.reference.act_inferred and article.reference.part is None


def test_an_article_in_a_note_takes_the_only_act_of_the_document(tmp_path):
    body = _said("Informativa ai sensi del GDPR.", _mark(1))
    footnotes = _notes("footnote", (1, "Si veda l'art. 13."))
    check = _checked(_read(_docx(tmp_path / "nota.docx", body, footnotes=footnotes)))
    article = _finding(check, "art. 13")
    assert article.act is not None and article.act.key == "32016R0679"
    assert article.reference.part is not None
    assert article.reference.part.label == "nota a piè di pagina 1"


def test_the_api_reads_every_part_of_a_word_document(tmp_path):
    from src.document_check import service

    data = _footnoted(tmp_path).read_bytes()
    assert service.text_from_bytes("nota.docx", data).split("\n") == [
        "Informativa ai sensi dell'art. 13 del GDPR.",
        "",
        " Si veda anche l'art. 99 del GDPR.",
    ]
    outcome = service.check_document(
        FakeSource(), filename="nota.docx", data=data, now=datetime(2026, 12, 15, tzinfo=UTC)
    )
    note = next(item for item in outcome.findings if item["raw"] == "art. 99 del GDPR")
    assert note["part"]["label"] == "nota a piè di pagina 1" and note["line"] == 0
