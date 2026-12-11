"""Re-run the case of one outcome card in a few seconds.

    python solver/cards.py 1        # card 1; "all" for every card

Each card's check fixes a concrete case (dates, facts, role) and prints the answer of
the agreed form under each reading the card is about; a "no case" check asks the
solver to prove that no case exists. The agreed form's citation receipt is checked
first (``receipts/quotes_agreed.json``).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import z3

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from engine import (  # noqa: E402
    PILOT,
    STATE,
    active_rules,
    answer,
    binding,
    in_question,
    load_form,
    locked_texts,
    require_receipt,
)
from vocab import DEPLOYER, NEVER, OTHER, PROVIDER, UNITS, Case, D, iso  # noqa: E402

AGREED = PILOT / "forms" / "agreed.py"
ROLE = {"provider": PROVIDER, "deployer": DEPLOYER, "other": OTHER}
ARTICLE_111_FROM = D("2026-08-02")  # 113.p2: no point of the third paragraph names Article 111


def fixed(case: Case, facts: dict[str, Any]) -> list[z3.BoolRef]:
    out = [case.day == D(facts["day"]), case.placed == D(facts["placed"])]
    out.append(case.changed == (D(facts["changed"]) if facts.get("changed") else NEVER))
    out.append(case.role == ROLE[facts.get("role", "provider")])
    out += [getattr(case, n) == bool(facts.get(n, False)) for n in Case.FLAGS]
    return out


def evaluate(reading: dict[str, str], kind: str, unit: str, facts: dict[str, Any]) -> str:
    form = load_form(AGREED, reading)
    case = Case()
    solver = z3.Solver()
    solver.add(*fixed(case, facts), case.well_formed())
    if solver.check() != z3.sat:
        return "caso non ben formato"
    model = solver.model()
    if kind == "applies":
        state = STATE[model.eval(answer(form, unit, case)["state"]).as_long()]
        rules = [
            f"{r.clause}: {'sì' if D(facts['day']) >= r.start else 'non ancora'} (dal {iso(r.start)})"
            for r, cond in active_rules(form, unit, case)
            if z3.is_true(model.eval(cond, model_completion=True))
        ]
        return f"{state}  [{'; '.join(rules) or 'nessuna regola'}]"
    if kind == "binding":
        value = binding(form, unit, case)
    else:  # "literal": Article 111 only from the day Article 113 gives it
        value = z3.If(
            case.day >= ARTICLE_111_FROM,
            binding(form, unit, case),
            answer(form, unit, case)["applies"],
        )
    return "obbligo" if z3.is_true(model.eval(value, model_completion=True)) else "nessun obbligo"


def no_case(reading: dict[str, str], what: str) -> str:
    form = load_form(AGREED, reading)
    case = Case()
    if what == "conflict":
        cond = z3.Or([answer(form, u, case)["conflict"] for u in UNITS])
    elif what == "gap":
        cond = z3.Or([answer(form, u, case)["gap"] for u in UNITS])
    elif what == "art_6_5_before_deadline":
        cond = answer(form, "Art.6(5)", case)["start"] <= D("2026-02-02")
    else:
        raise SystemExit(what)
    solver = z3.Solver()
    solver.add(in_question(case), cond)
    return "nessun caso (dimostrato)" if solver.check() == z3.unsat else "c'è un caso"


def show_text(card: str) -> None:
    texts = locked_texts()
    original = {
        e["chiave"]: e["testo"]
        for e in json.loads((PILOT / "texts" / "ai_act_original.json").read_text(encoding="utf-8"))[
            "dipendenze"
        ]
        if e["lingua"] == "EN"
    }
    if card == "2":
        para = [line for line in original["art:111"].split("\n") if line.startswith("2.")][0]
        print(
            f"  testo originale 2024, art. 111(2): «...{para[para.find('placed on the market') :][:120]}...»"
        )
    if card == "10":
        print(
            "  paragrafi numerati dell'art. 113:",
            [p for p in texts["113"]["paragrafi"]] or "nessuno",
        )
        for line in texts["111"]["testo"].split("\n"):
            if "Article 113" in line:
                at = line.find("Article 113")
                print(f"  art. 111, {line[:2]}: «...{line[at : at + 40]}...»")
        for line in original["art:111"].split("\n"):
            if "Article 113" in line:
                at = line.find("Article 113")
                print(f"  testo originale 2024, art. 111, {line[:2]}: «...{line[at : at + 30]}...»")


ANNEX_III = {"annex_III": True}
DUAL = {"annex_I": True, "third_party": True, "annex_III": True}

CARDS: dict[str, dict[str, Any]] = {
    "1": {
        "titolo": "Art. 111(2): quale «date of application of Chapter III»",
        "lettura": "ch3_date",
        "casi": [
            (
                "allegato III, immesso il 1/9/2026, il 1/1/2028, sezione 2",
                "binding",
                "Ch.III.S2",
                dict(ANNEX_III, placed="2026-09-01", day="2028-01-01"),
            ),
            (
                "allegato III, immesso il 1/3/2028, il 1/4/2028, sezione 2",
                "binding",
                "Ch.III.S2",
                dict(ANNEX_III, placed="2028-03-01", day="2028-04-01"),
            ),
        ],
    },
    "2": {
        "titolo": "Componenti dell'allegato X immessi dal 2/8/2027 alla data del capo III",
        "lettura": "in_any_case",
        "casi": [
            (
                "allegato X e III, non per autorità pubbliche, immesso il 1/8/2027, il 2/1/2031, sezione 2",
                "binding",
                "Ch.III.S2",
                dict(ANNEX_III, annex_X=True, placed="2027-08-01", day="2031-01-02"),
            ),
            (
                "lo stesso, immesso il 2/8/2027",
                "binding",
                "Ch.III.S2",
                dict(ANNEX_III, annex_X=True, placed="2027-08-02", day="2031-01-02"),
            ),
            (
                "allegato X e III, per autorità pubbliche, immesso il 1/8/2027, il 1/9/2030, sezione 2",
                "binding",
                "Ch.III.S2",
                dict(
                    ANNEX_III,
                    annex_X=True,
                    public_authority=True,
                    placed="2027-08-01",
                    day="2030-09-01",
                ),
            ),
            (
                "lo stesso, immesso il 2/8/2027",
                "binding",
                "Ch.III.S2",
                dict(
                    ANNEX_III,
                    annex_X=True,
                    public_authority=True,
                    placed="2027-08-02",
                    day="2030-09-01",
                ),
            ),
            (
                "allegato X e allegato I (art. 6(1)), immesso il 1/8/2027, il 2/1/2031, sezione 2",
                "binding",
                "Ch.III.S2",
                dict(
                    annex_X=True,
                    annex_I=True,
                    third_party=True,
                    placed="2027-08-01",
                    day="2031-01-02",
                ),
            ),
            (
                "lo stesso, immesso il 2/12/2027",
                "binding",
                "Ch.III.S2",
                dict(
                    annex_X=True,
                    annex_I=True,
                    third_party=True,
                    placed="2027-12-02",
                    day="2031-01-02",
                ),
            ),
            (
                "lo stesso, immesso il 2/8/2028",
                "binding",
                "Ch.III.S2",
                dict(
                    annex_X=True,
                    annex_I=True,
                    third_party=True,
                    placed="2028-08-02",
                    day="2031-01-02",
                ),
            ),
        ],
    },
    "3": {
        "titolo": "Sistema dell'allegato III non ad alto rischio per l'art. 6(3)",
        "lettura": "c_scope",
        "casi": [
            (
                "allegato III con deroga, immesso il 1/9/2026, il 1/10/2026, sezione 1",
                "applies",
                "Ch.III.S1",
                dict(ANNEX_III, derogation=True, placed="2026-09-01", day="2026-10-01"),
            ),
            (
                "allegato III con deroga, immesso il 1/9/2026, il 1/1/2028, sezione 1",
                "binding",
                "Ch.III.S1",
                dict(ANNEX_III, derogation=True, placed="2026-09-01", day="2028-01-01"),
            ),
            (
                "allegato III ad alto rischio, immesso il 1/9/2026, il 1/1/2028, sezione 1",
                "binding",
                "Ch.III.S1",
                dict(ANNEX_III, placed="2026-09-01", day="2028-01-01"),
            ),
        ],
        "nessun_caso": [("lacune, con la lettura «as_regards»", {"c_scope": "as_regards"}, "gap")],
    },
    "4": {
        "titolo": "Sistema ad alto rischio per l'art. 6(1) e per l'art. 6(2): due date",
        "lettura": "overlap",
        "casi": [
            (
                "allegato I con terzi e allegato III, il 1/1/2028, sezione 2",
                "applies",
                "Ch.III.S2",
                dict(DUAL, placed="2024-01-01", day="2028-01-01"),
            ),
        ],
        "nessun_caso": [
            (
                "conflitti, con «In addition to» che esclude i sistemi dell'art. 6(1)",
                {"overlap": "annex_I_first"},
                "conflict",
            )
        ],
    },
    "5": {
        "titolo": "Art. 111(2): tutto il regolamento o solo il capo III",
        "lettura": "scope_111_2",
        "casi": [
            (
                "deployer, allegato III, immesso nel 2024, il 1/9/2026, capo I (art. 4)",
                "binding",
                "Ch.I",
                dict(ANNEX_III, role="deployer", placed="2024-01-01", day="2026-09-01"),
            ),
            (
                "deployer, allegato III, immesso nel 2024, il 1/9/2026, capo IV (art. 50)",
                "binding",
                "Ch.IV",
                dict(ANNEX_III, role="deployer", placed="2024-01-01", day="2026-09-01"),
            ),
            (
                "fornitore, allegato III, contenuti sintetici, immesso il 2/8/2026, il 1/9/2026, art. 50(2)",
                "binding",
                "Art.50(2)",
                dict(ANNEX_III, synthetic=True, placed="2026-08-02", day="2026-09-01"),
            ),
            (
                "fornitore, non ad alto rischio, contenuti sintetici, immesso il 2/8/2026, il 1/9/2026, art. 50(2)",
                "binding",
                "Art.50(2)",
                dict(synthetic=True, placed="2026-08-02", day="2026-09-01"),
            ),
        ],
    },
    "6": {
        "titolo": "Art. 50(2): art. 111(4) contro art. 111(1) e 111(2)",
        "lettura": "art50_2_transition",
        "casi": [
            (
                "componente dell'allegato X, contenuti sintetici, immesso nel 2024, il 1/1/2027",
                "binding",
                "Art.50(2)",
                dict(annex_X=True, synthetic=True, placed="2024-01-01", day="2027-01-01"),
            ),
            (
                "allegato III ad alto rischio, contenuti sintetici, immesso nel 2024, il 1/1/2027",
                "binding",
                "Art.50(2)",
                dict(ANNEX_III, synthetic=True, placed="2024-01-01", day="2027-01-01"),
            ),
        ],
    },
    "7": {
        "titolo": "Art. 6(5): scadenza del 2/2/2026, applicazione dal 2/8/2026",
        "lettura": None,
        "casi": [
            (
                "qualunque caso, il 1/9/2026, art. 6(5)",
                "applies",
                "Art.6(5)",
                dict(placed="2024-01-01", day="2026-09-01"),
            )
        ],
        "nessun_caso": [
            (
                "un caso in cui l'art. 6(5) si applica entro il 2/2/2026",
                {},
                "art_6_5_before_deadline",
            )
        ],
    },
    "8": {
        "titolo": "L'art. 111 si applica dal 2/8/2026: obblighi che si spengono",
        "lettura": None,
        "casi": [
            (
                "fornitore di modello per finalità generali immesso nel 2024, il 28/7/2026, capo V",
                "literal",
                "Ch.V",
                dict(gpai_model=True, placed="2024-01-01", day="2026-07-28"),
            ),
            (
                "lo stesso, il 2/8/2026",
                "literal",
                "Ch.V",
                dict(gpai_model=True, placed="2024-01-01", day="2026-08-02"),
            ),
            (
                "lo stesso, il 2/8/2027",
                "literal",
                "Ch.V",
                dict(gpai_model=True, placed="2024-01-01", day="2027-08-02"),
            ),
            (
                "componente dell'allegato X immesso nel 2024, il 1/8/2026, capo I",
                "literal",
                "Ch.I",
                dict(annex_X=True, placed="2024-01-01", day="2026-08-01"),
            ),
            (
                "lo stesso, il 2/8/2026",
                "literal",
                "Ch.I",
                dict(annex_X=True, placed="2024-01-01", day="2026-08-02"),
            ),
        ],
    },
    "9": {
        "titolo": "Art. 78(3): già applicabile, rinvia ad alto rischio e allegato IV",
        "lettura": None,
        "casi": [
            (
                "il 1/9/2026, art. 78",
                "applies",
                "Art.78",
                dict(ANNEX_III, placed="2024-01-01", day="2026-09-01"),
            ),
            (
                "allegato III ad alto rischio, il 1/9/2026, sezione 1 (art. 6(2))",
                "applies",
                "Ch.III.S1",
                dict(ANNEX_III, placed="2024-01-01", day="2026-09-01"),
            ),
            (
                "allegato III ad alto rischio, il 1/9/2026, sezione 2 (art. 11, allegato IV)",
                "applies",
                "Ch.III.S2",
                dict(ANNEX_III, placed="2024-01-01", day="2026-09-01"),
            ),
            (
                "il 1/8/2026, capo IX (art. 74)",
                "applies",
                "Ch.IX",
                dict(ANNEX_III, placed="2024-01-01", day="2026-08-01"),
            ),
        ],
    },
    "10": {"titolo": "«Article 113(3)» nell'art. 111(1)", "lettura": None, "casi": []},
    "11": {
        "titolo": "Parole di confine: «by» e «as from that date»",
        "lettura": "by",
        "casi": [
            (
                "fornitore di modello immesso nel 2024, il 2/8/2027, capo V",
                "binding",
                "Ch.V",
                dict(gpai_model=True, placed="2024-01-01", day="2027-08-02"),
            ),
        ],
        "altra_lettura": (
            "change_before_date",
            [
                (
                    "allegato III, immesso nel 2024, modifica significativa il 1/12/2027, il 1/1/2028, sezione 2",
                    "binding",
                    "Ch.III.S2",
                    dict(ANNEX_III, placed="2024-01-01", changed="2027-12-01", day="2028-01-01"),
                )
            ],
        ),
    },
}


def omnibus_rules() -> None:
    """The four hand-written rules of src/document_check/stale_facts.py, found again or not.

    R1 and R2 are dates of Article 113: the solver compares the 2024 text
    (forms/original_113.py) with the agreed form. R3 (Article 4) and R4 (Article 10(5)
    moved to Article 4a) are about what articles say, not when they apply: the logical
    form cannot see them; the locked texts show the change.
    """
    original, agreed = load_form(PILOT / "forms" / "original_113.py"), load_form(AGREED)
    print("Le quattro regole sull'Omnibus (src/document_check/stale_facts.py)")
    checks = [
        ("R1: alto rischio dell'allegato III", "Ch.III.S2", {"annex_III": True}),
        ("R2: alto rischio dell'allegato I", "Ch.III.S2", {"annex_I": True, "third_party": True}),
    ]
    for label, unit, facts in checks:
        case = Case()
        then, now = answer(original, unit, case), answer(agreed, unit, case)
        base = [in_question(case)] + [getattr(case, n) == bool(facts.get(n)) for n in Case.FLAGS]
        days = []
        for goal in ("min", "max"):
            opt = z3.Optimize()
            opt.add(*base, then["applies"], z3.Not(now["applies"]))
            (opt.minimize if goal == "min" else opt.maximize)(case.day)
            if opt.check() != z3.sat:
                days = []
                break
            days.append(iso(opt.model().eval(case.day).as_long()))
        solver = z3.Solver()
        solver.add(*base)
        solver.check()
        m = solver.model()
        start_then, start_now = (
            iso(m.eval(then["start"]).as_long()),
            iso(m.eval(now["start"]).as_long()),
        )
        found = f"ritrovata: giorni {days[0]}..{days[1]}" if days else "NON ritrovata"
        print(
            f"- {label}, sezione 2: testo 2024 dal {start_then}, testo 2026 dal {start_now}; {found}"
        )
    texts = {
        (e["chiave"], "2024"): e
        for e in json.loads((PILOT / "texts" / "ai_act_original.json").read_text(encoding="utf-8"))[
            "dipendenze"
        ]
        if e["lingua"] == "EN"
    }
    lock = json.loads(
        (PILOT / "texts" / "ai_act_20260727.norma-lock.json").read_text(encoding="utf-8")
    )
    texts.update({(e["chiave"], "2026"): e for e in lock["dipendenze"] if e["lingua"] == "EN"})
    same_4 = texts[("art:4", "2024")]["sha256_testo"] == texts[("art:4", "2026")]["sha256_testo"]
    print(
        f"- R3: art. 4, impronte 2024 e 2026 {'uguali' if same_4 else 'diverse'}: testo cambiato; la data (capo I, 2/2/2025) no"
    )
    par_10 = {v: texts[("art:10", v)]["paragrafi"] for v in ("2024", "2026")}
    has_4a = (("art:4a", "2024") in texts, ("art:4a", "2026") in texts)
    print(
        f"- R4: art. 10, paragrafi 2024 {par_10['2024']}, 2026 {par_10['2026']}; art. 4a nel 2024 "
        f"{'sì' if has_4a[0] else 'no'}, nel 2026 {'sì' if has_4a[1] else 'no'} (capo I: si applica dal 2/2/2025, "
        "esiste dal 27/7/2026)"
    )
    print(
        "  R3 e R4 dicono che cosa chiedono gli articoli, non da quando: la forma logica di 111 e 113 non le vede."
    )


def run(card: str) -> None:
    spec = CARDS[card]
    print(f"Scheda {card}: {spec['titolo']}")
    form = load_form(AGREED)
    groups = [(spec["lettura"], spec["casi"])]
    if "altra_lettura" in spec:
        groups.append(spec["altra_lettura"])
    for name, cases in groups:
        values = form.READINGS[name] if name else (None,)
        for label, kind, unit, facts in cases:
            print(f"- {label}:")
            for value in values:
                reading = {name: value} if name else {}
                shown = "forma concordata"
                if kind == "literal":
                    shown = "forma concordata, art. 111 solo dal 2/8/2026 (alla lettera)"
                if name:
                    shown = f"{name}={value}"
                print(f"    {shown}: {evaluate(reading, kind, unit, facts)}")
    for label, reading, what in spec.get("nessun_caso", []):
        print(f"- {label}: {no_case(reading, what)}")
    show_text(card)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = argv if argv is not None else sys.argv[1:]
    require_receipt(AGREED)
    if args == ["omnibus"]:
        require_receipt(PILOT / "forms" / "original_113.py")
        omnibus_rules()
        return 0
    for card in CARDS if args == ["all"] else args:
        run(card)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
