"""The vocabulary shared by the logical forms of Articles 111 and 113 of the AI Act.

Both forms (``forms/form_a.py``, ``forms/form_b.py``) import this module and
nothing else of the pilot, so the solver can ask them the same questions and
list the cases where they answer differently. Nothing here is a reading of
Article 111 or 113: it only names the facts of a case, the parts of the
Regulation the two articles give dates to, and how a form writes its rules.

Days are numbers: ``D("2026-08-02")`` is the proleptic Gregorian ordinal of that
day, so "before", "from" and "by" are comparisons between integers.

Run with the solver's Python (z3-solver 4.16), not NormaAI's environment.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

import z3


def D(iso: str) -> int:  # noqa: N802 - one capital letter, read as "Day" in the forms
    """The day ``iso`` ("2026-08-02") as a number."""
    return date.fromisoformat(iso).toordinal()


def iso(day: int) -> str:
    """The number of a day back as an ISO date."""
    return date.fromordinal(day).isoformat()


# The days a question may be about. NEVER stands for "no significant change".
LOW = D("2024-01-01")
HIGH = D("2035-12-31")
NEVER = HIGH + 1

# Who the operator in the question is.
PROVIDER, DEPLOYER, OTHER = 0, 1, 2
ROLES = {PROVIDER: "provider", DEPLOYER: "deployer", OTHER: "another operator"}


class Case:
    """One question: one AI system or general-purpose AI model, one operator, one day.

    Every field is a z3 variable; the solver chooses their values.
    """

    FLAGS = (
        "gpai_model",
        "annex_I",
        "third_party",
        "annex_III",
        "derogation",
        "profiling",
        "annex_X",
        "public_authority",
        "synthetic",
    )

    def __init__(self, tag: str = "") -> None:
        # The day the question is about.
        self.day = z3.Int(f"day{tag}")
        # The day the system or model was placed on the market or put into service
        # (for a general-purpose AI model: placed on the market).
        self.placed = z3.Int(f"placed{tag}")
        # The first day from which the system is subject to a significant change in
        # its design; NEVER if it never is.
        self.changed = z3.Int(f"changed{tag}")
        # PROVIDER, DEPLOYER or OTHER (importer, distributor, ...).
        self.role = z3.Int(f"role{tag}")
        # The object is a general-purpose AI model, not an AI system.
        self.gpai_model = z3.Bool(f"gpai_model{tag}")
        # Article 6(1)(a): the AI system is intended to be used as a safety component
        # of a product, or is itself a product, covered by the Union harmonisation
        # legislation listed in Annex I.
        self.annex_I = z3.Bool(f"annex_I{tag}")
        # Article 6(1)(b): that product, or the system as a product, is required to
        # undergo a third-party conformity assessment under that legislation.
        self.third_party = z3.Bool(f"third_party{tag}")
        # Article 6(2): the AI system is referred to in Annex III.
        self.annex_III = z3.Bool(f"annex_III{tag}")
        # Article 6(3), first and second subparagraphs: the system does not pose a
        # significant risk of harm and one of the conditions (a) to (d) is fulfilled.
        self.derogation = z3.Bool(f"derogation{tag}")
        # Article 6(3), third subparagraph: the system performs profiling of natural persons.
        self.profiling = z3.Bool(f"profiling{tag}")
        # Article 111(1): the system is a component of the large-scale IT systems
        # established by the legal acts listed in Annex X.
        self.annex_X = z3.Bool(f"annex_X{tag}")
        # Article 111(2): the system is intended to be used by public authorities.
        self.public_authority = z3.Bool(f"public_authority{tag}")
        # Articles 50(2) and 111(4): the system generates synthetic audio, image,
        # video or text content.
        self.synthetic = z3.Bool(f"synthetic{tag}")

    def well_formed(self) -> z3.BoolRef:
        """What every case satisfies. These are facts of the case, not readings."""
        system_only = z3.Or(
            self.annex_I,
            self.third_party,
            self.annex_III,
            self.derogation,
            self.profiling,
            self.annex_X,
            self.public_authority,
            self.synthetic,
        )
        return z3.And(
            self.placed >= LOW,
            self.placed <= self.day,  # the question is about a day after placing
            self.day <= HIGH,
            self.placed <= self.changed,
            self.changed <= NEVER,
            z3.Or(self.role == PROVIDER, self.role == DEPLOYER, self.role == OTHER),
            # A model is not a system: the system facts are false and it has no design change.
            z3.Implies(self.gpai_model, z3.And(z3.Not(system_only), self.changed == NEVER)),
            # 6(1)(b) is about the product of 6(1)(a); 6(3) is about Annex III systems.
            z3.Implies(self.third_party, self.annex_I),
            z3.Implies(self.derogation, self.annex_III),
        )

    def values(self, model: z3.ModelRef) -> dict[str, object]:
        """The case the solver chose, in words a reader can check."""

        def num(x: z3.ArithRef) -> int:
            return model.eval(x, model_completion=True).as_long()

        def flag(x: z3.BoolRef) -> bool:
            return z3.is_true(model.eval(x, model_completion=True))

        changed = num(self.changed)
        out: dict[str, object] = {
            "day": iso(num(self.day)),
            "placed": iso(num(self.placed)),
            "changed": "never" if changed >= NEVER else iso(changed),
            "role": ROLES.get(num(self.role), "?"),
        }
        for name in self.FLAGS:
            out[name] = flag(getattr(self, name))
        return out


# ─── Units: the parts of the Regulation that Article 113 gives dates to ─────────
# Membership read from the consolidated text (texts/ai_act_20260727.structure.json).

UNITS: dict[str, str] = {
    "Ch.I": "Chapter I (Articles 1 to 4a)",
    "Art.5": "Article 5, except paragraph 1, first subparagraph, points (ba) and (bb), and "
    "paragraphs 1a and 1b",
    "Art.5(1)(ba)": "Article 5(1), first subparagraph, point (ba)",
    "Art.5(1)(bb)": "Article 5(1), first subparagraph, point (bb)",
    "Art.5(1a)": "Article 5(1a)",
    "Art.5(1b)": "Article 5(1b)",
    "Ch.III.S1": "Chapter III, Section 1 (Articles 6 and 7), except Article 6(5)",
    "Art.6(5)": "Article 6(5)",
    "Ch.III.S2": "Chapter III, Section 2 (Articles 8 to 15)",
    "Ch.III.S3": "Chapter III, Section 3 (Articles 16 to 27)",
    "Ch.III.S4": "Chapter III, Section 4 (Articles 28 to 39)",
    "Ch.III.S5": "Chapter III, Section 5 (Articles 40 to 49)",
    "Ch.IV": "Chapter IV (Article 50), except Article 50(2)",
    "Art.50(2)": "Article 50(2)",
    "Ch.V": "Chapter V (Articles 51 to 56)",
    "Ch.VI": "Chapter VI (Articles 57 to 63)",
    "Ch.VII": "Chapter VII (Articles 64 to 70)",
    "Ch.VIII": "Chapter VIII (Article 71)",
    "Ch.IX": "Chapter IX (Articles 72 to 94), except Article 78",
    "Art.78": "Article 78",
    "Ch.X": "Chapter X (Articles 95 and 96)",
    "Ch.XI": "Chapter XI (Articles 97 and 98)",
    "Ch.XII": "Chapter XII (Articles 99 and 100), except Article 101",
    "Art.101": "Article 101",
    "Arts.102-110": "Articles 102 to 110",
}

# Units with obligations or prohibitions for providers or deployers of AI systems or
# general-purpose AI models: the units ``binding`` is asked about.
BINDING_UNITS: tuple[str, ...] = (
    "Ch.I",
    "Art.5",
    "Art.5(1)(ba)",
    "Art.5(1)(bb)",
    "Ch.III.S1",
    "Ch.III.S2",
    "Ch.III.S3",
    "Ch.III.S5",
    "Ch.IV",
    "Art.50(2)",
    "Ch.V",
)


# ─── How a form writes the rules of Article 113 ─────────────────────────────────

Condition = Callable[[Case], z3.BoolRef]


@dataclass(frozen=True)
class Rule:
    """A rule of Article 113: some units apply from a day, for some cases.

    ``clause`` is the key of the form's CLAUSES entry that quotes the words the rule
    comes from. ``start`` is the first day the units apply (``D("...")``). ``when``
    limits the rule to some cases (None: every case).

    A ``general`` rule is displaced, for a unit, by the specific (non-general) rules
    that give that unit a date: for a unit and a case, when at least one specific
    rule for the unit ``displaces`` (None: always), only the specific rules count;
    otherwise only the general ones. Among the rules that count, those whose
    ``when`` holds give the answer: none is a gap, two with different days a conflict.
    """

    clause: str
    units: tuple[str, ...]
    start: int
    when: Condition | None = None
    general: bool = False
    displaces: Condition | None = None
