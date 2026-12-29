"""Check a document's legal references against the official texts in force.

"Controlla un documento" from the command line (src/document_check). From the
repository root:

    python scripts/check_document.py informativa.docx
    python scripts/check_document.py nota_cliente.pdf --data 2026-03-15
    python scripts/check_document.py --ricontrolla informativa.norma-lock.json

EU acts are read on CELLAR (Publications Office of the EU), Italian acts on
Normattiva, article by article (open data API, licence CC BY 4.0). The first
run writes, next to the document, an HTML report and a lock file (the
provisions the document cites, with today's text). --ricontrolla compares a
lock file with the texts in force and writes a report of what changed.

Texts are cached in ~/.cache/normaai/cellar (Italian articles in its
"normattiva" folder), or in $NORMAAI_TEXT_CACHE. The first check of an EU act
downloads it (about 5 s); an Italian article takes about half a second.

Formats: .docx, .pdf, .html, .txt, .md. Of a .docx the check reads also the
footnotes and endnotes, the headers and footers and the text boxes; a reference
found there says where it is ("nota a piè di pagina 2"). The report says what was
not read: comments, images, embedded objects, text deleted with tracked changes.
"""

import argparse
import json
import logging
import os
import re
import shutil
import sys
from datetime import date
from pathlib import Path
from typing import Any, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.document_check.check import UNAVAILABLE, build_lock, check_text, recheck  # noqa: E402
from src.document_check.extract import (  # noqa: E402
    DocumentTextError,
    UnsupportedFormatError,
    load_document,
)
from src.document_check.report import (  # noqa: E402
    render_html,
    render_recheck_html,
    summary_lines,
    where,
)
from src.document_check.sources import default_cache_dir, default_source  # noqa: E402

LOCK_SUFFIX = ".norma-lock.json"

NOT_REACHED = (
    "Non ho potuto leggere nessun testo ufficiale: controlla la connessione a internet e rilancia "
    "il comando. Se internet funziona, sono EUR-Lex o Normattiva a non rispondere: riprova più "
    "tardi."
)

EPILOG = """\
esiti:
  da correggere   Citazione superata (corrisponde solo a un testo precedente);
                  Affermazione superata (una frase dice, con parole sue, una regola
                  cambiata: per esempio una data dell'AI Act spostata dall'Omnibus
                  digitale; il report mostra il testo vigente che la dice oggi);
                  Cambiato dopo la data del documento (con --data, anche per le
                  affermazioni scritte prima della modifica);
                  Non esiste nel testo vigente (articolo, paragrafo o comma);
                  Citazione diversa dal testo ufficiale (con le parole diverse);
                  Citazione non trovata; Citazione in un altro paragrafo (o comma)
  da controllare  Citazione in un altro articolo; Testo ufficiale non raggiungibile;
                  Versione più recente non leggibile; Affermazione da controllare (il
                  testo vigente letto non conferma la modifica); Estremi dell'atto da
                  controllare; Articolo letto solo in parte; Modifica pubblicata, non
                  ancora in vigore; Sentenza della Corte costituzionale in nota;
                  Atto non indicato
  a posto         Riferimento valido; Citazione verificata
  fuori copertura Atto che il controllo non legge (leggi regionali, decreti ministeriali,
                  circolari, allegati; i trattati dell'Unione, la Carta dei diritti
                  fondamentali e la CEDU; ciò che il controllo non conosce: un contratto
                  collettivo, un regolamento aziendale, un altro contratto)

I testi di EUR-Lex e di Normattiva non sono ufficiali: fanno fede la Gazzetta ufficiale
dell'Unione europea e la Gazzetta Ufficiale. Testi italiani: Normattiva, licenza CC BY 4.0.
"""


# The package that gives the module a reader imports, where the two names differ.
_PACKAGES = {"docx": "python-docx", "bs4": "beautifulsoup4"}


def _beside(path: Path, suffix: str) -> Path:
    name = path.name[: -len(LOCK_SUFFIX)] if path.name.endswith(LOCK_SUFFIX) else path.stem
    return path.with_name(name + suffix)


def _stop(message: str) -> NoReturn:
    """End the command with what went wrong, in words: no traceback, no usage text."""
    print(f"check_document.py: {message}", file=sys.stderr)
    raise SystemExit(2)


