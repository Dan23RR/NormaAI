"""Official texts of EU acts by version, from CELLAR, cached on disk.

``check`` asks for the versions of an act and for the articles of one version.
The versions are the act as adopted (``32024R1689``) followed by its CELLAR
consolidated texts, oldest first (``02024R1689-20260727``: the AI Act as
consolidated on 27 July 2026). A text is downloaded once per version and
language and kept in ``cache_dir``, with the articles parsed from it (see
``PARSER_VERSION``); the list of versions is asked again after a day, so a new
consolidated text is seen the next day.

Articles are rebuilt from the chunks of src/nlp/chunking/legal_chunker.py, the
same parsing the corpus uses, so a provision found here is labelled as the
assistant labels it. EUR-Lex consolidated texts are documentation: only the
Official Journal is authentic, and the report says so.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import threading
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from html import unescape
from typing import TYPE_CHECKING, Protocol

from src.agents.citation_verifier import parse_article, same_article
from src.crawler.eurlex import celex as celex_utils
from src.crawler.eurlex.client import EurLexClient, get_tracked_act
from src.document_check.validity import UNREACHABLE, Validity, decide
from src.nlp.chunking.legal_chunker import EURLexHTMLChunker

if TYPE_CHECKING:
    from pathlib import Path

    from src.nlp.chunking.legal_chunker import LegalChunk

# Version of what turns an XHTML text into articles (the chunker and
# ``assemble_articles``). Raise it whenever either changes what it gives: the
# parsed articles kept on disk by an older parser are then ignored.
PARSER_VERSION = 2

_PARAGRAPH_RE = re.compile(r"(?m)^[ \t]*(\d{1,3})\.[ \t]+\S")
# EUR-Lex consolidation marks: "▼B" (basic act), "▼M1" (first amending act), "▼C1"
# (corrigendum), "►M1 ... ◄" around inserted words. Editorial, not part of the law.
_CONSOLIDATION_MARKS = re.compile(r"[▼►◄](?:\s*[A-Z]\d{0,3}\b)?")
# The title of an article or of an annex in the XHTML, by its class: the first two in a
# consolidated text, the others in the Official Journal.
_TITLE_RE = re.compile(
    r"<p\b[^>]*\bclass=\"(?:title-article-norm|title-annex-1|(?:oj-)?ti-art|(?:oj-)?doc-ti)\""
    r"[^>]*>(?P<title>.{1,400}?)</p>",
    re.DOTALL,
)
_TITLE_WORD_RE = re.compile(r"\W{0,3}(?:articol[oi]|article|allegato|annex)\s", re.IGNORECASE)


class TextUnavailableError(RuntimeError):
    """CELLAR could not give the text (offline, no text in this language, endpoint error)."""


@dataclass(frozen=True)
class Version:
    """One version of an act: the act as adopted or a consolidated text."""

    celex: str  # "32024R1689" or "02024R1689-20260727"
    as_of: str | None  # ISO date of a consolidated text; None for the act as adopted
    # A consolidated text dated like the act itself: CELLAR's snapshot of the act
    # as published, before any amendment. Same wording as the act as adopted.
    initial: bool = False

    @property
    def label(self) -> str:
        if self.as_of is None:
            return "testo originale"
        return f"testo consolidato al {_italian_date(self.as_of)}"

    def url(self, lang: str) -> str:
        return celex_utils.eurlex_txt_url(self.celex, celex_utils.normalize_lang(lang, "IT"))


@dataclass(frozen=True)
class ArticleText:
    """The text of one article, recital or annex in one version."""

    key: str  # parse_article key: "art:4", "recital:47", "annex:III"
    label: str  # the chunker's label: "Art. 4", "Recital 47", "Annex III"
    text: str
    # Numbered paragraphs, in order ("1", "2", ...), plain numbers only. The check
    # reads the numbers of ``text`` with check.numbering instead, which also sees
    # "1 bis." and the numbers it cannot check (citation_verifier.read_numbering).
    paragraphs: tuple[str, ...]


class TextSource(Protocol):
    """Where ``check`` reads the official texts (CELLAR, or a fake in tests)."""

    def versions(self, celex: str) -> list[Version]: ...

    def articles(self, version: Version, lang: str) -> list[ArticleText]: ...


def _italian_date(iso: str) -> str:
    year, month, day = iso.split("-")
    return f"{day}/{month}/{year}"


def find_article(articles: list[ArticleText], key: str) -> ArticleText | None:
    """The article with this key ("art:19a" also finds "Art. 19 bis")."""
    return next((a for a in articles if same_article(a.key, key)), None)


def assemble_articles(chunks: list[LegalChunk]) -> list[ArticleText]:
    """One ArticleText per article, recital and annex, from the chunker's output.

    A long article is split into chunks that each repeat its heading lines
    ("Articolo 50", its title); the repeats are dropped so the rebuilt text is
    the same however a version happens to be split. Consolidation marks
    ("▼M1") are removed: they would break quotes and change the fingerprint of
    a provision whose words did not change.
    """
    groups: dict[str, list[str]] = {}
    for chunk in chunks:
        label = str(chunk.metadata.get("article") or "").strip()
        if label and parse_article(label) is not None:
            groups.setdefault(label, []).append(chunk.text)
    articles: list[ArticleText] = []
    for label, texts in groups.items():
        first = texts[0].split("\n")
        lines = list(first)
        for text in texts[1:]:
            part = text.split("\n")
            i = 0
            while i < min(len(part), len(first)) and part[i].strip() == first[i].strip():
                i += 1
            lines.extend(part[i:])
        body = _CONSOLIDATION_MARKS.sub("", "\n".join(lines))
        body = re.sub(r"[ \t]+(?=\n)|(?<=\n)[ \t]+", "", body)
        body = re.sub(r"[ \t]{2,}", " ", body)
        body = re.sub(r"\n{2,}", "\n", body).strip()
        paragraphs = tuple(dict.fromkeys(_PARAGRAPH_RE.findall(body)))
        key = parse_article(label)
        if key is not None:
            articles.append(ArticleText(key, label, body, paragraphs))
    return articles


def titles_not_read(
    html: str, chunks: list[LegalChunk], articles: list[ArticleText]
) -> frozenset[str]:
    """The articles and annexes that have a title in ``html`` and no text in ``articles``.

    The check cannot say that these do not exist. An article that the act writes into
    another one ("«Articolo 4 bis") is not the act's own: left out.
    """
    quoted = {parse_article(c.metadata.get("quoted_article")) for c in chunks}
    read = [*quoted, *(a.key for a in articles)]
    found = set()
    for m in _TITLE_RE.finditer(html):
        title = " ".join(unescape(re.sub(r"<[^>]+>", " ", m.group("title"))).split())
        if len(title) <= 40 and _TITLE_WORD_RE.match(title) and title[0] not in "«“‘\"'":
            found.add(parse_article(title))
    return frozenset(key for key in found if key and not any(same_article(key, r) for r in read))


def _read_validity(path: Path) -> tuple[dict[str, list[dict[str, str]]] | None, datetime]:
    """The rows kept in the cache for ``validity`` and when they were asked for."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        asked = datetime.fromisoformat(str(data["asked_at"]))
        rows = {
            name: [{str(k): str(v) for k, v in row.items()} for row in data[name]]
            for name in ("ends", "acts")
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None, datetime.now(UTC)
    return rows, asked


# A CELEX identifier: it names the files of the cache, and a lock file received from
# somebody else may hold anything in its place ("../elsewhere/x").
_CELEX_RE = re.compile(r"[0-9A-Z][0-9A-Z()_-]{4,39}")


class CellarTextSource:
    """Official texts from CELLAR, with an on-disk cache."""

    VERSIONS_TTL = timedelta(days=1)
    # Some consolidated versions have no XHTML text in CELLAR (02024R1689-20240712 in
    # Italian, 404): remembered for a week instead of asked again on every check.
    MISSING_TTL = timedelta(days=7)
    # A consolidated text dated within this time of the act's own date is the
    # snapshot of the act as published (the Data Act: act of 13 December 2023,
    # "consolidated" on 22 December 2023, the day of the Official Journal).
    INITIAL_WINDOW = timedelta(days=60)

    def __init__(self, cache_dir: Path, client: EurLexClient | None = None) -> None:
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._client = client or EurLexClient(request_delay=0.5)
        self._articles: dict[tuple[str, str], list[ArticleText]] = {}
        self._not_read: dict[tuple[str, str], frozenset[str]] = {}
        self._unavailable: dict[tuple[str, str], str] = {}
        # base CELEX -> ISO date of the list of versions used, when CELLAR could
        # not be asked today and an older list was read from the cache.
        self.stale: dict[str, str] = {}
        # Questions in a row about the end of an act that CELLAR did not answer: after two it
        # is not asked again in this run, because each one that fails takes seconds.
        self._unanswered = 0

    def validity(self, celex: str, today: str) -> Validity:
        """Whether the act is still in force on ``today`` (ISO), as CELLAR says."""
        base = celex_utils.base_celex(celex)
        if not _CELEX_RE.fullmatch(base):
            return Validity(UNREACHABLE)
        path = self.cache_dir / f"{base}.validity.json"
        rows, asked = _read_validity(path)
        answered = rows is not None and datetime.now(UTC) - asked < self.VERSIONS_TTL
        if not answered:
            fresh = self._ask_validity(base)
            if fresh is not None:
                rows, answered = fresh, True
                data = {"asked_at": datetime.now(UTC).isoformat(), **fresh}
                path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        found = Validity(UNREACHABLE) if rows is None else decide(rows, base, today)
        # An older answer is still good for a repeal, which is not undone. That some days ago the
        # act was in force, or was not in CELLAR, does not say how it is today.
        return found if answered or found.ended or found.limited else Validity(UNREACHABLE)

    def _ask_validity(self, base: str) -> dict[str, list[dict[str, str]]] | None:
        if self._unanswered >= 2:
            return None
        try:
            rows = self._client.fetch_validity(base)
        except Exception:  # noqa: BLE001 - the check says that CELLAR did not answer
            self._unanswered += 1
            return None
        self._unanswered = 0
        return rows

    def versions(self, celex: str) -> list[Version]:
        base = celex_utils.base_celex(celex)
        if not _CELEX_RE.fullmatch(base):
            raise TextUnavailableError(f"{celex!r} non è un identificativo CELEX")
        path = self.cache_dir / f"{base}.versions.json"
        cached: dict[str, object] | None = None
        if path.exists():
            try:
                cached = json.loads(path.read_text(encoding="utf-8"))
                asked = datetime.fromisoformat(str(cached["asked_at"]))
            except (ValueError, KeyError, TypeError):
                cached = None
        if cached is not None and "act_date" in cached:
            if datetime.now(UTC) - asked < self.VERSIONS_TTL:
                return self._build(base, cached)
        try:
            ids = self._client.list_consolidated_celex(base)
        except Exception as e:
            if cached is None:
                raise TextUnavailableError(
                    f"CELLAR non ha risposto: manca l'elenco delle versioni di {base}"
                ) from e
            # CELLAR cannot be asked now: yesterday's list is better than no check,
            # and the report says which list was used.
            self.stale[base] = asked.date().isoformat()
            return self._build(base, cached)
        fresh: dict[str, object] = {
            "asked_at": datetime.now(UTC).isoformat(),
            "ids": ids,
            "act_date": self._act_date(base, cached),
        }
        path.write_text(json.dumps(fresh), encoding="utf-8")
        self.stale.pop(base, None)
        return self._build(base, fresh)

    def _act_date(self, base: str, cached: dict[str, object] | None) -> str | None:
        """ISO date of the act itself (it never changes: asked once, then cached)."""
        known = (cached or {}).get("act_date")
        if isinstance(known, str) and known:
            return known
        try:
            value = self._client.fetch_regulation_metadata(base).date_document
        except Exception:  # noqa: BLE001 - the date only refines a label
            return None
        text = str(value or "")[:10]
        try:
            datetime.fromisoformat(text)
        except ValueError:
            return None
        return text

    def _build(self, base: str, cached: dict[str, object]) -> list[Version]:
        raw_ids = cached.get("ids")
        ids = [str(i) for i in raw_ids] if isinstance(raw_ids, list) else []
        act_date = cached.get("act_date")
        versions = [Version(base, None)]
        for celex in ids:
            as_of = celex_utils.consolidated_as_of(celex)
            versions.append(Version(celex, as_of, self._is_initial(as_of, act_date)))
        return versions

    def _is_initial(self, as_of: str | None, act_date: object) -> bool:
        if not as_of or not isinstance(act_date, str) or not act_date:
            return False
        try:
            gap = datetime.fromisoformat(as_of) - datetime.fromisoformat(act_date)
        except ValueError:
            return False
        return timedelta(0) <= gap <= self.INITIAL_WINDOW

    def articles(self, version: Version, lang: str) -> list[ArticleText]:
        lang = celex_utils.normalize_lang(lang, "IT")
        memo = (version.celex, lang)
        if memo in self._unavailable:
            raise TextUnavailableError(self._unavailable[memo])
        if memo not in self._articles:
            cached = self._parsed(version.celex, lang)
            if cached is not None:
                self._articles[memo], self._not_read[memo] = cached
                return self._articles[memo]
            try:
                html = self._html(version.celex, lang)
            except TextUnavailableError as e:
                self._unavailable[memo] = str(e)
                raise
            act = get_tracked_act(version.celex)
            chunker = EURLexHTMLChunker(
                version.celex,
                act.framework if act else "OTHER",
                lang,
                eli_type=act.eli_type if act else None,
            )
            chunks = chunker.chunk_html(html)
            self._articles[memo] = assemble_articles(chunks)
            self._not_read[memo] = titles_not_read(html, chunks, self._articles[memo])
            self._keep_parsed(version.celex, lang, self._articles[memo], self._not_read[memo])
        return self._articles[memo]

    def not_read(self, version: Version, lang: str) -> frozenset[str]:
        """The articles and annexes of the text that ``articles`` does not give."""
        lang = celex_utils.normalize_lang(lang, "IT")
        self.articles(version, lang)
        return self._not_read[(version.celex, lang)]

    # ─── Parsed articles on disk ──────────────────────────────────────
    # Parsing the XHTML of a large act takes seconds; the articles it gives are
    # kept next to it. The file name carries PARSER_VERSION, and the file the
    # size of the XHTML it was parsed from: a new parser or a new download
    # makes the check parse again. A file that cannot be read is parsed again
    # and written over.

    def _parsed_path(self, celex: str, lang: str) -> Path:
        return self.cache_dir / f"{celex}.{lang}.articles-v{PARSER_VERSION}.json"

    def _parsed(self, celex: str, lang: str) -> tuple[list[ArticleText], frozenset[str]] | None:
        path = self._parsed_path(celex, lang)
        source = self.cache_dir / f"{celex}.{lang}.xhtml"
        try:
            if not path.exists() or not source.exists():
                return None
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("parser") != PARSER_VERSION:
                return None
            if data.get("xhtml_bytes") != source.stat().st_size:
                return None
            articles = [
                ArticleText(
                    str(item["key"]),
                    str(item["label"]),
                    str(item["text"]),
                    tuple(str(p) for p in item["paragraphs"]),
                )
                for item in data["articles"]
            ]
            return articles, frozenset(str(key) for key in data["not_read"])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None

    def _keep_parsed(
        self, celex: str, lang: str, articles: list[ArticleText], not_read: frozenset[str]
    ) -> None:
        path = self._parsed_path(celex, lang)
        source = self.cache_dir / f"{celex}.{lang}.xhtml"
        partial = path.with_name(f"{path.name}.{os.getpid()}-{threading.get_ident()}.tmp")
        try:
            data = {
                "parser": PARSER_VERSION,
                "xhtml_bytes": source.stat().st_size,
                "not_read": sorted(not_read),
                "articles": [
                    {
                        "key": a.key,
                        "label": a.label,
                        "text": a.text,
                        "paragraphs": list(a.paragraphs),
                    }
                    for a in articles
                ],
            }
            partial.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            os.replace(partial, path)
        except OSError:
            # A cache that cannot be written only costs the next parse.
            with contextlib.suppress(OSError):
                partial.unlink(missing_ok=True)

    def _html(self, celex: str, lang: str) -> str:
        path = self.cache_dir / f"{celex}.{lang}.xhtml"
        if path.exists():
            return path.read_text(encoding="utf-8")
        missing = self.cache_dir / f"{celex}.{lang}.missing"
        no_text = f"CELLAR non ha il testo di {celex} in {lang}"
        if missing.exists():
            marked = datetime.fromtimestamp(missing.stat().st_mtime, UTC)
            if datetime.now(UTC) - marked < self.MISSING_TTL:
                raise TextUnavailableError(no_text)
        try:
            html = self._client.download_full_text_html(celex, lang)
        except Exception as e:
            raise TextUnavailableError(f"testo di {celex} non disponibile: {e}")
        if not html:
            missing.write_text(datetime.now(UTC).isoformat(), encoding="utf-8")
            raise TextUnavailableError(no_text)
        path.write_text(html, encoding="utf-8")
        return html
