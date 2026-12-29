"""Whether an EU act, as a whole, is still in force: what CELLAR says of its end.

The consolidated text of an act stays in CELLAR after the act is repealed: Article 2 of
Directive 1999/44/EC can still be read there, and the act has not been law since 1 January
2022. This module reads the dates of end of validity, the codes written on them (table
fd_330: A/PAR "repealed by", AR/PAR "repealed and replaced by", FIN/VAL/PART "partial end
of validity", VOID "annulled by", V "see"), the acts that repeal the act and the judgments
that declare it void (``EurLexClient.fetch_validity``).

The rule says that an act is over only when the data agree. When CELLAR does not say whether
the act is in force, or says that it is not and does not say why, the state is ``UNCLEAR``:
the check goes on, and the report says that this has to be looked at by hand. It was tried on
114 acts on 16 December 2026, and each repeal of the test cases was read on its source.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

UNKNOWN = "unknown"  # nobody was asked: the source of the texts cannot tell
UNCLEAR = "unclear"  # CELLAR does not say, or says that it is over and not since when or why
ABSENT = "absent"  # CELLAR has no act with this CELEX number
UNREACHABLE = "unreachable"  # CELLAR could not be asked, and nothing was read before
IN_FORCE = "in_force"
REPEALED = "repealed"
EXPIRED = "expired"  # not in force, and no act in force that repeals it is named
VOID = "void"  # declared invalid by the Court of Justice
EXCEPT = "except"  # not in force, save for some provisions
TRANSITIONAL = "transitional"  # repealed, and still applied by transitional provisions

_OPEN = "9999-12-31"
_REPEAL = ("A/PAR", "AR/PAR")
_PARTIAL = ("FIN/VAL/PART",)
_VOID = ("VOID",)
_SEE = ("V",)
# They add an article, or another act, to the group open: they do not open one.
_INNER = frozenset({"ART", "ET", "ETX"})
_CODE_RE = re.compile(r"[A-Z]+(?:/[A-Z]+)*")
_CELEX_RE = re.compile(r"\d{5}[A-Z]{1,2}\d{4}(?:\(\d+\))?")
_TOKEN_RE = re.compile(r"\{([^{}]*)\}|([^\s{}]+)")
_LINK_RE = re.compile(r"\|http[^}]*")
_CASE_RE = re.compile(r"6(\d{4})CJ(\d{4})")
# "Direttiva (UE) 2019/771 del Parlamento...": the title up to the number.
_LABEL_RE = re.compile(
    r"(.{0,80}?\d{1,4}\s?/\s?\d{1,4}(?:\s?/\s?(?:UE|CE|CEE|EU|EC|EEC))?)(?!\d)", re.DOTALL
)
# "2010/87/: Decisione della Commissione...": an old title that starts with the number.
_NUMBER_FIRST_RE = re.compile(r"(\d{1,4}/\d{1,4}(?:/(?:UE|CE|CEE|EU|EC|EEC))?)/?\s?:")
_KINDS = {"L": "direttiva", "R": "regolamento", "D": "decisione"}
_OF = {"direttiva": "dalla", "decisione": "dalla", "regolamento": "dal"}
_IN = {"direttiva": "nella", "decisione": "nella", "regolamento": "nel"}
_DATA = "(dati CELLAR)"


@dataclass(frozen=True)
class Validity:
    """What can be said of an act on the day of the check."""

    state: str = UNKNOWN
    since: str | None = None  # ISO, the first day of that state
    by: tuple[str, ...] = ()  # the acts that repeal it: "direttiva (UE) 2019/771"
    cases: tuple[str, ...] = ()  # the judgments that declare it void: "C-362/14"

    @property
    def ended(self) -> bool:
        """Nothing of the act is in force any more."""
        return self.state in (REPEALED, EXPIRED, VOID)

    @property
    def limited(self) -> bool:
        """Some of it still applies: whether the provision cited does is not told."""
        return self.state in (EXCEPT, TRANSITIONAL)

    @property
    def not_said(self) -> bool:
        """Whether the act is still in force was asked, and it is not known."""
        return self.state in (UNREACHABLE, UNCLEAR)

    @property
    def message(self) -> str:
        """The sentence a finding carries; "" when there is nothing to say."""
        day = _italian_date(self.since)
        by = f" {_join([_with(_OF, name) for name in self.by])}" if self.by else ""
        if self.state == ABSENT:
            return "CELLAR non ha nessun atto con questo tipo, questo anno e questo numero."
        if self.state == REPEALED:
            return f"L'atto risulta abrogato{by} a decorrere dal {day} {_DATA}."
        if self.state == EXPIRED:
            return f"L'atto non è più in vigore dal {day} {_DATA}."
        if self.state == VOID:
            word = "la sentenza nella causa" if len(self.cases) == 1 else "le sentenze nelle cause"
            return (
                "La Corte di giustizia ha dichiarato invalido l'atto con "
                f"{word} {_join(self.cases)} {_DATA}."
            )
        if self.state == EXCEPT:
            where = f"{_join([_with(_IN, name) for name in self.by])} " if self.by else ""
            return (
                f"L'atto non è più in vigore dal {day}, salvo alcune disposizioni {_DATA}: "
                f"controlla {where}se il riferimento è fra queste."
            )
        if self.state == TRANSITIONAL:
            where = _join([_with(_IN, name) for name in self.by]) or "nell'atto che lo abroga"
            return (
                f"L'atto risulta abrogato{by}; dal {day} si applica solo come prevedono le "
                f"disposizioni transitorie {_DATA}. Controlla {where} se il riferimento vale "
                "ancora per il caso del documento."
            )
        if self.state == UNREACHABLE:
            return "CELLAR non ha detto se l'atto è ancora in vigore: da controllare su EUR-Lex."
        if self.state == UNCLEAR:
            return (
                "Dai dati di CELLAR non si capisce se l'atto è ancora in vigore: da controllare "
                "su EUR-Lex."
            )
        return ""


def decide(rows: Mapping[str, Sequence[Mapping[str, Any]]], celex: str, today: str) -> Validity:
    """The state of the act ``celex`` on ``today`` (ISO), from the rows of ``fetch_validity``.

    ``rows["ends"]``: ``inForce``, ``target`` (a day of end of validity) and ``comment``
    (the codes written on it). ``rows["acts"]``: ``rel`` ("repeals" or "voids"),
    ``otherCelex``, ``otherInForce`` and ``otherTitle`` in Italian.
    """
    if not rows["ends"]:
        return Validity(ABSENT)
    values = {_yes(r.get("inForce")) for r in rows["ends"] if r.get("inForce") is not None}
    if len(values) != 1 or None in values:
        return Validity(UNCLEAR)  # not said, said both ways, or in a form not known
    ends: dict[str, list[str]] = {}
    for row in rows["ends"]:
        if not row.get("target"):
            continue
        day = _real_day(row["target"])
        if day is None:
            return Validity(UNCLEAR)
        ends.setdefault(day, [])
        if row.get("comment"):
            ends[day].append(str(row["comment"]))
    repealing = {str(r["otherCelex"]): r for r in rows["acts"] if r.get("rel") == "repeals"}
    judgments = {str(r["otherCelex"]) for r in rows["acts"] if r.get("rel") == "voids"}

    def names(celexes: Iterable[str]) -> tuple[str, ...]:
        """Only of acts that repeal it for CELLAR and are in force themselves."""
        return tuple(
            short_label(repealing[c].get("otherTitle"), c)
            for c in sorted(set(celexes))
            if c in repealing and _yes(repealing[c].get("otherInForce"))
        )

    if True in values:
        return _in_force(ends, names, repealing, today)
    if not ends or _OPEN in ends:
        return Validity(UNCLEAR)
    last = max(ends)
    if last >= today:
        return Validity(IN_FORCE)  # it was, on that day
    since = _day_after(last)
    comments = ends[last]
    if _has(comments, _VOID):
        # The end CELLAR gives for a void act is the day it began: not a date to report.
        cases = tuple(_case(c) for c in sorted(_named(comments, _VOID) & judgments))
        return Validity(VOID, cases=cases) if cases else Validity(UNCLEAR)
    if _has(comments, _PARTIAL):
        return Validity(EXCEPT, since, names(_named(comments, _SEE)))
    by = names(_named(comments, _REPEAL))
    if by:
        return Validity(REPEALED, since, by)
    # A decision may end because it did what it was for: its end is not told as a mistake.
    return Validity(EXPIRED, since) if celex[5:6] in ("R", "L") else Validity(UNCLEAR)


def _in_force(ends: Mapping[str, list[str]], names: Any, repealing: Any, today: str) -> Validity:
    """An act CELLAR gives as in force: repealed with transitional provisions, or not.

    The repeal is written on the last end: the open one, or a day to come (Directive
    2006/66/EC is repealed from 18 August 2025, and its last provision ends on 30 June 2027).
    It counts only with a date, the first partial end that points ("see") to the act that
    repeals: without one the act applies in full (Directive 2004/82/EC is repealed from a day
    not yet set, Directive 2006/42/EC from 20 January 2027).
    """
    last = _OPEN if _OPEN in ends else max(ends, default=_OPEN)
    if last < today or not _has(ends.get(last, []), _REPEAL):
        return Validity(IN_FORCE)
    seen = {day: _named(found, _SEE) for day, found in ends.items() if day != last}
    named = _named(ends[last], _REPEAL)
    if not named:  # the code without its act: the act a partial end points to
        named = {
            c
            for pointed in seen.values()
            for c in pointed
            if c in repealing and _yes(repealing[c].get("otherInForce"))
        }
    in_force = {c for c in named if names([c])}
    days = sorted(day for day, pointed in seen.items() if pointed & (in_force or named))
    if not days or days[0] >= today:
        return Validity(IN_FORCE)
    return Validity(TRANSITIONAL, _day_after(days[0]), names(named))


# ─── Reading the data ────────────────────────────────────────────────


def _yes(value: Any) -> bool | None:
    """CELLAR writes "true" or "1", "false" or "0"; None for anything else."""
    return {"1": True, "true": True, "0": False, "false": False}.get(str(value).strip().lower())


def _real_day(value: Any) -> str | None:
    day = str(value)[:10]
    try:
        return day if date.fromisoformat(day).isoformat() == day else None
    except ValueError:
        return None


def _day_after(iso: str) -> str:
    return (date.fromisoformat(iso) + timedelta(days=1)).isoformat()


def codes(comment: str) -> list[tuple[str, list[str]]]:
    """ "{A/PAR} {32008R0450} {V} {32013R0952}": [("A/PAR", ["32008R0450"]), ("V", [...])]."""
    groups: list[tuple[str, list[str]]] = []
    for braced, bare in _TOKEN_RE.findall(_LINK_RE.sub("", comment)):
        token = (braced or bare).strip()
        if _CELEX_RE.fullmatch(token):
            if groups:
                groups[-1][1].append(token)
        elif _CODE_RE.fullmatch(token) and token not in _INNER:
            groups.append((token, []))
    return groups


def _has(comments: Iterable[str], wanted: Sequence[str]) -> bool:
    return any(code in wanted for comment in comments for code, _ in codes(comment))


def _named(comments: Iterable[str], wanted: Sequence[str]) -> set[str]:
    """The acts written after one of the codes ``wanted``."""
    return {
        act
        for comment in comments
        for code, acts in codes(comment)
        if code in wanted
        for act in acts
    }


# ─── Names, for the messages ─────────────────────────────────────────


def short_label(title: Any, celex: str) -> str:
    """ "direttiva (UE) 2019/771", from the Italian title; the CELEX number without one."""
    clean = re.sub(r"\s+", " ", str(title or "").replace("\xa0", " ")).strip()
    clean = re.sub(r"(?<=[a-zà-ú])\(", " (", clean)  # "Regolamento(UE) 2021/2116"
    first = _NUMBER_FIRST_RE.match(clean)
    kind = _KINDS.get(celex[5:6])
    if first and kind:
        return f"{kind} {first.group(1)}"
    m = None if first else _LABEL_RE.match(clean)
    if m is None:
        return f"atto {celex}"
    return m.group(1)[:1].lower() + m.group(1)[1:]


def _case(celex: str) -> str:
    """ "62014CJ0362" is case C-362/14; before 1989 the number had no "C-"."""
    m = _CASE_RE.match(celex)
    if m is None:
        return celex
    return f"{'C-' if int(m.group(1)) >= 1989 else ''}{int(m.group(2))}/{m.group(1)[2:]}"


def _with(words: Mapping[str, str], name: str) -> str:
    """ "dalla direttiva ...", "nel regolamento ...", "dall'atto 3...": with its preposition."""
    word = words.get(name.split(" ", 1)[0])
    if word is None:
        return ("dall'" if words is _OF else "nell'") + name
    return f"{word} {name}"


def _join(items: Sequence[str]) -> str:
    return " e ".join(filter(None, [", ".join(items[:-1]), *items[-1:]]))


def _italian_date(iso: str | None) -> str:
    return "/".join(reversed(iso.split("-"))) if iso else ""
