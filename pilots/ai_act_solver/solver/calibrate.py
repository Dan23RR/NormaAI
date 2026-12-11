"""Step 6: alter copies of the agreed form on purpose and see whether the method finds each.

    python solver/calibrate.py 113        # the rules of Article 113
    python solver/calibrate.py 111        # Article 111 (the binding function)

The list of alterations is fixed in this file, as CRITERI.md asks, before any run:
every date moved one day back and one day forward and swapped with the next date of
the same article, every exception removed, every condition dropped or reversed.

An alteration is found when the method flags it with a concrete case:
- by the comparison of the altered copy with form B, which is not altered (the
  question the pilot really relies on), or
- by the date check: every date of a rule must be in the quote of its clause.
An alteration neither finds is compared with the unaltered agreed form under every
combination of its readings (one reading changed at a time first): it is equivalent
(counted apart) only if no answer changes under any of them; otherwise it is a hole
of the method, with the reading that shows it. (A first version compared only the
default readings, and called equivalent four alterations that are holes: see
RELAZIONE.md.) The result goes to runs/calibration_<article>.json.
"""

from __future__ import annotations

import dataclasses
import json
import re
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import z3

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import ModuleType

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from engine import (  # noqa: E402
    PILOT,
    answer,
    binding,
    day_words,
    in_question,
    load_form,
    plain,
    readings_of,
    relevant,
    require_receipt,
)
from vocab import BINDING_UNITS, UNITS, Case, iso  # noqa: E402

AGREED = PILOT / "forms" / "agreed.py"
FORM_B = PILOT / "forms" / "form_b.py"


def first_difference(left: ModuleType, right: ModuleType) -> dict[str, Any] | None:
    """One case where the two forms answer differently, or None."""
    case = Case()
    for unit in UNITS:
        a, b = answer(left, unit, case)["state"], answer(right, unit, case)["state"]
        solver = z3.Solver()
        solver.add(in_question(case), a != b)
        if solver.check() == z3.sat:
            return {"question": "applies", "unit": unit, "case": case.values(solver.model())}
    for unit in BINDING_UNITS:
        a, b = binding(left, unit, case), binding(right, unit, case)
        solver = z3.Solver()
        solver.add(in_question(case), relevant(unit, case), a != b)
        if solver.check() == z3.sat:
            return {"question": "binding", "unit": unit, "case": case.values(solver.model())}
    return None


def date_problems(form: ModuleType) -> list[str]:
    """Rules whose date is not in the quote of their clause."""
    out = []
    for rule in form.RULES:
        quote = plain(form.CLAUSES[rule.clause]["quote"])
        if plain(day_words(iso(rule.start))) not in quote:
            out.append(f"{rule.clause}: {iso(rule.start)}")
    return out


# ─── Alterations of Article 113 (the RULES list, altered in memory) ─────────────


def _shift(day: int, days: int) -> int:
    return (date.fromordinal(day) + timedelta(days=days)).toordinal()


def mutants_113(form: ModuleType) -> list[tuple[str, Callable[[ModuleType], None]]]:
    rules = list(form.RULES)
    starts = [r.start for r in rules]
    out: list[tuple[str, Callable[[ModuleType], None]]] = []

    def replace(i: int, **changes: Any) -> Callable[[ModuleType], None]:
        def apply(m: ModuleType) -> None:
            m.RULES = list(m.RULES)
            m.RULES[i] = dataclasses.replace(m.RULES[i], **changes)

        return apply

    for i, rule in enumerate(rules):
        out.append(
            (f"data {rule.clause} un giorno prima", replace(i, start=_shift(rule.start, -1)))
        )
        out.append((f"data {rule.clause} un giorno dopo", replace(i, start=_shift(rule.start, 1))))
        other = starts[(i + 1) % len(starts)]
        out.append((f"data {rule.clause} scambiata con {iso(other)}", replace(i, start=other)))

    def index(clause: str) -> int:
        return next(i for i, r in enumerate(rules) if r.clause == clause)

    def drop_rule(clause: str) -> Callable[[ModuleType], None]:
        def apply(m: ModuleType) -> None:
            m.RULES = [r for r in m.RULES if r.clause != clause]

        return apply

    out.append(
        ("eccezione tolta: art. 5(1)(ba), (bb), (1a), (1b) dal 2/12/2026", drop_rule("113.a.exc"))
    )
    b = index("113.b")
    out.append(
        (
            "eccezione tolta: art. 101 fuori dalla lettera b)",
            replace(b, units=(*rules[b].units, "Art.101")),
        )
    )
    ci, cii = index("113.c.i"), index("113.c.ii")

    def with_6_5(m: ModuleType) -> None:
        m.RULES = list(m.RULES)
        for i in (ci, cii):
            m.RULES[i] = dataclasses.replace(m.RULES[i], units=(*m.RULES[i].units, "Art.6(5)"))

    out.append(("eccezione tolta: art. 6(5) fuori dalla lettera c)", with_6_5))
    for i in (ci, cii):
        name = rules[i].clause
        when, disp = rules[i].when, rules[i].displaces
        out.append((f"condizione tolta: {name}, per quali sistemi", replace(i, when=None)))
        out.append(
            (
                f"condizione rovesciata: {name}, per quali sistemi",
                replace(i, when=lambda c, f=when: z3.Not(f(c))),
            )
        )
        out.append(
            (
                f"condizione tolta: {name}, quando sposta la regola generale",
                replace(i, displaces=None),
            )
        )
        out.append(
            (
                f"condizione rovesciata: {name}, quando sposta la regola generale",
                replace(i, displaces=lambda c, f=disp: z3.Not(f(c))),
            )
        )
    return out


