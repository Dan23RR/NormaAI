"""Compare a document's references with the official text in force.

For every reference ``extract`` finds:

1. No act at all, an act the check does not read (a regional law, a
   ministerial decree, a circular, a treaty) or something it does not know by
   name (``Reference.other``: a collective agreement, a company regulation):
   reported as such. An Italian act is read on Normattiva, article by article
   (see "Italian law" below); the steps that follow are those of an EU act.
2. The provision must exist in the version in force (the latest consolidated
   text dated no later than the day of the check: CELLAR lists some ahead of
   their date, and those are only mentioned), and so must each cited
   paragraph. A provision missing today but present in an earlier version was
   repealed or renumbered. A recital is read in the act as adopted when the
   consolidated text leaves the recitals out. A provision missing from an act
   the document never wrote for it (the only act it names, the act of the line
   that opens a list, the act written for the article before it on the line)
   is reported as a reference without act, not as an error of the document.
3. Each quote goes through the production verifier
   (src/agents/citation_verifier.py: same normalisation, same thresholds): in
   the cited provision, then elsewhere in the act, then in the earlier
   versions, newest first. A quote found only in an earlier version is
   outdated, and the report shows the provision then and now. A quote that is
   in no version but differs from the text in force only by a few words (a
   number, a "non") is altered: the report shows the words that differ. The
   searches outside the cited provisions read a whole version of the act each:
   a check makes at most ``WIDE_SEARCHES`` of them, and a quote past them is
   reported with what was not read.
4. When the document's date is known, the provision in force on that date is
   compared with today's: a change means the document rests on the old text.
5. CELLAR does not give every consolidated version as text. The check reads
   the newest version it can. When the unread versions are only the snapshot
   of the act as published, that is the same wording and a note says so; when
   a later consolidated text could not be read, the provision is to be checked
   by hand.

The document's own articles ("art. 12 del presente Contratto", "Art. 5 -
Durata" in a contract) are not references to an act: they are listed in
``DocumentCheck.own_articles``, neither checked nor put in the lock file.

Italian law. Normattiva gives one article per request, as in force on a day,
with the days between which that wording holds. The article must exist and be
in force today, and so must each cited comma; a repealed article is reported
with its last wording. So is a repealed comma, which Normattiva keeps as a
note in place of its words ("8. COMMA ABROGATO DAL ..."): the day of its repeal
and its last words are given when the earlier wordings show them, and the
document's date changes nothing, as for a repealed article. A quote is verified
against the article in force today (a quote cited to a repealed comma is never
verified); failing that against its earlier wordings (the one in force on the
document's date, the ones before today's, the original): found there, it is
outdated, or, cited to commi that are all repealed, of the text before their
repeal, which leaves the reference not in force, as for a repealed article.
With a document date, a wording that started after that date is compared with
the one in force then. A wording whose last day is already set (a repeal or an
amendment published but not yet in force) is reported too. Only the cited
articles are read, never the whole act.

Statements. A sentence can state, in its own words, a rule that an amendment
changed ("the obligations for Annex III systems apply from 2 August 2026"):
``stale_facts`` finds them. Each one is a finding of its own, on the provision
that states the rule now, read on the official source: its words are shown and
the rule's message is given only when they confirm it. A document dated before
the change is "changed after the document's date"; otherwise the statement is
outdated.

The worst outcome gives a provision its status. Every provision found in force
becomes a dependency in the lock file (source, version, text, SHA-256 of the
normalised text); ``recheck`` compares a lock file with the texts in force
later and says which provisions changed, so a consultant knows which documents
to redo.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

from src.agents.citation_verifier import (
    MIN_QUOTE_CHARS,
    MIN_QUOTE_WORDS,
    Numbering,
    VerificationResult,
    canonical_article,
    normalize,
    parse_article,
    read_numbering,
    same_article,
    same_part,
    verify_citation,
)
from src.document_check import letters
from src.document_check.extract import (
    ACT_NAMES,
    OWN_TITLE,
    Act,
    LooseQuote,
    Part,
    Provision,
    Reference,
    body_text,
    detect_language,
    eu_act,
    loose_quotes,
    paragraph_label,
    part_at,
    part_references,
    quote_language,
    split_references,
)
from src.document_check.normattiva import (
    IN_FORCE,
    NOT_IN_FORCE,
    PART_SIZE,
    REPEALED,
    ActNotFoundError,
    ArticleNotFoundError,
    ItalianArticle,
    ItalianTextSource,
    ItalianVersion,
)
from src.document_check.official import (
    ArticleText,
    TextSource,
    TextUnavailableError,
    Version,
    find_article,
)
from src.document_check.stale_facts import Rule, Statement, find_statements, official_passage
from src.document_check.validity import ABSENT, UNREACHABLE, VOID, Validity
from src.nlp.article_numbers import LATIN

if TYPE_CHECKING:
    from collections.abc import Sequence

# ─── Statuses ────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Status:
    code: str
    label: str
    group: str  # "correggere" | "controllare" | "a_posto" | "non_coperto"


OUTDATED = Status("superata", "Citazione superata", "correggere")
CHANGED = Status("cambiato", "Cambiato dopo la data del documento", "correggere")
MISSING = Status("inesistente", "Non esiste nel testo vigente", "correggere")
ALTERED = Status("alterata", "Citazione diversa dal testo ufficiale", "correggere")
NOT_FOUND = Status("non_trovata", "Citazione non trovata", "correggere")
# The quote is in the article cited, word for word, but not in the paragraph (or
# comma) the reference names: the reference is wrong.
OTHER_PARAGRAPH = Status("altro_paragrafo", "Citazione in un altro paragrafo", "correggere")
OTHER_COMMA = Status("altro_comma", "Citazione in un altro comma", "correggere")
ELSEWHERE = Status("altro_articolo", "Citazione in un altro articolo", "controllare")
# The quote is in the article cited, but the number of the paragraph the reference
# names cannot be checked on the text read (citation_verifier.read_numbering).
PARAGRAPH_UNCHECKED = Status(
    "paragrafo_da_controllare", "Numero del paragrafo da controllare", "controllare"
)
# The article and the paragraph are there, but the text read does not tell whether the
# letter cited is (letters.Official.has).
LETTER_UNCHECKED = Status("lettera_da_controllare", "Lettera da controllare", "controllare")
# The words quoted are there, and the word before them, left out, is a "non".
NEGATION = Status("senza_negazione", "Citazione senza il «non» che la precede", "controllare")
# The words quoted are there, and the document puts a "non" of its own before them.
NEGATION_ADDED = Status(
    "negazione_del_documento", "Citazione dopo un «non» del documento", "controllare"
)
# The act is repealed, and some of it still applies (validity.Validity.limited).
TRANSITIONAL = Status("abrogato_transitorio", "Abrogato, con regime transitorio", "controllare")
UNAVAILABLE = Status("non_disponibile", "Testo ufficiale non raggiungibile", "controllare")
UNREAD = Status("versione_non_letta", "Versione più recente non leggibile", "controllare")
NO_ACT = Status("atto_mancante", "Atto non indicato", "controllare")
VALID = Status("valido", "Riferimento valido", "a_posto")
VERIFIED = Status("verificata", "Citazione verificata", "a_posto")
NOT_COVERED = Status("non_coperto", "Atto che il controllo non legge", "non_coperto")
# Italian law only (Normattiva).
ACT_UNCLEAR = Status("atto_da_controllare", "Estremi dell'atto da controllare", "controllare")
PARTIAL = Status("letto_in_parte", "Articolo letto solo in parte", "controllare")
SCHEDULED = Status(
    "modifica_pubblicata", "Modifica pubblicata, non ancora in vigore", "controllare"
)
RULING = Status("sentenza_in_nota", "Sentenza della Corte costituzionale in nota", "controllare")
# Statements (stale_facts): a sentence states a rule as it was before an amendment.
STALE = Status("affermazione_superata", "Affermazione superata", "correggere")
# The text in force read does not confirm the rule: older than the change, or changed again.
STALE_UNCONFIRMED = Status(
    "affermazione_da_controllare", "Affermazione da controllare", "controllare"
)

# Worst first: a provision keeps the worst outcome of its checks.
_ORDER = (
    OUTDATED,
    STALE,
    CHANGED,
    MISSING,
    ALTERED,
    NOT_FOUND,
    OTHER_PARAGRAPH,
    OTHER_COMMA,
    ELSEWHERE,
    PARAGRAPH_UNCHECKED,
    LETTER_UNCHECKED,
    NEGATION,
    NEGATION_ADDED,
    TRANSITIONAL,
    UNAVAILABLE,
    UNREAD,
    STALE_UNCONFIRMED,
    ACT_UNCLEAR,
    PARTIAL,
    SCHEDULED,
    RULING,
    NO_ACT,
    VALID,
    VERIFIED,
)
GROUPS = ("correggere", "controllare", "a_posto", "non_coperto")


def _worse(a: Status, b: Status) -> Status:
    if a not in _ORDER or b not in _ORDER:
        return a
    return a if _ORDER.index(a) <= _ORDER.index(b) else b


# ─── Results ─────────────────────────────────────────────────────────


# How EUR-Lex names the articles, the annexes and the recitals of a text in its pages.
_ANCHORS = {"art": "art", "annex": "anx", "recital": "rct"}


def at_provision(url: str, key: str | None) -> str:
    """``url``, of a text on EUR-Lex, at one of its provisions ("...#art_33", "...#art_19a").

    A text whose page does not name its articles opens at the start, as without it.
    """
    kind, _, number = canonical_article(key or "").partition(":")
    anchor = _ANCHORS.get(kind)
    return f"{url}#{anchor}_{number}" if anchor and number.isalnum() and number != "0" else url


@dataclass
class Finding:
    """The outcome for one provision of one reference."""

    reference: Reference
    provision: Provision | None
    act: Act | None
    status: Status
    messages: list[str] = field(default_factory=list)
    lang: str = "IT"
    version: Version | None = None  # the version in force that was checked
    article: ArticleText | None = None  # the provision in force, when found
    official_quote: str | None = None  # the official words a quote matched
    before: str | None = None  # the provision in an earlier version (outdated, changed)
    before_version: Version | None = None
    # ``before`` when it holds a part of the article only: the last words of the
    # repealed commi it cites. Shown alone, as the last text of a repealed article
    # is. A later ``before`` (a quote found in an earlier wording) takes its place.
    before_part: str | None = None
    shows_quotes: bool = False  # the first finding of a reference shows its quotes
    # An altered quote: the document's words and how they differ from ``official_quote``.
    altered_quote: str | None = None
    differences: list[dict[str, str]] = field(default_factory=list)
    # A statement, not a reference: the stale_facts rule it matched ("R1"). Its
    # reference is the words that state the old rule; ``official_quote`` is the
    # passage of the provision in force that states the rule now.
    rule: str | None = None
    # The act whose text was read for a reference that ends up without act: the act
    # deduced for it, where the provision turned out not to be.
    read_in: Act | None = None
    # The official source has no article with this number in the act: not one it gives as
    # repealed or not yet in force (an Italian act, on Normattiva).
    not_in_act: bool = False
    # The provision was law and is not any more: its act, its article or a comma cited is
    # repealed.
    ended: bool = False
    # What a reader of "Riferimento valido" has to know next to it: a part of the reference
    # that was not looked at ("punto 7 non controllato").
    notes: list[str] = field(default_factory=list)
    # The official source did not answer today: ISO day of the older answer used in its place.
    read_on: str | None = None

    @property
    def act_name(self) -> str:
        if self.act is None:
            # An act or a document the check does not know keeps the name the document
            # gives it: "Carta dei servizi", "CCNL applicato".
            if self.status is NOT_COVERED and self.reference.other:
                return self.reference.other
            return "Atto non indicato"
        return ACT_NAMES.get(self.act.key, self.act.label)

    @property
    def url(self) -> str | None:
        if self.act is None:
            return None
        if not self.act.eu and self.version is None:
            return self.act.normattiva_url
        # Of an act no longer in force, the last text that has the provision.
        read = self.version or self.before_version
        if read is None:
            return None
        key = self.provision.key if self.provision else None
        return at_provision(read.url(self.lang), key) if self.act.eu else read.url(self.lang)

    @property
    def after_text(self) -> str | None:
        """The article in force that ``before`` is compared with, word by word.

        None when there is nothing to compare: no earlier text, no article in force
        (a repealed article), or ``before`` is a part of the article (``before_part``).
        """
        if self.before and self.article and self.before != self.before_part:
            return self.article.text
        return None


@dataclass
class DocumentCheck:
    """The outcome for a whole document."""

    document: str
    checked_on: str
    document_date: str | None
    lang: str
    findings: list[Finding]
    # References to the document's own articles ("art. 12 del presente
    # Contratto"): listed, neither checked nor in the lock file.
    own_articles: list[Reference] = field(default_factory=list)
    # What the check did not read in the document ("2 immagini", "1 commento").
    unread: list[str] = field(default_factory=list)
    # Words between quotation marks that no reference took: compared with no text.
    loose_quotes: list[LooseQuote] = field(default_factory=list)

    def group(self, name: str) -> list[Finding]:
        return [f for f in self.findings if f.status.group == name]


# ─── Checking ────────────────────────────────────────────────────────


def fingerprint(text: str) -> str:
    """SHA-256 of a provision's normalised text: the same words give the same print."""
    return "sha256:" + hashlib.sha256(normalize(text).encode("utf-8")).hexdigest()


def _italian_date(iso: str) -> str:
    year, month, day = iso.split("-")
    return f"{day}/{month}/{year}"


def _readable_at(
    versions: list[Version], day: str, source: TextSource, lang: str
) -> tuple[Version, list[ArticleText]] | None:
    """The newest version in force on ``day`` whose text CELLAR gives.

    A consolidated text without an XHTML manifestation falls back to the one
    before it, down to the act as adopted.
    """
    candidates = [v for v in versions if v.as_of is None or v.as_of <= day]
    for version in reversed(candidates):
        try:
            return version, source.articles(version, lang)
        except TextUnavailableError:
            continue
    return None


def numbering(article: ArticleText) -> Numbering:
    """The numbered paragraphs (or points) of an official text, as the verifier reads them."""
    return read_numbering(article.text, annex=article.key.startswith("annex:"))


def paragraph_text(text: str, number: str) -> str | None:
    """Numbered paragraph ``number`` of an article ("1-bis" too), up to the next one.

    None when the article does not number it, or when its numbers cannot be
    checked (citation_verifier.read_numbering): a paragraph read there may run on
    into the next one.
    """
    read = read_numbering(text)
    return _part_text(text, read, number) if read.problem is None else None


