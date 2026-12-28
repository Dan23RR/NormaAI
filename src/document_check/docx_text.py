"""The text of a Word document (.docx): its body, and the parts outside it.

python-docx gives the paragraphs of the body and then its tables, and of a paragraph
only the runs and links right under it. Word shows more: text in content controls,
fields, smart tags and tracked insertions, tables in cells, footnotes and endnotes,
headers and footers, text boxes. This module reads the XML of the document itself.

The body comes first, in Word's order, as python-docx wrote it: a line for each
paragraph, a line for each table row with its cells joined by " | ", each table now in
its place. The parts outside the body follow, each after an empty line: text boxes,
footnotes, endnotes, headers, footers. Each is a ``Part`` with the name Word gives it
("nota a piè di pagina 2", "intestazione"), for a reference found there to say where
it is: Word has no line numbers. A note or a text box also knows the line of the body
that calls it. What is not text (comments, images, embedded objects) is counted, for
the report to say it was not read.

What Word does not show is not read: text deleted with tracked changes (the document is
read with its changes accepted, and the report says so), the old place of text moved
with tracked changes, a field's code, a note no mark calls, a header of a kind the
document does not use, the building blocks of the glossary. Hidden text is read, as
python-docx read it.
"""

from __future__ import annotations

import re
import zipfile
from collections import Counter
from typing import IO, Any

from src.document_check.extract import DocumentText, Part

_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
_M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
_PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
_V = "urn:schemas-microsoft-com:vml"
_RELATIONSHIP = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"


def _w(tag: str) -> str:
    return f"{{{_W}}}{tag}"


_P, _TBL, _TR, _TC, _RUN = _w("p"), _w("tbl"), _w("tr"), _w("tc"), _w("r")
_SDT, _SDT_CONTENT, _CUSTOM_XML = _w("sdt"), _w("sdtContent"), _w("customXml")
_T, _TAB, _PTAB, _BR, _CR = _w("t"), _w("tab"), _w("ptab"), _w("br"), _w("cr")
_NO_BREAK_HYPHEN, _FLD_CHAR = _w("noBreakHyphen"), _w("fldChar")
_FOOTNOTE_REF, _ENDNOTE_REF = _w("footnoteReference"), _w("endnoteReference")
_INS, _DEL, _MOVE_TO, _MOVE_FROM = _w("ins"), _w("del"), _w("moveTo"), _w("moveFrom")
_TEXT_BOX = _w("txbxContent")
_ALTERNATE = f"{{{_MC}}}AlternateContent"
_CHOICE, _FALLBACK = f"{{{_MC}}}Choice", f"{{{_MC}}}Fallback"
_GRAPHIC_DATA, _PICTURE = f"{{{_A}}}graphicData", f"{{{_PIC}}}pic"
_IMAGE_DATA, _TEXT_PATH = f"{{{_V}}}imagedata", f"{{{_V}}}textpath"
_EQUATIONS = (f"{{{_M}}}oMath", f"{{{_M}}}oMathPara")

# Inside a paragraph: elements whose text Word shows as the text around them.
_INLINE = frozenset(
    _w(tag)
    for tag in ("hyperlink", "ins", "moveTo", "smartTag", "customXml", "fldSimple", "dir", "bdo")
)
# Elements of a run that hold a drawing, a picture or an object (and maybe a text box).
_DRAWN = frozenset((_w("drawing"), _w("pict"), _w("object"), _ALTERNATE))
# What a deleted run may hold that Word does not show as deleted text.
_NOT_SHOWN = frozenset((_w("rPr"), _FLD_CHAR, _w("instrText"), _w("delInstrText")))
# The notes that are not notes: the line above them, the words that say they go on.
_NOT_NOTES = frozenset(("separator", "continuationSeparator", "continuationNotice"))

# What a graphic is, by the URI of its data (pictures are found by their own element).
_GRAPHICS = {
    "http://schemas.openxmlformats.org/drawingml/2006/chart": "chart",
    "http://schemas.microsoft.com/office/drawing/2014/chartex": "chart",
    "http://schemas.openxmlformats.org/drawingml/2006/diagram": "smartart",
}
# How the report names what was not read: one, more than one.
_UNREAD = {
    "comment": ("commento", "commenti"),
    "image": ("immagine", "immagini"),
    "chart": ("grafico", "grafici"),
    "smartart": ("elemento SmartArt", "elementi SmartArt"),
    "wordart": ("scritta WordArt o filigrana", "scritte WordArt o filigrane"),
    "object": ("oggetto incorporato", "oggetti incorporati"),
    "equation": ("equazione", "equazioni"),
    "chunk": ("parte importata da un altro file", "parti importate da altri file"),
    "subdoc": ("documento secondario collegato", "documenti secondari collegati"),
}
DELETED = "il testo cancellato con le revisioni (il documento è letto con le revisioni accettate)"

