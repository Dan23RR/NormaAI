"""The extractor measured on labelled sample documents (src/document_check/extract.py).

tests/fixtures/document_check/linking holds forty documents of the kinds the
check meets (contracts, notices, policies, minutes, opinions, letters), each
with the act of every reference in a label, written with an AI assistant: see its README. For each
labelled reference the extractor's answer is one of:

- right: what the label says. The same act, the document's own article, something
  the check does not read; for a label that not even a careful reader could
  settle ("unclear"), no act; and what the extractor does not read as a
  reference at all, when it is no citation of law (the list UNSEEN);
- prudent: it does not decide ("Atto non indicato"), or it says something that
  checks nothing against the wrong text (own for unknown, unknown for own);
- lost: a citation of law that is not checked, because it was given to the
  document or to something unknown, or was not seen;
- wrong: an act of law that is not the right one. The provision is then looked
  for in the wrong text: found there by chance, or reported as missing.

The tests hold the extractor to the exact lists below: a change that adds a
prudent, a lost or a wrong reference fails here, and a change that settles one
has to take it off its list.

The documents came in three series. The linking rules were written on the
first, measured and corrected on the second, and measured on the third, which
nobody had opened before: the one lost reference and the two wrong ones are
what that reading found and the rules cannot settle. On 29 November 2026 the
forty documents gave 993 right, 119 prudent, 1 lost and 2 wrong references of
1,115; `main`, on the same documents, gave 89 of them to the wrong act. Of the
619 labels that are citations of law, 537 are given to their act, 79 are left
without act, 1 is lost and 2 go to the wrong act.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

import pytest

from src.document_check.extract import Reference, split_references

CORPUS = Path(__file__).parent / "fixtures" / "document_check" / "linking"
DOCUMENTS = sorted(path.stem for path in CORPUS.glob("*.json"))

# The three series, by the numbers the names of their documents begin with, and what
# each gives.
SERIES = {
    "first": (1, 18, {"right": 389, "prudent": 20, "lost": 0, "wrong": 0}),
    "second": (21, 38, {"right": 388, "prudent": 81, "lost": 0, "wrong": 0}),
    "third": (41, 48, {"right": 216, "prudent": 18, "lost": 1, "wrong": 2}),
}

# The references on which the extractor does not decide, by their number in the labels.
# Nearly all are references without an act next to them that a reader settles by the
# meaning of the sentence, where the document gives the extractor two things to choose
# from; five are articles of another document taken for the document's own.
PRUDENT: dict[str, list[int]] = {
    "02_condizioni_generali_vendita": [4, 25],
    "04_lettera_assunzione": [5],
    "05_nomina_responsabile_trattamento": [22, 24],
    "06_modello_231_estratto": [23],
    "08_regolamento_strumenti_informatici": [5, 15, 19],
    "11_informativa_sito_web": [13],
    "12_informativa_dipendenti": [4, 12],
    "13_cookie_policy": [6],
    "14_policy_ia_aziendale": [27],
    "15_ai_policy_en": [17, 28],
    "16_parere_legale": [17],
    "17_nota_sicurezza_informatica": [4, 8, 10],
    "21_contratto_appalto_servizi": [15, 22, 23, 27],
    "22_nda_en": [15, 18],
    "23_verbale_assemblea": [2, 5, 13, 18, 24, 25],
    "24_contestazione_disciplinare": [12, 19, 22],
    "25_dpia_estratto": [2, 5, 11, 12, 13, 14, 16, 17, 23, 26, 27],
    "26_policy_whistleblowing": [13, 19, 25],
    "27_informativa_con_articoli": [13, 24, 26],
    "28_condizioni_uso_app": [17, 21, 24],
    "31_dpa_en": [5, 7, 13, 18, 19],
    "32_codice_etico": [11],
    "33_memo_ai_act_en": [2, 3, 4, 5, 7, 8, 9, 10, 11, 13, 16, 18, 19, 26],
    "34_regolamento_videosorveglianza": [15, 21, 24, 25, 28],
    "35_contratto_lavoro_estratto": [5, 8],
    "36_nota_compliance_finanziaria": [6, 15, 16, 22, 26, 28],
    "37_diffida_legale": [2, 3, 5, 8, 11, 12, 16, 24, 26],
    "38_capitolato_estratto": [10, 14, 22, 30],
    "41_locazione_commerciale": [18, 28],
    "42_privacy_notice_app_en": [25, 27],
    "43_regolamento_del_personale": [13],
    "44_verbale_cda": [9, 16, 22],
    "45_accordo_contitolarita": [7, 18, 21],
    "46_parere_licenziamento": [11, 23, 27],
    "47_marketplace_terms_en": [28],
    "48_relazione_odv": [6, 28, 29],
}

# The labels at which the extractor reads no reference at all: annexes with a letter
# ("Allegato A": the document's own) and an article of a foreign code ("Article L. 1221-8
# of the French Labour Code"). They count as right, being no citations of law the check
# could read: the list is exact, so that a reference that stops being seen fails here.
UNSEEN: dict[str, list[int]] = {
    "02_condizioni_generali_vendita": [6, 10],
    "05_nomina_responsabile_trattamento": [5, 14],
    "06_modello_231_estratto": [2, 5, 22],
    "33_memo_ai_act_en": [28],
}

# A citation of law taken for an article of the document. Under the heading of its
# article 9 a company regulation says that no sanction comes before the written charge
# and five days, "secondo l'art. 7": the workers' statute, which the line does not
# name, and the regulation has an article 7 of its own. Only the meaning tells.
LOST: dict[str, list[int]] = {
    "43_regolamento_del_personale": [28],
}

# An article given to the act written at the article before it on the line, when it is
# of another one: "non opera il divieto dell'art. 22 del GDPR, e [...] gli obblighi sui
# sistemi ad alto rischio si applicheranno secondo il calendario dell'art. 113" (the AI
# Act's), "as allowed by Article 130(4) of Italian Legislative Decree No. 196/2003. You
# may object at any time (Article 21)" (the GDPR's). Only the meaning tells. In both the
# act taken has no such article in force, and the check then reports a reference whose
# act the document does not say, not an error of the document: see
# test_an_article_missing_in_the_act_of_the_article_before_it_is_not_called_an_error in
# tests/test_document_check_linking.py.
WRONG: dict[str, list[int]] = {
    "44_verbale_cda": [25],
    "47_marketplace_terms_en": [24],
}


def _said(ref: Reference, own: bool) -> str:
    """What the extractor says of a reference: "own", "other", "none" or the key of an act."""
    if own:
        return "own"
    if ref.act is None:
        return "other" if ref.other else "none"
    return "other" if ref.act.not_read else ref.act.key


def _verdict(expected: str, said: list[str]) -> str:
    """The worst of the verdicts on the references found where a label is."""
    if not said:
        return "right" if expected in ("own", "other", "unclear") else "lost"
    verdicts = []
    for answer in said:
        if expected == "unclear":
            verdicts.append(
                "right"
                if answer == "none"
                else "prudent"
                if answer in ("own", "other")
                else "wrong"
            )
        elif expected in ("own", "other"):
            verdicts.append(
                "right"
                if answer == expected
                else "prudent"
                if answer in ("none", "own", "other")
                else "wrong"
            )
        elif answer == expected:
            verdicts.append("right")
        else:
            verdicts.append(
                "prudent" if answer == "none" else "lost" if answer in ("own", "other") else "wrong"
            )
    return next(v for v in ("wrong", "lost", "prudent", "right") if v in verdicts)


@cache
def _measure(name: str) -> tuple[dict[str, list[int]], list[str], list[int]]:
    """The labels of a document by verdict, the references found that no label covers,
    and the labels at which no reference is found."""
    labels = json.loads((CORPUS / f"{name}.json").read_text(encoding="utf-8"))
    text = (CORPUS / labels["document"]).read_text(encoding="utf-8")
    lines = text.split("\n")
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line) + 1)
    references, own = split_references(text)
    found = [(ref, False) for ref in references] + [(ref, True) for ref in own]
    covered: set[int] = set()
    seen: dict[tuple[int, str], int] = {}
    verdicts: dict[str, list[int]] = {"right": [], "prudent": [], "lost": [], "wrong": []}
    unseen: list[int] = []
    for label in labels["references"]:
        line = lines[label["line"] - 1]
        at = line.find(label["written"], seen.get((label["line"], label["written"]), 0))
        assert at >= 0, f"{name}: label {label['n']} is not on line {label['line']}"
        seen[(label["line"], label["written"])] = at + 1
        start = starts[label["line"] - 1] + at
        end = start + len(label["written"])
        said = []
        for i, (ref, is_own) in enumerate(found):
            if ref.start < end and ref.end > start:
                covered.add(i)
                said.append(_said(ref, is_own))
        verdicts[_verdict(label["belongs_to"], said)].append(label["n"])
        if not said:
            unseen.append(label["n"])
    extra = [ref.raw for i, (ref, _) in enumerate(found) if i not in covered]
    return verdicts, extra, unseen


def test_the_corpus_is_there():
    assert len(DOCUMENTS) == 40
    assert set(PRUDENT) | set(LOST) | set(WRONG) | set(UNSEEN) <= set(DOCUMENTS)
    # Every document is of a series.
    spans = [range(first, last + 1) for first, last, _ in SERIES.values()]
    assert all(any(int(name[:2]) in span for span in spans) for name in DOCUMENTS)


@pytest.mark.parametrize("name", DOCUMENTS)
def test_each_document_is_read_as_listed(name):
    verdicts, extra, unseen = _measure(name)
    assert verdicts["wrong"] == WRONG.get(name, []), f"{name}: checked against the wrong act"
    assert verdicts["lost"] == LOST.get(name, []), f"{name}: citations of law left unchecked"
    assert verdicts["prudent"] == PRUDENT.get(name, [])
    # Every reference the extractor sees is one a label covers, and every label but the
    # listed ones is a reference it sees.
    assert extra == []
    assert unseen == UNSEEN.get(name, [])


@pytest.mark.parametrize("series", SERIES)
def test_each_series(series):
    first, last, expected = SERIES[series]
    totals = {"right": 0, "prudent": 0, "lost": 0, "wrong": 0}
    for name in DOCUMENTS:
        if first <= int(name[:2]) <= last:
            for verdict, numbers in _measure(name)[0].items():
                totals[verdict] += len(numbers)
    assert totals == expected


def test_the_whole_corpus():
    totals = {"right": 0, "prudent": 0, "lost": 0, "wrong": 0}
    for name in DOCUMENTS:
        for verdict, numbers in _measure(name)[0].items():
            totals[verdict] += len(numbers)
    assert totals == {"right": 993, "prudent": 119, "lost": 1, "wrong": 2}
    assert sum(totals.values()) == 1115