def _part_text(text: str, read: Numbering, number: str) -> str | None:
    """The part numbered ``number`` as ``read`` reads it, up to the next one read."""
    for i, (label, start) in enumerate(read.parts):
        if same_part(label, number):
            end = read.parts[i + 1][1] if i + 1 < len(read.parts) else len(text)
            return text[start:end].strip()
    return None


def _paragraph_change(old: ArticleText, new: ArticleText, number: str) -> str:
    """Whether paragraph ``number`` reads the same in two texts of an article.

    "same", "changed", or why it cannot be told (read_numbering). Where a number
    without the full stop may open a paragraph ("undotted"), the paragraph read
    runs on to the next number read, past it: the same text there in both holds
    the same paragraph. A text without numbered paragraphs did not have it.
    """
    then, now = numbering(old), numbering(new)
    a, b = _part_text(old.text, then, number), _part_text(new.text, now, number)
    same = a is not None and b is not None and normalize(a) == normalize(b)
    problem = then.problem or now.problem
    if problem is None or problem == "unnumbered":
        return "same" if same and problem is None else "changed"
    if same and all((r.problem or "undotted").startswith("undotted") for r in (then, now)):
        return "same"
    return problem


# Why the numbers of an official text cannot be checked (read_numbering), as a
# message says it.
_NUMBERING_PROBLEMS = {
    "unnumbered": "l'articolo non numera i paragrafi",
    "quoted": "l'articolo riporta il testo di un altro atto, con i suoi paragrafi",
    "amending": "l'articolo modifica un altro atto e ne riporta i paragrafi",
    "colon": (
        "i paragrafi numerati dell'articolo possono essere le voci di un elenco o i "
        "paragrafi di un altro atto che modifica"
    ),
    "before": "la citazione è prima del primo paragrafo numerato",
    "points": "l'articolo numera i punti di un elenco, non i paragrafi",
}
# Numbered lines that may not be the article's paragraphs: the items of a list, the
# paragraphs of an act it amends. No paragraph cited can be told there.
_NOT_ITS_PARAGRAPHS = frozenset({"quoted", "amending", "colon"})


def _listed(read: Numbering, number: str) -> bool:
    """Whether ``number`` is one of the points of the list of an article ("points")."""
    return any(same_part(number, point) for point in read.listed)


def _numbering_problem(problem: str | None) -> str:
    kind, _, number = (problem or "").partition(" ")
    if kind == "undotted":
        return f"il testo ufficiale scrive il numero {number} senza il punto"
    if kind == "twice":
        return f"il testo ufficiale ha due parti col numero {number}"
    return _NUMBERING_PROBLEMS.get(kind, "i numeri dei paragrafi del testo non si leggono")


def _day_before(iso: str) -> str:
    return (date.fromisoformat(iso) - timedelta(days=1)).isoformat()


def _specific_enough(quote: str) -> bool:
    text = normalize(quote)
    return len(text) >= MIN_QUOTE_CHARS and len(text.split()) >= MIN_QUOTE_WORDS


# Searches of a quote in a whole version of an act that one check may make. A
# quote is first looked for in the provision it cites, a few milliseconds; only
# a quote that is not there is looked for in the rest of the act and in its
# earlier versions, and each of those searches reads the whole act again (a
# tenth of a second, more when the quote shares many words with the act). The
# budget keeps a document with thousands of such quotes from holding a worker
# for an hour: a quote past it is reported as not found in the cited provision,
# with the parts of the act that were not searched.
WIDE_SEARCHES = 60


@dataclass
class _Searches:
    """What a check asks once: the searches in whole versions of acts, and how many are
    left, and whether each act is still in force."""

    left: int = field(default_factory=lambda: WIDE_SEARCHES)
    done: dict[tuple[str, ...], VerificationResult] = field(default_factory=dict)
    validity: dict[str, Validity] = field(default_factory=dict)

    def run(
        self,
        quote: str,
        provision: Provision,
        act: Act,
        version: Version,
        articles: list[ArticleText],
        lang: str,
    ) -> VerificationResult | None:
        """The verifier on a whole version; None when the check has no searches left."""
        # One version is read in two parts, its recitals and its articles.
        part = "recitals" if articles and _is_recital(articles[-1].key) else "articles"
        key = (quote, provision.label, act.key, version.celex, lang, part)
        if key not in self.done:
            if self.left <= 0:
                return None
            self.left -= 1
            self.done[key] = _verify(quote, provision, act, version, articles)
        return self.done[key]


def _unsearched(what: str) -> str:
    return (
        f"{what}: il documento ha più di {WIDE_SEARCHES} ricerche da fare fuori dalle "
        "disposizioni citate. Per un controllo completo, dividilo in parti."
    )


def _verify(
    quote: str, provision: Provision, act: Act, version: Version, articles: list[ArticleText]
) -> VerificationResult:
    # Whole articles, as the official text gives them: without the chunker's
    # ``part``, ``paragraph`` and ``title``, the verifier reads each one as whole
    # (citation_verifier._whole_article), one that amends another act too.
    chunks: list[dict[str, Any]] = [
        {
            "text": a.text,
            "celex": act.key,
            "source_celex": version.celex,
            "article": a.label,
            "framework": act.key,
        }
        for a in articles
    ]
    return verify_citation(
        {"framework": act.key, "reference": provision.label, "quote_snippet": quote}, chunks
    )


def _capitalized(label: str) -> str:
    return label[:1].upper() + label[1:]


def _inferred_note(ref: Reference, act: Act) -> str:
    """ "Atto dedotto dal contesto: ...", with the act that amends it when that led there."""
    by = f", come modificato da {ref.amended_by.label}" if ref.amended_by else ""
    return f"Atto dedotto dal contesto: {act.label}{by}."


def _paragraphs_it_has(paragraphs: tuple[str, ...], points: bool = False) -> str:
    """ "ha i paragrafi da 1 a 6", or the ones it has when some are missing: "1-4 e 6".

    ``points``: the parts are points (of an annex, definitions): "ha i punti da 1 a 68".
    """
    one, many = ("punto", "punti") if points else ("paragrafo", "paragrafi")
    if not paragraphs:
        return f"non ha {many} numerati"
    numbers = sorted({int(p) for p in paragraphs if p.isdigit()})
    runs: list[list[int]] = []
    for n in numbers:
        if runs and n == runs[-1][-1] + 1:
            runs[-1].append(n)
        else:
            runs.append([n])
    parts = [f"{r[0]}-{r[-1]}" if len(r) > 1 else str(r[0]) for r in runs]
    parts += [paragraph_label(p) for p in dict.fromkeys(paragraphs) if not p.isdigit()]
    if len(parts) == 1:
        if len(runs) == 1 and len(runs[0]) > 1:
            return f"ha i {many} da {runs[0][0]} a {runs[0][-1]}"
        return f"ha solo il {one} {parts[0]}"
    return f"ha i {many} {', '.join(parts[:-1])} e {parts[-1]}"


def _is_recital(key: str) -> bool:
    return key.startswith("recital:")


def _with_recitals(
    articles: list[ArticleText], versions: list[Version], source: TextSource, lang: str
) -> tuple[list[ArticleText], Version | None]:
    """``articles`` with the recitals of the act as adopted, when they have none.

    A consolidated text on EUR-Lex leaves the recitals out: later acts do not amend
    them, and those of the act as adopted stay the act's recitals. Without them
    "considerando 47 del GDPR" was reported as missing from the text in force. The
    version the recitals were read in comes second; None when nothing was added.
    """
    if any(_is_recital(a.key) for a in articles):
        return articles, None
    for version in versions:
        if version.as_of is not None and not version.initial:
            continue
        try:
            recitals = [a for a in source.articles(version, lang) if _is_recital(a.key)]
        except TextUnavailableError:
            continue
        if recitals:
            return [*recitals, *articles], version
    return articles, None


def _not_read(
    in_force: list[ArticleText], source: TextSource, version: Version, lang: str, key: str
) -> str | None:
    """Why an article that is not in ``in_force`` cannot be called missing; None when it can.

    The official text has its title and the reader did not take it, or the reader found no
    article at all: until 28 December 2026 an article of the VAT directive, of REACH or of the
    customs code was "Non esiste", because their texts open with a table of contents.
    """
    ask = getattr(source, "not_read", None)
    if ask is not None and any(same_article(key, k) for k in ask(version, lang)):
        return f"Il {version.label} ha questo titolo, ma il controllo non ne legge il testo"
    if key.startswith("art:") and not any(a.key.startswith("art:") for a in in_force):
        return f"Il controllo non trova articoli nel {version.label}"
    return None


def _check_provision(
    ref: Reference,
    provision: Provision,
    act: Act,
    versions: list[Version],
    in_force: list[ArticleText],
    source: TextSource,
    lang: str,
    document_date: str | None,
    recitals_in: Version | None = None,
) -> Finding:
    current = versions[-1]
    finding = Finding(ref, provision, act, VALID, lang=lang, version=current)
    name = _capitalized(Provision(provision.key).label)
    article = find_article(in_force, provision.key)
    if article is not None and recitals_in is not None and _is_recital(provision.key):
        # Read in the act as adopted: that is the text its link opens.
        finding.article, finding.version = article, recitals_in
        finding.messages.append(
            f"{name} esiste nel {recitals_in.label}: i testi consolidati non riportano i "
            "considerando."
        )
        return finding
    if article is None and recitals_in is not None and _is_recital(provision.key):
        # Looked for where the recitals are: the act as adopted.
        finding.status, finding.version = MISSING, recitals_in
        finding.messages.append(
            f"{name} non esiste nel {recitals_in.label} ({act.label}): i testi consolidati "
            "non riportano i considerando."
        )
        return finding
    if article is None and _is_recital(provision.key) and current.as_of is not None:
        if not any(_is_recital(a.key) for a in in_force):
            # No text with the recitals could be read: nothing says this one is missing.
            finding.status = UNAVAILABLE
            finding.messages.append(
                f"Il {current.label} non riporta i considerando, e il testo originale di "
                f"{act.label} non è leggibile su CELLAR: da controllare su EUR-Lex."
            )
            return finding
    if article is None and (not_read := _not_read(in_force, source, current, lang, provision.key)):
        finding.status = UNAVAILABLE
        finding.messages.append(f"{not_read}: {name} è da controllare su EUR-Lex.")
        return finding
    if article is None:
        finding.status = MISSING
        for version in reversed(versions[:-1]):
            try:
                earlier = find_article(source.articles(version, lang), provision.key)
            except TextUnavailableError:
                continue
            if earlier is not None:
                finding.before, finding.before_version = earlier.text, version
                finding.messages.append(
                    f"{name} non c'è nel {current.label}; c'era nel {version.label}: "
                    "è stato abrogato o rinumerato."
                )
                break
        else:
            finding.messages.append(f"{name} non esiste nel {current.label} ({act.label}).")
        return finding

    finding.article = article
    if provision.point and provision.key.startswith("annex:"):
        _check_annex_point(finding, provision, article.text, f"nel {current.label}")
        return finding
    read = numbering(article)
    has = tuple(dict.fromkeys(label for label, _ in read.parts))
    missing = [p for p in provision.paragraphs if not any(same_part(p, q) for q in has)]
    if not has:
        # An article without numbered paragraphs is its own paragraph 1.
        missing = [p for p in missing if p != "1"]
    # Numbers read where the text may number its paragraphs in a way the check does
    # not see ("4" without the full stop): a paragraph not read may be there. Where
    # the numbered lines may not be paragraphs at all, no paragraph cited is sure.
    # An article that numbers only the points of a list ("2)", "(2)": "points")
    # is one paragraph: "par. 2" may stand for its point 2, or for nothing; a
    # number that is neither 1 nor one of its points is not there either way.
    problem = read.problem
    unsure: list[str] = []
    beyond: list[str] = []  # counted by whoever cites them, and more than the text has
    if missing and provision.commi and not has and problem in (None, "unnumbered"):
        # "art. 113, terzo comma, del regolamento (UE) 2024/1689": where the paragraphs have
        # no number, whoever cites one counts them.
        whole, lines = _unnumbered_paragraphs(article.text)
        counted = [p for p in missing if p.isdigit() and int(p) <= lines]
        missing = [p for p in missing if p not in counted]
        beyond = [p for p in counted if int(p) > whole]
        if beyond:
            finding.status = _worse(finding.status, PARAGRAPH_UNCHECKED)
            finding.messages.append(
                f"L'{Provision(provision.key).label} non ha commi numerati e il controllo ne conta "
                f"{whole}: controlla il numero a mano sul testo ufficiale."
            )
    elif problem == "points":
        unsure = [p for p in missing if _listed(read, p)]
        missing = [p for p in missing if not _listed(read, p)]
    elif problem in _NOT_ITS_PARAGRAPHS:
        unsure, missing = list(provision.paragraphs), []
    elif problem not in (None, "unnumbered"):
        unsure, missing = missing, []
    if missing:
        finding.status = MISSING
        one = len(missing) == 1
        if read.points:
            word = "Il punto" if one else "I punti"
        else:
            word = "Il paragrafo" if one else "I paragrafi"
        verb = "non esiste" if one else "non esistono"
        it_has = _paragraphs_it_has(has, read.points)
        if problem == "points":
            it_has += f", e il suo elenco {_paragraphs_it_has(read.listed, points=True)}"
        finding.messages.append(
            f"{word} {', '.join(paragraph_label(p) for p in missing)} {verb} nel "
            f"{current.label}: l'{Provision(provision.key).label} {it_has}."
        )
    if unsure:
        finding.status = _worse(finding.status, PARAGRAPH_UNCHECKED)
        labels = ", ".join(paragraph_label(p) for p in unsure)
        word = "del paragrafo" if len(unsure) == 1 else "dei paragrafi"
        finding.messages.append(
            f"L'esistenza {word} {labels} non si può controllare nel {current.label}: "
            f"{_numbering_problem(problem)}. Controlla il numero a mano sul testo "
            "ufficiale."
        )
    if not missing and not unsure:
        parts = [_part_text(article.text, read, p) for p in provision.paragraphs]
        cited = "\n".join(part for part in parts if part) or article.text
        # Of a paragraph the text may not have, only the article is said to be there.
        there = tuple(p for p in provision.paragraphs if p not in beyond)
        said = replace(provision, paragraphs=there)
        _check_letters(finding, said, cited, f"nel {current.label}")
        # Definitions are the points of the whole article, whatever paragraph is cited.
        _check_point(
            finding, provision, article.text if read.points else cited, f"nel {current.label}"
        )

    if document_date and not missing:
        _compare_with_date(finding, provision, article, versions, source, lang, document_date)
    return finding