# What every provision of a lock file has, and the re-check reads.
_ENTRY_KEYS = ("atto", "nome", "versione", "articolo", "chiave", "impronta")
# An act of the Union (CELEX) or an Italian one (URN of Normattiva).
_ACT_RE = re.compile(r"[0-9A-Z][0-9A-Z()_-]{4,39}|urn:nir:[\w.:;~!=@,-]+")


def _is_a_lock(lock: object) -> bool:
    """Whether ``lock`` has the shape of a lock file written by this command.

    The file may come from somebody else: its acts name files of the cache.
    """
    if not isinstance(lock, dict) or not isinstance(lock.get("dipendenze"), list):
        return False
    checked_on = lock.get("controllato_il")
    if checked_on is not None:
        try:
            date.fromisoformat(checked_on)
        except (TypeError, ValueError):
            return False
    return all(
        isinstance(entry, dict)
        and all(isinstance(entry.get(key), str) for key in _ENTRY_KEYS)
        and _ACT_RE.fullmatch(entry["atto"])
        for entry in lock["dipendenze"]
    )


def _writable(path: Path, what: str) -> None:
    """Stop before the check when ``path`` cannot be written: its folder does not exist."""
    if not path.parent.is_dir():
        _stop(f"non posso scrivere {what} {path}: la cartella {path.parent} non esiste")


def _shown(path: Path) -> str:
    """``path`` as it is written in a command: between quotation marks when it needs them."""
    return f'"{path}"' if re.search(r"[^\w.:/\\-]", str(path)) else str(path)


def _recheck_command(lock_path: Path) -> str:
    """The command that checks ``lock_path`` again, with the Python that runs this one."""
    python = Path(sys.executable)
    name = python.with_suffix("") if python.suffix.lower() == ".exe" else python
    called = shutil.which("python")
    if name.is_relative_to(Path.cwd()):
        shown = _shown(name.relative_to(Path.cwd()))
    elif called and Path(called).resolve() == python.resolve():
        shown = "python"  # the one the reader calls
    else:
        shown = _shown(name)  # "python" alone would be one without the packages
    if shown.startswith('"') and os.name == "nt":
        shown = f"& {shown}"  # or PowerShell only prints a path between quotation marks
    script = Path(sys.argv[0])
    if script.name != "check_document.py":
        script = Path("scripts") / "check_document.py"
    return f"{shown} {_shown(script)} --ricontrolla {_shown(lock_path)}"