# ─── Alterations of Article 111 (the source of binding, altered on a copy) ──────

# The part of the agreed form that states Article 111 starts at this line.
ART111_MARK = "# ─── Article 111"
# Every date literal, D("...") or _due("..."): a first run matched only D("...") and
# left out the four dates written with _due (see RELAZIONE.md, taratura).
_DATE = re.compile(r'"(\d{4}-\d{2}-\d{2})"')

# Conditions and exceptions of Article 111 in the agreed form: (description, the
# exact text, what replaces it). Fixed before any run.
CONDITIONS_111: list[tuple[str, str, str]] = [
    ("condizione tolta: par. 1, componenti dell'allegato X", "c.annex_X, c.placed", "c.placed"),
    (
        "condizione rovesciata: par. 1, componenti dell'allegato X",
        "c.annex_X, c.placed",
        "z3.Not(c.annex_X), c.placed",
    ),
    (
        "condizione tolta: par. 1, immessi prima della data",
        'c.annex_X, c.placed < D("2027-08-02")',
        "c.annex_X",
    ),
    ("condizione tolta: par. 2, sistemi ad alto rischio", "        high_risk(c),\n", ""),
    (
        "condizione rovesciata: par. 2, sistemi ad alto rischio",
        "        high_risk(c),\n",
        "        z3.Not(high_risk(c)),\n",
    ),
    (
        "eccezione tolta: par. 2, «other than the systems referred to in paragraph 1»",
        "        z3.Not(paragraph_1(c)),\n",
        "",
    ),
    (
        "condizione tolta: par. 2, immessi prima della data del capo III",
        "        c.placed < chapter_iii_date(c),\n",
        "",
    ),
    (
        "condizione rovesciata: par. 2, immessi prima della data del capo III",
        "        c.placed < chapter_iii_date(c),\n",
        "        c.placed >= chapter_iii_date(c),\n",
    ),
    (
        "condizione tolta: par. 2, modifica dalla data in poi",
        "changed = z3.And(c.changed >= cutoff, c.day >= c.changed)",
        "changed = c.day >= c.changed",
    ),
    (
        "condizione rovesciata: par. 2, modifica dalla data in poi",
        "changed = z3.And(c.changed >= cutoff, c.day >= c.changed)",
        "changed = z3.And(c.changed < cutoff, c.day >= c.changed)",
    ),
    (
        "condizione tolta: par. 2, autorità pubbliche",
        "public = z3.And(c.public_authority, ",
        "public = z3.And(True, ",
    ),
    (
        "condizione rovesciata: par. 2, autorità pubbliche",
        "public = z3.And(c.public_authority, ",
        "public = z3.And(z3.Not(c.public_authority), ",
    ),
    (
        "condizione tolta: par. 2, solo fornitori e deployer",
        "z3.Or(c.role == PROVIDER, c.role == DEPLOYER))",
        "True)",
    ),
    (
        "eccezione tolta: par. 1 e 2, «without prejudice to the application of Article 5»",
        "    if unit in ARTICLE_5:\n        return base\n",
        "",
    ),
    (
        "condizione tolta: par. 4, contenuti sintetici",
        "early = z3.And(c.synthetic, c.placed",
        "early = z3.And(c.placed",
    ),
    (
        "condizione rovesciata: par. 4, contenuti sintetici",
        "early = z3.And(c.synthetic, c.placed",
        "early = z3.And(z3.Not(c.synthetic), c.placed",
    ),
    (
        "condizione tolta: par. 4, immessi prima della data",
        'c.synthetic, c.placed < D("2026-08-02"), c.role',
        "c.synthetic, c.role",
    ),
    (
        "condizione tolta: par. 4, solo fornitori",
        'D("2026-08-02"), c.role == PROVIDER)',
        'D("2026-08-02"))',
    ),
    (
        "condizione tolta: par. 3, modelli immessi prima della data",
        'c.gpai_model, c.placed < D("2025-08-02"), c.role',
        "c.gpai_model, c.role",
    ),
    (
        "condizione tolta: par. 3, solo fornitori",
        'D("2025-08-02"), c.role == PROVIDER)',
        'D("2025-08-02"))',
    ),
]