def _check_annex_point(finding: Finding, provision: Provision, text: str, where: str) -> None:
    """Say whether an annex has the point cited ("allegato III, punto 9"), and its letters.

    A point is said to be missing only where the annex numbers its points 1, 2, 3 to the
    end, once: an annex in parts, each with a point 1, is to be looked at by hand.
    """
    label = Provision(provision.key).label
    starts = list(re.finditer(r"(?m)^\s*\(?(\d{1,2})[.)](?=\s|$)", text))
    numbers = [str(int(m.group(1))) for m in starts]
    if provision.point in numbers:
        if numbers.count(provision.point) == 1:
            i = numbers.index(provision.point)
            end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
            _check_letters(finding, provision, text[starts[i].start() : end], where)
        else:
            _check_letters(finding, replace(provision, letters=()), text, where)
    elif len(numbers) > 1 and numbers == [str(n) for n in range(1, len(numbers) + 1)]:
        finding.status = MISSING
        finding.messages.append(
            f"Il punto {provision.point} non esiste {where}: l'{label} ha i punti da 1 a "
            f"{numbers[-1]}."
        )
    else:
        finding.status = _worse(finding.status, PARAGRAPH_UNCHECKED)
        finding.messages.append(
            f"Il punto {provision.point} non si può controllare {where}: guarda l'{label} a mano "
            "sul testo ufficiale."
        )


def _unnumbered_paragraphs(text: str) -> tuple[int, int]:
    """How many paragraphs an article has that numbers none, and how many lines in all.

    The items of a list are lines of its paragraph; the title of the article is neither.
    """
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    if lines and re.match(r"(?:articolo|article)\s+\d", lines[0], re.IGNORECASE):
        lines = lines[1:]
        if len(lines) > 1 and not re.search(r"[.:;]$", lines[0]):
            lines = lines[1:]  # its heading
    items = sum(1 for x in lines if re.match(r"\(?(?:[a-z]{1,4}|\d{1,2})[).]\s|[-–—•]", x))
    return len(lines) - items, len(lines)


def _check_letters(finding: Finding, provision: Provision, text: str, where: str) -> None:
    """Say that the provision is there, and whether the letters cited are in ``text``.

    ``text`` is the part cited (its paragraphs, or the whole article); ``where`` names
    the official text read: "nel testo consolidato al 27/07/2026".
    """
    read = letters.official(text)
    found = [x for x in provision.letters if read.has(x)]
    missing = [x for x in provision.letters if read.has(x) is False]
    unsure = [x for x in provision.letters if read.has(x) is None]
    gone = {x: note for x in found if (note := read.repeal_note(x))}
    held = ", ".join(letters.label(x) for x in found if x not in gone)
    what = provision.label + (f", lett. {held}" if held else "")
    finding.messages.append(f"{_capitalized(what)} esiste {where}.")
    if missing:
        finding.status = _worse(finding.status, MISSING)
        one = len(missing) == 1
        finding.messages.append(
            f"{_the_letters(missing)} {'non esiste' if one else 'non esistono'} {where}: "
            f"l'{provision.label} {read.it_has(missing)}."
        )
    for letter, note in gone.items():
        finding.status = _worse(finding.status, MISSING)
        finding.messages.append(
            f"{_the_letters([letter])} dell'{provision.label} risulta abrogata. Normattiva "
            f"riporta: «{note}»."
        )
    if unsure:
        finding.status = _worse(finding.status, LETTER_UNCHECKED)
        verb = "non si può controllare" if len(unsure) == 1 else "non si possono controllare"
        finding.messages.append(
            f"{_the_letters(unsure)} {verb} {where}: guarda l'elenco a mano sul testo ufficiale."
        )


# A numbered point of a list, at the start of its line: "27) ...", "(27) ...", "1° ..." of
# the codes, "2-bis) ...", "11-bis. ...", "(14a) ..." of an act of the Union.
_NUMBERED_POINT_RE = re.compile(
    rf"(?m)^[ \t]*\(?(\d{{1,3}})(?:[ \t]?[)°]|[ \t-]?((?i:{LATIN}))[ \t]?[).]|([a-z])[ \t]?\))"
    r"(?=\s|$)"
)
# The points of an inner list with roman numbers: "ii) ...", "(ii) ...".
_ROMAN_POINT_RE = re.compile(r"(?m)^[ \t]*\(?([ivx]{1,5})\)(?=\s|$)")
_ROMAN = "i ii iii iv v vi vii viii ix x xi xii xiii xiv xv xvi xvii xviii xix xx".split()
# What Normattiva writes in the place of a repealed point.
_POINT_REPEALED_RE = re.compile(r"\s*NUMERO\s+(?:ABROGAT|SOPPRESS)O\b")


def _check_point(finding: Finding, provision: Provision, text: str, where: str) -> None:
    """Whether the numbered point cited ("punto 27", "n. 2-bis)") is in ``text``.

    Said to be missing only where the text numbers its points 1, 2, 3 to the end, once, and
    the number is past the last one. Where it cannot be told, the outcome says so.
    """
    if not provision.point:
        return
    label = Provision(provision.key).label
    named = f"punto {paragraph_label(provision.point)}"
    # The points under the letter cited, where it can be found: "lett. a), n. 3)".
    under = letters.official(text).part(provision.letters[0]) if len(provision.letters) == 1 else ""
    if under:
        text, label = under, f"{provision.label}, lett. {letters.label(provision.letters[0])}"
    if provision.point in _ROMAN:
        _check_roman_point(finding, provision.point, text if under else "", label, where)
        return
    points = [
        (m.group(1).lstrip("0") + (m.group(2) or m.group(3) or "").lower(), m.end())
        for m in _NUMBERED_POINT_RE.finditer(text)
    ]
    plain = [int(number) for number, _ in points if number.isdigit()]
    ends = [end for number, end in points if same_part(number, provision.point)]
    in_order = len(plain) > 1 and plain == list(range(1, len(plain) + 1))
    if len(ends) == 1 and _POINT_REPEALED_RE.match(text, ends[0]):
        finding.status = _worse(finding.status, MISSING)
        finding.messages.append(f"Il {named} dell'{label} risulta abrogato {where}.")
    elif len(ends) == 1:
        finding.messages.append(f"Il {named} è nell'elenco dell'{label}.")
    elif not ends and in_order and provision.point.isdigit() and int(provision.point) > plain[-1]:
        finding.status = _worse(finding.status, MISSING)
        finding.messages.append(
            f"Il {named} non esiste {where}: l'elenco dell'{label} arriva al punto "
            f"{paragraph_label(points[-1][0])}."
        )
    else:
        finding.notes.append(f"{named} non controllato")
        finding.messages.append(
            f"Il {named} non è stato controllato: guarda l'elenco a mano sul testo ufficiale."
        )


def _check_roman_point(finding: Finding, point: str, text: str, label: str, where: str) -> None:
    """Whether the inner list of a letter has the point cited: "lett. h), punto iii)".

    ``text`` is the text of that letter, empty when it was not found. Missing only where
    the list goes i, ii, iii to its end and stops before it.
    """
    points = _ROMAN_POINT_RE.findall(text)
    if point in points:
        finding.messages.append(f"Il punto {point} è nell'elenco dell'{label}.")
    elif len(points) > 1 and points == _ROMAN[: len(points)]:
        finding.status = _worse(finding.status, MISSING)
        finding.messages.append(
            f"Il punto {point} non esiste {where}: l'elenco dell'{label} arriva al punto {points[-1]}."
        )
    else:
        finding.notes.append(f"punto {point} non controllato")
        finding.messages.append(
            f"Il punto {point} non è stato controllato: guarda l'elenco a mano sul testo ufficiale."
        )


def _the_letters(cited: Sequence[str]) -> str:
    word = "La lettera" if len(cited) == 1 else "Le lettere"
    return f"{word} {', '.join(letters.label(x) for x in cited)}"


def _compare_with_date(
    finding: Finding,
    provision: Provision,
    article: ArticleText,
    versions: list[Version],
    source: TextSource,
    lang: str,
    document_date: str,
) -> None:
    """Say whether the cited provision changed between the document's date and today."""
    current = versions[-1]
    name = _capitalized(Provision(provision.key).label)
    day = _italian_date(document_date)
    readable = _readable_at(versions, document_date, source, lang)
    if readable is None:
        finding.messages.append("Testo alla data del documento non disponibile.")
        return
    then, articles = readable
    if then.celex == current.celex:
        return
    old = find_article(articles, provision.key)
    if old is None:
        finding.messages.append(
            f"Alla data del documento ({day}) {name} non c'era ancora: è stato inserito dopo."
        )
        return
    if normalize(old.text) == normalize(article.text):
        return
    # The paragraphs cited, one by one where the article numbers its paragraphs,
    # or the points of a list that "par. 2" may stand for; an article without
    # numbered lines is compared whole.
    read = numbering(article)
    cited = [p for p in provision.paragraphs if read.parts or read.problem == "points"]
    changes = [_paragraph_change(old, article, p) for p in cited]
    if cited and all(c == "same" for c in changes):
        finding.messages.append(
            f"{name} è cambiato dopo la data del documento ({day}), ma non nella parte citata."
        )
        return
    finding.status = _worse(finding.status, CHANGED)
    finding.before, finding.before_version = old.text, then
    unknown = next((c for c in changes if c not in ("same", "changed")), None)
    if unknown is not None and "changed" not in changes:
        finding.messages.append(
            f"{name} è cambiato dopo la data del documento ({day}): il documento si basa "
            f"sul {then.label}, oggi vale il {current.label}. Non si può controllare se è "
            f"cambiata la parte citata: {_numbering_problem(unknown)}."
        )
        return
    finding.messages.append(
        f"{_capitalized(provision.label)} è cambiato dopo la data del documento ({day}): il "
        f"documento si basa sul {then.label}, oggi vale il {current.label}."
    )


# The languages of the official texts, and how a message names them.
_LANGUAGE_NAMES = {"IT": "italiano", "EN": "inglese"}
_OTHER_LANGUAGE = {"IT": "EN", "EN": "IT"}


def _language_name(language: str, document: str) -> str | None:
    """How a message names the language of a text: nothing when it is the document's."""
    return None if language == document else _LANGUAGE_NAMES.get(language, language)


@dataclass
class _Placement:
    """Where a quote is in the texts of an act in one language."""

    # "verified" (in a provision cited), "elsewhere" (in another one), "outdated"
    # (only in an earlier version), "altered" (almost: a few words differ),
    # "unsearched" (the check had no searches left), "absent" (nowhere).
    kind: str
    result: VerificationResult | None = None
    finding: Finding | None = None  # verified: the finding of the provision that has it
    text: str = ""  # verified: that provision, in the language of the quote
    version: Version | None = None  # outdated: the version that has it
    then: ArticleText | None = None  # outdated: the provision in that version
    now: ArticleText | None = None  # outdated: the provision in force
    until: str | None = None  # outdated: the last day of that version
    where: str = ""  # unsearched: what the quote is not in
    unsearched: str = ""  # unsearched: what was not read


def _place(
    quote: str,
    findings: list[Finding],
    act: Act,
    versions: list[Version],
    in_force: list[ArticleText],
    source: TextSource,
    lang: str,
    searches: _Searches,
) -> _Placement:
    """Where ``quote`` is in the texts of ``act`` in ``lang``: the cited provisions first."""
    current = versions[-1]
    first = findings[0]
    # In the provisions cited first: the verifier reads one article, not the act.
    near_cited: VerificationResult | None = None
    for f in findings:
        if f.provision is None:
            continue
        cited = [a for a in in_force if same_article(a.key, f.provision.key)]
        if not cited:
            continue
        r = _verify(quote, f.provision, act, current, cited)
        if r.verified:
            return _Placement("verified", r, finding=f, text="\n".join(a.text for a in cited))
        if r.differences and near_cited is None:
            near_cited = r
    provision = first.provision or Provision("art:0")
    result = searches.run(quote, provision, act, current, in_force, lang)
    if result is None:
        return _Placement(
            "unsearched",
            near_cited,
            where="La citazione non è nella disposizione citata",
            unsearched="Il resto dell'atto e le versioni precedenti non sono stati cercati",
        )
    if result.verified:
        return _Placement("elsewhere", result)
    # Close to the text in force but with different words: kept for the end,
    # an earlier version may have the quote word for word.
    near = near_cited or (result if result.differences else None)
    # The words of a recital next to an article ("l'art. 6 del GDPR: «...»"): the
    # consolidated text has no recitals, and found in the act as adopted they would
    # look like an older wording of the article.
    with_recitals = any(_is_recital(a.key) for a in in_force)
    if not with_recitals:
        recitals, read_in = _with_recitals([], versions, source, lang)
        if read_in is not None:
            in_recitals = searches.run(quote, provision, act, read_in, recitals, lang)
            if in_recitals is not None and in_recitals.verified:
                return _Placement("elsewhere", in_recitals)
    # The quote stopped matching at the oldest newer version that lacks it.
    newer_without = current
    for version in reversed(versions[:-1]):
        try:
            articles = source.articles(version, lang)
        except TextUnavailableError:
            continue
        if not with_recitals:
            articles = [a for a in articles if not _is_recital(a.key)]
        old = searches.run(quote, provision, act, version, articles, lang)
        if old is None:
            return _Placement(
                "unsearched",
                near,
                where="La citazione non è nel testo vigente",
                unsearched="Le versioni precedenti non sono state cercate",
            )
        if not old.verified:
            newer_without = version
            continue
        key = parse_article(old.article) or provision.key
        return _Placement(
            "outdated",
            old,
            version=version,
            then=find_article(articles, key),
            now=find_article(in_force, key),
            until=_day_before(newer_without.as_of) if newer_without.as_of else None,
        )
    return _Placement("altered", near) if near is not None else _Placement("absent")


