"""Check every quote of a logical form with NormaAI's citation verifier, and write a receipt.

Run from the repository root, in NormaAI's environment (it imports ``src``):

    poetry run python pilots/ai_act_solver/verify_quotes.py pilots/ai_act_solver/forms/form_a.py

The form's ``CLAUSES`` literal is read without running the file (``ast``), so this
needs neither z3 nor the form's code. Each quote goes to
``src.agents.citation_verifier.verify_citation`` with the article it names, against
the locked English text of ``texts/*.norma-lock.json`` (whose SHA-256 is checked
first, and whose NormaAI fingerprint is computed again). A quote passes only when
the verifier finds it word for word (``match == "exact"``) in the article it names
(``level == "article"``). The receipt, ``receipts/quotes_<form>.json``, records
for each clause the quote's SHA-256, the article's fingerprint and the outcome, and
the SHA-256 of the form file: the solver side refuses a form whose receipt is
missing, failed, or older than the file.
"""

from __future__ import annotations

import ast
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from src.agents.citation_verifier import verify_citation  # noqa: E402
from src.document_check.check import fingerprint  # noqa: E402

LOCKS = (
    HERE / "texts" / "ai_act_20260727.norma-lock.json",
    HERE / "texts" / "reg_2026_1744.norma-lock.json",
)
# A clause with "version": "original" is checked against the act as adopted in 2024.
ORIGINAL = HERE / "texts" / "ai_act_original.json"


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def clauses_of(path: Path) -> dict[str, dict[str, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "CLAUSES" for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise SystemExit(f"{path}: nessun CLAUSES")


def locked(paths: tuple[Path, ...] = LOCKS) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for path in paths:
        lock = json.loads(path.read_text(encoding="utf-8"))
        for entry in lock["dipendenze"]:
            if entry["lingua"] != "EN":
                continue
            if sha256(entry["testo"]) != entry["sha256_testo"]:
                raise SystemExit(f"{path.name}: {entry['articolo']} non ha più l'impronta")
            if fingerprint(entry["testo"]) != entry["impronta"]:
                raise SystemExit(f"{path.name}: {entry['articolo']}, impronta NormaAI diversa")
            number = entry["chiave"].split(":", 1)[1]
            key = number if entry["atto"] == "32024R1689" else f"1744:{number}"
            out[key] = entry
    return out


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 1:
        raise SystemExit("uso: verify_quotes.py <form.py>")
    form = Path(args[0])
    texts = locked()
    original = locked((ORIGINAL,))
    results = []
    for cid, clause in clauses_of(form).items():
        source = original if clause.get("version") == "original" else texts
        entry = source.get(str(clause["article"]))
        if entry is None:
            results.append({"clausola": cid, "esito": "articolo non bloccato"})
            continue
        chunk = {
            "text": entry["testo"],
            "celex": entry["atto"],
            "article": entry["articolo"],
            "framework": entry["atto"],
        }
        citation = {
            "framework": entry["atto"],
            "reference": entry["articolo"],
            "quote_snippet": clause["quote"],
        }
        result = verify_citation(citation, [chunk])
        ok = result.verified and result.match == "exact" and result.level == "article"
        results.append(
            {
                "clausola": cid,
                "articolo": entry["articolo"],
                "versione": entry["versione"],
                "impronta_articolo": entry["impronta"],
                "sha256_citazione": sha256(clause["quote"]),
                "esito": "verificata" if ok else "non verificata",
                "match": result.match,
                "level": result.level,
                "paragrafo": result.paragraph,
                "testo_ufficiale": result.official_quote,
                "quasi": result.near_quote,
                "differenze": result.differences,
            }
        )
    failed = [r for r in results if r["esito"] != "verificata"]
    receipt = {
        "forma": form.name,
        "sha256_forma": hashlib.sha256(form.read_bytes()).hexdigest(),
        "verificato_il": datetime.now(UTC).isoformat(timespec="seconds"),
        "verificatore": "src.agents.citation_verifier.verify_citation (NormaAI)",
        "esito": "tutte verificate" if not failed else f"{len(failed)} non verificate",
        "clausole": results,
    }
    out = HERE / "receipts"
    out.mkdir(exist_ok=True)
    (out / f"quotes_{form.stem}.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    for r in results:
        print(
            f"{r['esito']:>15}  {r['clausola']}  {r.get('articolo', '')} {r.get('paragrafo') or ''}"
        )
    print(
        f"{receipt['esito']} ({len(results)} clausole); ricevuta: receipts/quotes_{form.stem}.json"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
