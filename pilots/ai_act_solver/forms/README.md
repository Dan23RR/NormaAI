# How a logical form is written

> Note added on 11 December 2026: the "different people" below were two AI agents, one for
> each form (see `../README.md`). This file holds the instructions given to the agent that
> wrote form B; without this note it is in commit 6e97b03.

A logical form is one Python file in this folder. It states, as z3 formulas, what Article 113
(when each part of the AI Act applies) and Article 111 (AI systems and models already on the
market) of Regulation (EU) 2024/1689, as consolidated on 27 July 2026, say. Two forms written
by different people from the same text are compared by the solver: every case where they
answer differently is either an error of one of them or a real ambiguity of the text.

The text is in `../texts/en/` (one file per article, English, as locked from CELLAR on
1 December 2026). The vocabulary is `../solver/vocab.py`: read it first.

## What the file contains

```python
import z3
from vocab import BINDING_UNITS, NEVER, UNITS, Case, D, Rule, PROVIDER, DEPLOYER, OTHER

# Every clause: the article, where in it, and the exact words (copied from ../texts/en/).
CLAUSES = {
    "113.p2": {
        "article": "113",
        "where": "second paragraph",
        "quote": "It shall apply from 2 August 2026.",
    },
    # ...
}

# Article 113: when each unit applies, for which cases.
RULES = [
    Rule("113.p2", tuple(UNITS), D("2026-08-02"), general=True),
    # ...
]


# Article 111 read with Article 113: on case.day, must the operator (case.role) comply
# with ``unit`` as regards this system or model? ``applies(u)`` is this form's own
# Article 113 answer for unit u on case.day.
def binding(unit, case, applies):
    ...
    return some_z3_bool


BINDING_USES = ("111.1", "111.2", ...)  # the clause ids binding relies on

# Optional: where the text allows more than one reading, name the choice, list the
# readings (the first is your default) and branch on reading["name"] in your code.
READINGS = {"some_choice": ("reading_one", "reading_two")}
reading = {}
```

## Rules

- `CLAUSES` must be a plain dict literal (no function calls inside), because a separate tool
  reads it without running the file. Every quote is copied word for word from
  `../texts/en/<article>.txt`; it may span lines (spaces and line breaks count as one space).
  Keep each quote to the passage the clause comes from.
- Every date you write (`D("YYYY-MM-DD")`) must appear, written as in the text
  ("2 August 2026"), in the quote of the clause it comes from.
- A `Rule` gives a date to some units, for the cases where `when` holds. The general rule is
  `general=True`; a specific rule displaces it, for its units, when `displaces` holds
  (`None`: always). See the docstring of `Rule` in `vocab.py`. If the text gives no date for
  a unit and a case, leave the gap: the solver reports it. If it gives two, write both: the
  solver reports the conflict.
- `binding` covers the units in `BINDING_UNITS`. Model only what Articles 111 and 113 say
  (and the provisions they name); do not model what the obligations themselves require.
- Write down a reading choice in `READINGS` only where you think the words really allow both;
  explain each choice in a comment next to the code.
- Each case satisfies `Case.well_formed()`: read it, it fixes some facts (for example, the
  question is always about a day after the system was placed on the market).

## Self-check

From `pilots/ai_act_solver`, with the Python that has z3-solver:

```
python solver/engine.py check forms/<your_form>.py
```

It must print `nessun problema` ("no problem").