_NEGATION = r"(?:non|né|mai|not|nor|never|cannot)"
# A negation, and at most two words between it and the quote: "non [possono essere] trattati".
_NEGATION_BEFORE_RE = re.compile(rf"\b{_NEGATION}(?:\s+[^\W\d_]+){{0,2}}\s*$", re.IGNORECASE)
# The document says it in its own words before the quote.
_DENIES_RE = re.compile(
    rf"\b(?:{_NEGATION}|no|senza|without|nessun\w*|viet\w+|divieto|proibi\w+|esclu\w+|prohibit\w*"
    r"|exclud\w+|oppo(?:rsi|ne|ngono|sizione)|rifiut\w+|oppose|object|refus\w+)\b",
    re.IGNORECASE,
)
# Words between two commas say nothing of the quote: "prevede, senza eccezioni, che «...»".
_ASIDE_RE = re.compile(r",[^,«»“”\"]{1,80},")
# Where another clause of the sentence begins: "non si applica alle PMI, e l'art. 34 prevede".
_CLAUSE_RE = re.compile(
    r"[.;:]\s|\b(?:e|ed|ma|però|mentre|and|but|while|whereas)\b(?=[^.;:]*\b(?:dispon|preved|stabil"
    r"|recit|sanc|afferm|dic|impon|richied|chied|states?|provides?|requires?|says?|reads?))",
    re.IGNORECASE,
)
# The words that turn an obligation round, right before its words: "il titolare non «notifica
# ...»", "non deve «notificare ...»". Not a fact: "la società non ha adottato «misure ...»", "i
# dati non erano «adeguati ...»", "the company did not notify "without undue delay ..."".
_TURNS_ROUND_RE = re.compile(
    rf"(?<!\bwas )(?<!\bwere )(?<!\bis )(?<!\bare )(?<!\bhas )(?<!\bhave )(?<!\bhad )(?<!\bdid )"
    rf"\b({_NEGATION})\s+(?:(?:deve|devono|dovrà|dovranno|può|possono|è\s+tenut[oa]\s+a|sono\s+tenut[ie]\s+a"
    r"|shall|must|may|can|should|need|needs\s+to|has\s+to|have\s+to|be)\s+)?$",
    re.IGNORECASE,
)
# Who says that the law was broken says "non" and quotes it right: "in violazione dell'art.
# 33". Not the breach the law speaks of ("notifica la violazione dei dati").
_BREACH_RE = re.compile(
    r"\b(?:in\s+violazione\s+d|violazione\s+dell['’]\s*art|viola(?:to|ta|ti|te|no|ndo|va|vano)?\s+(?:l['’]|gli?\s|il\s|le\s|la\s)"
    r"|contrariamente|in\s+contrasto|inadempi\w+|contesta\w*|sanziona\w*"
    r"|(?:in\s+)?(?:breach|violation|infringement)\s+of\s+(?:article|the\s+(?:gdpr|regulation|directive|act|law))"
    r"|breache[sd]\s+article|infringe[sd]?\s|contrary\s+to)",
    re.IGNORECASE,
)
_PROHIBITED_RE = re.compile(
    r"\b(?:viet\w+|divieto|proibi\w+|prohibit\w*|forbid\w*)\b", re.IGNORECASE
)
# The document's own "non" that denies nothing: "se il titolare non «...»", "chi non «...»",
# "il titolare che non «...»", "non solo «...»".
_NO_DENIAL_RE = re.compile(
    r"\b(?:se|qualora|quando|ove|laddove|chi|chiunque|if|when|where|unless|whoever)\b[^,.;:]*$"
    r"|\b(?:che|who|which|that)\s+(?:(?:does|do|did|has|have|is|are)\s+)?(?:non|not)\b[^,.;:]*$"
    r"|\b(?:non|not)\s+(?:solo|soltanto|solamente|only|just|merely)\s*$",
    re.IGNORECASE,
)


def _denied(lead: str) -> bool:
    """Whether the words before a quote deny it, in the clause that introduces it."""
    clause = _CLAUSE_RE.split(_ASIDE_RE.sub(" ", lead))[-1]
    return bool(_DENIES_RE.search(clause))


def _note_cut_negation(finding: Finding, quote: str, official: str) -> None:
    """A quote that leaves out a "non" of the ``official`` text, right before it or under its
    "[...]", or that follows a "non" of the document that the official text does not have:
    word for word, and the opposite of what the provision says."""
    words = finding.official_quote
    if not words or finding.status.group != "a_posto":
        return
    text, end, cut = " ".join(official.split()), 0, None
    lead = finding.reference.leads.get(quote, "")
    denied = _denied(lead)
    negated = False  # the official text has a negation right before the quote
    for n, part in enumerate(" ".join(words.split()).split(" [...] ")):
        at = text.find(part, end)
        if at < 0:
            return
        left = text[end:at] if n else text[max(0, at - 120) : at]
        before = re.split(r"[.;]\s", left)[-1]
        cut = _NEGATION_BEFORE_RE.search(re.split(r":\s", before)[-1])
        # "È vietato «trattare dati ...»": who says "non si può" says the same.
        negated = negated or (not n and bool(cut or _PROHIBITED_RE.search(before)))
        if cut is not None and (n or not denied):
            break
        cut, end = None, at + len(part)
    if cut is not None:
        finding.status = NEGATION
        finding.messages.append(
            f"Nel testo ufficiale, prima delle parole citate c'è «{cut.group().strip()}»: controlla "
            "che il documento non dica il contrario."
        )
        return
    added = _TURNS_ROUND_RE.search(f"{lead} ")
    breach = _BREACH_RE.search(finding.reference.context.replace(quote, " "))
    if added is not None and not negated and not breach and not _NO_DENIAL_RE.search(lead):
        finding.status = NEGATION_ADDED
        finding.messages.append(
            f"Nel documento, prima delle parole citate c'è «{added.group().strip()}», che nel testo "
            "ufficiale non c'è: controlla che il documento non dica il contrario."
        )


def _apply(
    placement: _Placement,
    first: Finding,
    quote: str,
    provision: Provision,
    name: str | None,
) -> None:
    """Write where a quote is on the findings; ``name`` is its language when not the document's."""
    in_name = f" in {name}" if name else ""
    result = placement.result
    if placement.kind == "verified" and result is not None and placement.finding is not None:
        found = placement.finding
        # A provision without numbered paragraphs (no numbered line, or only the
        # points of a letter) is its own paragraph 1, as in _check_provision. The
        # verifier says so for the whole articles the check gives it (_verify), one
        # that amends another act too; in the corpus it does not say so for an
        # amending article, which the chunker may cut at the articles it quotes,
        # nor for an annex: it cannot tell a whole one there.
        read = numbering(found.article) if found.article is not None else None
        cited = found.provision.paragraphs if found.provision is not None else ()
        if read is not None and read.problem == "points":
            # In an article of one paragraph and a list, a number that is neither
            # 1 nor one of its points is not there (the existence check says so):
            # only the others may hold the quote.
            cited = tuple(p for p in cited if p == "1" or _listed(read, p))
        if cited and not result.paragraph and result.numbering_problem != "unnumbered":
            _mark_unchecked(found, result, name, cited)
        else:
            other = _other_paragraph(found.provision, result.paragraph)
            if read is not None and read.problem == "unnumbered":
                # An article without numbered paragraphs: the existence check says
                # which paragraph cited it does not have, not "in par. 1".
                other = None
            _mark_verified(found, result, other, name, points=read is not None and read.points)
            _note_cut_negation(found, quote, placement.text)
    elif placement.kind == "elsewhere" and result is not None:
        first.status = _worse(first.status, ELSEWHERE)
        first.official_quote = result.official_quote
        key = parse_article(result.article) if result.article else None
        if key and _is_recital(key):
            first.messages.append(
                f"La citazione è nel {Provision(key).label} dell'atto{in_name}, non nella "
                "disposizione citata."
            )
        else:
            where = result.article or "un'altra parte dell'atto"
            first.messages.append(
                f"La citazione è nel testo vigente{in_name}, ma in {where}, non nella "
                "disposizione citata."
            )
    elif placement.kind == "outdated" and placement.version is not None:
        first.status = _worse(first.status, OUTDATED)
        if name is None:
            # Then and now side by side, in the document's language. For a quote in
            # the other language only the version that has it is said: its
            # provision and the one in force read here are in two languages.
            then, now = placement.then, placement.now
            first.before, first.before_version = (then.text if then else None), placement.version
            if first.article is None and now is not None:
                first.article = now
        until = placement.until
        period = f", in vigore fino al {_italian_date(until)}" if until else ""
        first.messages.append(
            f"La citazione corrisponde al {placement.version.label}{in_name}{period}, non al "
            "testo vigente: la disposizione è cambiata."
        )
    elif placement.kind == "altered" and result is not None:
        _mark_altered(first, quote, result, provision, name)
    elif placement.kind == "unsearched":
        where = f"{placement.where}, nel testo in {name}" if name else placement.where
        _not_placed(first, quote, result, provision, f"{where}.", placement.unsearched, name)


_NOT_JUDGED = "tra virgolette non giudicato"


def _set_aside(finding: Finding, quote: str) -> None:
    """A quote that is not in the text, and that the document does not give as its words: it
    is listed apart, with the reason, and is no mistake. The outcome says so."""
    ref = finding.reference
    ref.set_aside[quote] = ref.own_words[quote]
    ref.quotes.remove(quote)
    short = quote if len(quote) <= 80 else quote[:80].rsplit(" ", 1)[0] + " [...]"
    finding.messages.append(f"«{short}» {ref.own_words[quote]}: non è stato giudicato.")
    aside = len(ref.set_aside)
    finding.notes = [n for n in finding.notes if not n.endswith(_NOT_JUDGED)]
    finding.notes.append(f"{aside} pass{'o' if aside == 1 else 'i'} {_NOT_JUDGED}")


def _check_quotes(
    ref: Reference,
    findings: list[Finding],
    act: Act,
    versions: list[Version],
    in_force: list[ArticleText],
    source: TextSource,
    lang: str,
    searches: _Searches | None = None,
) -> None:
    """Each quote in the texts of its own language, then in those of the other one.

    A quote is in the language its short words say (``quote_language``), or in
    the document's when they do not tell. A quote that is nowhere in the texts
    of that language is looked for in the other language's before it is called
    not found, and the other language's text is read only then.
    """
    searches = searches if searches is not None else _Searches()
    current = versions[-1]
    first = findings[0]
    provision = first.provision or Provision("art:0")
    for quote in list(ref.quotes):
        if not _specific_enough(quote):
            first.messages.append("Citazione troppo breve per una verifica parola per parola.")
            continue
        own = quote_language(quote) or lang
        languages = [own, *([_OTHER_LANGUAGE[own]] if own in _OTHER_LANGUAGE else [])]
        if lang not in languages:
            languages.append(lang)
        absent: list[str] = []  # languages whose texts were all searched, in vain
        unsearched: list[tuple[_Placement, str]] = []  # languages the budget cut short
        unreadable: list[str] = []
        placed = False
        for language in languages:
            texts = in_force
            if language != lang:
                try:
                    texts = source.articles(current, language)
                except TextUnavailableError:
                    unreadable.append(language)
                    continue
                if any(f.provision and _is_recital(f.provision.key) for f in findings):
                    texts, _ = _with_recitals(texts, versions, source, language)
            placement = _place(quote, findings, act, versions, texts, source, language, searches)
            if ref.own_words.get(quote) == OWN_TITLE and placement.kind != "verified":
                # The title of a document may be close to the words of an article.
                placement = _Placement("absent")
            if placement.kind == "absent":
                absent.append(language)
                continue
            if placement.kind == "unsearched" and placement.result is None:
                # Not even almost in the provisions cited: the other language may have it.
                unsearched.append((placement, language))
                continue
            _apply(placement, first, quote, provision, _language_name(language, lang))
            placed = True
            break
        if placed:
            continue
        if absent and quote in ref.own_words:
            _set_aside(first, quote)
            continue
        if absent:
            first.status = _worse(first.status, NOT_FOUND)
            if set(absent) == {"IT", "EN"}:
                where = " né nelle versioni precedenti, né in italiano né in inglese"
            else:
                name = _language_name(absent[0], lang)
                where = f"{f' in {name}' if name else ''} né nelle versioni precedenti"
            first.messages.append(
                f"La citazione non è nel testo vigente{where}: può essere una parafrasi o un "
                "errore."
            )
            for placement, language in unsearched:
                cut = placement.unsearched
                first.messages.append(
                    _unsearched(
                        f"Nel testo in {_LANGUAGE_NAMES[language]}, {cut[:1].lower()}{cut[1:]}"
                    )
                )
        elif unsearched:
            placement, language = unsearched[0]
            _apply(placement, first, quote, provision, _language_name(language, lang))
        for language in unreadable:
            first.messages.append(
                f"Il testo ufficiale in {_LANGUAGE_NAMES.get(language, language)} non è "
                "disponibile: la citazione non vi è stata cercata."
            )


def _parts(provision: Provision, parts: list[str] | tuple[str, ...]) -> str:
    """ "par. 2", "parr. 2 e 3", "comma 1-bis", "commi 1 e 2", as the reference calls them."""
    one = len(parts) == 1
    word = ("comma" if one else "commi") if provision.commi else ("par." if one else "parr.")
    labels = [paragraph_label(p) for p in parts]
    listed = labels[0] if one else f"{', '.join(labels[:-1])} e {labels[-1]}"
    return f"{word} {listed}"


def _other_paragraph(provision: Provision | None, found: str | None) -> str | None:
    """The paragraph a quote was found in, when the reference cites others.

    ``found`` is the verifier's: one paragraph ("1 bis", "1a", "2") or the run
    the quote crosses ("2-3"), which is cited when both its ends are. "1-bis",
    "1 bis" and "1a" are the same paragraph (citation_verifier.same_part).
    """
    if provision is None or not provision.paragraphs or not found:
        return None
    ends = found.split("-")
    if all(any(same_part(end, p) for p in provision.paragraphs) for end in ends):
        return None
    return found


def _words(result: VerificationResult) -> str:
    """How a quote matches the official text: word for word, or with small differences."""
    if result.match == "exact":
        return "parola per parola"
    return (
        "con piccole differenze di forma (punteggiatura, accenti, a capo, una lettera mancante "
        "o in più)"
    )


def _mark_unchecked(
    finding: Finding,
    result: VerificationResult,
    name: str | None = None,
    cited: tuple[str, ...] | None = None,
) -> None:
    """A quote found in the article cited, whose paragraph number cannot be checked there.

    ``cited``: the paragraphs cited that may hold it, when not all of them may (a
    number the existence check says is not there is left out).
    """
    in_name = f" in {name}" if name else ""
    finding.official_quote = result.official_quote
    provision = finding.provision
    if cited is None:
        cited = provision.paragraphs if provision is not None else ()
    finding.status = _worse(finding.status, PARAGRAPH_UNCHECKED)
    where = _parts(provision, cited) if provision is not None else "paragrafo"
    one = len(cited) == 1
    finding.messages.append(
        f"La citazione è nel testo vigente{in_name}, {_words(result)}, ma non si può "
        f"controllare che sia {'nel' if one else 'nei'} {where} {'citato' if one else 'citati'}: "
        f"{_numbering_problem(result.numbering_problem)}. Controlla il numero a mano sul testo "
        "ufficiale."
    )


