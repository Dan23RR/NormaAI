"""The solver side of the pilot: load a logical form, check it, compare two forms.

A form is a Python file (see ``forms/README.md``) with:

- ``CLAUSES``: a dict literal, clause id -> {"article", "where", "quote"}; every quote is
  a passage of the locked English text, word for word;
- ``RULES``: the rules of Article 113 (``vocab.Rule``), each with the id of its clause;
- ``binding(unit, case, applies)``: Article 111 read with Article 113, a z3 formula;
- ``BINDING_USES``: the clause ids ``binding`` relies on;
- optionally ``READINGS`` (name -> allowed values, the first is the default) and a
  module-level dict ``reading`` that the engine fills before asking.

Usage, with the solver's Python (z3-solver 4.16), from ``pilots/ai_act_solver``:

    python solver/engine.py check forms/form_b.py
    python solver/engine.py compare forms/form_a.py forms/form_b.py

``check`` verifies the form's shape, that every clause is used, that every date the
form writes appears in a quote, and that every quote is in the locked text (a quick
self-check; the citation check that counts is NormaAI's, ``verify_quotes.py``).
``compare`` lists, for every unit, cases where the two forms answer differently.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import itertools
import json
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any

import z3

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import ModuleType

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent
sys.path.insert(0, str(HERE))

from vocab import BINDING_UNITS, NEVER, UNITS, Case, D, Rule, iso  # noqa: E402

LOCKS = (
    PILOT / "texts" / "ai_act_20260727.norma-lock.json",
    PILOT / "texts" / "reg_2026_1744.norma-lock.json",
)
# The act as adopted in 2024: for the quotes marked "version": "original".
ORIGINAL = (PILOT / "texts" / "ai_act_original.json",)
MONTHS = (
    "January February March April May June July August September October November December"
).split()

# Tri-state answer of Article 113 for a unit and a case.
GAP, CONFLICT, APPLIES, NOT_YET = 0, 1, 2, 3
STATE = {
    GAP: "no answer",
    CONFLICT: "two answers",
    APPLIES: "applies",
    NOT_YET: "does not apply yet",
}

# Questions are asked about days on which the consolidated text is the law: from the
# entry into force of Regulation (EU) 2026/1744 (its Article 4, and the date of the
# consolidated version 02024R1689-20260727). Placing dates may be earlier.
QUESTION_FROM = D("2026-07-27")


def in_question(case: Case) -> z3.BoolRef:
    """The cases every question ranges over."""
    return z3.And(case.well_formed(), case.day >= QUESTION_FROM)


def relevant(unit: str, case: Case) -> z3.BoolRef:
    """The cases for which ``binding(unit)`` is asked: whom the unit's duties concern.

    This only narrows the questions (Chapter V is asked about providers of models,
    Article 50(2) about providers of systems generating synthetic content, the sections
    on high-risk systems about the systems of Article 6), it does not answer them.
    """
    system = z3.Not(case.gpai_model)
    if unit == "Ch.V":
        return z3.And(case.gpai_model, case.role == 0)
    if unit == "Art.50(2)":
        return z3.And(system, case.synthetic, case.role == 0)
    annex_i = z3.And(case.annex_I, case.third_party)
    if unit in ("Ch.III.S2", "Ch.III.S3"):
        listed = z3.And(case.annex_III, z3.Or(z3.Not(case.derogation), case.profiling))
        return z3.And(system, z3.Or(annex_i, listed))
    if unit in ("Ch.III.S1", "Ch.III.S5"):
        return z3.And(system, z3.Or(annex_i, case.annex_III))
    return system


# ─── Texts ─────────────────────────────────────────────────────────────────────


def article_key(entry: dict[str, Any]) -> str:
    """ "113" for an AI Act article, "1744:4" for an article of Regulation (EU) 2026/1744."""
    number = str(entry["chiave"]).split(":", 1)[1]
    return number if entry["atto"] == "32024R1689" else f"1744:{number}"


def locked_texts(lang: str = "EN", paths: tuple[Path, ...] = LOCKS) -> dict[str, dict[str, Any]]:
    """The locked articles in ``lang``, by article key, after checking their SHA-256."""
    out: dict[str, dict[str, Any]] = {}
    for path in paths:
        if not path.exists():
            continue
        lock = json.loads(path.read_text(encoding="utf-8"))
        for entry in lock["dipendenze"]:
            if entry["lingua"] != lang:
                continue
            digest = hashlib.sha256(entry["testo"].encode("utf-8")).hexdigest()
            if digest != entry["sha256_testo"]:
                raise SystemExit(
                    f"{path.name}: il testo di {entry['articolo']} non ha più l'impronta"
                )
            out[article_key(entry)] = entry
    return out


def plain(text: str) -> str:
    """Text compared loosely: NFKC, ASCII quotes and dashes, one space, case folded."""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[‘’‚‛′`]", "'", text)
    text = re.sub(r"[“”„‟″]", '"', text)
    text = re.sub(r"[‐-―−]", "-", text)
    return " ".join(text.split()).casefold()


def day_words(day_iso: str) -> str:
    d = date.fromisoformat(day_iso)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


# ─── Forms ─────────────────────────────────────────────────────────────────────


def load_form(path: Path, reading: dict[str, str] | None = None) -> ModuleType:
    """Import the form at ``path`` (a fresh module each time) with the readings given."""
    name = f"form_{hashlib.sha256(str(path.resolve()).encode()).hexdigest()[:10]}"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"non riesco a leggere {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    choices = {k: v[0] for k, v in getattr(module, "READINGS", {}).items()}
    for key, value in (reading or {}).items():
        allowed = getattr(module, "READINGS", {}).get(key)
        if allowed is None or value not in allowed:
            raise SystemExit(f"{path.name}: lettura sconosciuta {key}={value}")
        choices[key] = value
    if hasattr(module, "reading"):
        module.reading.clear()
        module.reading.update(choices)
    return module


def readings_of(form: ModuleType) -> list[dict[str, str]]:
    """Every combination of the form's readings (one empty dict when it has none)."""
    options = getattr(form, "READINGS", {})
    keys = sorted(options)
    return [
        dict(zip(keys, combo, strict=True))
        for combo in itertools.product(*(options[k] for k in keys))
    ]


