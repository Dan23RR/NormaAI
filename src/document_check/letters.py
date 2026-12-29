"""The letters of a list: those a reference cites, and those an official text has.

"art. 6, par. 1, lett. g), del GDPR" names a letter: the paragraph has a) to f).

- ``cited`` reads the letters written with a reference, after it ("lett. b) e f)",
  "(1)(f)", ", points (a) to (c)") or before it ("point (f) of Article 6(1)");
- ``official`` reads the letters that open a point of an official text, one per line
  ("a) ...", "(a) ...", "b bis) ..."), and sets aside what is not surely one of them:
  the roman numerals of an inner list, a letter written inside a sentence.

A letter is said to be missing only where the list read begins with a) and the letter is
written nowhere else in the text, or where the text has no letter at all. What cannot be
told is said to be so.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from string import ascii_lowercase
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

_ADVERBS = (
    "bis ter quater quinquies sexies septies octies novies nonies decies undecies duodecies "
    "terdecies quaterdecies quinquiesdecies quindecies sexiesdecies sedecies"
).split()
_ADVERB = "|".join(sorted(_ADVERBS, key=len, reverse=True))
_ADVERB_PLACE = {word: place for place, word in enumerate(_ADVERBS, start=1)}

# A letter with its bracket: "a)", "(a)", "b-bis)", "b bis)", "aa)", "(ba)".
_NAME = rf"[a-z]{{1,2}}(?:[ -]?(?:{_ADVERB}))?"
_LETTER = rf"\(?\s?{_NAME}\s?\)"
_LETTER_RE = re.compile(rf"\(?\s?({_NAME})\s?\)", re.IGNORECASE)
# Where the word is left out, "par. 1, b) GDPR", the reader puts this sign in the place of the
# space before the letter: "\s" matches it too, so every other rule reads a space there.
NO_WORD = "\x1f"
_WORD = (
    r"(?:\b(?:lettere|lettera|lett\.|lett\b|let\.|l\.(?=\s?[a-z]\))|letters|letter|litt?\.|lit\b"
    rf"|points|point)|{NO_WORD})"
)
# Between two letters: ", ", " e ", ", e ", " to ", " a ", "-". After the first sign or
# word nothing but a word can follow, so a run of spaces is read in one way only.
_AND = r"\b(?:ed|e|o|and|or)\b"
_BETWEEN = rf"\s*(?:,|/|-|–|\b(?:ed|e|o|a|and|or|to)\b)\s*(?:{_AND}\s*)?"
_NEXT = rf"(?:{_BETWEEN}{_LETTER})"
_LIST = rf"{_LETTER}{_NEXT}*"
_MORE_RE = re.compile(rf"{_NEXT}+", re.IGNORECASE)
# "lett. f del GDPR", "lett. f GDPR", "lett. f d.lgs. 81/2008": one letter without its
# bracket, only where the reference goes on or an act is named right after.
_BARE = (
    r"(?P<bare>[a-z])(?=\s*(?:[,;.)]|$|(?:del|dello|della|of)\b|dell['’])"
    r"|\s+(?:(?-i:[A-Z])|d\.\s?l|d\.\s?p\.|c\.\s?[cp]|cod\.|reg\.|dir\.|t\.\s?u\.|l\.\s*(?:n\.|\d)))"
)
_UNIT = (
    r"(?:(?:primo|secondo|terzo|quarto)\s+(?:comma|capoverso)"
    r"|(?:first|second|third|fourth)\s+sub-?paragraph)"
)
_FROM = r"(?:(?:da|dalla|from)\s+)?"
# "comma 5 dello stesso art. 1-bis", "paragraph 9 of the said Article 5".
SAME = (
    r"(?:(?:(?:(?:già|più\s+volte)\s+)?(?:(?:sopra\s?|soprac|succ?|sum)?"
    r"(?:citat|menzionat|richiamat|indicat|ricordat)|predett|suddett|anzidett|stess|medesim|dett)"
    r"[oaie]|tal[ei]|same|(?:afore)?said|afore-?mentioned|above[- ]?mentioned|that)\s+)"
)
OF_THE = rf"(?:dell['’]\s*|del\s+{SAME}?|(?:dello|della|di)\s+{SAME}|of\s+(?:the\s+)?{SAME}?)"

# After a reference: ", lett. b) e f)", ", primo comma, lettera a)", ", point (f)".
_AFTER_RE = re.compile(
    rf"\s*(?:,\s*)?(?:{_UNIT}\s*(?:,\s*)?)?{_WORD}\s*{_FROM}(?:(?P<list>{_LIST})|{_BARE})",
    re.IGNORECASE,
)
# Between brackets and without its word, what comes after a space is often a note of whoever
# writes: "art. 32 (IT)", "par. 3 (ok)", "art. 17 (DL)", "art. 30 (X)", "art. 1175 (cc)". It is a
# point when it is like the names in the official texts: "a", "aa", "zz", "ba", "ia", a roman
# number. Joined to its number, "6(1)(f)", only two capitals are a note.
_LIKE_A_POINT = (
    rf"(?!cc|ue|ce|ec)(?:{'|'.join(2 * c for c in ascii_lowercase)}|[a-z][a-f]|iv|vi|ix|xi|xv)"
)
A_NOTE = rf"(?:(?-i:[A-Z]{{2}})|(?!{_LIKE_A_POINT})[a-z]{{2}})"
BRACKET = (
    r"(?:\(\s*(?!(?-i:[A-Z]{2})\s*\))[a-z]{1,2}\s*\)"
    rf"|\s+\(\s*(?!(?:{A_NOTE}|(?-i:[A-Z])|x)\s*\))[a-z]{{1,2}}\s*\))"
)
# Right after the number of a paragraph or of an article: "6(1)(f)", "9(a)". The spaces before
# the second bracket are of _BETWEEN only.
_BRACKETS_RE = re.compile(
    rf"(?P<list>{BRACKET}(?:{_BETWEEN}\(\s*(?!{A_NOTE}\s*\))[a-z]{{1,2}}\s*\))*)", re.IGNORECASE
)
# "point (c) of Article 24(3)", "point (aa) of the second subparagraph of Article 34(1)", after
# another reference: the letter is of the next one.
_OF_THE_NEXT_RE = re.compile(
    rf"\s*(?:,\s*)?(?:(?:del|of)\s+(?:the\s+)?(?:{_UNIT}|(?:paragrafo|comma|paragraph)\s+\d{{1,3}})"
    rf"\s*(?:,\s*)?)?{OF_THE}(?:article|articolo|art\b)",
    re.IGNORECASE,
)
# Before a reference: "point (f) of Article 6(1)", "la lettera f) del paragrafo 1".
_BEFORE_RE = re.compile(
    rf"{_WORD}\s*{_FROM}(?P<list>{_LIST})\s*(?:,\s*)?"
    rf"(?:(?:del|of)\s+(?:the\s+)?{_UNIT}\s*(?:,\s*)?)?(?:{OF_THE}|(?:del|of(?:\s+the)?)\s*)$",
    re.IGNORECASE,
)
BEFORE = 90  # how far before a reference its letters are looked for


def key(letter: str) -> str:
    """One spelling for a letter: "B-bis", "b bis" and "bbis" give "bbis"."""
    return re.sub(r"[\s-]+", "", letter).lower()


def label(letter: str) -> str:
    """A letter as it is written: "bbis" gives "b-bis)"."""
    m = re.fullmatch(rf"([a-z]{{1,2}}?)({_ADVERB})", letter)
    return f"{m.group(1)}-{m.group(2)})" if m else f"{letter})"


def cited(text: str, start: int | None, numbers_end: int) -> tuple[str, ...]:
    """The letters cited with a reference in ``text``.

    ``numbers_end`` is where its article and its paragraph end: after "art. 6, par. 1" in
    "art. 6, par. 1, lett. f)". ``start`` is where the reference starts, for the letters
    written before it; None when it is not the first of its list.
    """
    found: list[str] = []
    after = _BRACKETS_RE.match(text, numbers_end) or _AFTER_RE.match(text, numbers_end)
    if after and not _OF_THE_NEXT_RE.match(text, after.end()):
        bare = after.groupdict().get("bare")
        found += [bare.lower()] if bare else _letters(after.group("list"))
    if start is not None:
        before = _BEFORE_RE.search(text[max(0, start - BEFORE) : start])
        if before:
            found += _letters(before.group("list"))
    return tuple(dict.fromkeys(found))


def after(text: str, position: int) -> tuple[tuple[str, ...], int]:
    """The letters written from ``position`` on, and where they end: "2, lett. a), dell'art."."""
    m = _BRACKETS_RE.match(text, position) or _AFTER_RE.match(text, position)
    if m is None:
        return (), position
    bare = m.groupdict().get("bare")
    return ((bare.lower(),) if bare else tuple(_letters(m.group("list")))), m.end()


def end_of_list(text: str, position: int) -> int:
    """Where the letters after the first end: "lett. a), b) e c)", read up to "a)"."""
    m = _MORE_RE.match(text, position)
    return m.end() if m else position


def _letters(text: str) -> list[str]:
    return [key(m.group(1)) for m in _LETTER_RE.finditer(text)]


# ─── The official text ───────────────────────────────────────────────

_POINT_NAME = rf"[a-z]{{1,4}}(?:[ \t-]?(?:{_ADVERB}))?"
_OPENING_RE = re.compile(rf"^[ \t]*\(?({_POINT_NAME})\)(?=\s|$)", re.MULTILINE)
_ANYWHERE_RE = re.compile(rf"(?<![a-zà-ù])\(?({_POINT_NAME})\)", re.IGNORECASE)
_ROMAN = frozenset("i ii iii iv v vi vii viii ix x xi xii xiii xiv xv".split())
# A point that holds only the note of its repeal: "LETTERA SOPPRESSA DAL D.L. ...".
_REPEAL_RE = re.compile(r"LETTERA\s+(?:ABROGAT|SOPPRESS)A\b[^a-z]*")


def _order(letter: str, last: tuple[int, int] | None = None) -> tuple[int, int] | None:
    """Where a letter comes: a < b < b-bis = ba < c < ... < z < aa < bb.

    "bb" right after "b" or "ba" (``last``) is one more letter inserted there, as in the
    English text of article 5(1) of the AI Act: "(b)", "(ba)", "(bb)", "(c)".
    """
    m = re.fullmatch(rf"([a-z]{{1,2}}?)({_ADVERB})", letter)
    base, place = (m.group(1), _ADVERB_PLACE[m.group(2)]) if m else (letter, 0)
    if len(base) == 1:
        return ord(base) - ord("a"), place
    if len(base) == 2 and base[0] == base[1] and (last is None or last[0] != ord(base[0]) - 97):
        return 26 + ord(base[0]) - ord("a"), place
    if len(base) == 2 and not place:
        return ord(base[0]) - ord("a"), ord(base[1]) - ord("a") + 1
    return None


@dataclass(frozen=True)
class Official:
    """The letters of a piece of official text."""

    text: str = ""
    # The letters that open a point of its lists, in order, with where the point starts.
    points: tuple[tuple[str, int], ...] = ()
    # Every other letter with a bracket: a roman numeral, "lettera k)" in a sentence.
    others: frozenset[str] = field(default_factory=frozenset)

    @property
    def letters(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(letter for letter, _ in self.points))

    def has(self, letter: str) -> bool | None:
        """Whether the text has the letter: True, False, or None when it cannot be told."""
        if letter in self.letters:
            return True
        if not self.points and not self.others:
            return False  # no list with letters
        if letter in self.others or "a" not in self.letters or len(self.letters) < 2:
            return None
        return False

    def it_has(self, missing: Sequence[str]) -> str:
        """The letters the text has, for a message: "ha le lettere da a) a z), senza k)"."""
        if not self.points:
            return "non ha un elenco con lettere"
        last = _order(self.letters[-1])
        inside = [x for x in missing if (o := _order(x)) and last and o < last]
        without = f", senza {', '.join(label(x) for x in inside)}" if inside else ""
        return f"ha le lettere da {label(self.letters[0])} a {label(self.letters[-1])}{without}"

    def part(self, letter: str) -> str | None:
        """The text of a letter, up to the next one; None when it is not there, or is twice."""
        starts = [i for i, (found, _) in enumerate(self.points) if found == letter]
        if len(starts) != 1:
            return None
        i = starts[0]
        end = self.points[i + 1][1] if i + 1 < len(self.points) else len(self.text)
        return self.text[self.points[i][1] : end]

    def repeal_note(self, letter: str) -> str | None:
        """Normattiva's note when the point holds nothing else; None when it is in force."""
        for i, (found, start) in enumerate(self.points):
            if found == letter:
                end = self.points[i + 1][1] if i + 1 < len(self.points) else len(self.text)
                body = " ".join(self.text[start:end].partition(")")[2].split())
                return body.rstrip(" ;.") if _REPEAL_RE.fullmatch(body) else None
        return None


def official(text: str) -> Official:
    """The letters of an official text, and which of them open a point of a list."""
    openings = [(key(m.group(1)), m.start()) for m in _OPENING_RE.finditer(text)]
    points: list[tuple[str, int]] = []
    aside: set[str] = set()
    last: tuple[int, int] | None = None
    roman = False  # inside an inner list of roman numerals
    for i, (letter, start) in enumerate(openings):
        following = openings[i + 1][0] if i + 1 < len(openings) else ""
        roman = letter in _ROMAN and (roman or (letter == "i" and following == "ii"))
        order = _order(letter, last)
        if letter == "a":
            last = None  # a list starts, or starts again in another subparagraph
        if roman or order is None or (last is not None and order <= last):
            aside.add(letter)
            continue
        points.append((letter, start))
        last = order
    written = {key(m.group(1)) for m in _ANYWHERE_RE.finditer(text)}
    return Official(text, tuple(points), frozenset((written | aside) - {p for p, _ in points}))