def _mark_verified(
    finding: Finding,
    result: VerificationResult,
    found_in: str | None,
    name: str | None = None,
    *,
    points: bool = False,
) -> None:
    """A quote found in the article the finding cites: verified, unless in another paragraph.

    ``found_in`` is the paragraph or comma that has the quote when the reference
    names others: the quote is right, the reference is to be corrected. ``name``
    is the language of the text that has it, when not the document's.
    ``points``: the article's numbered parts are points (definitions), and
    ``found_in`` is named "punto".
    """
    in_name = f" in {name}" if name else ""
    finding.official_quote = result.official_quote
    words = _words(result)
    provision = finding.provision
    if found_in and provision is not None:
        cited = provision.paragraphs
        finding.status = _worse(finding.status, OTHER_COMMA if provision.commi else OTHER_PARAGRAPH)
        one = len(cited) == 1
        named = (
            f"{'nel' if one else 'nei'} {_parts(provision, cited)} {'citato' if one else 'citati'}"
        )
        ends = found_in.split("-")
        if points:
            unit, units, short = "punto", "punti", "punti"
        elif provision.commi:
            unit, units, short = "comma", "commi", "commi"
        else:
            unit, units, short = "par.", "paragrafi", "parr."
        if len(ends) == 1:
            where = f"nel {unit} {paragraph_label(ends[0])}, non {named}"
        else:
            first, last = paragraph_label(ends[0]), paragraph_label(ends[-1])
            run = f"{short} da {first} a {last}"
            if any(same_part(end, p) for end in ends for p in cited):
                # A quote across paragraphs, partly in the one cited.
                where = f"in più {units} ({run}), non solo {named}"
            else:
                where = f"nei {run}, non {named}"
        finding.messages.append(f"La citazione è nel testo vigente{in_name}, {words}, ma {where}.")
        return
    if finding.status is VALID:
        finding.status = VERIFIED
    finding.messages.append(f"La citazione è nel testo vigente{in_name}, {words}.")


def _not_placed(
    finding: Finding,
    quote: str,
    near: VerificationResult | None,
    provision: Provision,
    where: str,
    unsearched: str,
    name: str | None = None,
) -> None:
    """A quote the check could not look for everywhere: what it found, and what it did not read."""
    if near is not None:
        _mark_altered(finding, quote, near, provision, name)
    else:
        finding.status = _worse(finding.status, NOT_FOUND)
        finding.messages.append(where)
    finding.messages.append(_unsearched(unsearched))


def _describe_differences(differences: list[dict[str, str]]) -> str:
    parts: list[str] = []
    for difference in differences:
        quoted, official = difference.get("quoted", ""), difference.get("official", "")
        if quoted and official:
            parts.append(f"nel documento «{quoted}», nel testo ufficiale «{official}»")
        elif official:
            parts.append(f"nel documento manca «{official}»")
        elif quoted:
            parts.append(f"nel testo ufficiale non c'è «{quoted}»")
    return "; ".join(parts)


def _mark_altered(
    finding: Finding,
    quote: str,
    near: VerificationResult,
    provision: Provision,
    name: str | None = None,
) -> None:
    """A quote that differs from the text in force by a few words that matter."""
    finding.status = _worse(finding.status, ALTERED)
    finding.altered_quote = quote
    finding.official_quote = near.near_quote
    finding.differences = list(near.differences or [])
    elsewhere = near.near_article and not same_article(
        parse_article(near.near_article), provision.key
    )
    where = f" (trovato in {near.near_article})" if elsewhere else ""
    in_name = f" in {name}" if name else ""
    finding.messages.append(
        f"La citazione è diversa dal testo vigente{in_name}{where}: "
        f"{_describe_differences(finding.differences)}."
    )


def _applicable(versions: list[Version], day: str) -> tuple[list[Version], list[Version]]:
    """The versions already applicable on ``day``, and those consolidated at a later date.

    CELLAR lists consolidated texts ahead of their date (the Accounting Directive
    as consolidated on 30 January 2027, listed in November 2026): such a text is
    not yet the one in force.
    """
    now = [v for v in versions if v.as_of is None or v.as_of <= day]
    return now, [v for v in versions if v.as_of is not None and v.as_of > day]


def _note_later(later: list[Version], read: Version) -> str:
    """What a check says of the consolidated texts dated after its day."""
    return (
        f"Esiste già il {later[0].label}, non ancora applicabile: il controllo è fatto sul "
        f"{read.label}."
    )


def _newest_readable(
    versions: list[Version], source: TextSource, lang: str
) -> tuple[int, list[ArticleText]] | None:
    """Index and articles of the newest version whose text the source gives."""
    for index in range(len(versions) - 1, -1, -1):
        try:
            return index, source.articles(versions[index], lang)
        except TextUnavailableError:
            continue
    return None


def _note_unread(findings: list[Finding], read: Version, unread: list[Version]) -> None:
    """Say which newer versions could not be read, and whether that matters."""
    newest = unread[-1]
    if read.as_of is None and all(v.initial for v in unread):
        note = (
            f"CELLAR non dà come testo il {newest.label}, che è l'atto come pubblicato: "
            f"il controllo è fatto sul {read.label}, che ha le stesse parole."
        )
        for finding in findings:
            finding.messages.append(note)
        return
    note = (
        f"Esiste il {newest.label}, che CELLAR non dà come testo in questa lingua: il "
        f"controllo è fatto sul {read.label} e va ripetuto su EUR-Lex."
    )
    for finding in findings:
        finding.status = _worse(finding.status, UNREAD)
        finding.messages.append(note)


# Why an article whose act the check does not know is not checked.
_UNKNOWN_ACT = "Il controllo non riconosce questo atto o documento"


def _doubt_the_deduced_act(ref: Reference, findings: list[Finding]) -> list[Finding]:
    """A provision that is not in the act deduced for it may not be that act's at all.

    "Si veda l'art. 114" in a notice that names only the GDPR: the GDPR has no article
    114, and the document never said the article is the GDPR's. The act was deduced
    because it is the only one the check reads among those named, so the missing
    provision is not reported as to be corrected: it is a reference whose act the
    document does not say, with what was found. The same for the item of a list, whose
    act is the one of the line that opens the list, and for an article whose act was
    named earlier on its line for something else: at another article ("non opera il
    divieto dell'art. 22 del GDPR, e gli obblighi seguono il calendario dell'art. 113":
    article 113 is the AI Act's) or in another sentence ("Il GDPR chiede trasparenza.
    Il preavviso è regolato dall'art. 2118"). An act written next to the article, named
    in its sentence before it ("Il GDPR chiede trasparenza: si veda l'art. 114") or meant
    by its kind ("art. 114 del Regolamento") is the document's own word and stays.

    A bare «Codice» after the document introduced a code with its name and its number is
    that code, but the word does not say which: an article the code never had ("Ai sensi
    dell'art. 2050 del codice civile il danno va risarcito. L'art. 2059 del Codice prevede
    il danno non patrimoniale", after the Codice privacy was introduced) may be another
    code's. An article the code had and repealed stays to be corrected: the Garante cites
    articles of the Codice privacy repealed in 2018.
    """
    if ref.two_acts is not None:
        name, number = ref.two_acts
        for finding in findings:
            finding.status = _worse(finding.status, ACT_UNCLEAR)
            finding.messages.insert(
                0,
                f"Il documento scrive «{name}» e, accanto, «{number}», che non è il suo numero. "
                f"Il controllo ha letto {name}: uno dei due è sbagliato.",
            )
        return findings
    if ref.inferred_by not in ("only", "list", "after", "introduced"):
        return findings
    for finding in findings:
        if finding.status is not MISSING or finding.act is None:
            continue
        if ref.inferred_by == "introduced" and not finding.not_in_act:
            continue
        found = [m for m in finding.messages if not m.startswith("Atto dedotto dal contesto")]
        where = {
            "only": "nell'unico atto che legge fra quelli che il documento nomina",
            "list": "nell'atto nominato dalla riga che apre l'elenco",
            "after": "nell'atto nominato prima sulla stessa riga",
            "introduced": "nel codice che il documento ha introdotto",
        }[ref.inferred_by]
        kind = "codice" if ref.inferred_by == "introduced" else "atto"
        outcome = (
            f"e lì non è più in vigore: può essere di un altro {kind}."
            if finding.ended
            else f"e lì non c'è: può essere di un altro {kind}, oppure il numero è sbagliato."
        )
        finding.messages = [
            f"Il documento non scrive di quale {kind} è questo riferimento. Il controllo l'ha "
            f"cercato {where} ({finding.act_name}), {outcome}",
            *found,
        ]
        finding.read_in, finding.status, finding.act = finding.act, NO_ACT, None
        finding.version = finding.article = finding.before = finding.before_version = None
    return findings


_SEVERAL_PARTS_RE = re.compile(
    r"(?:parr\.|paragrafi|paragraphs|commi|lettere|letters|punti|points|nn\.)", re.IGNORECASE
)


def _note_parts_not_read(ref: Reference, findings: Sequence[Finding]) -> None:
    """Name next to the outcome the parts written with ``ref`` that no rule has read.

    "art. 33, nono paragrafo, GDPR": the article is there, and nobody looked at the paragraph.
    """
    if not ref.unread:
        return
    quoted = [f"«{part}»" for part in ref.unread]
    parts = " e ".join(filter(None, [", ".join(quoted[:-1]), quoted[-1]]))
    many = len(quoted) > 1 or bool(_SEVERAL_PARTS_RE.match(ref.unread[0]))
    for finding in findings:
        if finding.status in (NO_ACT, NOT_COVERED, UNAVAILABLE, ACT_UNCLEAR):
            continue  # no text was read: the whole reference is to be looked at by hand
        finding.notes.append(f"{parts} non controllat{'i' if many else 'o'}")
        finding.messages.append(
            f"Il controllo non ha letto {parts}: da guardare a mano sul testo ufficiale."
        )


def _check_reference(
    ref: Reference,
    source: TextSource,
    lang: str,
    document_date: str | None,
    today: str,
    searches: _Searches | None = None,
) -> list[Finding]:
    act = ref.act
    if act is None and ref.other:
        # "art. 8 della Carta dei servizi": the article of something the check does not
        # know. It is not checked, and no act named elsewhere takes it.
        findings = [
            Finding(ref, provision, None, NOT_COVERED, [f"{_UNKNOWN_ACT}: da controllare a mano."])
            for provision in ref.provisions
        ]
        findings[0].shows_quotes = True
        return findings
    if act is None:
        messages = ["Il documento non dice di quale atto è questo riferimento."]
        if ref.maybe_own:
            messages.append(
                "Può essere un articolo del documento stesso, non di una legge: il controllo "
                "non sceglie."
            )
        if ref.maybe_act is not None:
            # "art. 7 dello Statuto": the workers' statute, or the statute of the company.
            messages.append(
                f"«{ref.maybe_other}» può essere {ref.maybe_act.label}, che il documento nomina, "
                "oppure un documento che il controllo non legge (lo statuto di una società, per "
                "esempio): il controllo non sceglie."
            )
        elif ref.maybe_other:
            messages.append(
                f"Il documento nomina «{ref.maybe_other}», che il controllo non legge: il "
                "riferimento può essere suo."
            )
        if ref.conversion is not None:
            # "D.L. 18/2020, convertito dalla L. 27/2020, art. 1": both have an article 1.
            decree, law = ref.conversion
            messages.append(
                f"Scritto dopo la legge di conversione, l'art. 1 può essere del {decree.label} "
                f"o della {law.label}, che lo converte: il controllo non sceglie."
            )
        return [Finding(ref, None, None, NO_ACT, messages, lang=lang, shows_quotes=True)]
    if not act.eu:
        italian: ItalianTextSource | None = getattr(source, "italian", None)
        if italian is not None and act.urn:
            return _check_italian(ref, act, italian, document_date, today)
        reason = act.not_read or "Questa fonte non legge i testi italiani"
        findings = [
            Finding(ref, provision, act, NOT_COVERED, [f"{reason}: da controllare a mano."])
            for provision in ref.provisions
        ]
        findings[0].shows_quotes = True
        return findings

    searches = searches or _Searches()
    validity = _validity(source, act.key, today, searches.validity)
    if validity.ended:
        return _check_ended(ref, act, validity, source, lang, today)

    def unavailable(reason: str) -> list[Finding]:
        status = ACT_UNCLEAR if validity.state == ABSENT else UNAVAILABLE
        out = [
            Finding(ref, provision, act, status, [f"{reason}."], lang=lang)
            for provision in ref.provisions
        ]
        out[0].shows_quotes = True
        _note_validity(out, validity)
        return out

    try:
        versions, later = _applicable(source.versions(act.key), today)
    except TextUnavailableError as e:
        return unavailable(str(e))
    readable = _newest_readable(versions, source, lang)
    if readable is None:
        return unavailable(f"CELLAR non ha nessun testo di {act.label} in {lang}")
    index, in_force = readable
    # Newer versions that could not be read are set aside: everything below
    # treats the newest readable version as the text in force, and says so.
    unread, versions = versions[index + 1 :], versions[: index + 1]
    recitals_in: Version | None = None
    cites_recitals = any(_is_recital(provision.key) for provision in ref.provisions)
    if cites_recitals:
        in_force, recitals_in = _with_recitals(in_force, versions, source, lang)
    findings = [
        _check_provision(
            ref, provision, act, versions, in_force, source, lang, document_date, recitals_in
        )
        for provision in ref.provisions
    ]
    findings[0].shows_quotes = True
    if cites_recitals and not any(_is_recital(a.key) for a in in_force):
        # The text with the recitals could not be read: a quote of one is not in the
        # articles, and "Citazione non trovata" would be said of a quote nobody read.
        if ref.quotes:
            findings[0].messages.append(
                "La citazione non è stata cercata: i considerando non sono leggibili."
            )
    elif ref.quotes and any(f.status == UNAVAILABLE for f in findings):
        # Nor is a quote of an article that the reader did not take.
        findings[0].status = _worse(findings[0].status, UNAVAILABLE)
        findings[0].messages.append(
            "La citazione non è stata cercata: il testo di un articolo citato non è leggibile."
        )
    else:
        _check_quotes(ref, findings, act, versions, in_force, source, lang, searches)
    if unread:
        _note_unread(findings, versions[-1], unread)
    if later:
        for finding in findings:
            finding.messages.append(_note_later(later, versions[-1]))
    stale = getattr(source, "stale", {}).get(act.key)
    if stale:
        for finding in findings:
            finding.read_on = stale
            finding.messages.append(
                "Oggi CELLAR non ha dato l'elenco delle versioni: usato quello del "
                f"{_italian_date(stale)}."
            )
    if ref.act_inferred:
        for finding in findings:
            finding.messages.append(_inferred_note(ref, act))
    if validity.state == ABSENT:  # its text was read: the empty answer says nothing
        validity = Validity(UNREACHABLE)
    _note_validity(findings, validity)
    return findings