def _cond(fn: Callable[[Case], z3.BoolRef] | None, case: Case) -> z3.BoolRef:
    return z3.BoolVal(True) if fn is None else fn(case)


def active_rules(form: ModuleType, unit: str, case: Case) -> list[tuple[Rule, z3.BoolRef]]:
    """The rules of ``form`` for ``unit`` with the condition under which each one counts."""
    rules = [r for r in form.RULES if unit in r.units]
    specific = [r for r in rules if not r.general]
    general = [r for r in rules if r.general]
    displaced = (
        z3.Or([_cond(r.displaces, case) for r in specific]) if specific else z3.BoolVal(False)
    )
    active = [(r, z3.And(displaced, _cond(r.when, case))) for r in specific]
    active += [(r, z3.And(z3.Not(displaced), _cond(r.when, case))) for r in general]
    return active


def answer(form: ModuleType, unit: str, case: Case) -> dict[str, z3.ExprRef]:
    """Article 113 in ``form`` for ``unit``: gap, conflict, start day, applies, state."""
    active = active_rules(form, unit, case)
    if not active:
        gap: z3.BoolRef = z3.BoolVal(True)
    else:
        gap = z3.Not(z3.Or([a for _, a in active]))
    pairs = [
        z3.And(a1, a2)
        for (r1, a1), (r2, a2) in itertools.combinations(active, 2)
        if r1.start != r2.start
    ]
    conflict = z3.Or(pairs) if pairs else z3.BoolVal(False)
    start: z3.ArithRef = z3.IntVal(NEVER)
    for rule, cond in reversed(active):
        start = z3.If(cond, z3.IntVal(rule.start), start)
    applies = z3.And(z3.Not(gap), z3.Not(conflict), case.day >= start)
    state = z3.If(gap, GAP, z3.If(conflict, CONFLICT, z3.If(case.day >= start, APPLIES, NOT_YET)))
    return {"gap": gap, "conflict": conflict, "start": start, "applies": applies, "state": state}


def binding(form: ModuleType, unit: str, case: Case) -> z3.BoolRef:
    """Article 111 read with Article 113 in ``form``: must the operator comply on that day?"""

    def applies(u: str) -> z3.BoolRef:
        if u not in UNITS:
            raise SystemExit(f"unità sconosciuta: {u}")
        return answer(form, u, case)["applies"]

    return form.binding(unit, case, applies)


# ─── Receipts ──────────────────────────────────────────────────────────────────


def require_receipt(path: Path) -> dict[str, Any]:
    """The receipt of NormaAI's citation check for the form at ``path``, or stop.

    ``verify_quotes.py`` writes it; it must say every quote was verified and carry the
    SHA-256 of the file as it is now.
    """
    receipt_path = PILOT / "receipts" / f"quotes_{path.stem}.json"
    if not receipt_path.exists():
        raise SystemExit(f"{path.name}: manca la ricevuta delle citazioni ({receipt_path.name})")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt.get("esito") != "tutte verificate":
        raise SystemExit(f"{path.name}: citazioni non tutte verificate ({receipt.get('esito')})")
    if receipt.get("sha256_forma") != hashlib.sha256(path.read_bytes()).hexdigest():
        raise SystemExit(f"{path.name}: il file è cambiato dopo la verifica delle citazioni")
    return receipt


