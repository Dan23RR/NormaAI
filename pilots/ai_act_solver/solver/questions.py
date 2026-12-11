"""Step 5: the six questions of CRITERI.md, asked of the agreed form under every reading.

    python solver/questions.py            # all questions, results in runs/questions.json

1. two answers: a case for which two rules give different dates (internal conflict),
   and the cases where the answer depends on a reading choice;
2. no answer: a case for which no rule gives a date;
3. boundary dates: (a) a system placed later treated more leniently than the same
   system placed earlier (at a cut-off), (b) an obligation that applies on one day
   and no longer on a later day with the same facts, once Article 111 itself is given
   the date Article 113 gives it;
4. forward references: a unit that applies while a unit it refers to does not yet;
5. a deadline written in a unit that falls before the day the unit applies;
6. references to articles, paragraphs or points that the consolidated text does not have.

Each finding carries a witness (a concrete case) or the proof that none exists in the
agreed form. References (4, 6) and deadlines (5) are read mechanically from the locked
texts; the list is printed so a reader can check it.
"""

from __future__ import annotations

import itertools
import json
import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

import z3

if TYPE_CHECKING:
    from types import ModuleType

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from engine import (  # noqa: E402
    MONTHS,
    PILOT,
    QUESTION_FROM,
    STATE,
    answer,
    binding,
    in_question,
    load_form,
    locked_texts,
    relevant,
    require_receipt,
)
from vocab import BINDING_UNITS, NEVER, UNITS, Case, D, iso  # noqa: E402

AGREED = PILOT / "forms" / "agreed.py"
STRUCTURE = PILOT / "texts" / "ai_act_20260727.structure.json"
READINGS_113 = ("c_scope", "overlap")


def _solve(constraints: list[z3.BoolRef], case: Case, soft: bool = True) -> z3.ModelRef | None:
    opt = z3.Optimize()
    opt.add(*constraints)
    if soft:
        for name in Case.FLAGS:
            opt.add_soft(z3.Not(getattr(case, name)), weight=2)
        opt.add_soft(case.changed == NEVER, weight=3)
        opt.add_soft(case.role == 0)
    return opt.model() if opt.check() == z3.sat else None


def _days(constraints: list[z3.BoolRef], case: Case, model: z3.ModelRef) -> list[str]:
    fixed = [
        getattr(case, n) == model.eval(getattr(case, n), model_completion=True) for n in Case.FLAGS
    ]
    fixed += [
        x == model.eval(x, model_completion=True) for x in (case.role, case.placed, case.changed)
    ]
    out = []
    for goal in ("min", "max"):
        opt = z3.Optimize()
        opt.add(*constraints, *fixed)
        (opt.minimize if goal == "min" else opt.maximize)(case.day)
        opt.check()
        out.append(iso(opt.model().eval(case.day, model_completion=True).as_long()))
    return out


def _form(reading: dict[str, str] | None = None):
    return load_form(AGREED, reading or {})


# ─── 1 and 2: conflicts and gaps (Article 113) ──────────────────────────────────


def conflicts_and_gaps() -> list[dict[str, Any]]:
    found = []
    defaults = {k: v[0] for k, v in _form().READINGS.items()}
    options = _form().READINGS
    for combo in itertools.product(*(options[k] for k in READINGS_113)):
        choice = dict(defaults, **dict(zip(READINGS_113, combo, strict=True)))
        form = _form(choice)
        case = Case()
        for unit in UNITS:
            a = answer(form, unit, case)
            for kind, cond in (("due risposte", a["conflict"]), ("nessuna risposta", a["gap"])):
                constraints = [in_question(case), cond]
                model = _solve(constraints, case)
                if model is None:
                    continue
                found.append(
                    {
                        "domanda": 1 if kind == "due risposte" else 2,
                        "tipo": kind,
                        "unita": unit,
                        "letture": {k: choice[k] for k in READINGS_113},
                        "caso": case.values(model),
                        "giorni": _days(constraints, case, model),
                    }
                )
    return found