def _validity(source: TextSource, celex: str, today: str, known: dict[str, Validity]) -> Validity:
    """Whether the act is still in force, asked once per act (``known``).

    A source that cannot tell (the one of a test) says nothing.
    """
    if celex not in known:
        ask = getattr(source, "validity", None)
        known[celex] = ask(celex, today) if ask is not None else Validity()
    return known[celex]


# Next to the outcome when CELLAR did not say whether the act still is law: the last text of
# a repealed act is there, and its articles look valid.
VALIDITY_NOT_SAID = "non so se l'atto è ancora in vigore"


def _note_validity(findings: list[Finding], validity: Validity) -> None:
    """What CELLAR says of an act that is not, or not wholly, out of force: before the rest."""
    for finding in findings:
        if validity.not_said:
            finding.notes.append(VALIDITY_NOT_SAID)
        if validity.limited:
            finding.status = _worse(finding.status, TRANSITIONAL)
        if validity.message:
            finding.messages.insert(0, validity.message)


def _check_ended(
    ref: Reference, act: Act, validity: Validity, source: TextSource, lang: str, today: str
) -> list[Finding]:
    """The findings of a reference to an act repealed, expired or declared void.

    Nothing of it is in the text in force, whatever its last consolidated text, which
    CELLAR keeps, still says: that text is given as the wording before.
    """
    findings = [
        Finding(ref, provision, act, MISSING, [validity.message], lang=lang, ended=True)
        for provision in ref.provisions
    ]
    findings[0].shows_quotes = True
    last: list[tuple[Finding, ArticleText]] = []
    if validity.state != VOID:  # a void act has no last wording: it never was law
        try:
            versions, _ = _applicable(source.versions(act.key), today)
        except TextUnavailableError:
            versions = []
        for finding in findings:
            found = _last_with(finding, versions, source, lang)
            if found is not None:
                last.append((finding, found))
    for quote in ref.quotes:
        findings[0].messages.append(_quote_of_ended(quote, act, last))
    if ref.act_inferred:
        for finding in findings:
            finding.messages.append(_inferred_note(ref, act))
    return findings


# The newest texts of an ended act that are looked at for an article: the last one may be
# a page that says only by what the act was repealed.
_LAST_TEXTS = 3


def _last_with(
    finding: Finding, versions: list[Version], source: TextSource, lang: str
) -> ArticleText | None:
    """The provision in the newest text that has it, kept as the wording before."""
    if finding.provision is None:
        return None
    for version in list(reversed(versions))[:_LAST_TEXTS]:
        try:
            article = find_article(source.articles(version, lang), finding.provision.key)
        except TextUnavailableError:
            continue
        if article is not None:
            finding.before, finding.before_version = article.text, version
            return article
    return None


def _quote_of_ended(quote: str, act: Act, last: list[tuple[Finding, ArticleText]]) -> str:
    if not _specific_enough(quote):
        return "Citazione troppo breve per una verifica parola per parola."
    if not last:
        return "Citazione non controllata: l'ultimo testo dell'atto non è stato letto."
    for finding, article in last:
        if finding.before_version and _verify_in(quote, act, article).verified:
            return (
                f"La citazione corrisponde al {finding.before_version.label}, l'ultimo in vigore."
            )
    return "La citazione non corrisponde all'ultimo testo in vigore dell'atto."


# ─── Italian law (Normattiva) ────────────────────────────────────────

# Earlier wordings of an article read, newest first, to place a quote that is
# not in the text in force.
MAX_EARLIER = 5
# The first article of an act that only approves a text kept in an annex.
_APPROVAL_RE = re.compile(
    r"\b[EÈ]['’]?\s+approvat[oa]\s+(?:l['’]\s?unit[oa]|l['’]\s?allegat[oa]|il)\s+"
    r"(?:testo|codice|regolamento)",
    re.IGNORECASE,
)


# "La Corte Costituzionale, con sentenza 7 aprile - 19 maggio 2022, n. 125 (...), ha
# dichiarato l'illegittimità costituzionale ...": how Normattiva's notes report a ruling.
_RULING_RE = re.compile(
    r"Corte\s+costituzionale,?\s+con\s+sentenza\s+(?P<dates>[^()]{0,80}?)\b(?P<year>\d{4}),?\s*"
    r"n\.\s*(?P<number>\d+)",
    re.IGNORECASE,
)


def _day_after(iso: str) -> str:
    return (date.fromisoformat(iso) + timedelta(days=1)).isoformat()


def _note_rulings(finding: Finding, provision: Provision, now: ItalianArticle) -> None:
    """Flag an article whose notes on Normattiva report a ruling of unconstitutionality.

    Normattiva leaves the wording as it is and reports the ruling under the
    article: a quote can be word for word and still be of a wording the Court
    struck down.
    """
    rulings: list[str] = []
    for note in now.notes.split("\n"):
        if not re.search(r"illegittimit[aà]'?\s+costituzionale", note, re.IGNORECASE):
            continue
        for m in _RULING_RE.finditer(note):
            ruling = f"n. {m.group('number')}/{m.group('year')}"
            if ruling not in rulings:
                rulings.append(ruling)
    if not rulings:
        return
    name = Provision(provision.key).label
    one = len(rulings) == 1
    finding.status = _worse(finding.status, RULING)
    finding.messages.append(
        f"Sotto l'{name} Normattiva riporta {'la sentenza' if one else 'le sentenze'} della Corte "
        f"costituzionale {', '.join(rulings)}, che ne {'dichiara' if one else 'dichiarano'} "
        "l'illegittimità in tutto o in parte: il testo su Normattiva non ne tiene conto, vanno "
        "lette le note."
    )


def _commi(commi: list[str]) -> str:
    """ "il comma 1-bis", "i commi 2, 3"."""
    names = ", ".join(paragraph_label(c) for c in commi)
    return f"il comma {names}" if len(commi) == 1 else f"i commi {names}"


def _verify_in(quote: str, act: Act, article: ArticleText) -> VerificationResult:
    """The production verifier on one article (the only text read of an Italian act)."""
    chunk: dict[str, Any] = {
        "text": article.text,
        "celex": act.key,
        "article": article.label,
        "framework": act.key,
    }
    citation = {"framework": act.key, "reference": article.label, "quote_snippet": quote}
    return verify_citation(citation, [chunk])


def _other_comma(
    provision: Provision | None, article: ItalianArticle, result: VerificationResult
) -> str | None:
    """The comma that has a quote found in an Italian article, when the reference cites others.

    The comma is the one whose text holds the first words of the official
    passage found; when none or more than one does, nothing is said.
    """
    if provision is None or not provision.paragraphs or not result.official_quote:
        return None
    first = normalize(result.official_quote.split(" [...] ")[0])
    holding = [c for c, text in article.comma_texts.items() if first and first in normalize(text)]
    if len(holding) != 1 or holding[0] in provision.paragraphs:
        return None
    return holding[0]


def _wording_before(italian: ItalianTextSource, article: ItalianArticle) -> ItalianArticle | None:
    """The wording in force the day before ``article`` started, when there was one."""
    if not article.start:
        return None
    try:
        earlier = italian.article(article.urn, article.key, _day_before(article.start))
    except (LookupError, TextUnavailableError):
        return None
    return earlier if earlier.state == IN_FORCE else None


def _last_wording(italian: ItalianTextSource, repealed: ItalianArticle) -> ItalianArticle | None:
    """The last wording a repealed article had.

    A repeal by decree-law and its confirmation by the converting law are two
    entries on Normattiva: the walk back goes past them.
    """
    current = repealed
    for _ in range(3):
        if not current.start:
            return None
        try:
            earlier = italian.article(current.urn, current.key, _day_before(current.start))
        except (LookupError, TextUnavailableError):
            return None
        if earlier.state == IN_FORCE:
            return earlier
        if earlier.state != REPEALED:
            return None
        current = earlier
    return None


def _changed_commi(
    cited: tuple[str, ...], before: ItalianArticle, after: ItalianArticle
) -> tuple[list[str], list[str]]:
    """Of the cited commi, those that differ between two wordings and those not read.

    A comma differs when its words changed or when only one wording has it. A
    comma of a long article given in part is in neither wording: nothing can be
    said of it.
    """
    changed: list[str] = []
    unread: list[str] = []
    for comma in cited:
        old, new = before.comma_texts.get(comma), after.comma_texts.get(comma)
        if old is None and new is None:
            if after.partial or before.partial:
                unread.append(comma)
        elif old is None or new is None or normalize(old) != normalize(new):
            changed.append(comma)
    return changed, unread


def _earlier_wordings(
    italian: ItalianTextSource, now: ItalianArticle, document_date: str | None
) -> list[ItalianArticle]:
    """Wordings a quote may come from: at the document's date, before today's, the original."""
    found: list[ItalianArticle] = []
    seen = {now.start}

    def add(article: ItalianArticle | None) -> None:
        if article is not None and article.state == IN_FORCE and article.start not in seen:
            seen.add(article.start)
            found.append(article)

    if document_date and now.start and document_date < now.start:
        try:
            add(italian.article(now.urn, now.key, document_date))
        except (LookupError, TextUnavailableError):
            pass
    current = now
    for _ in range(MAX_EARLIER):
        earlier = _wording_before(italian, current)
        if earlier is None:
            break
        add(earlier)
        current = earlier
    try:
        add(italian.original(now.urn, now.key))
    except (LookupError, TextUnavailableError):
        pass
    return found


def _repealed(provision: Provision | None, article: ItalianArticle) -> list[str]:
    """The cited commi that the article keeps only as the note of their repeal."""
    if provision is None:
        return []
    gone = article.repealed_commi
    return [comma for comma in provision.paragraphs if comma in gone]


def _all_repealed(provision: Provision | None, article: ItalianArticle) -> bool:
    """Whether the reference cites commi and the article keeps them all only as a note."""
    cited = provision.paragraphs if provision is not None else ()
    return bool(cited) and len(_repealed(provision, article)) == len(cited)


def _all_in_words(provision: Provision | None, old: ItalianArticle, now: ItalianArticle) -> bool:
    """Whether the reference cites commi and the earlier wording has words of law in them all.

    An earlier wording in which a comma repealed today still had its words, not
    one in which it was already a note. Commi without numbers are counted by
    their place: when the two wordings do not number them alike, or do not have
    as many, a comma of one may be another comma of the other (as in
    _last_wordings_with).
    """
    if old.numbered != now.numbered or (not now.numbered and len(old.commi) != len(now.commi)):
        return False
    cited = provision.paragraphs if provision is not None else ()
    gone = old.repealed_commi
    return bool(cited) and all(c in old.comma_texts and c not in gone for c in cited)


def _in_cited_commi(
    quote: str, act: Act, provision: Provision | None, article: ItalianArticle
) -> bool:
    """Whether a quote found in ``article`` is in the commi the reference cites.

    The quote is looked for again in the words of those commi alone, in the
    order of the article: found there, they hold it, whatever other comma has
    the same words. The comma the verifier names is not enough: it reads an
    article whose commi have no numbers as one paragraph, and names no comma
    when it cannot check the numbers.
    """
    cited = provision.paragraphs if provision is not None else ()
    words = [text for comma, text in article.comma_texts.items() if comma in cited]
    if not words:
        return False
    alone = replace(
        article.article,
        text="\n".join(words),
        paragraphs=tuple(p for p in article.article.paragraphs if p in cited),
    )
    return _verify_in(quote, act, alone).verified


def _mark_in_repealed(finding: Finding, result: VerificationResult) -> None:
    """A quote in the article in force, cited to commi that are all repealed.

    It cannot be in them, they hold only Normattiva's note: it is in another
    comma the check cannot tell (in more than one, or across two), and the
    reference is to be corrected. The finding stays "not in force".
    """
    cited = finding.provision.paragraphs if finding.provision is not None else ()
    one = len(cited) == 1
    where = _parts(finding.provision, cited) if finding.provision is not None else "comma"
    finding.official_quote = result.official_quote
    finding.messages.append(
        f"La citazione è nel testo vigente, {_words(result)}, ma non {'nel' if one else 'nei'} "
        f"{where} {'citato' if one else 'citati'}, che {'non è' if one else 'non sono'} più in "
        "vigore."
    )


def _mark_before_repeal(finding: Finding, old: ItalianArticle) -> None:
    """A quote of the words that the commi cited, all repealed today, had in an earlier wording.

    As for a repealed article, the finding stays "not in force": the quote is of
    the text as it was before the repeal. ``before`` keeps the words the commi had
    in their last wording (_note_repealed_commi). The message says only that the
    commi were still in force then: how each one went (repealed, or left out by a
    converting law) is in Normattiva's note, among the messages before it.
    """
    cited = finding.provision.paragraphs if finding.provision is not None else ()
    one = len(cited) == 1
    where = _parts(finding.provision, cited) if finding.provision is not None else "comma"
    finding.messages.append(
        f"La citazione corrisponde al {old.version().label}, quando {'il' if one else 'i'} "
        f"{where} {'era' if one else 'erano'} ancora in vigore."
    )


def _last_wordings_with(
    italian: ItalianTextSource, now: ItalianArticle, commi: list[str]
) -> dict[str, ItalianArticle]:
    """For each repealed comma, the last wording in which it still had words of law.

    The walk goes back one wording at a time while the comma holds only the note,
    at most ``MAX_EARLIER`` wordings. A comma that a wording on the way does not
    have is left without one. Commi without numbers are counted by their place:
    when two wordings do not have as many, a comma of one may be another comma of
    the other, and the walk stops.
    """
    found: dict[str, ItalianArticle] = {}
    waiting = list(commi)
    later = now
    for _ in range(MAX_EARLIER):
        earlier = _wording_before(italian, later)
        if earlier is None or earlier.numbered != later.numbered:
            break
        if not later.numbered and len(earlier.commi) != len(later.commi):
            break
        for comma in list(waiting):
            if comma not in earlier.comma_texts:
                waiting.remove(comma)
            elif comma not in earlier.repealed_commi:
                found[comma] = earlier
                waiting.remove(comma)
        if not waiting:
            break
        later = earlier
    return found


