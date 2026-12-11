"""Read the AI Act provisions of the pilot on CELLAR with NormaAI's own source, and lock them.

Run from the repository root, in NormaAI's environment (it imports ``src``), with
all the articles of the pilot, as in README.md: the lock files it writes keep only
the articles given.

    poetry run python pilots/ai_act_solver/fetch_texts.py 113 111 4 4a 5 6 7 10 50 78 101 102 103 104 105 106 107 108 109 110 --modifica 4

The texts are read with ``CellarTextSource`` (src/document_check/official.py),
the same code the document check uses, into a cache folder of the pilot's own
(``pilots/ai_act_solver/.cache``, ignored by git), so a first run downloads them
on the day. It writes, under ``texts/``:

- ``ai_act_20260727.norma-lock.json``: the articles asked for, in English and in
  Italian, as consolidated on 27 July 2026 (02024R1689-20260727), in the format of
  the lock file that ``scripts/check_document.py`` writes: ``--ricontrolla`` on it
  says whether a newer version in force came out since and, if so, whether these
  articles changed. Each entry also carries
  ``sha256_testo``, the SHA-256 of the exact text, which the solver side checks
  without NormaAI's code;
- ``ai_act_original.json``: the same articles as adopted in 2024 (32024R1689),
  only to compare the two texts;
- ``ai_act_20260727.structure.json``: which chapter and section every article
  of the consolidated English text is in, read from the XHTML, with that file's
  SHA-256;
- ``reg_2026_1744.norma-lock.json``, with ``--modifica``: articles of the amending
  act, Regulation (EU) 2026/1744, read by CELEX (its entry into force).

``sha256_xhtml`` is the SHA-256 of the XHTML file read as UTF-8 text with line
ends as LF (NormaAI keeps the file as text, so its bytes on disk depend on the
operating system); ``sha256_testo`` is the SHA-256 of an article's text as
NormaAI rebuilds it, UTF-8, LF.

EUR-Lex and CELLAR texts are documentation: only the Official Journal of the
European Union is authentic.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from src.document_check.check import fingerprint  # noqa: E402
from src.document_check.official import CellarTextSource, Version, find_article  # noqa: E402

BASE = "32024R1689"
CONSOLIDATED = "02024R1689-20260727"
AMENDING = "32026R1744"
LANGS = ("EN", "IT")
NAME = "Regolamento (UE) 2024/1689 (AI Act)"
AMENDING_NAME = "Regolamento (UE) 2026/1744 (Omnibus digitale sull'IA)"
NOTE = (
    "I testi di EUR-Lex e CELLAR non fanno fede: fa fede la Gazzetta ufficiale dell'Unione "
    "europea. EUR-Lex and CELLAR texts are documentation; only the Official Journal is authentic."
)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class _Structure(HTMLParser):
    """Chapter and section of every article, from the nesting of the XHTML's div ids."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str | None] = []
        self.articles: list[dict[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "div":
            return
        ident = dict(attrs).get("id")
        self.stack.append(ident)
        if ident and ident.startswith("art_") and "." not in ident:
            chapter = section = None
            for outer in self.stack[:-1]:
                if not outer or not outer.startswith("cpt_"):
                    continue
                parts = outer.split(".")
                chapter = parts[0][len("cpt_") :]
                section = parts[1][len("sct_") :] if len(parts) > 1 else section
            self.articles.append(
                {"article": ident[len("art_") :], "chapter": chapter, "section": section}
            )

    def handle_endtag(self, tag: str) -> None:
        if tag == "div" and self.stack:
            self.stack.pop()


def structure(xhtml: str) -> list[dict[str, str | None]]:
    parser = _Structure()
    parser.feed(xhtml)
    return parser.articles


def entry(
    version: Version,
    lang: str,
    article_key: str,
    source: CellarTextSource,
    act: str = BASE,
    name: str = NAME,
) -> dict:
    articles = source.articles(version, lang)
    article = find_article(articles, article_key)
    if article is None:
        raise SystemExit(f"{article_key} non c'è in {version.celex} ({lang})")
    return {
        "fonte": "eurlex",
        "atto": act,
        "nome": name,
        "versione": version.celex,
        "consolidato_al": version.as_of,
        "articolo": article.label,
        "chiave": article.key,
        "lingua": lang,
        "impronta": fingerprint(article.text),
        "sha256_testo": sha256(article.text),
        "testo": article.text,
        "paragrafi": list(article.paragraphs),
        "url": version.url(lang),
        "riferimenti": [f"Article {article_key.split(':', 1)[1]}"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("articoli", nargs="+", help="numeri degli articoli: 113 111 4a ...")
    parser.add_argument(
        "--modifica", nargs="*", default=[], help="articoli del regolamento (UE) 2026/1744: 4"
    )
    parser.add_argument("--cache", type=Path, default=HERE / ".cache" / "cellar")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    source = CellarTextSource(args.cache)
    versions = {v.celex: v for v in source.versions(BASE)}
    print("Versioni su CELLAR:", ", ".join(versions))
    if CONSOLIDATED not in versions:
        raise SystemExit(f"CELLAR non elenca {CONSOLIDATED}")
    consolidated, original = versions[CONSOLIDATED], versions[BASE]
    keys = [f"art:{a.lower()}" for a in args.articoli]
    read_at = datetime.now(UTC).isoformat(timespec="seconds")

    texts = HERE / "texts"
    texts.mkdir(exist_ok=True)
    meta_versions = []
    for version in (consolidated, original):
        files = {}
        for lang in LANGS:
            source.articles(version, lang)  # downloads the XHTML when it is not cached
            xhtml = (args.cache / f"{version.celex}.{lang}.xhtml").read_text(encoding="utf-8")
            files[lang] = {
                "url": version.url(lang),
                "sha256_xhtml": sha256(xhtml),
                "chars": len(xhtml),
            }
        meta_versions.append(
            {"celex": version.celex, "consolidato_al": version.as_of, "testi": files}
        )

    lock = {
        "documento": "Pilota: risolutore sugli articoli 111 e 113 dell'AI Act",
        "controllato_il": read_at[:10],
        "letto_il": read_at,
        "data_documento": None,
        "lingua": "EN",
        "nota": NOTE,
        "versioni": meta_versions[:1],
        "dipendenze": [entry(consolidated, lang, k, source) for k in keys for lang in LANGS],
    }
    (texts / "ai_act_20260727.norma-lock.json").write_text(
        json.dumps(lock, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    older = {
        "documento": "Pilota: gli stessi articoli nel testo adottato (solo per il confronto)",
        "letto_il": read_at,
        "nota": NOTE,
        "versioni": meta_versions[1:],
        "dipendenze": [
            entry(original, lang, k, source)
            for k in keys
            for lang in LANGS
            if find_article(source.articles(original, lang), k) is not None
        ],
    }
    (texts / "ai_act_original.json").write_text(
        json.dumps(older, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    xhtml_en = (args.cache / f"{CONSOLIDATED}.EN.xhtml").read_text(encoding="utf-8")
    shape = {
        "versione": CONSOLIDATED,
        "lingua": "EN",
        "sha256_xhtml": sha256(xhtml_en),
        "letto_il": read_at,
        "articoli": structure(xhtml_en),
    }
    (texts / "ai_act_20260727.structure.json").write_text(
        json.dumps(shape, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    if args.modifica:
        # Read by CELEX: the act as adopted, without asking CELLAR for its versions.
        amending = Version(AMENDING, None)
        files = {}
        for lang in LANGS:
            source.articles(amending, lang)
            xhtml = (args.cache / f"{AMENDING}.{lang}.xhtml").read_text(encoding="utf-8")
            files[lang] = {
                "url": amending.url(lang),
                "sha256_xhtml": sha256(xhtml),
                "chars": len(xhtml),
            }
        amended = {
            "documento": "Pilota: articoli del regolamento modificativo",
            "controllato_il": read_at[:10],
            "letto_il": read_at,
            "data_documento": None,
            "lingua": "EN",
            "nota": NOTE,
            "versioni": [{"celex": AMENDING, "consolidato_al": None, "testi": files}],
            "dipendenze": [
                entry(amending, lang, f"art:{a.lower()}", source, AMENDING, AMENDING_NAME)
                for a in args.modifica
                for lang in LANGS
            ],
        }
        (texts / "reg_2026_1744.norma-lock.json").write_text(
            json.dumps(amended, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        lock["dipendenze"] += amended["dipendenze"]  # only for the lines printed below
    for e in lock["dipendenze"]:
        print(
            f"{e['versione']} {e['lingua']} {e['articolo']}: {e['impronta'][:19]}… {len(e['testo'])} car."
        )
    print(
        f"Struttura: {len(shape['articoli'])} articoli; XHTML EN sha256 {shape['sha256_xhtml'][:16]}…"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