# ─── 1: where a reading changes the answer ──────────────────────────────────────


def reading_effects() -> list[dict[str, Any]]:
    found = []
    base_form = _form()
    defaults = {k: v[0] for k, v in base_form.READINGS.items()}
    for name, values in base_form.READINGS.items():
        for value in values[1:]:
            left, right = _form(defaults), _form(dict(defaults, **{name: value}))
            case = Case()
            questions = [
                ("applies", u, answer(left, u, case)["state"], answer(right, u, case)["state"])
                for u in UNITS
            ]
            questions += [
                ("binding", u, binding(left, u, case), binding(right, u, case))
                for u in BINDING_UNITS
            ]
            for kind, unit, a, b in questions:
                constraints = [in_question(case), a != b]
                if kind == "binding":
                    constraints.append(relevant(unit, case))
                model = _solve(constraints, case)
                if model is None:
                    continue

                def shown(x: z3.ExprRef, m: z3.ModelRef = model, k: str = kind) -> str:
                    if k == "applies":
                        return STATE[m.eval(x).as_long()]
                    return (
                        "obbligo"
                        if z3.is_true(m.eval(x, model_completion=True))
                        else "nessun obbligo"
                    )

                found.append(
                    {
                        "domanda": 1,
                        "tipo": "dipende dalla lettura",
                        "lettura": name,
                        "valori": [values[0], value],
                        "domanda_su": kind,
                        "unita": unit,
                        "caso": case.values(model),
                        "giorni": _days(constraints, case, model),
                        "risposte": [shown(a), shown(b)],
                    }
                )
    return found


# ─── 3: boundary dates ─────────────────────────────────────────────────────────


def placed_later_treated_better() -> list[dict[str, Any]]:
    """Two systems equal but for the placing day: the later free, the earlier bound."""
    found = []
    base_form = _form()
    defaults = {k: v[0] for k, v in base_form.READINGS.items()}
    variants = [defaults] + [
        dict(defaults, **{name: value})
        for name, values in base_form.READINGS.items()
        for value in values[1:]
        if name
        in ("ch3_date", "in_any_case", "art50_2_transition", "scope_111_2", "overlap", "c_scope")
    ]
    for choice in variants:
        form = _form(choice)
        early, late = Case("_1"), Case("_2")
        same = [getattr(early, n) == getattr(late, n) for n in Case.FLAGS]
        same += [early.role == late.role, early.day == late.day]
        # Same history after placing: no change, or the same change day.
        same += [early.changed == late.changed]
        for unit in BINDING_UNITS:
            constraints = [
                in_question(early),
                in_question(late),
                relevant(unit, early),
                *same,
                early.placed < late.placed,
                binding(form, unit, early),
                z3.Not(binding(form, unit, late)),
            ]
            model = _solve(constraints, early)
            if model is None:
                continue
            changed = {k: v for k, v in choice.items() if v != defaults[k]}
            found.append(
                {
                    "domanda": 3,
                    "tipo": "immesso dopo, trattato meglio",
                    "unita": unit,
                    "letture": changed or "impostazione di base",
                    "prima": early.values(model),
                    "dopo": late.values(model),
                }
            )
    return found


ARTICLE_111_FROM = D("2026-08-02")  # 113.p2: no point of the third paragraph names Article 111