def _note_repealed_commi(
    finding: Finding, provision: Provision, now: ItalianArticle, italian: ItalianTextSource
) -> None:
    """The cited commi that Normattiva keeps only as the note of their repeal.

    Like a repealed article: not in force, reported with Normattiva's note, with
    the day of the repeal and the words the comma had in its last wording when
    the earlier wordings show them. The day is the one after that wording ended,
    never read from the note (which gives the date of the repealing act).
    """
    gone = _repealed(provision, now)
    if not gone:
        return
    label = Provision(provision.key).label
    notes = now.repealed_commi
    lasts = _last_wordings_with(italian, now, gone)
    finding.status, finding.ended = _worse(finding.status, MISSING), True
    for comma in gone:
        last = lasts.get(comma)
        since = f" dal {_italian_date(_day_after(last.end))}" if last and last.end else ""
        word = "soppresso" if "SOPPRESS" in notes[comma] else "abrogato"
        finding.messages.append(
            f"{_capitalized(_commi([comma]))} dell'{label} risulta {word}{since}. Normattiva "
            f"riporta: «{notes[comma]}»."
        )
    last = next((lasts[comma] for comma in gone if comma in lasts), None)
    if last is not None:
        # The words of the commi only: the rest of the article, which may have changed
        # many times since, is in the text in force.
        finding.before = finding.before_part = "\n".join(
            last.comma_texts[comma] for comma in gone if lasts.get(comma) is last
        )
        finding.before_version = last.version()


def _check_commi(finding: Finding, provision: Provision, now: ItalianArticle) -> None:
    """Every cited comma must be in the article in force (a repealed one: _note_repealed_commi)."""
    label = Provision(provision.key).label
    current = finding.version.label if finding.version else "testo vigente"
    missing = [p for p in provision.paragraphs if p not in now.commi]
    unread: list[str] = []
    if now.partial:
        unread = [p for p in missing if int((re.match(r"\d+", p) or [0])[0]) > PART_SIZE]
        missing = [p for p in missing if p not in unread]
    if unread:
        verb = (
            "non è stato letto e va controllato"
            if len(unread) == 1
            else "non sono stati letti e vanno controllati"
        )
        finding.status = _worse(finding.status, PARTIAL)
        finding.messages.append(
            f"Su Normattiva l'{label} è diviso in più parti e l'API ne dà solo la prima "
            f"(commi da 1 a {PART_SIZE}): {_commi(unread)} {verb} a mano."
        )
    if missing:
        if now.numbered and now.commi:
            first, last = paragraph_label(now.commi[0]), paragraph_label(now.commi[-1])
            have = f"ha i commi da {first} a {last}" if first != last else "ha un solo comma"
        elif len(now.commi) == 1:
            have = "ha un solo comma"
        else:
            have = f"ha {len(now.commi)} commi, non numerati"
        verb = "non esiste" if len(missing) == 1 else "non esistono"
        finding.status = _worse(finding.status, MISSING)
        finding.messages.append(
            f"{_capitalized(_commi(missing))} {verb} nel {current}: l'{label} {have}."
        )
    elif not unread and not _repealed(provision, now):
        parts = [now.comma_texts.get(comma, "") for comma in provision.paragraphs]
        cited = "\n".join(part for part in parts if part) or now.text
        _check_letters(finding, provision, cited, f"nel {current} su Normattiva")
        _check_point(finding, provision, cited, f"nel {current} su Normattiva")


def _note_scheduled(
    finding: Finding, provision: Provision, now: ItalianArticle, italian: ItalianTextSource
) -> None:
    """A wording whose last day is set: a repeal or an amendment already published."""
    if not now.end:
        return
    label = Provision(provision.key).label
    start = _day_after(now.end)
    try:
        coming: ItalianArticle | None = italian.article(now.urn, now.key, start)
    except (LookupError, TextUnavailableError):
        coming = None
    if coming is not None and coming.state == REPEALED:
        what = f"l'{label} risulta abrogato. Normattiva riporta: «{coming.repeal_note}»"
    elif coming is None or coming.state != IN_FORCE:
        what = f"l'{label} ha un testo diverso, già pubblicato"
    elif normalize(coming.text) == normalize(now.text):
        return  # the same words: only Normattiva's notes change
    else:
        changed, unread = _changed_commi(provision.paragraphs, now, coming)
        if provision.paragraphs and not changed:
            rest = "; i commi non letti restano da controllare" if unread else ""
            finding.messages.append(
                f"Dal {_italian_date(start)} l'{label} ha un testo diverso, già pubblicato, ma "
                f"non nei commi citati{rest}."
            )
            return
        what = f"l'{label} ha un testo diverso, già pubblicato"
    finding.status = _worse(finding.status, SCHEDULED)
    finding.messages.append(f"Dal {_italian_date(start)} {what}.")


def _compare_italian_with_date(
    finding: Finding,
    provision: Provision,
    now: ItalianArticle,
    italian: ItalianTextSource,
    document_date: str,
) -> None:
    """Say whether the cited article changed between the document's date and today.

    A cited comma repealed today is left out: it is reported as repealed whatever
    the document's date, as a repealed article is.
    """
    if not now.start or now.start <= document_date:
        return  # today's wording was already in force on the document's date
    gone = _repealed(provision, now)
    cited = tuple(comma for comma in provision.paragraphs if comma not in gone)
    if gone and not cited:
        return
    name = _capitalized(Provision(provision.key).label)
    day = _italian_date(document_date)
    try:
        then = italian.article(now.urn, now.key, document_date)
    except (LookupError, TextUnavailableError):
        finding.messages.append("Testo alla data del documento non disponibile.")
        return
    if then.state != IN_FORCE:
        finding.messages.append(
            f"Alla data del documento ({day}) {name} non era in vigore: è entrato in vigore dopo."
        )
        return
    if normalize(then.text) == normalize(now.text):
        if normalize(then.notes) != normalize(now.notes):
            finding.messages.append(
                f"Dopo la data del documento ({day}) Normattiva ha cambiato le note sotto "
                f"l'{Provision(provision.key).label}; il testo è lo stesso."
            )
        return
    changed, unread = _changed_commi(cited, then, now)
    if cited and not changed:
        if not gone:  # the repealed commi were not compared: "not in the commi cited" is unsure
            rest = "; i commi non letti restano da controllare" if unread else ""
            finding.messages.append(
                f"{name} è cambiato dopo la data del documento ({day}), ma non nei commi "
                f"citati{rest}."
            )
        return
    finding.status = _worse(finding.status, CHANGED)
    finding.before, finding.before_version = then.text, then.version()
    finding.messages.append(
        f"{_capitalized(provision.label)} è cambiato dopo la data del documento ({day}): il "
        f"documento si basa sul {then.version().label}, oggi vale il testo in vigore dal "
        f"{_italian_date(now.start)}."
    )


def _read_italian(
    finding: Finding,
    provision: Provision,
    act: Act,
    italian: ItalianTextSource,
    document_date: str | None,
    today: str,
) -> ItalianArticle | None:
    """Check one article on Normattiva; the wording a quote is to be compared with, if any."""
    name = _capitalized(Provision(provision.key).label)
    if not provision.key.startswith("art:"):
        finding.status = NOT_COVERED
        finding.messages.append(
            "Degli atti italiani il controllo legge gli articoli, non gli allegati: da "
            "controllare a mano."
        )
        return None
    try:
        now = italian.article(act.urn or "", provision.key, today)
    except ActNotFoundError:
        finding.status = ACT_UNCLEAR
        finding.messages.append(
            f"Normattiva non trova {act.label}: il numero, l'anno o il tipo dell'atto "
            "potrebbero essere sbagliati."
        )
        return None
    except ArticleNotFoundError:
        finding.status, finding.not_in_act = MISSING, True
        finding.messages.append(
            f"{name} non esiste: {act.label} non ha questo articolo su Normattiva (testo "
            f"vigente al {_italian_date(today)})."
        )
        return None
    except TextUnavailableError as e:
        finding.status = UNAVAILABLE
        finding.messages.append(f"{_capitalized(str(e))}.")
        return None

    finding.version = now.version(current=True)
    if now.stale:
        finding.read_on = now.asked
        finding.messages.append(
            f"Oggi Normattiva non ha risposto: usato il testo letto il {_italian_date(now.asked)}."
        )
    if act.date and now.act_date and act.date != now.act_date:
        finding.status = _worse(finding.status, ACT_UNCLEAR)
        finding.messages.append(
            f"Nel documento l'atto è datato {_italian_date(act.date)}; su Normattiva è "
            f"«{now.act_title}»: controlla gli estremi."
        )

    if now.state == REPEALED:
        since = f" dal {_italian_date(now.start)}" if now.start else ""
        finding.status, finding.ended = MISSING, True
        finding.messages.append(
            f"{name}, {act.label}, risulta abrogato{since}. Normattiva riporta: "
            f"«{now.repeal_note}»."
        )
        last = _last_wording(italian, now)
        if last is not None:
            finding.before, finding.before_version = last.text, last.version()
        return last
    if now.state == NOT_IN_FORCE:
        when = f": entra in vigore il {_italian_date(_day_after(now.end))}" if now.end else ""
        finding.status = MISSING
        finding.messages.append(
            f"{name}, {act.label}, non è in vigore al {_italian_date(today)}{when}."
        )
        return None

    finding.article = now.article
    _check_commi(finding, provision, now)
    _note_repealed_commi(finding, provision, now, italian)
    if provision.key == "art:1" and _APPROVAL_RE.search(now.text):
        finding.status = _worse(finding.status, PARTIAL)
        finding.messages.append(
            "Normattiva dà qui l'articolo 1 dell'atto di approvazione: se il documento intende "
            "l'articolo 1 del testo approvato, in allegato, va controllato a mano."
        )
    _note_scheduled(finding, provision, now, italian)
    _note_rulings(finding, provision, now)
    if document_date:
        _compare_italian_with_date(finding, provision, now, italian, document_date)
    return now


def _check_italian_quotes(
    ref: Reference,
    findings: list[Finding],
    readings: list[ItalianArticle | None],
    act: Act,
    italian: ItalianTextSource,
    document_date: str | None,
) -> None:
    """Each quote against the cited articles: today's wording, then the earlier ones."""
    read = [(f, r) for f, r in zip(findings, readings, strict=True) if r is not None]
    in_force = [(f, r) for f, r in read if f.article is not None]
    first = findings[0]
    for quote in list(ref.quotes):
        if not _specific_enough(quote):
            first.messages.append("Citazione troppo breve per una verifica parola per parola.")
            continue
        if not read:
            first.messages.append("Citazione non controllata: l'articolo citato non è stato letto.")
            continue
        near: tuple[Finding, VerificationResult] | None = None
        done = False
        for finding, now in in_force:
            result = _verify_in(quote, act, now.article)
            if result.verified:
                other = _other_comma(finding.provision, now, result)
                if other is None and _all_repealed(finding.provision, now):
                    _mark_in_repealed(finding, result)
                else:
                    _mark_verified(finding, result, other)
                    _note_cut_negation(finding, quote, now.article.text)
                done = True
                break
            if result.differences and near is None:
                near = (finding, result)
        if done:
            continue
        # A repealed article: the quote can only be of its last wording.
        for finding, last in read:
            if finding.article is None and _verify_in(quote, act, last.article).verified:
                finding.messages.append(
                    f"La citazione corrisponde al {last.version().label}, l'ultimo prima "
                    "dell'abrogazione."
                )
                done = True
                break
        if done:
            continue
        for finding, now in in_force:
            for old in _earlier_wordings(italian, now, document_date):
                earlier = _verify_in(quote, act, old.article)
                if not earlier.verified:
                    continue
                if (
                    _all_repealed(finding.provision, now)
                    and _all_in_words(finding.provision, old, now)
                    and _in_cited_commi(quote, act, finding.provision, old)
                ):
                    _mark_before_repeal(finding, old)
                    done = True
                    break
                finding.status = _worse(finding.status, OUTDATED)
                finding.before, finding.before_version = old.text, old.version()
                finding.messages.append(
                    f"La citazione corrisponde al {old.version().label}, non al testo vigente: "
                    "la disposizione è cambiata."
                )
                done = True
                break
            if done:
                break
        if done:
            continue
        if ref.own_words.get(quote) == OWN_TITLE:
            near = None
        if near is None and quote in ref.own_words:
            _set_aside(first, quote)
            continue
        if near is not None:
            finding, result = near
            finding.status = _worse(finding.status, ALTERED)
            finding.altered_quote = quote
            finding.official_quote = result.near_quote
            finding.differences = list(result.differences or [])
            finding.messages.append(
                "La citazione è diversa dal testo vigente: "
                f"{_describe_differences(finding.differences)}."
            )
        elif any(now.partial for _, now in in_force):
            first.status = _worse(first.status, PARTIAL)
            first.messages.append(
                f"La citazione non è nei primi {PART_SIZE} commi dell'articolo, i soli che l'API "
                "di Normattiva dà: va controllata a mano."
            )
        elif in_force:
            first.status = _worse(first.status, NOT_FOUND)
            first.messages.append(
                "La citazione non è nell'articolo citato, né nel testo vigente né nelle versioni "
                "precedenti: può essere una parafrasi, un errore o il testo di un altro articolo "
                "(degli atti italiani il controllo legge solo gli articoli citati)."
            )
        else:
            first.messages.append(
                "La citazione non corrisponde all'ultimo testo in vigore dell'articolo abrogato."
            )


def _check_italian(
    ref: Reference,
    act: Act,
    italian: ItalianTextSource,
    document_date: str | None,
    today: str,
) -> list[Finding]:
    """The findings of a reference to an Italian act, read on Normattiva."""
    findings: list[Finding] = []
    readings: list[ItalianArticle | None] = []
    for provision in ref.provisions:
        finding = Finding(ref, provision, act, VALID)
        readings.append(_read_italian(finding, provision, act, italian, document_date, today))
        findings.append(finding)
    findings[0].shows_quotes = True
    _check_italian_quotes(ref, findings, readings, act, italian, document_date)
    for finding, reading in zip(findings, readings, strict=True):
        if reading is not None and reading.act_title:
            finding.messages.append(f"Atto letto su Normattiva: {reading.act_title}.")
        if ref.act_inferred:
            finding.messages.append(_inferred_note(ref, act))
    return findings


# ─── Statements (stale_facts) ────────────────────────────────────────

# An act as read for its statements: the versions up to the newest readable one,
# that version's articles and the newer versions that could not be read.
_InForce = tuple[list[Version], list[ArticleText], list[Version]]


def _in_force_for_statements(
    celex: str, source: TextSource, lang: str, memo: dict[str, _InForce | str], today: str
) -> _InForce | str:
    """The act's text in force on ``today``, read once per check; why not, when it cannot be.

    A consolidated version dated after ``today`` is not the text in force yet
    (_applicable), as for the references.
    """
    if celex not in memo:
        try:
            versions, _later = _applicable(source.versions(celex), today)
        except TextUnavailableError as e:
            memo[celex] = str(e)
            return memo[celex]
        readable = _newest_readable(versions, source, lang)
        if readable is None:
            memo[celex] = f"CELLAR non ha nessun testo di {ACT_NAMES.get(celex, celex)} in {lang}"
        else:
            index, articles = readable
            memo[celex] = (versions[: index + 1], articles, versions[index + 1 :])
    return memo[celex]