# Marks put in the text while it is read, taken out before it is given: where a note is
# called, where a text box stands, where a page or a column breaks. XML text cannot
# hold these characters.
_NOTE_HERE, _BOX_HERE, _BREAK = "\x00", "\x01", "\x02"

_TRUE = ("1", "true", "on")
_ROMAN = (
    (1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"),
    (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i"),
)  # fmt: skip
_CHICAGO = ("*", "†", "‡", "§")  # *, †, ‡, §
_MOST_REPEATS = 10  # up to "zzzzzzzzzz", the 260th note in letters, "§" * 10 the 40th
_MOST_ROMAN = 3999  # "mmmcmxcix"
_NUMBER_START = re.compile(r"[0-9]{1,6}")  # a first number Word can be given
_MOST_SIGN = 10  # characters of a note's own sign in its label
_MOST_SECTIONS = 5  # sections, or runs of them, a header's label names


def note_number(n: int, fmt: str) -> str:
    """Note ``n`` as Word writes it in the format ``fmt`` (a number for formats not known).

    Letters and signs repeat as the numbers grow ("aa", "**"): past a few repeats, and
    past the Roman numerals, the label is the number, so that a file that starts its
    notes at 100 million cannot make a label of millions of characters.
    """
    letters_needed = (n - 1) // 26 + 1 if fmt in ("lowerLetter", "upperLetter") else 0
    signs_needed = (n - 1) // 4 + 1 if fmt == "chicago" else 0
    if max(letters_needed, signs_needed) > _MOST_REPEATS or (
        fmt in ("lowerRoman", "upperRoman") and n > _MOST_ROMAN
    ):
        return str(n)
    if fmt in ("lowerRoman", "upperRoman"):
        roman = []
        rest = n
        for value, letters in _ROMAN:
            while rest >= value:
                roman.append(letters)
                rest -= value
        return "".join(roman) if fmt == "lowerRoman" else "".join(roman).upper()
    if fmt in ("lowerLetter", "upperLetter"):
        letters = chr(ord("a") + (n - 1) % 26) * ((n - 1) // 26 + 1)  # a ... z, aa ... zz
        return letters if fmt == "lowerLetter" else letters.upper()
    if fmt == "chicago":
        return _CHICAGO[(n - 1) % 4] * ((n - 1) // 4 + 1)
    if fmt == "decimalZero":
        return f"{n:02d}"
    return str(n)


def _attr(el: Any, name: str, ns: str = _W) -> str | None:
    value = None if el is None else el.get(f"{{{ns}}}{name}")
    return None if value is None else str(value)


def _on(el: Any) -> bool:
    """A property of Word that is on or off: on when present, unless set to false."""
    return el is not None and (_attr(el, "val") or "true").lower() in _TRUE


def _paragraph(pieces: list[str]) -> str:
    """The text of a paragraph: a page or column break is a space between two words."""
    text = "".join(pieces)
    if _BREAK in text:
        text = re.sub(rf"(?<=\S){_BREAK}+(?=\S)", " ", text).replace(_BREAK, "")
    return text


class _Numbering:
    """How a kind of note is numbered: format, first number, when it starts again."""

    def __init__(self, fmt: str, start: int, restart: str) -> None:
        self.fmt, self.start, self.restart = fmt, start, restart

    def under(self, pr: Any) -> _Numbering:
        """These rules, changed by those a footnotePr or endnotePr element states."""
        if pr is None:
            return self
        fmt = _attr(pr.find(_w("numFmt")), "val") or self.fmt
        start = _attr(pr.find(_w("numStart")), "val") or ""
        restart = _attr(pr.find(_w("numRestart")), "val") or self.restart
        first = int(start) if _NUMBER_START.fullmatch(start) else self.start
        return _Numbering(fmt, first, restart)


class _Story:
    """The state of the walk through one story (the body, a note, a header): the fields
    open at that point, and the text boxes it anchors, read after it."""

    def __init__(self, fields: bool = True) -> None:
        self.tracks_fields = fields
        self.fields: list[bool] = []  # for each open field: True while in its code
        self.text_boxes: list[Any] = []

    def in_code(self) -> bool:
        return any(self.fields)

    def field_mark(self, mark: Any) -> None:
        """A field begins, passes from its code to its result, or ends."""
        if not self.tracks_fields:
            return
        kind = _attr(mark, "fldCharType")
        if kind == "begin":
            self.fields.append(True)
        elif kind == "separate" and self.fields:
            self.fields[-1] = False
        elif kind == "end" and self.fields:
            self.fields.pop()


class _Reader:
    def __init__(self, document: Any) -> None:
        from docx.oxml.parser import parse_xml

        self._parse = parse_xml
        self.part = document.part
        self.unread: Counter[str] = Counter()
        self.damaged: list[str] = []
        self.deleted = False
        related: dict[str, Any] = {}
        for rel in self.part.rels.values():
            if not rel.is_external:
                related.setdefault(rel.reltype, rel.target_part)
        self.settings = self.root_of(related.get(_RELATIONSHIP + "settings"), "")
        self.notes = {
            "footnote": self._notes(related.get(_RELATIONSHIP + "footnotes"), "footnote"),
            "endnote": self._notes(related.get(_RELATIONSHIP + "endnotes"), "endnote"),
        }
        comments = self.root_of(related.get(_RELATIONSHIP + "comments"), "i commenti")
        if comments is not None:
            self.unread["comment"] += len(comments.findall(_w("comment")))
        body = document.element.body
        # The sections, in order: the old properties a tracked change keeps are not one.
        self.sections = [
            sect
            for sect in body.iter(_w("sectPr"))
            if not any(
                above.tag in (_w("sectPrChange"), _w("pPrChange")) for above in sect.iterancestors()
            )
        ]
        footnotes = _Numbering("decimal", 1, "continuous")
        endnotes = _Numbering("lowerRoman", 1, "continuous")
        if self.settings is not None:
            footnotes = footnotes.under(self.settings.find(_w("footnotePr")))
            endnotes = endnotes.under(self.settings.find(_w("endnotePr")))
        self.numbering = {
            "footnote": [footnotes.under(s.find(_w("footnotePr"))) for s in self.sections]
            or [footnotes],
            "endnote": [endnotes.under(s.find(_w("endnotePr"))) for s in self.sections]
            or [endnotes],
        }
        self.section = 0  # the section of the body being read
        self.counted: dict[str, tuple[int, int] | None] = {"footnote": None, "endnote": None}
        # The notes called from the body, in the order of their marks: kind, the note,
        # its mark as Word writes it, the section its number starts again in ("" if none).
        self.notes_met: list[tuple[str, Any, str, str]] = []
        self.notes_called: set[int] = set()  # the id() of each note in notes_met

    def root_of(self, part: Any, what: str) -> Any:
        """The root element of ``part``; None when there is none, or when it is damaged
        (then the report says that ``what`` was not read)."""
        if part is None:
            return None
        try:
            return self._parse(part.blob)
        except Exception:  # noqa: BLE001 - a damaged part: the rest of the document is read
            if what:
                self.damaged.append(what)
            return None

    def _notes(self, part: Any, tag: str) -> dict[str, Any]:
        what = "le note a piè di pagina" if tag == "footnote" else "le note di chiusura"
        root = self.root_of(part, what)
        if root is None:
            return {}
        return {
            _attr(note, "id") or "": note
            for note in root.findall(_w(tag))
            if _attr(note, "type") not in _NOT_NOTES
        }

    def _mark(self, kind: str, ref: Any) -> tuple[str, str]:
        """The mark Word writes for the note ``ref`` calls, and the section its number
        starts again in ("" when the numbers do not start again in each section)."""
        if (_attr(ref, "customMarkFollows") or "").lower() in _TRUE:
            # A sign of its own, in the text right after the mark: it takes no number.
            # A sign of a few characters: a longer one is cut, so that it cannot fill
            # the report.
            after = ref.getnext()
            sign = (after.text or "").strip() if after is not None and after.tag == _T else ""
            return (sign if len(sign) <= _MOST_SIGN else f"{sign[:_MOST_SIGN]}…"), ""
        rules = self.numbering[kind][min(self.section, len(self.numbering[kind]) - 1)]
        if rules.restart == "eachPage":
            return "", ""  # numbered again on each page: the page is Word's to know
        last = self.counted[kind]
        if last is None or (rules.restart == "eachSect" and last[1] != self.section):
            number = rules.start
        else:
            number = last[0] + 1
        self.counted[kind] = (number, self.section)
        section = ""
        if rules.restart == "eachSect" and len(self.sections) > 1:
            section = f"sezione {self.section + 1}"
        return ("" if rules.fmt == "none" else note_number(number, rules.fmt)), section

    def run(self, run: Any, story: _Story, out: list[str], body: bool) -> None:
        """The text of a run, as python-docx reads it; where notes are called."""
        for child in run:
            tag = child.tag
            if tag == _FLD_CHAR:
                story.field_mark(child)
            elif tag in _DRAWN:
                self.drawn(child, story, out)
            elif story.in_code():
                continue
            elif tag == _T:
                out.append(child.text or "")
            elif tag in (_TAB, _PTAB):
                out.append("\t")
            elif tag == _BR:
                kind = _attr(child, "type") or "textWrapping"
                out.append("\n" if kind == "textWrapping" else _BREAK)
            elif tag == _CR:
                out.append("\n")
            elif tag == _NO_BREAK_HYPHEN:
                out.append("-")
            elif tag in (_FOOTNOTE_REF, _ENDNOTE_REF) and body:
                kind = "footnote" if tag == _FOOTNOTE_REF else "endnote"
                note = self.notes[kind].get(_attr(child, "id") or "")
                if note is not None and id(note) not in self.notes_called:
                    self.notes_called.add(id(note))
                    self.notes_met.append((kind, note, *self._mark(kind, child)))
                    out.append(_NOTE_HERE)

    def drawn(self, el: Any, story: _Story, out: list[str]) -> None:
        """Count what is not text in a drawing, a picture or an object; keep its text
        boxes for later. Of the two forms Word may save a drawing in, the first."""
        tag = el.tag
        if tag == _ALTERNATE:
            chosen = el.find(_CHOICE)
            if chosen is None:
                chosen = el.find(_FALLBACK)
            for child in chosen if chosen is not None else ():
                self.drawn(child, story, out)
            return
        if tag == _TEXT_BOX:
            story.text_boxes.append(el)
            out.append(_BOX_HERE)
            return
        if tag == _w("object"):
            self.unread["object"] += 1  # its picture is only how it looks
            return
        if tag in (_PICTURE, _IMAGE_DATA):
            self.unread["image"] += 1
        elif tag == _TEXT_PATH:
            self.unread["wordart"] += 1
        elif tag == _GRAPHIC_DATA and (el.get("uri") or "") in _GRAPHICS:
            self.unread[_GRAPHICS[el.get("uri") or ""]] += 1
        for child in el:
            self.drawn(child, story, out)

    def inline(self, el: Any, story: _Story, out: list[str], body: bool) -> None:
        """The text of what a paragraph holds, in order."""
        for child in el:
            tag = child.tag
            if tag == _RUN:
                self.run(child, story, out, body)
            elif tag in _INLINE:
                self.inline(child, story, out, body)
            elif tag == _SDT:
                content = child.find(_SDT_CONTENT)
                if content is not None:
                    self.inline(content, story, out, body)
            elif tag in (_DEL, _MOVE_FROM):
                # Not read. Its field marks still open and close fields; what it deletes,
                # a note's mark included, the report says was not read.
                for mark in child.iter(_FLD_CHAR):
                    story.field_mark(mark)
                if tag == _DEL and any(
                    piece.tag not in _NOT_SHOWN for run in child.iter(_RUN) for piece in run
                ):
                    self.deleted = True
            elif tag in _EQUATIONS:
                self.unread["equation"] += 1
            elif tag == _w("subDoc"):
                self.unread["subdoc"] += 1
            elif tag in _DRAWN:
                self.drawn(child, story, out)

    def blocks(self, container: Any, story: _Story, body: bool, top: bool = False) -> list[str]:
        """The lines of the paragraphs and tables in ``container``, in order."""
        lines: list[str] = []
        for child in container:
            tag = child.tag
            if tag == _P:
                out: list[str] = []
                self.inline(child, story, out, body)
                lines.append(_paragraph(out))
                if top:
                    properties = child.find(_w("pPr"))
                    if properties is not None and properties.find(_w("sectPr")) is not None:
                        self.section += 1
            elif tag == _TBL:
                lines.extend(self.table(child, story, body))
            elif tag == _SDT:
                content = child.find(_SDT_CONTENT)
                if content is not None:
                    lines.extend(self.blocks(content, story, body, top))
            elif tag in (_CUSTOM_XML, _INS, _MOVE_TO):
                lines.extend(self.blocks(child, story, body, top))
            elif tag == _w("altChunk"):
                self.unread["chunk"] += 1
        return lines

    def _within(self, el: Any, tag: str) -> list[Any]:
        """The ``tag`` children of ``el``, also those in a content control or custom XML."""
        found: list[Any] = []
        for child in el:
            if child.tag == tag:
                found.append(child)
            elif child.tag == _SDT:
                content = child.find(_SDT_CONTENT)
                if content is not None:
                    found.extend(self._within(content, tag))
            elif child.tag == _CUSTOM_XML:
                found.extend(self._within(child, tag))
        return found

    def table(self, table: Any, story: _Story, body: bool) -> list[str]:
        """A line for each row, its cells joined by " | ": a cell merged over columns is
        one cell, the cells below a vertical merge are empty, a table in a cell is read
        in the cell."""
        return [
            " | ".join("\n".join(self.blocks(cell, story, body)) for cell in self._within(row, _TC))
            for row in self._within(table, _TR)
        ]

    def story(self, root: Any, body: bool = False, top: bool = False) -> tuple[str, _Story]:
        """The text of a story, with the marks of its notes and text boxes. Read again
        without fields when one is never closed (a damaged document), as python-docx
        read it: no text is lost to a field's code."""
        saved = (Counter(self.unread), self.deleted, self.section, len(self.notes_met))
        saved_counted = dict(self.counted)
        story = _Story()
        lines = self.blocks(root, story, body, top)
        if story.fields:
            self.unread, self.deleted, self.section = saved[0], saved[1], saved[2]
            for _, note, _, _ in self.notes_met[saved[3] :]:
                self.notes_called.discard(id(note))
            del self.notes_met[saved[3] :]
            self.counted = saved_counted
            story = _Story(fields=False)
            lines = self.blocks(root, story, body, top)
        return "\n".join(lines).replace("\r\n", "\n").replace("\r", "\n"), story


def _sections_said(sections: list[int]) -> str:
    """The sections a header is shown in, as its label says them: "sezione 3", "sezioni 1
    e 3", "sezioni 2-40". Past five, the others are counted ("sezioni 1, 3, 5, 7, 9 e altre
    16"), so that a file of thousands of sections cannot make a label of thousands of
    numbers."""
    runs: list[list[int]] = []
    for n in sections:
        if runs and n == runs[-1][1] + 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    said: list[tuple[str, int]] = []  # how a number or a run is written, how many it holds
    for first, last in runs:
        if last - first >= 2:
            said.append((f"{first}-{last}", last - first + 1))
        else:
            said.extend((str(n), 1) for n in range(first, last + 1))
    words = [word for word, _ in said[:_MOST_SECTIONS]]
    others = sum(count for _, count in said[_MOST_SECTIONS:])
    if others:
        words.append(f"altre {others}" if others > 1 else "un'altra")
    if len(words) == 1:
        return f"sezione {words[0]}" if len(sections) == 1 else f"sezioni {words[0]}"
    return f"sezioni {', '.join(words[:-1])} e {words[-1]}"


def _boxed(reader: _Reader, text: str, story: _Story) -> str:
    """The text of a story outside the body followed by that of the text boxes it holds,
    and of those they hold; without the marks of where they stand."""
    texts, waiting = [text], list(story.text_boxes)
    while waiting:
        inner_text, inner = reader.story(waiting.pop(0))
        texts.append(inner_text)
        waiting.extend(inner.text_boxes)
    return "\n".join(texts).replace(_BOX_HERE, "").replace(_NOTE_HERE, "")


# A part of more than a megabyte packed more than a hundred times is no document: a real
# one packs its text five to fifteen times; a zip bomb, thousands of times.
_ZIP_MAX_RATIO = 100
_ZIP_RATIO_FROM = 1024 * 1024


def unpacks_to_too_much(file: str | IO[bytes], max_unpacked: int) -> bool:
    """Whether a .docx, which is a zip, unpacks to far more than any real document.

    The sizes are those the archive declares: the zip reader never gives more
    than the declared size of a part and refuses a part that does not match it.
    """
    with zipfile.ZipFile(file) as archive:
        parts = archive.infolist()
    return sum(info.file_size for info in parts) > max_unpacked or any(
        info.file_size > _ZIP_RATIO_FROM
        and info.file_size > _ZIP_MAX_RATIO * max(info.compress_size, 1)
        for info in parts
    )


def read_docx(source: str | IO[bytes]) -> DocumentText:
    """The text of the .docx at ``source`` (a path or a binary file), its parts outside the
    body, and what it does not read. Raises whatever python-docx raises for a file that
    is not a Word document."""
    import docx

    reader = _Reader(docx.Document(source))
    marked, body = reader.story(reader.part.element.body, body=True, top=True)
    # Where the body calls each note and holds each text box, in order: the line, and the
    # characters of that line before it.
    note_at: list[tuple[int, int]] = []
    box_at: list[tuple[int, int]] = []
    for number, line in enumerate(marked.split("\n"), 1):
        if _NOTE_HERE not in line and _BOX_HERE not in line:
            continue
        column = 0
        for char in line:
            if char == _NOTE_HERE:
                note_at.append((number, column))
            elif char == _BOX_HERE:
                box_at.append((number, column))
            else:
                column += 1
    body_text = marked.replace(_NOTE_HERE, "").replace(_BOX_HERE, "")
    parts: list[Part] = []
    # The text is the body, then each part after an empty line: kept in pieces, joined
    # once at the end, so that thousands of notes do not copy it thousands of times.
    pieces = [body_text]
    lines = body_text.count("\n") + 1

    def add(block: str, label: str, **where: Any) -> None:
        nonlocal lines
        if not block.strip():
            return
        first = lines + 2  # after the last line and an empty one
        lines = first + block.count("\n")
        pieces.append(block)
        parts.append(Part(first, lines, label, **where))

    # Text boxes of the body, one part each, in the order of their anchors.
    for box, (anchor, column) in zip(body.text_boxes, box_at, strict=False):
        box_text, story = reader.story(box)
        add(
            _boxed(reader, box_text, story),
            "casella di testo",
            kind="textbox",
            anchor=anchor,
            column=column,
        )
    # Footnotes, then endnotes, each in the order of their marks: Word numbers them by
    # where they are called, not by the number it stores them with.
    for wanted, name in (("footnote", "nota a piè di pagina"), ("endnote", "nota di chiusura")):
        for (kind, note, mark, section), (anchor, column) in zip(
            reader.notes_met, note_at, strict=False
        ):
            if kind != wanted:
                continue
            label = f"{name} {mark}" if mark else name
            if section:
                label += f", {section}"
            note_text, story = reader.story(note)
            add(
                _boxed(reader, note_text, story),
                label,
                kind=kind,
                mark=mark,
                anchor=anchor,
                column=column,
            )
    # Headers and footers. A section without its own header of a kind has the one of the
    # section before; the first page has its own only when the section says so, even
    # pages only when the document does. Each is read once, where it is first shown.
    even_and_odd = reader.settings is not None and _on(
        reader.settings.find(_w("evenAndOddHeaders"))
    )
    for which, name in (("header", "intestazione"), ("footer", "piè di pagina")):
        shown: dict[str, tuple[str, Any, list[int]]] = {}
        current: dict[str, str] = {}
        for index, sect in enumerate(reader.sections, 1):
            for ref in sect.findall(_w(f"{which}Reference")):
                rid = _attr(ref, "id", _R)
                if rid:
                    current[_attr(ref, "type") or "default"] = rid
            for page in ("first", "default", "even"):
                rid = current.get(page)
                if not rid or (page == "first" and not _on(sect.find(_w("titlePg")))):
                    continue
                if page == "even" and not even_and_odd:
                    continue
                part = reader.part.related_parts.get(rid)
                if part is None:
                    continue
                entry = shown.setdefault(str(part.partname), (page, part, []))
                if not entry[2] or entry[2][-1] != index:
                    entry[2].append(index)
        for page, part, sections in shown.values():
            root = reader.root_of(
                part, "un'intestazione" if which == "header" else "un piè di pagina"
            )
            if root is None:
                continue
            label = name
            if page == "first":
                label += " della prima pagina"
            elif page == "even":
                label += " delle pagine pari"
            elif even_and_odd:
                label += " delle pagine dispari"
            if len(sections) < len(reader.sections):
                label += f", {_sections_said(sections)}"
            story_text, story = reader.story(root)
            add(
                _boxed(reader, story_text, story),
                label,
                kind=which,
                page={"default": "odd" if even_and_odd else ""}.get(page, page),
            )
    unread = [
        f"1 {one}" if reader.unread[kind] == 1 else f"{reader.unread[kind]} {more}"
        for kind, (one, more) in _UNREAD.items()
        if reader.unread[kind]
    ]
    if reader.deleted:
        unread.append(DELETED)
    unread.extend(f"{what}: la parte del file è danneggiata" for what in reader.damaged)
    return DocumentText("\n\n".join(pieces), parts, unread)