def obligation_switched_off() -> list[dict[str, Any]]:
    """An obligation that applies on a day and no longer later, with the same facts.

    Article 113 gives Article 111 no date of its own: by its second paragraph it applies
    from 2 August 2026. Before that day only Article 113 counts (``applies``); from it,
    Article 111 too (``binding``).
    """
    found = []
    base_form = _form()
    defaults = {k: v[0] for k, v in base_form.READINGS.items()}
    variants = [defaults] + [dict(defaults, scope_111_2="chapter_III_only")]
    for choice in variants:
        form = _form(choice)
        first, later = Case("_1"), Case("_2")
        same = [getattr(first, n) == getattr(later, n) for n in Case.FLAGS]
        same += [
            first.role == later.role,
            first.placed == later.placed,
            first.changed == later.changed,
        ]

        def literal(unit: str, c: Case, f: ModuleType = form) -> z3.BoolRef:
            return z3.If(
                c.day >= ARTICLE_111_FROM, binding(f, unit, c), answer(f, unit, c)["applies"]
            )

        for unit in BINDING_UNITS:
            constraints = [
                in_question(first),
                in_question(later),
                relevant(unit, first),
                *same,
                first.day < later.day,
                literal(unit, first),
                z3.Not(literal(unit, later)),
            ]
            model = _solve(constraints, first)
            if model is None:
                continue
            found.append(
                {
                    "domanda": 3,
                    "tipo": "obbligo che si spegne",
                    "unita": unit,
                    "letture": {k: v for k, v in choice.items() if v != defaults[k]}
                    or "impostazione di base",
                    "prima": first.values(model),
                    "dopo": later.values(model),
                }
            )
    return found


# ─── Texts of the units named article by article ────────────────────────────────

_PARAGRAPH = re.compile(r"(?m)^(\d+[a-z]?)\.(?:[ \t]|$)")


def paragraph(text: str, number: str) -> str:
    starts = list(_PARAGRAPH.finditer(text))
    for i, m in enumerate(starts):
        if m.group(1) == number:
            end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
            return text[m.start() : end]
    return ""


def point(text: str, label: str) -> str:
    m = re.search(rf"(?m)^\({label}\)[^\n]*", text)
    return m.group(0) if m else ""


def unit_texts() -> dict[str, str]:
    t = {k: v["testo"] for k, v in locked_texts().items()}
    art5_par1 = paragraph(t["5"], "1")
    return {
        "Art.5(1)(ba)": point(art5_par1, "ba"),
        "Art.5(1)(bb)": point(art5_par1, "bb"),
        "Art.5(1a)": paragraph(t["5"], "1a"),
        "Art.5(1b)": paragraph(t["5"], "1b"),
        "Art.6(5)": paragraph(t["6"], "5"),
        "Art.50(2)": paragraph(t["50"], "2"),
        "Art.78": t["78"],
        "Art.101": t["101"],
        "Arts.102-110": "\n".join(t[str(n)] for n in range(102, 111)),
    }


# ─── 4 and 6: references ───────────────────────────────────────────────────────

_OTHER_ACT = re.compile(
    r"^[^.;]{0,60}?\bof (?:Regulation|Directive|Decision)\b(?! \(EU\) 2024/1689)"
)
_REF = re.compile(
    r"\bArticles? (?P<num>\d+[a-z]?)(?P<par>\(\d+[a-z]?\))?(?P<more>(?:(?:, | and | or | to )\d+[a-z]?(?:\(\d+[a-z]?\))?)*)"
    r"|\bChapter (?P<ch>[IVX]+)(?:,? Section (?P<sec>\d))?"
    r"|\bthis Article\b"
)


def _chapter_of(article: str, rows: list[dict[str, str | None]]) -> tuple[str | None, str | None]:
    for row in rows:
        if row["article"] == article:
            return row["chapter"], row["section"]
    return None, None


def unit_of(article: str, rows: list[dict[str, str | None]], par: str | None = None) -> str | None:
    """The unit an article (and paragraph) belongs to."""
    special = {
        ("5", None): "Art.5",
        ("6", "5"): "Art.6(5)",
        ("50", "2"): "Art.50(2)",
        ("78", None): "Art.78",
    }
    if (article, par) in special:
        return special[(article, par)]
    if article == "101":
        return "Art.101"
    if article.isdigit() and 102 <= int(article) <= 110:
        return "Arts.102-110"
    chapter, section = _chapter_of(article, rows)
    if chapter is None:
        return None
    if chapter == "III":
        return f"Ch.III.S{section}"
    if chapter == "II":
        return "Art.5"
    name = f"Ch.{chapter}"
    return name if name in UNITS else None