def _wording_before_the_change(
    finding: Finding,
    rule: Rule,
    article: ArticleText,
    versions: list[Version],
    source: TextSource,
    lang: str,
) -> None:
    """The provision the day before the change: the wording the statement rests on."""
    readable = _readable_at(versions, _day_before(rule.since), source, lang)
    if readable is None:
        return
    then, articles = readable
    old = find_article(articles, rule.provision)
    if old is not None and normalize(old.text) != normalize(article.text):
        finding.before, finding.before_version = old.text, then


def _check_statement(
    statement: Statement,
    source: TextSource,
    lang: str,
    document_date: str | None,
    memo: dict[str, _InForce | str],
    today: str,
) -> Finding:
    """The finding for a sentence that states a rule as it was before an amendment.

    The rule's message is confirmed on the provision in force, read on the
    official source: its passage is the official text the report shows. When
    the text cannot be read, or does not say what the rule expects (it is older
    than the change, or changed again), the statement is to be checked by hand.
    """
    rule = statement.rule
    act = eu_act(rule.act)
    provision = rule.part
    reference = Reference(
        statement.start,
        statement.end,
        [provision],
        act,
        raw=statement.words,
        line=statement.line,
        context=statement.context,
    )
    finding = Finding(reference, provision, act, STALE, [rule.message], lang=lang, rule=rule.id)
    read = _in_force_for_statements(rule.act, source, lang, memo, today)
    if isinstance(read, str):
        finding.status = UNAVAILABLE
        finding.messages.append(
            f"{_capitalized(read)}: il controllo non ha potuto confermarlo sul testo vigente."
        )
        return finding
    versions, in_force, unread = read
    current = versions[-1]
    finding.version = current
    article = find_article(in_force, rule.provision)
    passage = official_passage(rule, article.text) if article is not None else None
    if article is None or passage is None:
        finding.status = STALE_UNCONFIRMED
        finding.messages.append(
            f"Il controllo non ha potuto confermarlo: nel {current.label} "
            f"l'{Provision(rule.provision).label} non lo dice. Va controllato su EUR-Lex."
        )
    else:
        finding.article, finding.official_quote = article, passage
        since = _italian_date(rule.since)
        if document_date and document_date < rule.since:
            finding.status = CHANGED
            finding.messages.append(
                f"Alla data del documento ({_italian_date(document_date)}) la regola era questa: "
                f"è cambiata il {since}, con il {rule.by}."
            )
        elif document_date:
            finding.messages.append(
                f"Alla data del documento ({_italian_date(document_date)}) la regola era già "
                f"cambiata: dal {since}, con il {rule.by}."
            )
        else:
            finding.messages.append(f"La regola è cambiata il {since}, con il {rule.by}.")
        if not rule.was_in:
            _wording_before_the_change(finding, rule, article, versions, source, lang)
    if unread:
        _note_unread([finding], current, unread)
    stale = getattr(source, "stale", {}).get(rule.act)
    if stale:
        finding.read_on = stale
        finding.messages.append(
            "Oggi CELLAR non ha dato l'elenco delle versioni: usato quello del "
            f"{_italian_date(stale)}."
        )
    return finding


def _check_statements(
    text: str,
    references: list[Reference],
    source: TextSource,
    lang: str,
    document_date: str | None,
    today: str,
    from_line: int = 1,
) -> list[Finding]:
    """A finding for each sentence of ``text`` that states a rule as it was before it changed,
    from line ``from_line`` on."""
    memo: dict[str, _InForce | str] = {}
    return [
        _check_statement(statement, source, lang, document_date, memo, today)
        for statement in find_statements(text, references)
        if statement.line >= from_line
    ]


def check_text(
    text: str,
    source: TextSource,
    *,
    document: str = "",
    lang: str | None = None,
    document_date: str | None = None,
    today: str | None = None,
    parts: Sequence[Part] = (),
    unread: Sequence[str] = (),
) -> DocumentCheck:
    """Check every reference and statement in ``text``; ``document_date`` is ISO or None.

    ``parts`` are the parts outside the body (footnotes, headers, text boxes) that
    ``text`` holds after it, as ``load_document`` gives them. The body is read alone, as
    if they were not there: what a note or a header names does not change what the body
    says. The parts are read with the whole document (``part_references``). ``unread``
    is what was not read, for the report to say it.
    """
    body = body_text(text, parts)
    lang = (lang or detect_language(body if body.strip() else text)).upper()
    today = today or date.today().isoformat()
    findings: list[Finding] = []
    searches = _Searches()
    references, own = split_references(body)
    in_parts, own_in_parts = part_references(text, parts, references)
    for ref in references + in_parts:
        checked = _check_reference(ref, source, lang, document_date, today, searches)
        _note_parts_not_read(ref, checked)
        findings.extend(_doubt_the_deduced_act(ref, checked))
    findings.extend(_check_statements(body, references, source, lang, document_date, today))
    if parts:
        findings.extend(
            _check_statements(
                text,
                references + in_parts,
                source,
                lang,
                document_date,
                today,
                from_line=parts[0].first_line,
            )
        )
        for f in findings:
            f.reference.part = part_at(parts, f.reference.line)
    findings.sort(key=lambda f: f.reference.start)  # stable: the document's order
    return DocumentCheck(
        document=document,
        checked_on=today,
        document_date=document_date,
        lang=lang,
        findings=findings,
        own_articles=own + own_in_parts,
        unread=list(unread),
        loose_quotes=loose_quotes(text, references + in_parts, parts),
    )


# ─── Lock file and re-check ──────────────────────────────────────────


def build_lock(check: DocumentCheck) -> dict[str, Any]:
    """The provisions a document depends on, as found in force on the day of the check."""
    entries: dict[tuple[str, str], dict[str, Any]] = {}
    for f in check.findings:
        if f.article is None or f.version is None or f.act is None:
            continue
        # An Italian article is identified by the URN that gave it (the annex included).
        urn = f.version.urn if isinstance(f.version, ItalianVersion) else None
        if not f.act.eu and not urn:
            continue
        key = (f.act.key, f.article.key)
        entry = entries.get(key)
        if entry is None:
            entries[key] = {
                "fonte": f.act.source,
                "atto": urn or f.act.key,
                "nome": f.act_name,
                "versione": f.version.celex,
                "consolidato_al": f.version.as_of,
                "articolo": (
                    _capitalized(Provision(f.article.key).label)
                    if _is_recital(f.article.key)
                    else f.article.label
                ),
                "chiave": f.article.key,
                "lingua": f.lang,
                "impronta": fingerprint(f.article.text),
                "testo": f.article.text,
                "riferimenti": [f.reference.raw],
            }
        elif f.reference.raw not in entry["riferimenti"]:
            entry["riferimenti"].append(f.reference.raw)
    return {
        "documento": check.document,
        "controllato_il": check.checked_on,
        "data_documento": check.document_date,
        "lingua": check.lang,
        "dipendenze": list(entries.values()),
    }


@dataclass
class Change:
    """What happened to one dependency of a lock file since it was written."""

    entry: dict[str, Any]
    code: str  # "invariato" | "cambiato" | "soppresso" | "non_disponibile"
    message: str
    version: Version | None = None
    before: str | None = None
    after: str | None = None


def _recheck_italian(entry: dict[str, Any], italian: ItalianTextSource | None) -> Change:
    """What happened to an article read on Normattiva since its lock entry was written."""
    name = str(entry.get("articolo") or "L'articolo")
    if italian is None:
        return Change(entry, "non_disponibile", "Questa fonte non legge i testi italiani.")
    today = date.today().isoformat()
    try:
        now = italian.article(str(entry.get("atto") or ""), str(entry.get("chiave") or ""), today)
    except ArticleNotFoundError:
        message = f"{name} non c'è più su Normattiva."
        return Change(entry, "soppresso", message, None, entry.get("testo"))
    except ActNotFoundError:
        return Change(entry, "non_disponibile", "Normattiva non trova più l'atto.")
    except TextUnavailableError as e:
        return Change(entry, "non_disponibile", f"{_capitalized(str(e))}.")
    if now.stale:
        message = (
            "Oggi Normattiva non ha risposto: l'ultimo testo letto è del "
            f"{_italian_date(now.asked)}."
        )
        return Change(entry, "non_disponibile", message)
    version = now.version(current=True)
    since = f" dal {_italian_date(now.start)}" if now.start else ""
    if now.state != IN_FORCE:
        note = f" Normattiva riporta: «{now.repeal_note}»." if now.state == REPEALED else ""
        message = f"{name} non è più in vigore{since}.{note}"
        return Change(entry, "soppresso", message, version, entry.get("testo"))
    if fingerprint(now.text) != entry.get("impronta"):
        message = f"{name} è cambiato: il testo vigente è in vigore{since}."
        return Change(entry, "cambiato", message, version, entry.get("testo"), now.text)
    message = f"{name} è uguale nel {version.label}."
    if now.end:
        message += (
            f" Dal {_italian_date(_day_after(now.end))} è pubblicata una modifica non ancora "
            "in vigore."
        )
    return Change(entry, "invariato", message, version)


def _recheck_recital(
    entry: dict[str, Any], versions: list[Version], source: TextSource, lang: str
) -> Change:
    """What happened to a recital since its lock entry was written.

    A recital is read in the act as adopted: the consolidated texts leave the recitals
    out, so a new consolidated text is no news for it, and one that cannot be read
    today is not a recital that was removed.
    """
    name = _capitalized(Provision(str(entry["chiave"])).label)
    recitals, read_in = _with_recitals([], versions, source, lang)
    if read_in is None:
        return Change(
            entry,
            "non_disponibile",
            "Il testo originale dell'atto, dove si leggono i considerando, oggi non è "
            "leggibile su CELLAR.",
        )
    article = find_article(recitals, entry["chiave"])
    if article is None:
        return Change(
            entry,
            "soppresso",
            f"{name} non c'è nel {read_in.label}.",
            read_in,
            entry.get("testo"),
        )
    if fingerprint(article.text) != entry["impronta"]:
        return Change(
            entry,
            "cambiato",
            f"{name} è cambiato nel {read_in.label}.",
            read_in,
            entry.get("testo"),
            article.text,
        )
    return Change(
        entry,
        "invariato",
        f"{name} è uguale nel {read_in.label}: i testi consolidati non riportano i considerando.",
    )


def recheck(lock: dict[str, Any], source: TextSource, today: str | None = None) -> list[Change]:
    """Compare a lock file's provisions with the texts in force now.

    An entry without ``fonte`` comes from a lock file written before Italian
    law was read: it is an EU provision. A consolidated text dated after
    ``today`` (ISO, the current day by default) is not yet in force: it is
    neither a change nor a reason to read the provision again.
    """
    today = today or date.today().isoformat()
    return [_not_asked_today(change, source) for change in _recheck(lock, source, today)]


def _not_asked_today(change: Change, source: TextSource) -> Change:
    """``change`` as it is, unless it says "invariato" on a list of versions that is not
    today's: CELLAR did not answer, and a newer text would not be in it."""
    act = str(change.entry.get("atto") or "")
    stale = getattr(source, "stale", {}).get(act)
    if not stale or change.code != "invariato":
        return change
    message = (
        "Oggi CELLAR non ha dato l'elenco delle versioni: l'ultimo letto è del "
        f"{_italian_date(stale)}."
    )
    return Change(change.entry, "non_disponibile", message)


def _recheck(lock: dict[str, Any], source: TextSource, today: str) -> list[Change]:
    changes: list[Change] = []
    # What to add to a change: its act is repealed and still applied in part, or CELLAR did
    # not say whether it is in force.
    limited: dict[int, str] = {}
    known: dict[str, Validity] = {}
    for entry in lock.get("dipendenze", []):
        if entry.get("fonte") == "normattiva":
            changes.append(_recheck_italian(entry, getattr(source, "italian", None)))
            continue
        lang = str(entry.get("lingua") or "IT")
        validity = _validity(source, str(entry["atto"]), today, known)
        if validity.ended:
            changes.append(Change(entry, "soppresso", validity.message, before=entry.get("testo")))
            continue
        if validity.state == ABSENT:  # it was read for the check: the empty answer says nothing
            validity = Validity(UNREACHABLE)
        if validity.limited or validity.not_said:
            limited[len(changes)] = validity.message
        try:
            versions, later = _applicable(source.versions(entry["atto"]), today)
            if not versions:
                raise TextUnavailableError(f"nessuna versione di {entry['atto']} in vigore oggi")
            if _is_recital(str(entry["chiave"])):
                changes.append(_recheck_recital(entry, versions, source, lang))
                continue
            current = versions[-1]
            if current.celex == entry["versione"]:
                note = f" {_note_later(later, current)}" if later else ""
                changes.append(
                    Change(
                        entry, "invariato", f"Nessuna versione nuova dopo il {current.label}.{note}"
                    )
                )
                continue
            readable = _newest_readable(versions, source, lang)
            if readable is None:
                raise TextUnavailableError(f"CELLAR non ha nessun testo di {entry['atto']}")
            index, articles = readable
            current, unread = versions[index], versions[index + 1 :]
            # A newer version that cannot be read is harmless only when it is
            # the snapshot of the act as published, read here as the original.
            if unread and not (current.as_of is None and all(v.initial for v in unread)):
                raise TextUnavailableError(
                    f"esiste il {unread[-1].label}, che CELLAR non dà come testo: "
                    "da controllare su EUR-Lex"
                )
            if current.celex == entry["versione"]:
                note = f" {_note_later(later, current)}" if later else ""
                changes.append(
                    Change(
                        entry, "invariato", f"Nessuna versione nuova dopo il {current.label}.{note}"
                    )
                )
                continue
            article = find_article(articles, entry["chiave"])
        except TextUnavailableError as e:
            changes.append(Change(entry, "non_disponibile", f"{str(e)[:1].upper()}{str(e)[1:]}."))
            continue
        if article is None:
            changes.append(
                Change(
                    entry,
                    "soppresso",
                    f"{entry['articolo']} non c'è più nel {current.label}.",
                    current,
                    entry.get("testo"),
                )
            )
        elif fingerprint(article.text) != entry["impronta"]:
            changes.append(
                Change(
                    entry,
                    "cambiato",
                    f"{entry['articolo']} è cambiato nel {current.label}.",
                    current,
                    entry.get("testo"),
                    article.text,
                )
            )
        else:
            changes.append(
                Change(
                    entry,
                    "invariato",
                    f"C'è il {current.label}, ma {entry['articolo']} è uguale.",
                    current,
                )
            )
    for index, message in limited.items():
        changes[index] = replace(changes[index], message=f"{changes[index].message} {message}")
    return changes