# ─── Checks ────────────────────────────────────────────────────────────────────

# Every date the form writes, whatever function it goes to (D("..."), _due("..."), ...).
_ISO_IN_SOURCE = re.compile(r"""["'](\d{4}-\d{2}-\d{2})["']""")


def check(path: Path) -> list[str]:
    """Problems of the form at ``path`` (empty list: none found)."""
    problems: list[str] = []
    form = load_form(path)
    texts = locked_texts()
    clauses: dict[str, dict[str, str]] = form.CLAUSES
    used: set[str] = set()
    for i, rule in enumerate(form.RULES):
        if not isinstance(rule, Rule):
            problems.append(f"RULES[{i}] non è una Rule")
            continue
        if rule.clause not in clauses:
            problems.append(f"RULES[{i}]: clausola {rule.clause!r} non è in CLAUSES")
        else:
            used.add(rule.clause)
            quote = plain(clauses[rule.clause]["quote"])
            if plain(day_words(iso(rule.start))) not in quote:
                problems.append(
                    f"RULES[{i}] ({rule.clause}): la data {iso(rule.start)} non è nella citazione"
                )
        for unit in rule.units:
            if unit not in UNITS:
                problems.append(f"RULES[{i}]: unità sconosciuta {unit!r}")
    for cid in getattr(form, "BINDING_USES", ()):
        if cid not in clauses:
            problems.append(f"BINDING_USES: clausola {cid!r} non è in CLAUSES")
        used.add(cid)
    for cid in sorted(set(clauses) - used):
        problems.append(f"la clausola {cid!r} non è usata da nessuna regola")
    original = locked_texts(paths=ORIGINAL)
    for cid, clause in clauses.items():
        source = original if clause.get("version") == "original" else texts
        text = source.get(str(clause.get("article")))
        if text is None:
            problems.append(f"{cid}: articolo {clause.get('article')!r} non bloccato in texts/")
        elif plain(clause["quote"]) not in plain(text["testo"]):
            problems.append(
                f"{cid}: la citazione non è, parola per parola, nell'articolo {clause['article']}"
            )
    all_quotes = " ".join(plain(c["quote"]) for c in clauses.values())
    for day_iso in sorted(set(_ISO_IN_SOURCE.findall(path.read_text(encoding="utf-8")))):
        if day_iso == "2024-01-01" or plain(day_words(day_iso)) in all_quotes:
            continue
        problems.append(f"la data {day_iso} è nella forma ma in nessuna citazione")
    # Every unit and every binding unit must give a formula without errors.
    case = Case()
    for unit in UNITS:
        answer(form, unit, case)
    for unit in BINDING_UNITS:
        value = binding(form, unit, case)
        if not z3.is_bool(value):
            problems.append(f"binding({unit!r}) non è una formula vera o falsa")
    return problems


# ─── Comparison ────────────────────────────────────────────────────────────────


def _simple(opt: z3.Optimize, case: Case) -> None:
    """Prefer witnesses a reader takes in at a glance: few facts true, no change."""
    for name in Case.FLAGS:
        opt.add_soft(z3.Not(getattr(case, name)), weight=2)
    opt.add_soft(case.changed == NEVER, weight=3)
    opt.add_soft(case.role == 0, weight=1)


def _day_range(constraints: list[z3.BoolRef], case: Case, model: z3.ModelRef) -> tuple[str, str]:
    """First and last day on which the difference holds for the facts of ``model``."""
    fixed = [
        getattr(case, n) == model.eval(getattr(case, n), model_completion=True) for n in Case.FLAGS
    ]
    fixed += [case.role == model.eval(case.role, model_completion=True)]
    fixed += [case.placed == model.eval(case.placed, model_completion=True)]
    fixed += [case.changed == model.eval(case.changed, model_completion=True)]
    out = []
    for direction in ("min", "max"):
        opt = z3.Optimize()
        opt.add(*constraints, *fixed)
        (opt.minimize if direction == "min" else opt.maximize)(case.day)
        opt.check()
        out.append(iso(opt.model().eval(case.day, model_completion=True).as_long()))
    return out[0], out[1]