OWN_ARTICLE = {
    "Art.6(5)": "6",
    "Art.50(2)": "50",
    "Art.78": "78",
    "Art.101": "101",
    "Art.111": "111",
    "Art.113": "113",
}


def references(
    name: str, text: str, own_article: str, rows: list[dict[str, str | None]]
) -> list[dict[str, Any]]:
    out = []
    for m in _REF.finditer(text):
        if _OTHER_ACT.match(text[m.end() : m.end() + 80]):
            continue  # an article of another act ("Article 2 of Directive 2011/93/EU")
        # Articles 102 to 110 amend other acts: their "Article N" are articles of those
        # acts; only "Chapter III, Section 2, of that Regulation" is the AI Act's.
        if name == "Arts.102-110" and not m.group("ch"):
            continue
        if m.group(0) == "this Article":
            out.append(
                {"da": name, "testo": "this Article", "articolo": own_article, "paragrafo": None}
            )
            continue
        if m.group("ch"):
            target = f"Ch.{m.group('ch')}" + (f".S{m.group('sec')}" if m.group("sec") else "")
            out.append({"da": name, "testo": m.group(0), "capo": target})
            continue
        numbers = [m.group("num")] + re.findall(r"\d+[a-z]?", m.group("more") or "")
        if " to " in (m.group("more") or ""):
            lo, hi = int(re.sub(r"\D", "", numbers[0])), int(re.sub(r"\D", "", numbers[-1]))
            numbers = [str(n) for n in range(lo, hi + 1)]
        par = m.group("par")[1:-1] if m.group("par") else None
        for number in numbers:
            out.append({"da": name, "testo": m.group(0), "articolo": number, "paragrafo": par})
    return out