def _keep_the_older(lock_path: Path, lock: dict[str, Any], unreachable: set[str]) -> bool:
    """Whether the file already at ``lock_path`` holds provisions of acts that could not be
    read today: written over, it would forget them."""
    try:
        older = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not _is_a_lock(older):
        return False
    now = {(entry["nome"], entry["chiave"]) for entry in lock["dipendenze"]}
    return any(
        entry["nome"] in unreachable and (entry["nome"], entry["chiave"]) not in now
        for entry in older["dipendenze"]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Controlla i riferimenti di legge di un documento sui testi in vigore: norme UE "
            "(EUR-Lex) e norme italiane (Normattiva)."
        ),
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("documento", nargs="?", type=Path, help="il documento da controllare")
    parser.add_argument(
        "--data", help="data del documento (AAAA-MM-GG): segnala cosa è cambiato dopo"
    )
    parser.add_argument(
        "--lingua",
        choices=["it", "en"],
        help="lingua dei testi UE (di solito si capisce); i testi italiani sono in italiano",
    )
    parser.add_argument("--report", type=Path, help="file HTML del report")
    parser.add_argument("--lock", type=Path, help="file delle disposizioni citate")
    parser.add_argument(
        "--ricontrolla", type=Path, metavar="LOCK", help="ricontrolla un file delle disposizioni"
    )
    parser.add_argument(
        "--cache",
        type=Path,
        default=default_cache_dir(),
        help="cartella dei testi scaricati (UE e, nella sottocartella normattiva, italiani)",
    )
    args = parser.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    source = default_source(args.cache)
    today = date.today().isoformat()
    # The PDF reader logs what it finds wrong before it gives up: the line below says it.
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    # A text that could not be read is said in the report, where it matters.
    logging.getLogger("src.crawler").setLevel(logging.CRITICAL)
    logging.getLogger("src.nlp").setLevel(logging.ERROR)

    if args.ricontrolla:
        if not args.ricontrolla.is_file():
            _stop(f"non trovo il file delle disposizioni {args.ricontrolla}")
        try:
            lock = json.loads(args.ricontrolla.read_text(encoding="utf-8"))
        except ValueError:
            lock = None
        if not _is_a_lock(lock):
            _stop(f"{args.ricontrolla} non è un file delle disposizioni scritto da questo comando")
        report = args.report or _beside(args.ricontrolla, ".ricontrollo.html")
        _writable(report, "il report")
        changes = recheck(lock, source)
        report.write_text(render_recheck_html(lock, changes, today), encoding="utf-8")
        for change in changes:
            entry = change.entry
            print(f"- {entry['nome']}, {entry['articolo']}: {change.code}")
        if not changes:
            print("Il file non registra nessuna disposizione: niente da ricontrollare.")
        elif all(change.code == "non_disponibile" for change in changes):
            print(NOT_REACHED)
        print(f"Report: {report}")
        return 0

    if args.documento is None:
        parser.error("indica un documento, oppure --ricontrolla con un file delle disposizioni")
    if args.data:
        try:
            date.fromisoformat(args.data)
        except ValueError:
            _stop("--data vuole una data AAAA-MM-GG, per esempio 2026-03-01")

    if not args.documento.is_file():
        _stop(f"non trovo il documento {args.documento}")
    report = args.report or _beside(args.documento, ".controllo.html")
    lock_path = args.lock or _beside(args.documento, LOCK_SUFFIX)
    _writable(report, "il report")
    _writable(lock_path, "il file delle disposizioni")
    suffix = args.documento.suffix.lower()
    try:
        document = load_document(args.documento)
    except UnsupportedFormatError as e:
        _stop(f"{e}. Formati letti: .docx, .pdf, .html, .txt, .md")
    except DocumentTextError as e:
        _stop(f"non riesco a leggere {args.documento}: {e}")
    except ImportError as e:
        package = _PACKAGES.get(e.name or "", e.name)
        _stop(f"per leggere un file {suffix} serve il pacchetto Python {package}")
    except Exception:  # noqa: BLE001 - whatever the parser raises, the file is not what it says
        if args.documento.stat().st_size == 0:
            _stop(f"il documento {args.documento} è vuoto")
        _stop(f"non riesco a leggere {args.documento}: non sembra un file {suffix} valido")
    if not document.text.strip():
        # A Word file that holds nothing, not even a picture, is as empty as one of 0 bytes.
        if args.documento.stat().st_size == 0 or (suffix == ".docx" and not document.unread):
            _stop(f"il documento {args.documento} è vuoto")
        why = ""
        pictures = any(item.endswith((" immagine", " immagini")) for item in document.unread)
        if suffix == ".pdf" or pictures:
            why = ": se è fatto di immagini, come una scansione, va prima convertito in testo"
        if document.unread:
            why += f" (non ho letto: {', '.join(document.unread)})"
        _stop(f"nel documento {args.documento} non c'è testo da leggere{why}")
    check = check_text(
        document.text,
        source,
        document=args.documento.name,
        lang=args.lingua,
        document_date=args.data,
        today=today,
        parts=document.parts,
        unread=document.unread,
    )
    lock = build_lock(check)
    not_read = [f for f in check.findings if f.status == UNAVAILABLE]
    kept = _keep_the_older(lock_path, lock, {f.act_name for f in not_read})
    # With no text read, a file that says "nothing to watch" would be false.
    written = not kept and bool(lock["dipendenze"] or not not_read)
    if written:
        lock_path.write_text(json.dumps(lock, ensure_ascii=False, indent=2), encoding="utf-8")
    report.write_text(
        render_html(
            check,
            _shown(lock_path) if written else None,
            _recheck_command(lock_path) if written else None,
        ),
        encoding="utf-8",
    )
    print("\n".join(summary_lines(check)))
    if check.own_articles:
        own = ", ".join(f"{ref.raw} ({where(ref)})" for ref in check.own_articles)
        print(f"Articoli del documento, non controllati: {own}")
    if not_read and not any(f.version for f in check.findings):
        print(NOT_REACHED)
    print(f"Report: {report}")
    if written:
        print(f"Disposizioni citate: {lock_path}")
    elif kept:
        print(f"Disposizioni citate: non ho riscritto {lock_path}, perché oggi mancano dei testi")
    else:
        print("Disposizioni citate: nessun file, perché non ho letto nessun testo")
    return 0


if __name__ == "__main__":
    sys.exit(main())