def differences(
    left: ModuleType, right: ModuleType, units: list[str] | None = None, per_unit: int = 4
) -> list[dict[str, Any]]:
    """Cases where ``left`` and ``right`` answer differently, a few per unit and question."""
    found: list[dict[str, Any]] = []
    case = Case()
    questions: list[tuple[str, str, z3.ExprRef, z3.ExprRef]] = []
    for unit in units or list(UNITS):
        questions.append(
            ("applies", unit, answer(left, unit, case)["state"], answer(right, unit, case)["state"])
        )
    for unit in units or list(BINDING_UNITS):
        if unit in BINDING_UNITS:
            questions.append(
                ("binding", unit, binding(left, unit, case), binding(right, unit, case))
            )
    for kind, unit, a, b in questions:
        blocked: list[z3.BoolRef] = []
        scope = [in_question(case)] + ([relevant(unit, case)] if kind == "binding" else [])
        for _ in range(per_unit):
            constraints = [*scope, a != b, *blocked]
            opt = z3.Optimize()
            opt.add(*constraints)
            _simple(opt, case)
            if opt.check() != z3.sat:
                break
            model = opt.model()
            first, last = _day_range(constraints, case, model)

            def value(x: z3.ExprRef, m: z3.ModelRef = model, k: str = kind) -> str:
                if k == "applies":
                    return STATE[m.eval(x).as_long()]
                return "yes" if z3.is_true(m.eval(x, model_completion=True)) else "no"

            found.append(
                {
                    "question": kind,
                    "unit": unit,
                    "case": case.values(model),
                    "days": [first, last],
                    "left": value(a),
                    "right": value(b),
                }
            )
            # The next witness must differ in the facts (not only in the operator's role).
            pattern = [
                getattr(case, n) == model.eval(getattr(case, n), model_completion=True)
                for n in Case.FLAGS
            ]
            pattern += [
                (case.changed == NEVER) == model.eval(case.changed == NEVER, model_completion=True)
            ]
            blocked.append(z3.Not(z3.And(pattern)))
    return found


def explain(form: ModuleType, unit: str, values: dict[str, Any]) -> list[str]:
    """Which rules of ``form`` count for ``unit`` in the case ``values`` (clause ids)."""
    case = Case()
    fixed = [case.day == D(values["day"]), case.placed == D(values["placed"])]
    fixed.append(case.changed == (NEVER if values["changed"] == "never" else D(values["changed"])))
    fixed.append(case.role == {"provider": 0, "deployer": 1}.get(values["role"], 2))
    fixed += [getattr(case, n) == bool(values[n]) for n in Case.FLAGS]
    solver = z3.Solver()
    solver.add(*fixed)
    solver.check()
    model = solver.model()
    return [
        f"{rule.clause} (dal {iso(rule.start)})"
        for rule, cond in active_rules(form, unit, case)
        if z3.is_true(model.eval(cond, model_completion=True))
    ]


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Controlla o confronta forme logiche.")
    sub = parser.add_subparsers(dest="command", required=True)
    p_check = sub.add_parser("check")
    p_check.add_argument("form", type=Path)
    p_cmp = sub.add_parser("compare")
    p_cmp.add_argument("left", type=Path)
    p_cmp.add_argument("right", type=Path)
    p_cmp.add_argument("--units", nargs="*")
    p_cmp.add_argument("--per-unit", type=int, default=4)
    p_cmp.add_argument("--json", type=Path)
    p_cmp.add_argument("--left-reading", nargs="*", default=[], metavar="NOME=VALORE")
    p_cmp.add_argument("--right-reading", nargs="*", default=[], metavar="NOME=VALORE")
    args = parser.parse_args(argv)

    if args.command == "check":
        problems = check(args.form)
        for p in problems:
            print(f"- {p}")
        print("nessun problema" if not problems else f"{len(problems)} problemi")
        return 1 if problems else 0

    def choices(pairs: list[str]) -> dict[str, str]:
        return dict(p.split("=", 1) for p in pairs)

    # Only forms whose quotes NormaAI verified, as they are now, are compared.
    require_receipt(args.left)
    require_receipt(args.right)
    left = load_form(args.left, choices(args.left_reading))
    right = load_form(args.right, choices(args.right_reading))
    found = differences(left, right, args.units, args.per_unit)
    for d in found:
        why_l = explain(left, d["unit"], d["case"]) if d["question"] == "applies" else []
        why_r = explain(right, d["unit"], d["case"]) if d["question"] == "applies" else []
        facts = ", ".join(n for n in Case.FLAGS if d["case"][n]) or "nessuna"
        print(
            f"{d['question']} {d['unit']}: {args.left.stem} {d['left']!r}, {args.right.stem} {d['right']!r}"
            f" | giorni {d['days'][0]}..{d['days'][1]}, immesso {d['case']['placed']}, modifica"
            f" {d['case']['changed']}, {d['case']['role']}, fatti: {facts}"
        )
        if why_l or why_r:
            print(f"    {args.left.stem}: {why_l}  {args.right.stem}: {why_r}")
    print(f"{len(found)} differenze")
    if args.json:
        args.json.write_text(
            json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