def forward_references(
    rows: list[dict[str, str | None]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    form = _form()
    case = Case()
    found, refs_all = [], []
    for name, text in unit_texts().items():
        refs = references(name, text, OWN_ARTICLE.get(name, "5"), rows)
        # "high-risk AI systems ... Annex III": the notion of Article 6(2), Section 1.
        if re.search(r"high-risk AI systems referred to in [^.;]*Annex III", text):
            refs.append(
                {
                    "da": name,
                    "testo": "high-risk AI systems referred to in ... Annex III",
                    "articolo": "6",
                    "paragrafo": "2",
                }
            )
        for ref in refs:
            target = ref.get("capo") or unit_of(
                str(ref.get("articolo")), rows, ref.get("paragrafo")
            )
            if target == "Ch.III" or (
                target and target.startswith("Ch.III.S") and target not in UNITS
            ):
                target = None
            ref["unita"] = target
            refs_all.append(ref)
            if target is None or target == name or target not in UNITS:
                continue
            constraints = [
                in_question(case),
                answer(form, name, case)["applies"],
                z3.Not(answer(form, target, case)["applies"]),
            ]
            model = _solve(constraints, case)
            if model is None:
                continue
            found.append(
                {
                    "domanda": 4,
                    "tipo": "rinvio in avanti",
                    "unita": name,
                    "rinvia_a": target,
                    "parole": ref["testo"],
                    "caso": case.values(model),
                    "giorni": _days(constraints, case, model),
                }
            )
    return found, refs_all


def missing_references(rows: list[dict[str, str | None]]) -> list[dict[str, Any]]:
    """References in Articles 111 and 113 and the named units to things the text lacks."""
    texts = locked_texts()
    articles = {r["article"] for r in rows}
    chapters = {f"Ch.{r['chapter']}" for r in rows} | {
        f"Ch.{r['chapter']}.S{r['section']}" for r in rows if r["section"]
    }
    sources = dict(unit_texts())
    sources["Art.111"] = texts["111"]["testo"]
    sources["Art.113"] = texts["113"]["testo"]
    found = []
    for name, text in sources.items():
        for ref in references(name, text, OWN_ARTICLE.get(name, "5"), rows):
            if "capo" in ref:
                if ref["capo"] not in chapters:
                    found.append({"domanda": 6, "tipo": "capo o sezione che non c'è", **ref})
                continue
            number, par = str(ref["articolo"]), ref.get("paragrafo")
            if number not in articles:
                found.append({"domanda": 6, "tipo": "articolo che non c'è", **ref})
                continue
            if par and number in texts and not paragraph(texts[number]["testo"], par):
                found.append(
                    {
                        "domanda": 6,
                        "tipo": "paragrafo numerato che non c'è",
                        **ref,
                        "paragrafi_che_ci_sono": sorted(
                            {m.group(1) for m in _PARAGRAPH.finditer(texts[number]["testo"])}
                        ),
                    }
                )
    # Points named in Article 113(a): Article 5(1), first subparagraph, points (ba) and (bb).
    art5 = paragraph(texts["5"]["testo"], "1")
    for label in ("ba", "bb"):
        if not point(art5, label):
            found.append(
                {
                    "domanda": 6,
                    "tipo": "punto che non c'è",
                    "da": "Art.113",
                    "testo": f"Article 5(1), point ({label})",
                }
            )
    for label in ("1a", "1b"):
        if not paragraph(texts["5"]["testo"], label):
            found.append(
                {
                    "domanda": 6,
                    "tipo": "paragrafo che non c'è",
                    "da": "Art.113",
                    "testo": f"Article 5({label})",
                }
            )
    return found


# ─── 5: deadlines before application ────────────────────────────────────────────

_DEADLINE = re.compile(r"\b(no later than|by) (\d{1,2}) (" + "|".join(MONTHS) + r") (\d{4})\b")


def deadlines_before_application() -> list[dict[str, Any]]:
    form = _form()
    case = Case()
    found, seen = [], []
    for name, text in unit_texts().items():
        for m in _DEADLINE.finditer(text):
            day = D(f"{m.group(4)}-{MONTHS.index(m.group(3)) + 1:02d}-{int(m.group(2)):02d}")
            seen.append({"unita": name, "parole": m.group(0)})
            start = answer(form, name, case)["start"]
            constraints = [case.well_formed(), start > day]
            model = _solve(constraints, case)
            if model is None:
                continue
            found.append(
                {
                    "domanda": 5,
                    "tipo": "scadenza prima dell'applicazione",
                    "unita": name,
                    "parole": m.group(0),
                    "scadenza": iso(day),
                    "si_applica_dal": iso(model.eval(start).as_long()),
                }
            )
    # Article 111 itself: its deadlines against the day it applies (113.p2).
    text_111 = locked_texts()["111"]["testo"]
    for m in _DEADLINE.finditer(text_111):
        day = D(f"{m.group(4)}-{MONTHS.index(m.group(3)) + 1:02d}-{int(m.group(2)):02d}")
        seen.append({"unita": "Art.111", "parole": m.group(0)})
        if day < ARTICLE_111_FROM:
            found.append(
                {
                    "domanda": 5,
                    "tipo": "scadenza prima dell'applicazione",
                    "unita": "Art.111",
                    "parole": m.group(0),
                }
            )
    return found + [{"domanda": 5, "tipo": "scadenze lette", "lette": seen}]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    require_receipt(AGREED)
    rows = json.loads(STRUCTURE.read_text(encoding="utf-8"))["articoli"]
    results: dict[str, Any] = {"forma": AGREED.name, "domande_dal": iso(QUESTION_FROM)}
    results["1_2_conflitti_e_lacune"] = conflicts_and_gaps()
    results["1_letture"] = reading_effects()
    results["3_immesso_dopo"] = placed_later_treated_better()
    results["3_obbligo_che_si_spegne"] = obligation_switched_off()
    forward, refs = forward_references(rows)
    results["4_rinvii_in_avanti"] = forward
    results["4_rinvii_letti"] = refs
    results["5_scadenze"] = deadlines_before_application()
    results["6_rinvii_mancanti"] = missing_references(rows)
    out = PILOT / "runs" / "questions.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for key, value in results.items():
        if isinstance(value, list):
            print(f"{key}: {len(value)}")
    print(f"risultati: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
