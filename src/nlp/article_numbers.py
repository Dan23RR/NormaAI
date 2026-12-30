"""How the acts of the Union number an article inserted between two others.

Italian writes a Latin adverb where English writes a letter: "325 bis" is "325a", "325
octovicies" is "325aa", "325 novosexagies" is "325bp". An article inserted after an inserted
one takes two: "29 quater bis" is "29ca" (Directive 2013/34/EU, voluntary standards).

Compared on 28 December 2026 on the article headings of the two languages of Regulation (EU)
No 575/2013 and of Directive 2014/59/EU, 899 articles: 68 adverbs, one letter each.
"""

from __future__ import annotations

import re

_UNITS = {
    "bis": 2,
    "ter": 3,
    "quater": 4,
    "quinquies": 5,
    "sexies": 6,
    "septies": 7,
    "octies": 8,
    "nonies": 9,
    "novies": 9,
}
_TENS = {
    "decies": 10,
    "vicies": 20,
    "tricies": 30,
    "quadragies": 40,
    "quinquagies": 50,
    "sexagies": 60,
}
_BEFORE_TENS = {
    "un": 1,
    "duo": 2,
    "ter": 3,
    "tri": 3,
    "quater": 4,
    "quin": 5,
    "sex": 6,
    "sept": 7,
    "sep": 7,  # "septricies"
    "octo": 8,
    "novo": 9,
}

# One adverb; its longer words come first ("quaterdecies" is not "quater").
LATIN = rf"(?:(?:{'|'.join(_BEFORE_TENS)})?(?:{'|'.join(_TENS)})|{'|'.join(_UNITS)})"
# The second one, of an article inserted after an inserted one: "29 quater bis".
AFTER_LATIN = r"(?:bis|ter|quater|quinquies|sexies)"
# Two letters joined to the number: "29ca", "325bp". Not a word that lost its space ("art.
# 13ed", "art. 5co. 2", "artt. 13ss"): the number alone is read then.
_WORDS = (
    "ad al cc co cp da di ed ex ff il in is la le lo nd no od of on or rd se si ss st su th to un"
)
TWO_LETTERS = rf"(?!(?:{'|'.join(_WORDS.split())})(?![a-z]))[a-z]{{2}}"

_ADVERBS_RE = re.compile(rf"({LATIN})[\s-]?({AFTER_LATIN})?", re.IGNORECASE)


def latin_words(suffix: str) -> tuple[str, ...]:
    """ "quaterbis", "quater-bis" and "quater bis" are ("quater", "bis"); () when not one."""
    m = _ADVERBS_RE.fullmatch(suffix.strip())
    return tuple(word.lower() for word in m.groups() if word) if m else ()


def latin_letters(suffix: str) -> str | None:
    """The English letters of a Latin suffix: "bis" is "a", "quater bis" "ca"; None if not one."""
    words = latin_words(suffix)
    return "".join(_letters(_ordinal(word)) for word in words) or None


def _ordinal(word: str) -> int:
    if word in _UNITS:
        return _UNITS[word]
    tens = next(t for t in _TENS if word.endswith(t))
    return _TENS[tens] + _BEFORE_TENS.get(word[: -len(tens)], 0)


def _letters(ordinal: int) -> str:
    """ "bis", the second, is "a"; after "z" come "aa", "ab"..."""
    tens, units = divmod(ordinal - 2, 26)
    last = chr(ord("a") + units)
    return f"{chr(ord('a') + tens - 1)}{last}" if tens else last