def mutants_111(source: str) -> list[tuple[str, str]]:
    """(description, altered source) for every alteration of Article 111."""
    start = source.index(ART111_MARK)
    head, tail = source[:start], source[start:]
    out: list[tuple[str, str]] = []
    matches = list(_DATE.finditer(tail))
    distinct = sorted({m.group(1) for m in matches})
    for m in matches:
        day = m.group(1)
        line = tail[: m.start()].count("\n") + source[:start].count("\n") + 1
        nxt = distinct[(distinct.index(day) + 1) % len(distinct)]
        for label, new in (
            ("un giorno prima", (date.fromisoformat(day) - timedelta(days=1)).isoformat()),
            ("un giorno dopo", (date.fromisoformat(day) + timedelta(days=1)).isoformat()),
            (f"scambiata con {nxt}", nxt),
        ):
            altered = tail[: m.start()] + f'"{new}"' + tail[m.end() :]
            out.append((f"data {day} (riga {line}) {label}", head + altered))
    for label, old, new in CONDITIONS_111:
        if tail.count(old) != 1:
            raise SystemExit(
                f"alterazione {label!r}: il testo cercato compare {tail.count(old)} volte"
            )
        out.append((label, head + tail.replace(old, new)))
    return out


def run(article: str) -> int:
    require_receipt(AGREED)
    require_receipt(FORM_B)
    reference = load_form(FORM_B)
    results: list[dict[str, Any]] = []
    if article == "113":
        for label, alter in mutants_113(load_form(AGREED)):

            def make(
                reading: dict[str, str], alter: Callable[[ModuleType], None] = alter
            ) -> ModuleType:
                mutant = load_form(AGREED, reading)
                alter(mutant)
                return mutant

            results.append(judge(label, make, reference, date_problems(make({}))))
    else:
        source = AGREED.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            for i, (label, text) in enumerate(mutants_111(source)):
                path = Path(tmp) / f"mutant_{i:03d}.py"
                path.write_text(text, encoding="utf-8")
                mutant = load_form(path)
                quotes = " ".join(plain(c["quote"]) for c in mutant.CLAUSES.values())
                dates = [d for d in _DATE.findall(text) if plain(day_words(d)) not in quotes]

                def make(reading: dict[str, str], path: Path = path) -> ModuleType:
                    return load_form(path, reading)

                results.append(
                    judge(label, make, reference, [f"data {d} in nessuna citazione" for d in dates])
                )
    found = [r for r in results if r["trovata"]]
    equivalent = [r for r in results if r["equivalente"]]
    missed = [r for r in results if not r["trovata"] and not r["equivalente"]]
    for r in results:
        how = ", ".join(r["come"]) or ("equivalente con ogni lettura" if r["equivalente"] else "")
        if r["cambia_con"]:
            defaults = reading_order()[0]
            changed = {k: v for k, v in r["cambia_con"]["letture"].items() if v != defaults[k]}
            how = f"NON TROVATA: cambia una risposta con le letture {changed}"
        print(f"{'ok ' if r['trovata'] else '-- '} {r['alterazione']}: {how}")
    summary = (
        f"art. {article}: trovate {len(found)} su {len(results) - len(equivalent)}"
        f" (più {len(equivalent)} equivalenti, {len(missed)} non trovate)"
    )
    print(summary)
    out = PILOT / "runs" / f"calibration_{article}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(
        json.dumps({"riassunto": summary, "alterazioni": results}, ensure_ascii=False, indent=1)
        + "\n",
        encoding="utf-8",
    )
    return 0 if not missed else 1


def reading_order() -> list[dict[str, str]]:
    """Every combination of the agreed form's readings: defaults, one change, then the rest."""
    form = load_form(AGREED)
    defaults = {k: v[0] for k, v in form.READINGS.items()}
    single = [dict(defaults, **{k: v}) for k, values in form.READINGS.items() for v in values[1:]]
    rest = [c for c in readings_of(form) if c != defaults and c not in single]
    return [defaults, *single, *rest]


def judge(
    label: str,
    make: Callable[[dict[str, str]], ModuleType],
    reference: ModuleType,
    dates: list[str],
) -> dict[str, Any]:
    """Whether the method finds the alteration that ``make`` builds (under a reading)."""
    witness = first_difference(make({}), reference)
    how = []
    if witness is not None:
        how.append(f"confronto con B ({witness['question']} {witness['unit']})")
    if dates:
        how.append("controllo date e citazioni")
    equivalent, shown_by = False, None
    if not how:
        for reading in reading_order():
            changed = first_difference(make(reading), load_form(AGREED, reading))
            if changed is not None:
                shown_by = {"letture": reading, "caso": changed}
                break
        equivalent = shown_by is None
    return {
        "alterazione": label,
        "trovata": bool(how),
        "come": how,
        "caso": witness,
        "date_fuori_citazione": dates,
        "equivalente": equivalent,
        "cambia_con": shown_by,
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = argv if argv is not None else sys.argv[1:]
    if args not in (["113"], ["111"]):
        raise SystemExit("uso: calibrate.py 113 | 111")
    return run(args[0])


if __name__ == "__main__":
    sys.exit(main())
