"""Whose article is it: the act a reference belongs to (src/document_check/extract.py).

A reference takes the act written next to it; failing that, an act is deduced
from the rest of the document. Until 29 November 2026 the deduction knew two
things only, the act named earlier on the line and the only act the document
names, so that "art. 8 della Carta dei servizi" in a notice that names the GDPR
was read as art. 8 of the GDPR, "di cui all'art. 2" in a contract as art. 2 of
the regulation the contract mentions, and "(Allegato 2)" after "Regolamento (UE)
2016/679" as an annex of a regulation that has none. These tests fix what the
words around an article say:

- an act or a document the check does not know ("della Carta dei servizi", "del
  CCNL applicato", "c.c.n.l."): the reference keeps that name and no act;
- a treaty of the Union, the Charter, the Convention on Human Rights: acts the
  check knows by name and does not read;
- a bare kind of act ("del Regolamento", "del medesimo decreto"): the act of
  that kind named last, or the only one the document names;
- the document itself ("della presente Policy", "il successivo art. 5", "art.
  5.3", "Allegato 1", the clauses approved one by one);
- nothing: then the article already cited, the act named earlier on the line,
  the line that opens a list, the only act of the document, and for a reference
  written as only EU acts are ("art. 6, par. 1") the only EU act.

Offline. Every article of law named here was read on its official source on 29
November 2026: Normattiva for the Italian acts, EUR-Lex for the acts of the
Union (both with scripts/check_document.py), the Publications Office for the
Charter (articles 8 and 52) and the TFEU (articles 16, 101 and 102), the
Court's site for article 8 ECHR, Fedlex for the Swiss civil code. Articles 113
and 114 of the GDPR are cited because they do not exist: the tests that name
them are about a provision missing from the act deduced for it.
"""

from __future__ import annotations

import pytest

from src.document_check.check import MISSING, NO_ACT, NOT_COVERED, VALID, build_lock, check_text
from src.document_check.extract import (
    extract_references,
    own_articles,
    pdf_lines,
    split_references,
)
from src.document_check.report import render_html, summary_lines
from tests.test_document_check import FakeSource

GDPR = "32016R0679"
AI_ACT = "32024R1689"
DORA = "32022R2554"
NIS2 = "32022L2555"
PRIVACY = "IT:dlgs:2003:196"
WORKERS = "IT:legge:1970:300"
D231 = "IT:dlgs:2001:231"
OWN = "own"


def _acts(text: str) -> list[tuple[str, str | None]]:
    """(provisions, whose) of each reference, in the document's order.

    ``whose`` is the key of an act, "?name" for an act or a document the check does not
    know, "own" for an article of the document itself, None when nothing is said.
    """
    refs, own = split_references(text)
    out: list[tuple[int, str, str | None]] = []
    for ref in refs:
        whose = ref.act.key if ref.act else (f"?{ref.other}" if ref.other else None)
        out.append((ref.start, ", ".join(p.label for p in ref.provisions), whose))
    out.extend((ref.start, ", ".join(p.label for p in ref.provisions), OWN) for ref in own)
    return [(label, whose) for _, label, whose in sorted(out)]


def _whose(text: str) -> list[str | None]:
    return [whose for _, whose in _acts(text)]


# ─── An act or a document the check does not know ────────────────────


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Si applica l'art. 13 del GDPR. Si veda anche l'art. 8 della Carta dei servizi.",
            [("art. 13", GDPR), ("art. 8", "?Carta dei servizi")],
        ),
        (
            "Si applica l'art. 13 del GDPR. Valgono anche l'art. 7 del CCNL applicato e l'art. 3 "
            "del Codice Etico.",
            [("art. 13", GDPR), ("art. 7", "?CCNL applicato"), ("art. 3", "?Codice Etico")],
        ),
        (
            "Si applica l'art. 13 del GDPR. Il Fornitore rispetta l'art. 5 del Regolamento "
            "aziendale.",
            [("art. 13", GDPR), ("art. 5", "?Regolamento aziendale")],
        ),
        (
            "Si applica l'art. 13 del GDPR. L'intervento è ammesso dall'art. 4 del Regolamento "
            "assembleare approvato dai soci.",
            [("art. 13", GDPR), ("art. 4", "?Regolamento assembleare")],
        ),
        (
            "Il trattamento segue il GDPR.\nIl contratto è retto dall'art. 2 del Codice civile "
            "svizzero.",
            [("art. 2", "?Codice civile svizzero")],
        ),
        (
            "Article 13 GDPR applies. See also Article 8 of the Supplier Code of Conduct.",
            [("art. 13", GDPR), ("art. 8", "?Supplier Code of Conduct")],
        ),
        (
            "Si applica l'art. 13 del GDPR. I prezzi sono quelli dell'art. 4 del Listino.",
            [("art. 13", GDPR), ("art. 4", "?Listino")],
        ),
    ],
)
def test_an_article_of_something_the_check_does_not_know_keeps_its_name(text, expected):
    assert _acts(text) == expected
    for ref in extract_references(text):
        if ref.other:
            assert ref.act is None and not ref.act_inferred


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # The act the check reads comes second: it is the second article's, not the first's.
        (
            "ai sensi dell'art. 7 del CCNL applicato e dell'art. 589 del Codice Penale",
            [("art. 7", "?CCNL applicato"), ("art. 589", "IT:cp")],
        ),
        (
            "art. 5 del Codice Penale Militare di Pace e art. 61 del Codice Penale",
            [("art. 5", "?Codice Penale Militare di Pace"), ("art. 61", "IT:cp")],
        ),
        (
            "l'art. 8 della Carta dei servizi tutela gli utenti, come l'art. 13 del GDPR",
            [("art. 8", "?Carta dei servizi"), ("art. 13", GDPR)],
        ),
        # The name of the first act ends where the "e" brings the next article.
        (
            "Si applica l'art. 13 del GDPR. Il rapporto è regolato dall'art. 7 del CCNL applicato "
            "e dall'art. 3 del Codice Etico aziendale.",
            [
                ("art. 13", GDPR),
                ("art. 7", "?CCNL applicato"),
                ("art. 3", "?Codice Etico aziendale"),
            ],
        ),
    ],
)
def test_the_act_named_later_in_the_sentence_is_not_the_first_articles(text, expected):
    assert _acts(text) == expected


def test_the_reference_shows_the_act_as_the_document_writes_it():
    [first, second] = extract_references(
        "Si applica l'art. 13 del GDPR. Si veda anche l'art. 8 della Carta dei servizi di Alfa."
    )
    assert first.raw == "art. 13 del GDPR"
    assert second.raw == "art. 8 della Carta dei servizi di Alfa"


def test_a_name_the_document_defines_is_read_as_it_is_defined():
    # "Contratto di Servizi" is another contract: the words after it are not its name.
    text = (
        "Con contratto del 15 dicembre 2025 (di seguito «Contratto di Servizi») le parti hanno "
        "regolato la fornitura.\n"
        "Il presente accordo prevale, fermo l'art. 7 del Contratto di Servizi in materia di "
        "corrispettivi."
    )
    assert _acts(text) == [("art. 7", "?Contratto di Servizi")]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Si applica l'art. 13 del GDPR. Al rapporto si applica l'art. 30 c.c.n.l. e, per il "
            "giudizio, l'art. 133 c.p.a.",
            [("art. 13", GDPR), ("art. 30", "?c.c.n.l."), ("art. 133", "?c.p.a.")],
        ),
        (
            "Si applica l'art. 13 del GDPR. Le ferie sono quelle dell'art. 36 CCNL Commercio.",
            [("art. 13", GDPR), ("art. 36", "?CCNL Commercio")],
        ),
    ],
)
def test_initials_the_check_does_not_know_right_after_an_article(text, expected):
    assert _acts(text) == expected


@pytest.mark.parametrize(
    ("text", "key"),
    [
        # What goes with the number of the article is not the initials of an act.
        ("Si veda l'art. 1341 u.c. c.c.", "IT:cc"),
        ("Si veda l'art. 1341, II comma, c.c.", "IT:cc"),
        ("Si veda l'art. 640 cpv. c.p.", "IT:cp"),
        ("Si vedano gli artt. 15 ss. GDPR.", GDPR),
        ("Si vedano gli artt. 15 e seguenti del GDPR.", GDPR),
        ("See Art. 28 EU GDPR.", GDPR),
    ],
)
def test_what_goes_with_the_number_is_not_the_name_of_an_act(text, key):
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == key and not ref.other


@pytest.mark.parametrize(
    "text",
    [
        "Si applica il GDPR.\nL'ART. 7 PREVEDE CHE IL CONSENSO SIA REVOCABILE.",
        "Si applica il GDPR.\nNel caso in esame l'art. 22 NON si applica.",
    ],
)
def test_capitals_of_the_sentence_are_no_initials(text):
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == GDPR and not ref.other


def test_capitals_that_may_be_a_name_stop_the_deduction():
    # "ALFA" may be a party or the initials of an act: the GDPR is not guessed over it.
    [ref] = extract_references("Si applica il GDPR.\nIn base all'art. 9 ALFA potrà recedere.")
    assert ref.act is None and not ref.other and ref.maybe_other == "ALFA"


@pytest.mark.parametrize(
    "words",
    [
        "della direttiva whistleblowing",
        "della legge anticorruzione",
        "del decreto trasparenza",
    ],
)
def test_words_that_may_name_another_act_stop_the_deduction(words):
    # The document names one directive, one law and one decree: none of them is guessed.
    text = (
        "Si applicano la direttiva (UE) 2022/2555, la legge 300/1970 e il d.lgs. 231/2001.\n"
        f"Si veda l'art. 6 {words}."
    )
    [ref] = extract_references(text)
    assert ref.act is None


def test_an_act_between_brackets_that_begin_with_other_words_is_not_the_act():
    [ref] = extract_references(
        "Si applica il GDPR.\nVale l'art. 5 del Codice Etico (adottato ai sensi del d.lgs. "
        "231/2001)."
    )
    assert ref.act is None and ref.other == "Codice Etico"
    # At the head of the bracket it is the act that the name stands for.
    [ref] = extract_references(
        "Si applica il GDPR.\nVale l'art. 6 del decreto sulla responsabilità degli enti (d.lgs. "
        "231/2001)."
    )
    assert ref.act is not None and ref.act.key == D231 and not ref.act_inferred


def test_the_article_of_what_stands_before_il_cui():
    [first, second] = extract_references(
        "I dati sono utilizzabili se il lavoratore è informato (art. 4, comma 3, St. lav.). "
        "L'informazione può stare nel Regolamento aziendale, il cui art. 12 disciplina i veicoli."
    )
    assert first.act is not None and first.act.key == WORKERS
    assert second.act is None and second.other == "Regolamento aziendale"
    assert second.raw == "Regolamento aziendale, il cui art. 12"
    # The name ends with its last word, not with the quotes and the bracket that close it.
    [ref] = extract_references(
        "Vale il regolamento di funzionamento dell'Organismo (di seguito, il «Regolamento»), "
        "il cui art. 9 prevede un'informativa annuale."
    )
    assert ref.act is None and ref.other == "Regolamento"
    [ref] = extract_references("La base è il GDPR, il cui art. 5 fissa i principi.")
    assert ref.act is not None and ref.act.key == GDPR and not ref.act_inferred
    [ref] = extract_references("The basis is the GDPR, whose Article 5 sets the principles.")
    assert ref.act is not None and ref.act.key == GDPR


def test_a_document_named_right_before_the_article():
    # After an article of the Codice del consumo on the same line: until 29 November 2026
    # "(art. 8)" was article 8 of the code.
    text = (
        "I dati per il recesso di cui all'art. 52 del Codice del consumo sono conservati per "
        "il tempo previsto dalle Condizioni generali di vendita (art. 8)."
    )
    assert _acts(text) == [
        ("art. 52", "IT:dlgs:2005:206"),
        ("art. 8", "?Condizioni generali di vendita"),
    ]
    text = (
        "Si applica il GDPR.\nIl dipendente rispetta il Codice Etico, art. 3, e la Policy (art. 5)."
    )
    assert _whose(text) == ["?Codice Etico", "?Policy"]
    # The document's own name before the article is the document.
    text = "Il presente Contratto richiama il GDPR.\nIl recesso segue il Contratto (art. 9)."
    assert _whose(text) == [OWN]
    # An annex is not "of" what stands before it: that text is the annex.
    text = "Si applica il GDPR.\nI servizi sono descritti nel Capitolato tecnico (Allegato 1)."
    assert _whose(text) == [OWN]


def test_an_act_listed_with_what_the_check_does_not_know_is_one_of_many():
    # Three documents are named, and the check reads one: it is not chosen for the others.
    [ref] = extract_references(
        "Copia dello Statuto dei lavoratori, del CCNL e del Regolamento aziendale è affissa in "
        "bacheca; La invitiamo a rileggere l'art. 4."
    )
    assert ref.act is None


def test_a_name_between_quotation_marks_after_a_kind_of_act():
    [ref] = extract_references(
        "Si applica il Regolamento (UE) 2016/679.\nI punti sono calcolati secondo l'art. 4 del "
        "Regolamento «Carta Beta»."
    )
    assert ref.act is None and ref.other == "Regolamento «Carta Beta»"


def test_a_possessive_names_what_was_just_said_not_the_document():
    text = (
        "Contratto di appalto. Si applicano il d.lgs. 231/2001 e il d.lgs. 81/2008.\n"
        "Art. 1 - Oggetto\nTesto.\nArt. 2 - Sicurezza\n"
        "Le Parti cooperano nel rispetto dello stesso decreto e delle finalità indicate al suo "
        "art. 1.\n"
    )
    assert _acts(text) == [("art. 1", OWN), ("art. 2", OWN), ("art. 1", None)]


@pytest.mark.parametrize(
    ("sentence", "name"),
    [
        ("Vale inoltre l'art. 3 del Codice Etico e il modello organizzativo.", "Codice Etico"),
        (
            "Per le ferie si applica l'art. 7 del CCNL Commercio e si rispetta il piano annuale.",
            "CCNL Commercio",
        ),
        (
            "Le forniture seguono l'art. 9 del Contratto Quadro firmato dalle parti il 3 marzo "
            "2026.",
            "Contratto Quadro",
        ),
        ("L'orario è quello dell'art. 7 del CCNL applicato dalla Società ai dipendenti.", "CCNL"),
        ("Le sanzioni sono quelle dell'art. 5 del Vostro Codice Etico.", "Codice Etico"),
        (
            "I reclami si presentano come indicato all'art. 8 della Carta dei servizi e al "
            "successivo art. 9.",
            "Carta dei servizi",
        ),
        (
            "Il futuro art. 8 del Regolamento e-Privacy disciplinerà i cookie.",
            "Regolamento e-Privacy",
        ),
        ("Il permesso segue l'art. 36 del T.U. Edilizia.", "T.U. Edilizia"),
        ("Vale l'art. 4 del Codice Etico e di Condotta.", "Codice Etico e di Condotta"),
        ("See Article 4 of the Code of Conduct signed by the parties.", "Code of Conduct"),
        ("In Spain, Article 5 of Royal Decree 1720/2007 applied.", "Royal Decree 1720/2007"),
    ],
)
def test_where_the_name_of_what_the_check_does_not_know_ends(sentence, name):
    # Until the test of 29 November 2026 the name ran on to the ninth word: "Codice Etico
    # e il modello organizzativo", "Carta dei servizi e al successivo art. 9".
    reference = extract_references(f"Si applica il GDPR.\n{sentence}")[0]
    assert reference.act is None and reference.other == name


def test_a_name_never_runs_over_an_act_the_check_knows():
    text = "Si applica il Codice privacy.\nSi veda l'art. 5 della Policy GDPR."
    assert _acts(text) == [("art. 5", "?Policy")]


def test_a_mark_that_is_no_word_ends_a_name():
    # A table saved as text: "Contratto" is the purpose in its row, not a document
    # the article belongs to.
    text = (
        "| Finalità | Base giuridica |\n| Marketing | art. 6, par. 1, lett. a) |\n"
        "| Contratto | art. 6, par. 1, lett. b) |\nIl Titolare rispetta il GDPR e il Codice privacy."
    )
    assert _whose(text) == [GDPR, GDPR]


def test_a_title_between_brackets_is_not_the_name_of_an_act():
    text = "Si applica il GDPR.\nSi veda l'art. 13 (Informativa agli interessati)."
    assert _whose(text) == [GDPR]
    # An act the check knows between brackets is still the act of the article.
    text = "Si applicano il GDPR e l'AI Act.\nSi veda l'art. 13 (GDPR)."
    assert _whose(text) == [GDPR]


def test_the_reference_shows_the_bracket_it_stands_in():
    text = (
        "Si applica il GDPR.\nLe penali sono quelle delle Condizioni generali di vendita (art. 8) "
        "e del Codice dell'amministrazione digitale (CAD), art. 20."
    )
    assert [r.raw for r in extract_references(text)] == [
        "Condizioni generali di vendita (art. 8)",
        "Codice dell'amministrazione digitale (CAD), art. 20",
    ]


def test_a_document_named_before_an_article_written_as_laws_are():
    # Commi and letters are how a law is cited: the article is the decree's, not the
    # Model's.
    text = (
        "Il Modello è adottato ai sensi del d.lgs. 231/2001.\n"
        "L'Organismo di Vigilanza è previsto dal Modello (art. 6, comma 1, lett. b)."
    )
    assert _whose(text) == [D231]


@pytest.mark.parametrize(
    "text",
    [
        "Alfa S.p.A. e Beta S.r.l. stipulano il presente Accordo sul trattamento dei dati "
        "(art. 28) in conformità al GDPR.",
        "This Data Processing Agreement (Art. 28) is entered into under the GDPR.",
    ],
)
def test_where_the_document_says_what_it_is_the_article_is_the_laws(text):
    assert _whose(text) == [GDPR]


def test_an_article_the_document_cannot_have_is_not_its_own():
    text = "Risoluzione del Contratto (art. 1456): il presente Contratto si risolve di diritto."
    assert _whose(text) == [None]
    assert own_articles(text) == []


# ─── Names a document defines for what is not an act ─────────────────


def test_a_name_defined_next_to_an_act_for_something_else():
    # "Modello" and "Gestore" are what the sentences are about, not names of the decree:
    # read as its names, every "Gestore" of the document was the decree.
    text = (
        "La Società ha adottato il modello di organizzazione previsto dall'art. 6 del D.Lgs. "
        "231/2001 (di seguito, il «Modello»); il sistema disciplinare è all'art. 6 del Modello.\n"
        "Il canale è gestito dall'Organismo di Vigilanza istituito in base all'art. 6, comma 1, "
        "lett. b), del D.Lgs. 231/2001 (di seguito, il «Gestore»).\n"
        "Si applica anche il GDPR.\n"
        "Con le modalità di cui all'art. 3, il Gestore redige un verbale."
    )
    assert _acts(text) == [
        ("art. 6", D231),
        ("art. 6", "?Modello"),
        ("art. 6, comma 1", D231),
        ("art. 3", None),
    ]
    # Initials that shorten the words before the act are those words.
    text = (
        'This Data Processing Agreement implements Article 28 of the GDPR (the "DPA"). The AI '
        "Act applies too.\nSee Article 7 of the DPA."
    )
    assert _acts(text) == [("art. 28", GDPR), ("art. 7", "?DPA")]


def test_a_name_that_can_be_an_acts_is_still_the_acts():
    for name in ("GDPR", "Regolamento", "Normativa Privacy", "Reg. UE", "RGPD"):
        text = (
            f"Si applicano il Regolamento (UE) 2016/679 (di seguito «{name}») e l'AI Act.\n"
            f"Si veda l'art. 5 del {name}."
        )
        [ref] = extract_references(text)
        assert ref.act is not None and ref.act.key == GDPR and not ref.act_inferred, name


def test_a_name_for_several_acts_together_is_none_of_them():
    # Until 29 November 2026 the name was the last act's of the list, and the article
    # was checked there.
    text = (
        "Si applicano il Regolamento (UE) 2016/679 e il d.lgs. 196/2003 (di seguito, "
        "congiuntamente, la «Normativa Privacy»).\nSi veda l'art. 5 della Normativa Privacy."
    )
    assert _acts(text) == [("art. 5", "?Normativa Privacy")]
    text = (
        '"Data Protection Laws" means the GDPR and the Italian Privacy Code.\n'
        "Supplier shall comply with Article 5 of the Data Protection Laws."
    )
    assert _acts(text) == [("art. 5", "?Data Protection Laws")]


def test_a_name_defined_in_a_clause_of_definitions():
    text = (
        '"Regulation" means Regulation (EU) 2016/679 of the European Parliament and of the '
        'Council. "AI Act" means Regulation (EU) 2024/1689.\n'
        "Health data are a special category under Article 9 of the Regulation; the Parties "
        "shall sign an agreement meeting the requirements of Article 28 thereof.\n"
        "Per «Decreto» si intende il d.lgs. 231/2001.\nSi veda l'art. 6 del Decreto."
    )
    refs = extract_references(text)
    assert [(r.act.key, r.act_inferred) for r in refs] == [
        (GDPR, False),
        (GDPR, True),  # "thereof": of the act just named
        (D231, False),
    ]


def test_a_kind_of_act_defined_for_another_document():
    # "Regolamento" is the treasury regulation of the company, also right after the GDPR.
    text = (
        "I soci approvano il regolamento interno di tesoreria (di seguito, il «Regolamento»).\n"
        "Il responsabile è designato secondo l'art. 37 del Regolamento (UE) 2016/679, e il suo "
        "compenso rientra nei limiti dell'art. 4 del Regolamento."
    )
    assert _acts(text) == [("art. 37", GDPR), ("art. 4", "?Regolamento")]


def test_a_recital_is_never_of_a_company_regulation():
    text = (
        "Il trattamento segue il Regolamento (UE) 2016/679; i controlli sono descritti nel "
        "Regolamento aziendale.\n"
        "La base è il legittimo interesse (art. 6, par. 1, lett. f), e considerando 47 del "
        "Regolamento)."
    )
    refs = extract_references(text)
    assert [r.act.key if r.act else None for r in refs] == [GDPR, GDPR]


def test_a_name_defined_after_the_act_that_amends_is_the_amended_acts():
    # A formula of every privacy notice. Until the review of 29 November 2026 "Codice
    # Privacy" became the decree of 2018 from there on.
    text = (
        "Informativa ai sensi del Regolamento (UE) 2016/679 e del D.Lgs. 196/2003, come "
        "modificato dal D.Lgs. 101/2018 (di seguito «Codice Privacy»).\n"
        "Il trattamento è lecito ai sensi dell'art. 2-ter del Codice Privacy e dell'art. 6 del GDPR."
    )
    assert _whose(text) == [PRIVACY, GDPR]


def test_a_name_for_the_acts_of_a_list_is_none_of_them():
    text = (
        "The parties comply with the GDPR and the Italian Privacy Code (the "
        '"Data Protection Laws").\nThe Processor acts under Article 28 of the Data Protection Laws.'
    )
    assert _acts(text) == [("art. 28", "?Data Protection Laws")]
    text = (
        "Il Titolare rispetta il Regolamento (UE) 2016/679 e il D.Lgs. 196/2003 (di seguito, la "
        "«Normativa Privacy»).\nL'informativa è resa ai sensi dell'art. 13 della Normativa Privacy."
    )
    assert _acts(text) == [("art. 13", "?Normativa Privacy")]
    # A name of one kind of act is the name of the act of that kind.
    text = (
        "Il Titolare rispetta il Regolamento (UE) 2016/679 e il D.Lgs. 196/2003 (di seguito, il "
        "«Codice»).\nSi veda l'art. 2-ter del Codice."
    )
    assert _whose(text) == [PRIVACY]


def test_the_name_of_a_party_is_not_the_name_of_the_act():
    text = (
        "Acme Italia S.p.A. tratta i dati ai sensi del Regolamento (UE) 2016/679 (di seguito "
        "«ACME» o «Titolare») e del codice civile.\nACME risponde ai sensi dell'art. 82."
    )
    [ref] = extract_references(text)
    assert ref.act is None
    # Initials written before the act on its line are somebody's name already.
    text = (
        "ACME S.p.A. è titolare ai sensi del Regolamento (UE) 2016/679 (di seguito «ACME») e "
        "del codice civile.\nACME risponde ai sensi dell'art. 82."
    )
    [ref] = extract_references(text)
    assert ref.act is None
    # Initials next to the name of a party are the party's, though nothing else says so.
    text = (
        "Beta S.p.A. tratta i dati ai sensi del Regolamento (UE) 2016/679 (di seguito «BSP» o "
        "«Titolare») e del codice civile.\nBSP risponde ai sensi dell'art. 82."
    )
    [ref] = extract_references(text)
    assert ref.act is None
    # A word for an act in the same brackets is still the name of the act.
    text = (
        "Alfa tratta i dati ai sensi del Regolamento (UE) 2016/679 (di seguito «Titolare» o "
        "«Regolamento») e del codice civile.\nSi veda l'art. 82 del Regolamento."
    )
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == GDPR and not ref.act_inferred


def test_a_name_alone_in_the_brackets_after_an_act():
    text = (
        "La Direttiva (UE) 2022/2555 è recepita dal d.lgs. 138/2024 (decreto NIS).\n"
        "Si veda l'art. 24 del decreto NIS."
    )
    assert _whose(text) == ["IT:dlgs:2024:138"]
    # Words that say what the act is about are no name: "(antiriciclaggio)".
    text = "Il d.lgs. 231/2007 (antiriciclaggio) e il GDPR.\nSi veda l'art. 3 dell'antiriciclaggio."
    assert _acts(text) == [("art. 3", "?antiriciclaggio")]


# ─── Treaties, the Charter, the Convention: known and not read ───────


@pytest.mark.parametrize(
    ("text", "key", "label"),
    [
        ("Si veda l'art. 16 TFUE.", "INT:tfue", "TFUE"),
        ("Si veda l'art. 16 del TFUE.", "INT:tfue", "TFUE"),
        ("(TFUE, art. 16)", "INT:tfue", "TFUE"),
        (
            "Si veda l'art. 16 del Trattato sul funzionamento dell'Unione europea.",
            "INT:tfue",
            "TFUE",
        ),
        ("See Article 16 TFEU.", "INT:tfue", "TFUE"),
        (
            "See Article 16 of the Treaty on the Functioning of the European Union.",
            "INT:tfue",
            "TFUE",
        ),
        (
            "Si veda l'art. 8 della Carta dei diritti fondamentali dell'Unione europea.",
            "INT:carta",
            "Carta dei diritti fondamentali dell'UE",
        ),
        (
            "Si veda l'art. 8 della Carta dei diritti fondamentali.",
            "INT:carta",
            "Carta dei diritti fondamentali dell'UE",
        ),
        (
            "See Article 8 of the Charter of Fundamental Rights of the European Union.",
            "INT:carta",
            "Carta dei diritti fondamentali dell'UE",
        ),
        ("Si veda l'art. 8 CEDU.", "INT:cedu", "CEDU"),
        ("Si veda l'art. 8 della Convenzione europea dei diritti dell'uomo.", "INT:cedu", "CEDU"),
        ("See Article 8 of the European Convention on Human Rights.", "INT:cedu", "CEDU"),
        ("See Article 8 ECHR.", "INT:cedu", "CEDU"),
    ],
)
def test_the_treaties_are_acts_the_check_knows_and_does_not_read(text, key, label):
    # In a document that names the GDPR: the article is the treaty's, not the regulation's.
    [ref] = extract_references(f"Il trattamento segue il GDPR.\n{text}")
    assert ref.act is not None and ref.act.key == key and ref.act.label == label
    assert ref.act.not_read and not ref.act.eu and ref.act.urn is None
    assert not ref.act_inferred and not ref.other


def test_the_court_is_not_the_convention():
    refs = extract_references("Il trattamento segue il GDPR.\nLa CEDU ha deciso; si veda l'art. 6.")
    assert [r.act.key for r in refs if r.act] == [GDPR]


def test_articles_joined_before_a_treaty_are_the_treatys():
    # Until 29 November 2026 both went to the only act the check read, the GDPR.
    text = "Si applica il GDPR.\nRilevano l'art. 101 e l'art. 102 del TFUE."
    assert _whose(text) == ["INT:tfue", "INT:tfue"]


def test_after_an_article_of_an_act_the_check_does_not_read_nothing_is_deduced():
    # "l'art. 52" may go on with the Charter, or come back to the regulation the document
    # is about: given to the Charter it would leave the check without a word.
    text = (
        "Si applica il GDPR.\nL'art. 8 della Carta dei diritti fondamentali tutela i dati; "
        "l'art. 52 ne fissa i limiti."
    )
    first, second = extract_references(text)
    assert first.act is not None and first.act.key == "INT:carta"
    assert second.act is None and not second.other
    assert second.maybe_other == "Carta dei diritti fondamentali dell'UE"
    # A document that names no act the check reads loses nothing: the article stays with
    # the act of its line.
    text = (
        "L'art. 8 della Carta dei diritti fondamentali tutela i dati; l'art. 52 ne fissa i limiti."
    )
    assert _whose(text) == ["INT:carta", "INT:carta"]


def test_an_article_of_a_treaty_is_outside_what_the_check_reads():
    check = check_text(
        "Il trattamento segue l'art. 13 del GDPR e l'art. 16 TFUE.",
        FakeSource(),
        today="2026-11-29",
    )
    assert [(f.act_name, f.status) for f in check.findings] == [
        ("GDPR", VALID),
        ("TFUE", NOT_COVERED),
    ]
    assert check.findings[1].messages == [
        "I trattati dell'Unione, la Carta dei diritti fondamentali e la Convenzione europea dei "
        "diritti dell'uomo non sono tra gli atti che il controllo legge: da controllare a mano."
    ]
    assert [d["articolo"] for d in build_lock(check)["dipendenze"]] == ["Art. 13"]


# ─── An act the check reads, written after "del" ─────────────────────


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("Si veda l'art. 13 del citato Regolamento (UE) 2016/679.", GDPR),
        ("Si veda l'art. 2-ter del predetto d.lgs. 196/2003.", PRIVACY),
        ("Si veda l'art. 2-ter del medesimo Codice privacy.", PRIVACY),
        ("Si veda l'art. 2-ter del novellato Codice privacy.", PRIVACY),
        ("See Article 5 of the said Regulation (EU) 2016/679.", GDPR),
        ("Si veda l'art. 13 del «GDPR».", GDPR),
        ("Si veda l'art. 13 del Regolamento GDPR.", GDPR),
        ("Si veda l'art. 28 del Regolamento DORA.", DORA),
        ("Si veda l'art. 21 della Direttiva NIS 2.", NIS2),
        ("See Article 5 of the EU GDPR.", GDPR),
        ("See Article 6 of the EU AI Act.", AI_ACT),
        ("Si veda l'art. 50 del testo consolidato del Regolamento (UE) 2024/1689.", AI_ACT),
        ("See Article 50 of the consolidated version of the AI Act.", AI_ACT),
        ("See Article 50 of the amended AI Act.", AI_ACT),
        # The act's name in words, then the act the check reads at the head of a bracket.
        ("Si veda l'art. 70 della legge sul diritto d'autore (l. 633/1941).", "IT:legge:1941:633"),
        (
            "Si veda l'art. 13 del Regolamento generale sulla protezione dei dati (Regolamento "
            "(UE) 2016/679).",
            GDPR,
        ),
    ],
)
def test_an_act_the_check_reads_after_the_article_is_still_its_act(text, key):
    [ref] = extract_references("Il trattamento segue la legge 132/2025.\n" + text)
    assert ref.act is not None and ref.act.key == key
    assert not ref.act_inferred


def test_del_wins_over_the_act_written_before():
    # "GDPR, art. 13" gives the article to the act before it; not when "del" follows.
    [ref] = extract_references("Si vedano il GDPR, art. 2-ter del Codice privacy.")
    assert ref.act is not None and ref.act.key == PRIVACY
    [ref] = extract_references("Riferimenti: Codice dell'amministrazione digitale (CAD), art. 20.")
    assert ref.act is not None and ref.act.key == "IT:dlgs:2005:82" and not ref.act_inferred


def test_the_act_before_is_on_the_same_line():
    # The act that ends the line before is not "written before" the article.
    text = (
        "Il presente Contratto richiama il GDPR.\n"
        "Art. 13 - Riservatezza e Codice Privacy\n"
        "Art. 14 - Foro competente\n"
    )
    assert _whose(text) == [OWN, OWN]
    text = "Si applicano il GDPR e l'AI Act.\nIl Fornitore rispetta il Codice privacy\nart. 2 e seguenti"
    assert _whose(text) == [None]


@pytest.mark.parametrize(
    ("text", "acts"),
    [
        ("GDPR, art. 33 (NIS2, art. 23; DORA, art. 19)", ["GDPR", "NIS2", "DORA"]),
        ("GDPR, Article 33 (NIS2, Article 23)", ["GDPR", "NIS2"]),
        ("GDPR, artt. 33 e 34 [NIS2, artt. 23 e 24]", ["GDPR", "NIS2"]),
        ("Il GDPR all'art. 33 (NIS2, art. 23) chiede una notifica", ["GDPR", "NIS2"]),
        ("GDPR, considerando 71 (AI Act, art. 86)", ["GDPR", "AI Act"]),
        ("AI Act, Annex III (GDPR, Article 22)", ["AI Act", "GDPR"]),
        ("D.Lgs. 196/2003 (Codice privacy), art. 2-ter (GDPR, art. 6)", ["196/2003", "GDPR"]),
        ("D.Lgs. 231/2001, art. 25-septies (D.Lgs. 81/2008)", ["231/2001"]),
        ("D.Lgs. 206/2005, art. 33 (direttiva 93/13/CEE, art. 3)", ["206/2005", "93/13/CEE"]),
        ("D.Lgs. 206/2005, art. 33 (che attua la direttiva 2005/29/CE)", ["206/2005"]),
        # The words after the article say whose it is.
        ("NIS2, art. 33 del GDPR", ["GDPR"]),
        ("NIS2, art. 33 (notifica) del GDPR", ["GDPR"]),
        # No act stands right before the article.
        ("Vedi art. 33 (GDPR), art. 23 (NIS2), art. 19 (DORA)", ["GDPR", "NIS2", "DORA"]),
        ("Il GDPR e la NIS2: l'art. 33 (GDPR) chiede una notifica", ["GDPR"]),
        ("GDPR\nart. 23 (NIS2)", ["NIS2"]),
        # The act before is of the article before it, or stands in the brackets after it.
        ("Art. 1229 del codice civile, art. 33 (GDPR)", ["codice civile", "GDPR"]),
        ("GDPR, art. 33 (NIS2), art. 19 (DORA)", ["GDPR", "DORA"]),
        ("GDPR, art. 33 [NIS2], art. 19 [DORA]", ["GDPR", "DORA"]),
        ("art. 33 [NIS2], art. 19 [DORA]", ["NIS2", "DORA"]),
        ("art. 33 (cfr. NIS2), art. 19 (DORA)", ["NIS2", "DORA"]),
        # The act before is in brackets, but not in those of the article before.
        ("GDPR, art. 33 [NIS2, art. 23 (DORA)]", ["GDPR", "NIS2"]),
        ("(art. 5 dell'AI Act; GDPR), art. 33 (NIS2, art. 23)", ["AI Act", "GDPR", "NIS2"]),
        (
            "Art. 5 dell'AI Act.\nRegolamento (UE) 2016/679 (GDPR), art. 33 (NIS2, art. 23)",
            ["AI Act", "GDPR", "NIS2"],
        ),
        # A list of articles, each with its act alone in brackets.
        (
            "Reati del D.Lgs. 231/2001: art. 640-ter (c.p.), art. 2621 (c.c.)",
            ["c.p.", "codice civile"],
        ),
        ("Informativa ai sensi del GDPR - art. 130 (Codice privacy)", ["196/2003"]),
        ("Le norme del GDPR – art. 23 [NIS2]", ["NIS2"]),
        ("GDPR: art. 33 (NIS2, art. 23)", ["GDPR", "NIS2"]),
        ("GDPR - art. 33 (NIS2: art. 23)", ["GDPR", "NIS2"]),
        ("D.Lgs. 206/2005: art. 33 (direttiva 93/13/CEE)", ["206/2005"]),
    ],
)
def test_an_act_in_the_brackets_after_an_article_that_has_its_own(text, acts):
    """As in a note, or in a table of what corresponds: "GDPR, art. 33 (NIS2, art. 23)". Every
    article of the sentence is looked at, not only the last."""
    keys = {
        "GDPR": "32016R0679",
        "NIS2": "32022L2555",
        "DORA": "32022R2554",
        "AI Act": "32024R1689",
        "93/13/CEE": "31993L0013",
        "codice civile": "IT:cc",
        "c.p.": "IT:cp",
        "196/2003": "IT:dlgs:2003:196",
        "206/2005": "IT:dlgs:2005:206",
        "231/2001": "IT:dlgs:2001:231",
    }
    assert [ref.act.key for ref in extract_references(text)] == [keys[act] for act in acts]


def test_the_article_after_an_act_in_brackets_has_it_only_by_deduction():
    """ "GDPR, art. 33 (NIS2), art. 34": nothing says whose article 34 is, and the report must say
    that its act was deduced."""
    noted, after = extract_references("GDPR, art. 33 (NIS2), art. 34.")
    assert (noted.act.key, noted.act_inferred) == ("32016R0679", False)
    assert (after.act.key, after.act_inferred) == ("32022L2555", True)


def test_an_act_in_brackets_after_the_number_of_an_article_the_document_has():
    text = (
        "Il presente Contratto richiama il GDPR.\nArt. 4 - Durata\nIl contratto dura un anno.\n"
        "Art. 5 - Riservatezza\nLe parti seguono anche l'art. 5 (GDPR).\n"
        "Art. 6 - Foro\nIl foro è Milano.\n"
    )
    assert _whose(text) == [OWN, OWN, GDPR, OWN]


def test_thousands_of_articles_each_with_an_act_in_brackets():
    refs = extract_references("GDPR, " + ", ".join(f"art. {n} (NIS2)" for n in range(1, 3001)))
    assert len(refs) == 3000


# ─── A bare kind of act ──────────────────────────────────────────────


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # One regulation is named: "del Regolamento" is that one.
        ("Informativa ai sensi del GDPR. L'art. 13 del Regolamento prevede le informazioni.", GDPR),
        ("Informativa ai sensi del GDPR. Si veda l'art. 13 del Regolamento.", GDPR),
        ("Informativa ai sensi del GDPR. Si veda l'art. 13 del Regolamento europeo.", GDPR),
        ("Informativa ai sensi del GDPR. Si veda l'art. 13 del Regolamento UE.", GDPR),
        ("Informativa ai sensi del GDPR. Si veda l'art. 13 del medesimo Regolamento.", GDPR),
        ("Informativa ai sensi del GDPR. Si veda l'art. 13 del suddetto Regolamento.", GDPR),
        ("Informativa ai sensi del GDPR. Si veda l'art. 5 del Regolamento stesso.", GDPR),
        ("Informativa ai sensi del GDPR. Si vedano gli artt. 15 e seguenti del Regolamento.", GDPR),
        (
            "Informativa ai sensi del GDPR. I diritti degli artt. 15-18 del Regolamento "
            "scrivendo al titolare.",
            GDPR,
        ),
        ("This policy follows the AI Act. Article 5 of the Regulation prohibits it.", AI_ACT),
        ("This policy follows the AI Act. Article 5 of the Act prohibits it.", AI_ACT),
        ("This policy follows the AI Act. See Article 5 of the said Regulation.", AI_ACT),
        ("This policy follows the AI Act. See Article 5 of that Regulation.", AI_ACT),
        (
            "La Società applica il d.lgs. 231/2001. L'art. 6 del Decreto prevede l'Organismo.",
            D231,
        ),
        ("La Società applica il d.lgs. 231/2001. Si veda l'art. 6 del decreto in parola.", D231),
        ("La Società applica il d.lgs. 231/2001. Si veda l'art. 6 del D.Lgs. citato.", D231),
        ("La Società applica il d.lgs. 231/2001 (art. 6 d.lgs. cit.).", D231),
        ("La Società applica il d.lgs. 231/2001. Si veda l'art. 6 del decreto legislativo.", D231),
    ],
)
def test_a_bare_kind_of_act_is_the_act_of_that_kind_the_document_names(text, expected):
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == expected
    assert ref.act_inferred and ref.inferred_by == "kind"


@pytest.mark.parametrize(
    ("text", "name"),
    [
        # No act of that kind is named: the article is of something the check does not know.
        ("Informativa ai sensi del GDPR. L'art. 2-ter del Codice riguarda la base.", "Codice"),
        ("Informativa ai sensi del GDPR. Si veda l'art. 4 dello Statuto.", "Statuto"),
        ("Il rapporto segue il Codice privacy. Si veda l'art. 13 del Regolamento.", "Regolamento"),
        ("Si applica il codice civile. Il compenso rispetta l'art. 12 dello Statuto.", "Statuto"),
    ],
)
def test_a_kind_of_act_the_document_does_not_name_is_no_act_of_the_document(text, name):
    [ref] = extract_references(text)
    assert ref.act is None and ref.other == name and not ref.act_inferred


def test_each_kind_finds_its_own_act_when_the_document_names_two():
    refs = extract_references(
        "Si applicano il GDPR e il Codice privacy.\n"
        "Si vedano l'art. 13 del Regolamento e l'art. 2-ter del Codice."
    )
    assert [(r.act.key if r.act else None, r.act_inferred) for r in refs] == [
        (GDPR, True),
        (PRIVACY, True),
    ]


def test_two_acts_of_the_kind_are_acts_to_choose_from():
    [ref] = extract_references(
        "Si applicano il GDPR e l'AI Act.\nSi veda l'art. 5 del Regolamento."
    )
    assert ref.act is None and not ref.other
    # The one named earlier on the line is the one meant.
    [ref] = extract_references(
        "Si applicano il GDPR e l'AI Act.\nL'AI Act vieta alcune pratiche: si veda l'art. 5 del "
        "Regolamento."
    )
    assert ref.act is not None and ref.act.key == AI_ACT and ref.act_inferred
    # An act the check does not read is one of the two all the same.
    [ref] = extract_references(
        "Si applicano il d.lgs. 231/2001 e il decreto ministeriale 14 gennaio 2008.\n"
        "Si veda l'art. 3 del Decreto."
    )
    assert ref.act is None and not ref.other


def test_a_word_that_points_back_takes_the_act_named_last():
    text = (
        "La Società applica il Regolamento (UE) 2016/679.\n"
        "Le pratiche vietate sono quelle dell'art. 5 del Regolamento (UE) 2024/1689.\n"
        "I lavoratori sono informati come previsto dall'art. 26, par. 7, del medesimo regolamento."
    )
    assert _whose(text) == [AI_ACT, AI_ACT]
    # "della medesima", "dello stesso": the act just named.
    text = (
        "Si applica il GDPR. La legge 20 maggio 1970, n. 300 tutela i lavoratori; l'art. 18 della "
        "medesima riguarda il licenziamento."
    )
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == WORKERS and ref.act_inferred


@pytest.mark.parametrize(
    "words",
    [
        "del Regolamento condominiale",
        "del Regolamento interno",
        "del Regolamento Consob",
        "del Regolamento n. 5/2019",
        "del Regolamento di condominio",
        "del Regolamento assembleare",
        "del Regolamento delegato",
        "del Regolamento CLP",
        "del Codice etico",
        "dello Statuto della società",
        "della legge regionale",
        "of the Regulation on medical devices",
    ],
)
def test_a_kind_of_act_with_more_words_is_another_act(words):
    [ref] = extract_references(f"Si applica il GDPR.\nSi veda l'art. 5 {words}.")
    assert ref.act is None or ref.act.not_read
    assert ref.other or (ref.act is not None and ref.act.not_read)


def test_a_document_that_uses_the_word_for_something_else():
    # "Regolamento" is also the company's own: the GDPR is not guessed.
    text = (
        "Il trattamento segue il GDPR. I controlli sono descritti nel Regolamento aziendale.\n"
        "Si richiama l'art. 8 del Regolamento."
    )
    [ref] = extract_references(text)
    assert ref.act is None and not ref.other and ref.maybe_other == "Regolamento aziendale"
    # Named last on the line, it is the one meant.
    text = (
        "Ai sensi dell'art. 4, comma 3, Statuto dei Lavoratori, le modalità d'uso sono descritte "
        "nel Regolamento aziendale sugli strumenti informatici, che riceve con la presente; "
        "richiamiamo l'art. 8 del Regolamento. I dati sono trattati secondo il GDPR."
    )
    assert _acts(text) == [
        ("art. 4, comma 3", WORKERS),
        ("art. 8", "?Regolamento aziendale sugli strumenti informatici"),
    ]


def test_a_code_is_an_act_only_if_the_document_calls_it_so():
    # The civil code is cited by its initials: "del Codice" is the decree defined so.
    text = (
        "Il d.lgs. 206/2005 (nel seguito: Codice) tutela i consumatori; resta fermo l'art. 2043 "
        "c.c.\nSi veda l'art. 33 del Codice."
    )
    assert _whose(text) == ["IT:cc", "IT:dlgs:2005:206"]
    # A code of ethics next to the civil code: "del Codice" is not the civil code.
    text = (
        "La Società adotta il Codice Etico ai sensi del d.lgs. 231/2001 e del codice civile.\n"
        "Si veda l'art. 5 del Codice."
    )
    [ref] = extract_references(text)
    assert ref.act is None and not ref.other
    # "Testo Unico" is the act the document calls so, not the other consolidated text.
    text = (
        "Si applicano il Testo Unico sulla sicurezza e l'art. 21 TUF.\n"
        "Si veda l'art. 18 del Testo Unico."
    )
    assert _whose(text) == ["IT:dlgs:1998:58", "IT:dlgs:2008:81"]


def test_the_number_alone_of_an_act_named_in_full():
    text = (
        "La Società applica il d.lgs. 81/2008.\n"
        "Si vedano l'art. 18 del D.Lgs. 81 e l'art. 1 del Decreto 81."
    )
    refs = extract_references(text)
    assert [(r.act.key, r.act_inferred) for r in refs] == [("IT:dlgs:2008:81", False)] * 2
    # A number the document does not name in full, or names in full only later, is no act.
    [ref] = extract_references("Si applica il GDPR.\nSi veda l'art. 3 della legge 104.")
    assert ref.act is None
    refs = extract_references("Si veda l'art. 18 del D.Lgs. 81.\nSi applica il d.lgs. 81/2008.")
    assert refs[0].act is None


def test_decree_231_is_the_decree_of_2001():
    # "il Decreto 231" is the name in use of d.lgs. 231/2001, also in a document that
    # names in full only the decree 231 of 2007, against money laundering.
    text = (
        "L'Organismo di Vigilanza esercita i poteri di cui all'art. 6 del Decreto 231.\n"
        "L'adeguata verifica segue il d.lgs. 21 novembre 2007, n. 231."
    )
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == D231 and not ref.act_inferred
    # A document that defines the name for the other decree means that one.
    text = (
        "La Banca applica il d.lgs. 21 novembre 2007, n. 231 (di seguito «Decreto 231»).\n"
        "Si veda l'art. 3 del Decreto 231."
    )
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == "IT:dlgs:2007:231"


@pytest.mark.parametrize(
    ("line", "act"),
    [
        ("Dati trattati: nome, cognome, codice fiscale, indirizzo.", PRIVACY),
        ("Per la fatturazione servono il Codice Fiscale e il codice IBAN.", PRIVACY),
        ("Il codice sorgente resta del Fornitore.", PRIVACY),
    ],
)
def test_common_words_made_with_a_kind_of_act_name_no_document(line, act):
    # Until the review of 29 November 2026 "codice fiscale" was something else the
    # document called a code, and "dell'art. 2-ter del Codice" was left without act.
    # The first line introduces the code with its name and its number: since 17 December
    # 2026 the act deduced so is marked "introduced", no longer "kind".
    text = (
        f"Informativa ai sensi del Codice privacy (d.lgs. 196/2003).\n{line}\n"
        "Il trattamento è lecito ai sensi dell'art. 2-ter del Codice."
    )
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == act and ref.inferred_by == "introduced"


@pytest.mark.parametrize(
    ("first", "second", "third", "act"),
    [
        (
            "Si contesta la violazione dello Statuto dei lavoratori.",
            "Il rapporto è regolato dalla legge italiana.",
            "Ai sensi dell'art. 7 della legge, Lei ha cinque giorni per le giustificazioni.",
            WORKERS,
        ),
        (
            "La società ha adottato il Modello ai sensi del d.lgs. 231/2001.",
            "Il decreto ingiuntivo è stato notificato ieri.",
            "L'art. 6 del Decreto esonera l'ente.",
            D231,
        ),
        (
            "Il Fornitore rispetta il Regolamento (UE) 2016/679.",
            "Il regolamento interno del personale è disponibile in bacheca.",
            "L'art. 32 del Regolamento impone misure di sicurezza.",
            GDPR,
        ),
        (
            "This policy implements the AI Act.",
            "The Supplier is not liable for any act of God.",
            "Article 5 of the Act prohibits certain practices.",
            AI_ACT,
        ),
        (
            "This memo concerns Regulation (EU) 2024/1689 (the AI Act).",
            "The regulation of artificial intelligence in Europe is new.",
            "Article 6 of the Regulation classifies high-risk systems.",
            AI_ACT,
        ),
    ],
)
def test_a_kind_of_act_in_small_letters_is_no_other_document(first, second, third, act):
    assert _whose(f"{first}\n{second}\n{third}") == [act]


def test_a_kind_of_act_in_small_letters_cited_with_an_article_is_another_document():
    text = (
        "Il Fornitore rispetta il Regolamento (UE) 2016/679.\n"
        "Il dipendente rispetta l'art. 4 del regolamento interno.\n"
        "L'art. 32 del Regolamento impone misure di sicurezza."
    )
    refs = extract_references(text)
    assert refs[0].other == "regolamento interno"
    assert refs[1].act is None and refs[1].maybe_other == "regolamento interno"


@pytest.mark.parametrize(
    "words",
    [
        "del Regolamento UE",
        "del Reg. UE",
        "del Regolamento U.E.",
        "del Regolamento europeo",
        "del Regolamento europeo sulla privacy",
        "of the EU Regulation",
    ],
)
def test_a_kind_of_act_said_to_be_of_the_union(words):
    # Whatever else the document calls a regulation, "del Regolamento UE" is the one of
    # the Union it names.
    article = "Article 13" if words.startswith("of") else "L'art. 13"
    text = f"Si applicano il GDPR e il Regolamento aziendale di Alfa.\n{article} {words} va letto."
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == GDPR and ref.inferred_by == "kind"


@pytest.mark.parametrize(
    ("words", "act"),
    [
        ("del c.d. Codice Privacy", PRIVACY),
        ("del cd. GDPR", GDPR),
        ("del cosiddetto GDPR", GDPR),
        ("del sopra citato GDPR", GDPR),
        ("del summenzionato GDPR", GDPR),
        ("del nostro Codice civile", "IT:cc"),
        ("of the EU's GDPR", GDPR),
    ],
)
def test_words_between_del_and_an_act_the_check_knows(words, act):
    article = "Article 2" if words.startswith("of") else "l'art. 2"
    text = (
        f"Si applicano il GDPR, il Codice privacy e il codice civile.\nSi veda {article} {words}."
    )
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == act and not ref.act_inferred


@pytest.mark.parametrize(
    "words",
    [
        "del più volte citato Regolamento",
        "of the above Regulation",
        "of the abovementioned Regulation",
    ],
)
def test_more_words_that_point_back(words):
    article = "Article 5" if words.startswith("of") else "l'art. 5"
    text = f"Il GDPR è la norma di riferimento. Si applica {article} {words}."
    assert _whose(text) == [GDPR]


def test_words_for_the_law_in_general_name_no_document():
    # "La normativa privacy" is the law the document is about, not a document of its own.
    text = "Il GDPR tutela i dati. I diritti sono quelli dell'art. 15 della normativa privacy."
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == GDPR and ref.act_inferred
    text = "Il GDPR tutela i dati. I diritti sono quelli dell'art. 15 della citata normativa."
    assert _whose(text) == [GDPR]
    # With two acts named, nobody says which.
    text = (
        "Il GDPR e il Codice privacy tutelano i dati.\n"
        "I diritti sono quelli dell'art. 15 della normativa privacy."
    )
    assert _whose(text) == [None]


def test_the_act_on_the_next_line_of_a_text_cut_short():
    # Lines wrapped by hand, or a link around the name of the act in a page.
    text = "The Processor shall assist the Controller as required by Article 28 of the\nGDPR."
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == GDPR and not ref.act_inferred
    assert ref.raw == "Article 28 of the GDPR"
    text = (
        "The AI Act lists high-risk systems. The GDPR also applies under Article 22 of that\n"
        "Regulation."
    )
    assert _whose(text) == [GDPR]
    # A kind of act at the end of its line may go on as the name of something else. Since 28
    # December 2026 the two lines are read as one, and the name is whole.
    text = "Il GDPR si applica. Il dipendente rispetta l'art. 5 del Regolamento\naziendale."
    assert _whose(text) == ["?Regolamento aziendale"]
    # Not at a fixed width: a line longer than the others is a paragraph of its own.
    text = f"{'Il GDPR si applica. ' * 10}Vale l'art. 5 del Regolamento\naziendale."
    assert _whose(text) == [None]


def test_dello_stesso_is_what_is_named_last_act_or_not():
    text = (
        "Il Fornitore dichiara di conoscere il d.lgs. 231/2001 e il Codice Etico del "
        "Committente, e di rispettare l'art. 3 dello stesso."
    )
    assert _acts(text) == [("art. 3", "?Codice Etico del Committente")]


def test_lo_statuto_alone_may_be_the_companys_or_the_workers():
    # In the papers of a company "lo Statuto" is its own; in a letter about a sanction it
    # is the workers' statute. On the documents of the third series, never seen before, the
    # workers' statute named ten lines above took the company's article; the second review
    # found the letters where the rule made to mend that lost the workers' one. Where the
    # document names the workers' statute, nobody decides.
    text = (
        "Le sanzioni seguono la procedura prevista dallo Statuto dei lavoratori (art. 7).\n"
        "Il budget è approvato dal Consiglio nell'esercizio dei poteri dell'art. 22 dello Statuto."
    )
    first, doubt = extract_references(text)
    assert first.act is not None and first.act.key == WORKERS
    assert doubt.act is None and not doubt.other and doubt.maybe_other == "Statuto"
    assert doubt.maybe_act is not None and doubt.maybe_act.key == WORKERS
    # On the same line too, before or after the article.
    for text in (
        "L'accordo è firmato come chiede l'art. 4 dello Statuto dei lavoratori. L'art. 23 dello "
        "Statuto riserva al Consiglio le decisioni sugli investimenti.",
        "L'accordo è firmato come chiede l'art. 4 dello Statuto dei lavoratori. Lo Statuto, "
        "all'art. 21, riserva al Consiglio le decisioni sugli investimenti.",
    ):
        assert _whose(text) == [WORKERS, None], text
    # The article already cited with the workers' statute is that one.
    text = (
        "Contestazione ai sensi dell'art. 7 della legge 300/1970 (Statuto dei lavoratori).\n"
        "A norma dell'art. 7 dello Statuto, potrà presentare le Sue giustificazioni."
    )
    second = extract_references(text)[1]
    assert second.act is not None and second.act.key == WORKERS and second.inferred_by == "kind"
    assert second.maybe_act is None and not second.maybe_other
    # A document that names no statute the check reads: the company's own.
    text = "Si applica il GDPR.\nIl Consiglio delibera ai sensi dell'art. 22 dello Statuto."
    assert _acts(text) == [("art. 22", "?Statuto")]
    # "dello Statuto medesimo" after a bare "Statuto" points at that one: both undecided.
    text = (
        "Si applica lo Statuto dei lavoratori.\nIl datore rispetta l'art. 19 dello Statuto; "
        "restano fermi gli artt. 23 e 24 dello Statuto medesimo."
    )
    assert _whose(text) == [None, None]
    # With its name in full it is written, wherever it stands.
    text = (
        "Si applica il GDPR.\nLo Statuto dei lavoratori, all'art. 4, vieta i controlli a distanza."
    )
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == WORKERS and not ref.act_inferred


def test_what_the_check_says_of_an_article_of_lo_statuto():
    text = (
        "Le sanzioni seguono la procedura prevista dallo Statuto dei lavoratori (art. 7).\n"
        "Il budget è approvato dal Consiglio nell'esercizio dei poteri dell'art. 22 dello Statuto."
    )
    doubt = check_text(text, FakeSource(), today="2026-11-29").findings[-1]
    assert doubt.status is NO_ACT
    assert doubt.messages == [
        "Il documento non dice di quale atto è questo riferimento.",
        "«Statuto» può essere Legge 300/1970 (Statuto dei lavoratori), che il documento nomina, "
        "oppure un documento che il controllo non legge (lo statuto di una società, per esempio): "
        "il controllo non sceglie.",
    ]


# ─── The document itself ─────────────────────────────────────────────


@pytest.mark.parametrize(
    "words",
    [
        "art. 6 della presente Policy",
        "art. 6 del presente Codice Etico",
        "art. 6 del presente Modello",
        "art. 6 della presente informativa",
        "art. 6 della presente",
        "Allegato 1 alla presente Cookie Policy",
        "Article 4 of this Code",
        "Article 4 of this Policy",
        "Annex 1 to this Policy",
        "Annex I to this Agreement",
    ],
)
def test_the_document_names_itself(words):
    text = f"Il Regolamento (UE) 2016/679 si applica. Si veda {words}."
    assert _whose(text) == [OWN]
    assert [r.raw for r in own_articles(text)] == [words]


def test_the_name_a_document_gives_itself():
    text = (
        "Il presente regolamento (di seguito «Regolamento») disciplina gli strumenti di Lambda.\n"
        "Il trattamento rispetta il Regolamento (UE) 2016/679 (di seguito «GDPR»).\n"
        "La violazione degli artt. 4, 5 e 6 del Regolamento è illecito disciplinare.\n"
    )
    assert _acts(text) == [("art. 4, art. 5, art. 6", OWN)]
    text = (
        'This Data Processing Agreement (the "DPA") implements Article 28 of the GDPR.\n'
        "Sub-processors are listed under Article 7 of the DPA.\n"
    )
    assert _acts(text) == [("art. 28", GDPR), ("art. 7", OWN)]
    text = (
        "Il presente Codice Etico vincola i dipendenti. Si applica il codice civile.\n"
        "Si veda l'art. 5 del Codice."
    )
    assert _whose(text) == [OWN]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # After an article of the civil code on the same line.
        (
            "I soci agiscono secondo buona fede (art. 1375 c.c.). Il trasferimento in violazione "
            "del presente art. 6 è inefficace.",
            ["IT:cc", OWN],
        ),
        ("Si applica il GDPR.\nLa responsabilità è regolata dall'art. 5.3.", [OWN]),
        (
            "Si applica il GDPR.\nVale l'art. 4.2, lett. b), della presente Policy.",
            [OWN],
        ),
        ("The AI Act applies.\nUsers are informed (Art. 6.1).", [OWN]),
    ],
)
def test_words_that_make_an_article_the_documents_own(text, expected):
    assert _whose(text) == expected


@pytest.mark.parametrize(
    ("sentence", "expected"),
    [
        ("I Servizi sono sospesi alle condizioni del successivo art. 5.", [OWN]),
        ("Il rimborso segue le modalità del precedente art. 3.", [OWN]),
        # Article 11 does not come after article 1218: it is a clause of the contract.
        (
            "La Lavoratrice risponde dei danni secondo l'art. 1218 del codice civile; resta "
            "salvo quanto previsto dal successivo art. 11 in materia disciplinare.",
            ["IT:cc", OWN],
        ),
        # The article after, or before, the one just cited is of the same act.
        ("Informativa ai sensi dell'art. 13 del GDPR e del successivo art. 14.", [GDPR, GDPR]),
        (
            "Vale l'art. 1218 del codice civile, come già il precedente art. 1176.",
            ["IT:cc", "IT:cc"],
        ),
    ],
)
def test_the_next_article_in_a_document_with_articles_of_its_own(sentence, expected):
    assert _whose(f"Il presente Contratto richiama il GDPR.\n{sentence}") == expected


def test_the_next_article_of_the_act_cited_on_the_line_before():
    # A commentary goes on from one line to the next.
    text = "L'art. 13 del GDPR riguarda i dati raccolti presso l'interessato.\nIl successivo art. 14 gli altri."
    assert _whose(text) == [GDPR, GDPR]
    # In a contract that has an article 14 of its own, that is the one.
    text = (
        "Il presente Contratto richiama il GDPR.\nArt. 1 - Oggetto\nArt. 14 - Dati\n"
        "L'informativa è resa ai sensi dell'art. 13 del GDPR.\nSi veda il successivo art. 14."
    )
    assert _whose(text)[-2:] == [GDPR, OWN]


def test_the_next_article_in_a_document_that_shows_no_article_of_its_own():
    # Until the review of 29 November 2026 it was taken for the document's, and a
    # citation of the law was left unchecked without a word: now nobody decides.
    for text in (
        "Informativa resa ai sensi del GDPR.\nI diritti sono previsti dai successivi artt. 15, 16 e 17.",
        "Notice under the GDPR.\nYour rights are in the next Article 15.",
    ):
        [ref] = extract_references(text)
        assert ref.act is None and ref.maybe_own
        assert own_articles(text) == []


@pytest.mark.parametrize(
    "text",
    [
        "Informativa resa ai sensi del GDPR.\nI diritti sono previsti dai seguenti artt. 15, 16 e 17.",
        "This notice is given under the GDPR.\nYou have the rights set out in the following "
        "Articles 15 to 22.",
    ],
)
def test_the_following_articles_announce_a_list(text):
    # "I seguenti artt." says a list follows, not where the articles are.
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == GDPR and ref.inferred_by == "only"
    assert own_articles(text) == []


@pytest.mark.parametrize(
    ("text", "act"),
    [
        (
            "Under the GDPR, controllers act lawfully. Article 6 in this respect lists the legal "
            "bases.",
            GDPR,
        ),
        (
            "Il GDPR regola il consenso. L'art. 7 nella presente fattispecie impone la prova del "
            "consenso.",
            GDPR,
        ),
        (
            "Ai sensi dell'art. 13, nella presente informativa trovi le informazioni sul "
            "trattamento. Titolare è Alfa S.r.l., che rispetta il GDPR.",
            GDPR,
        ),
        (
            "Il codice civile regola l'inadempimento. L'art. 1218 della presente disciplina è "
            "centrale.",
            "IT:cc",
        ),
        ("We comply with the GDPR. Under the GDPR, Article 6 of this kind is rare.", GDPR),
    ],
)
def test_words_with_presente_that_do_not_say_whose_the_article_is(text, act):
    # Only "del presente Contratto", "of this Agreement" say it: until the review of 29
    # November 2026 any preposition did, and these citations were lost.
    assert own_articles(text) == []
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == act


def test_an_annex_to_the_document():
    text = "Si applica l'AI Act.\nLe misure sono nell'Allegato II al presente Contratto."
    assert _whose(text) == [OWN]
    text = "The AI Act applies.\nThe measures are set out in Annex II to this Agreement."
    assert _whose(text) == [OWN]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # An annex with its own number is the document's, whatever act is named near it.
        (
            "Il Fornitore agisce ai sensi dell'art. 28 del Regolamento (UE) 2016/679 (di seguito "
            "«GDPR»), alle condizioni dell'accordo riportato nell'Allegato 3.",
            [GDPR, OWN],
        ),
        (
            "L'informativa è resa ai sensi dell'art. 13 del Regolamento (UE) 2016/679 "
            "(Allegato 2).",
            [GDPR, OWN],
        ),
        ("The AI Act applies.\nApproved systems are listed in Annex 1.", [OWN]),
        ("Si applica il GDPR.\nPer ricevuta e accettazione, anche degli Allegati 1 e 2", [OWN]),
        ("Si applica il GDPR.\nAllegato 1 - Elenco dei cookie", [OWN]),
        # An annex of another document is that document's.
        (
            "Si applica il GDPR.\nAggiornamento dell'Allegato 2 alla Procedura Incidenti.",
            ["?Procedura Incidenti"],
        ),
        (
            "The AI Act applies.\nSee Annex I to the Machinery Regulation.",
            ["?Machinery Regulation"],
        ),
        # A Roman number is how the acts of the Union number theirs.
        ("The AI Act applies.\nAn Annex III AI system needs human oversight.", [AI_ACT]),
        ("Si applica l'AI Act.\nIl sistema rientra nell'Allegato III.", [AI_ACT]),
        ("Si applica il GDPR.\nSi veda l'Allegato III dell'AI Act.", [AI_ACT]),
    ],
)
def test_annexes(text, expected):
    assert _whose(text) == expected


CONTRACT = """CONTRATTO DI FORNITURA DI SERVIZI CLOUD
tra Alfa Servizi S.r.l. (Fornitore) e Beta Logistica S.p.A. (Cliente).

Art. 1 - Oggetto
1.1 Il Fornitore eroga i servizi descritti nell'Allegato 1.

Art. 2 Corrispettivi
2.1 Le fatture sono pagate entro trenta giorni; in caso di ritardo vale il successivo art. 5.

Art. 3) Obblighi del Cliente
3.1 Il Cliente rispetta l'art. 3 della Policy di uso accettabile.

Art. 4
Durata e rinnovo
4.1 Il Contratto dura un anno.

ART. 5 SOSPENSIONE DEI SERVIZI
5.1 Il Fornitore può sospendere i Servizi in caso di mancato pagamento dei corrispettivi di cui all'art. 2.

Art. 6 - Limitazione di responsabilità
6.1 Resta ferma la responsabilità di cui all'art. 1218 Cod. Civ.; il Fornitore risponde nei limiti dell'art. 6, e non oltre.

Art. 7 - Riservatezza e Codice Privacy
7.1 Il Fornitore tratta i dati quale responsabile ai sensi dell'art. 28 del Regolamento (UE) 2016/679 (di seguito «GDPR») e segue le istruzioni dell'art. 3.
7.2 Le misure di sicurezza sono quelle dell'art. 32.

Art. 8 - Foro competente
8.1 Per ogni controversia è competente il foro di Milano.

Ai sensi e per gli effetti degli artt. 1341 e 1342 del codice civile, il Cliente dichiara di approvare specificamente le clausole di cui agli artt. 4 (Durata e rinnovo), 5 (Sospensione dei Servizi), 6 (Limitazione di responsabilità) e 8 (Foro competente).
"""


def test_a_contract_with_its_own_articles():
    assert _acts(CONTRACT) == [
        ("art. 1", OWN),  # the heading
        ("allegato 1", OWN),
        ("art. 2", OWN),  # a heading with no mark after the number
        ("art. 5", OWN),  # "il successivo art. 5"
        ("art. 3", OWN),  # "Art. 3) ..."
        ("art. 3", "?Policy di uso accettabile"),
        ("art. 4", OWN),  # the heading alone on its line
        ("art. 5", OWN),  # the heading in capitals
        ("art. 2", OWN),  # "di cui all'art. 2": the contract has an article 2
        ("art. 6", OWN),
        ("art. 1218", "IT:cc"),
        ("art. 6", None),  # after an article of the civil code: its own, or the code's
        ("art. 7", OWN),  # the heading names an act, and goes on from article 6
        ("art. 28", GDPR),
        ("art. 3", None),  # after an article of the GDPR: its own, or the regulation's
        ("art. 32", None),  # not its own (it has eight articles), and it names two acts
        ("art. 8", OWN),
        ("art. 1341, art. 1342", "IT:cc"),
        # The clauses approved one by one, each with its title between brackets.
        ("art. 4, art. 5, art. 6, art. 8", OWN),
    ]
    doubts = [r for r in extract_references(CONTRACT) if r.act is None and not r.other]
    assert [(r.provisions[0].label, r.maybe_own) for r in doubts] == [
        ("art. 6", True),
        ("art. 3", True),
        ("art. 32", False),
    ]


@pytest.mark.parametrize(
    "clause",
    [
        "Il Cliente dichiara di approvare specificamente gli artt. 2, 7 e 10.",
        "Il Cliente dichiara di approvare specificatamente le clausole di cui agli artt. 2, 7 e 10.",
        "Il Cliente dichiara di accettare espressamente gli artt. 2, 7 e 10.",
        "Per specifica approvazione delle clausole di cui agli artt. 2, 7 e 10.",
        "IL CLIENTE APPROVA SPECIFICAMENTE GLI ARTT. 2, 7 E 10.",
        "Customer specifically approves the following clauses: Articles 2, 7 and 10.",
    ],
)
def test_the_clauses_approved_one_by_one_are_the_documents(clause):
    # In a document that names the civil code only: until 29 November 2026 they were
    # read as articles 2, 7 and 10 of the code.
    text = f"Il contratto è regolato dal codice civile.\n{clause}"
    assert _acts(text) == [("art. 2, art. 7, art. 10", OWN)]


def test_the_clause_of_approval_keeps_the_articles_of_the_code():
    text = (
        "Il contratto è regolato dal codice civile.\n"
        "Ai sensi degli artt. 1341 e 1342 c.c. il Cliente approva specificamente gli artt. 5 e 7, "
        "nonché la deroga all'art. 1218 c.c."
    )
    assert _acts(text) == [
        ("art. 1341, art. 1342", "IT:cc"),
        ("art. 5, art. 7", OWN),
        ("art. 1218", "IT:cc"),
    ]
    # The list on the lines after the colon.
    text = (
        "Il contratto è regolato dal codice civile.\n"
        "Il Cliente approva specificamente le seguenti clausole:\n"
        "- art. 5 (Durata e rinnovo tacito);\n"
        "- art. 7 (Recesso);\n"
        "Per il resto si veda l'art. 1375.\n"
    )
    assert _whose(text) == [OWN, OWN, "IT:cc"]
    # A number no contract reaches is an article of the code, approved or not.
    text = (
        "Il contratto è regolato dal codice civile.\n"
        "Il Conduttore approva specificamente gli artt. 1218 e 1375."
    )
    assert _whose(text) == ["IT:cc"]
    assert _whose(text.replace("1218 e 1375", "5 e 7")) == [OWN]


def test_clauses_that_are_not_approved_stay_the_acts():
    # No word of approval: "le clausole di cui all'art. 28" are the GDPR's.
    [ref] = extract_references(
        "Si applica il GDPR.\nLe parti adottano le clausole contrattuali di cui all'art. 28."
    )
    assert ref.act is not None and ref.act.key == GDPR


@pytest.mark.parametrize(
    ("heading", "expected"),
    [
        # It goes on from the heading before it: the document's own article 3.
        ("Art. 3 - Riservatezza e Codice Privacy", OWN),
        ("Articolo 3 (Trattamento dei dati ai sensi del GDPR)", OWN),
        ("Art. 3 - Rinvio al Codice Civile", OWN),
        # It does not: an article of the act it names.
        ("Art. 15 - Diritto di accesso (GDPR)", GDPR),
        ("Art. 50 - Obblighi di trasparenza dell'AI Act", AI_ACT),
        # The act at the number is the article's own.
        ("Art. 33 GDPR - Notifica", GDPR),
    ],
)
def test_a_heading_that_names_an_act(heading, expected):
    text = f"Policy della Società.\nArt. 1 - Oggetto\nTesto.\nArt. 2 - Durata\nTesto.\n{heading}\nTesto."
    assert _whose(text) == [OWN, OWN, expected]


def test_the_title_and_the_article_it_cites():
    text = (
        "Policy della Società.\nArt. 1 - Oggetto\nTesto.\nArt. 4 - Usi vietati\nTesto.\n"
        "Art. 5 - Pratiche vietate ai sensi dell'art. 5 dell'AI Act\nTesto."
    )
    assert _whose(text) == [OWN, OWN, OWN, AI_ACT]


def test_a_title_that_begins_with_del_is_a_title():
    # "Dei soci" with its capital is how bylaws title their articles, not the name of an
    # act: until 29 November 2026 these were articles 4 and 12 of the civil code.
    text = (
        "Statuto della società, regolata dal codice civile.\n"
        "Art. 4 Dei soci\nPossono essere soci le persone fisiche.\n"
        "Art. 12 Del recesso\nIl socio recede nei casi di legge.\n"
    )
    assert _acts(text) == [("art. 4", OWN), ("art. 12", OWN)]


def test_the_headings_of_bylaws_are_not_the_constitution():
    text = (
        "STATUTO\n"
        "Art. 1 (Costituzione)\nÈ costituita una società a responsabilità limitata.\n"
        "Art. 2 (Sede)\nLa società ha sede in Como.\n"
        "Art. 8 - Costituzione in mora\nIl socio moroso è costituito in mora.\n"
        "Art. 12 - Costituzione dell'Assemblea\nL'assemblea è regolarmente costituita.\n"
    )
    assert _whose(text) == [OWN, OWN, OWN, OWN]


def test_the_headings_of_a_notice_are_the_articles_of_its_act():
    # No article 1, no contract: "Art. 15 Diritto di accesso" is the GDPR's.
    text = (
        "Informativa ai sensi del GDPR.\nArt. 15 Diritto di accesso\nArt. 16 Diritto di rettifica\n"
    )
    assert _whose(text) == [GDPR, GDPR]


def test_an_article_alone_in_a_document_with_articles_of_its_own():
    text = (
        "Policy della Società, adottata nel rispetto del GDPR e dell'AI Act.\n"
        "Art. 1 - Oggetto\nTesto.\nArt. 2 - Strumenti\nTesto.\nArt. 3 - Usi vietati\nTesto.\n"
        "La violazione dei divieti di cui all'art. 3 è sanzionata.\n"
        "I dati sono minimizzati come richiede l'art. 5, par. 1, lett. c).\n"
        "Il sistema è classificato secondo l'art. 6.\n"
    )
    assert _acts(text)[3:] == [
        ("art. 3", OWN),  # the document has an article 3
        ("art. 5, par. 1", None),  # paragraphs: not one of its own; two EU acts to choose from
        ("art. 6", None),  # it has no article 6, and names two acts
    ]


def test_a_notice_keeps_the_articles_of_its_act():
    # It calls itself a notice: its articles without an act are the law's, as before.
    text = (
        "La presente informativa è resa ai sensi del GDPR.\n"
        "Art. 1 - Titolare\nTesto.\nArt. 2 - Finalità\nTesto.\n"
        "Il consenso è revocabile (art. 2)."
    )
    assert _whose(text) == [OWN, OWN, GDPR]


@pytest.mark.parametrize(
    "text",
    [
        "Il sottoscritto, letta l'informativa resa ai sensi del GDPR, accetta espressamente il "
        "trattamento dei dati particolari di cui all'art. 9.",
        "Si applica il GDPR. L'interessato ha espressamente accettato il trattamento (art. 6, "
        "par. 1, lett. a).",
        "Ai sensi dell'art. 7 del GDPR il consenso è revocabile. Il Garante ha approvato "
        "espressamente il codice di condotta di cui all'art. 40.",
    ],
)
def test_words_of_approval_that_approve_no_clause(text):
    # Until the review of 29 November 2026 any article on a line with "accetta
    # espressamente" was a clause of the document, and these citations were lost.
    assert own_articles(text) == []
    assert all(ref.act is not None and ref.act.key == GDPR for ref in extract_references(text))


def test_the_clauses_approved_are_those_of_the_sentence_that_approves():
    text = (
        "The Customer specifically approves Articles 5, 7 and 12. Article 1341 of the Italian "
        "Civil Code requires it; Article 13 of the GDPR is not affected."
    )
    assert _acts(text) == [
        ("art. 5, art. 7, art. 12", OWN),
        ("art. 1341", "IT:cc"),
        ("art. 13", GDPR),
    ]
    # An opinion that cites article 1341 approves nothing.
    text = (
        "Parere. La clausola è vessatoria ai sensi dell'art. 1341 c.c. Si richiama inoltre "
        "l'art. 33 del Codice del consumo."
    )
    assert _whose(text) == ["IT:cc", "IT:dlgs:2005:206"]


def test_a_document_that_reports_the_words_of_a_law_is_not_that_law():
    # "Ai fini del presente decreto", "This Regulation applies": the words of the act,
    # said once in a note. Until the review of 29 November 2026 they made every "del
    # Decreto" an article of the document.
    text = (
        "Nota sul d.lgs. 231/2001. Il testo dispone: ai fini del presente decreto l'ente non "
        "risponde se prova l'adozione del modello. L'art. 6 del Decreto è quindi centrale."
    )
    assert _whose(text) == [D231]
    text = (
        "We comply with the GDPR.\nThis Regulation applies to processing of personal data "
        "wholly or partly by automated means.\nUnder Article 6 of the Regulation, processing "
        "must have a legal basis."
    )
    assert _whose(text) == [GDPR]
    assert own_articles(text) == []


def test_a_regulation_of_a_company_and_the_regulation_of_the_union():
    # The document is a regulation itself and names the GDPR: an article written as only
    # acts of the Union are is the GDPR's.
    text = (
        "Il presente Regolamento disciplina l'uso degli strumenti informatici nel rispetto "
        "del Regolamento (UE) 2016/679.\n"
        "Come previsto dall'art. 4, par. 2, del Regolamento, l'utente custodisce le credenziali.\n"
        "Si rinvia al considerando 47 del Regolamento."
    )
    assert _whose(text) == [GDPR, GDPR]
    # With headings, an article it has is its own; one it does not have may be the
    # GDPR's: nobody decides.
    text = (
        "Il presente Regolamento disciplina l'uso degli strumenti informatici nel rispetto "
        "del Regolamento (UE) 2016/679.\nArt. 1 - Oggetto\nArt. 2 - Credenziali\n"
        "Chi viola l'art. 2 del Regolamento risponde dei danni; resta fermo l'art. 32 del "
        "Regolamento."
    )
    refs, own = split_references(text)
    assert [r.raw for r in own] == ["Art. 1", "Art. 2", "art. 2 del Regolamento"]
    [doubt] = refs
    assert doubt.act is None and doubt.maybe_own and doubt.raw == "art. 32 del Regolamento"


def test_a_notice_that_names_the_terms_of_a_site_is_not_those_terms():
    text = (
        "Informativa privacy resa ai sensi del GDPR.\n"
        "L'utente accetta le Condizioni Generali di vendita del sito.\n"
        "Art. 15 - Diritto di accesso\nArt. 16 - Diritto di rettifica"
    )
    assert _whose(text) == [GDPR, GDPR]
    # At the head of the document they are the document.
    text = "CONDIZIONI GENERALI DI VENDITA\nSi applica il GDPR.\nArt. 5 - Prezzi\nArt. 6 - Recesso"
    assert _whose(text) == [OWN, OWN]


def test_an_article_with_a_quote_is_not_taken_for_the_documents_own():
    # The document has an article 5, and next to "art. 5" stand the words of a law:
    # taken for the document's, the quote would go unchecked without a word.
    text = (
        "Il presente Contratto richiama il GDPR.\nArt. 1 - Oggetto\nArt. 5 - Durata\n"
        "I dati sono trattati «in modo lecito, corretto e trasparente nei confronti "
        "dell'interessato» (art. 5).\nIl cliente può recedere nei casi di cui all'art. 5."
    )
    refs, own = split_references(text)
    assert [r.raw for r in own] == ["Art. 1", "Art. 5", "art. 5"]
    [quoted] = refs
    assert quoted.act is None and quoted.maybe_own and quoted.quotes


def test_an_act_in_the_sentence_but_not_at_the_article_in_a_contract_with_that_article():
    text = (
        "Il presente Contratto è regolato dalla legge italiana.\nArt. 1 - Oggetto\n"
        "Art. 5 - Corrispettivo\n"
        "Fermo restando quanto previsto all'art. 5, il Fornitore tratta i dati secondo il GDPR."
    )
    [ref] = extract_references(text)
    assert ref.act is None and ref.maybe_own


# ─── Nothing is written: what is deduced ─────────────────────────────


def test_an_article_alone_still_goes_to_the_only_act_named():
    [ref] = extract_references("Si applica il GDPR.\nSi veda l'art. 22.")
    assert ref.act is not None and ref.act.key == GDPR and ref.act_inferred
    [ref] = extract_references("Il GDPR chiede trasparenza; vedi in particolare l'art. 12.")
    assert ref.act is not None and ref.act.key == GDPR and ref.act_inferred
    [ref] = extract_references("L'art. 13 prevede le informazioni, come chiede il GDPR.")
    assert ref.act is not None and ref.act.key == GDPR


def test_the_only_act_may_be_named_on_another_line():
    [ref] = extract_references(
        "Il diritto alla salute è garantito dalla Costituzione.\nSi veda l'art. 41."
    )
    assert ref.act is not None and ref.act.key == "IT:cost" and ref.inferred_by == "only"


def test_a_pronoun_after_two_acts_names_neither():
    [ref] = extract_references(
        "Si applicano il GDPR e l'AI Act, l'art. 5 dei quali fissa i principi."
    )
    assert ref.act is None and not ref.other


def test_how_an_act_was_deduced_is_kept():
    def how(text: str) -> str:
        return extract_references(text)[-1].inferred_by

    assert how("Si veda l'art. 13 del GDPR.") == ""
    assert how("Si applica il GDPR.\nSi veda l'art. 22.") == "only"
    assert how("Il GDPR chiede trasparenza: vedi in particolare l'art. 12.") == "line"
    assert how("Il GDPR chiede trasparenza; vedi in particolare l'art. 12.") == "after"
    assert how("Informativa ai sensi del GDPR. Si veda l'art. 13 del Regolamento.") == "kind"
    assert (
        how("Article 50(2), as amended by Regulation (EU) 2026/1744, applies from December.")
        == "amending"
    )
    assert (
        how("Si applicano l'art. 6 del GDPR e il Codice privacy.\nSi veda il medesimo art. 6.")
        == "same"
    )
    assert (
        how(
            "Si applicano il GDPR e l'art. 6 dell'AI Act.\nCon il GDPR puoi:\n- accedere (art. 15)."
        )
        == "list"
    )


def test_articles_joined_share_the_act_written_after_the_last():
    assert _whose("Si vedano l'art. 13 e l'art. 14 del GDPR.") == [GDPR, GDPR]
    assert _whose("Si vedano l'art. 15 (accesso), l'art. 16 e l'art. 17 del GDPR.") == [GDPR] * 3
    assert _whose("Si applica l'AI Act.\nSi vedano l'art. 13 e l'art. 14 del Regolamento.") == [
        AI_ACT,
        AI_ACT,
    ]
    # Of something the check does not know, the first article only takes the doubt.
    refs = extract_references("Si applica il GDPR.\nValgono l'art. 3 e l'art. 5 della Procedura.")
    assert [(r.act, r.other, r.maybe_other) for r in refs] == [
        (None, "", "Procedura"),
        (None, "Procedura", ""),
    ]
    # Other words in between: the act after the second article is not the first's.
    refs = extract_references(
        "Si applicano il GDPR e il codice civile.\n"
        "Il Fornitore rispetta l'art. 7 e, in caso di violazione dell'art. 82 del GDPR, risponde."
    )
    assert [r.act.key if r.act else None for r in refs] == [None, GDPR]


def test_articles_joined_to_an_article_of_the_document():
    # The words that say so come after the second article and hold for both.
    text = "Si applica il GDPR.\nValgono l'art. 3 e l'art. 5 del presente Contratto."
    assert _whose(text) == [OWN, OWN]
    # An annex of the document says nothing of the article joined to it.
    text = "Si applica il GDPR.\nValgono l'art. 13 e l'Allegato 1."
    assert _whose(text) == [GDPR, OWN]


def test_thereof_is_the_act_named_on_the_line():
    [ref] = extract_references("The AI Act applies.\nSee the GDPR and Article 28 thereof.")
    assert ref.act is not None and ref.act.key == GDPR and ref.act_inferred
    # With no act on the line the word points at something else: nothing is deduced.
    [ref] = extract_references(
        "The GDPR applies.\nThe Parties shall perform the Framework Deed and Article 5 thereof."
    )
    assert ref.act is None


def test_the_same_article_twice_in_a_sentence():
    refs = extract_references(
        "The AI Act also applies. Provider processes billing data on the basis of Article "
        "6(1)(b) and, for service improvement, Article 6(1)(f) of the GDPR."
    )
    assert [(r.act.key, r.inferred_by) for r in refs] == [(GDPR, "same"), (GDPR, "")]


def test_the_article_already_cited():
    # "il medesimo art. 6" is the article 6 cited last, with its act.
    text = (
        "Il Modello risponde all'art. 6, comma 2, del d.lgs. 231/2001; si applica anche il GDPR.\n"
        "Si è tenuto conto dei codici di comportamento, come consente il comma 3 del medesimo "
        "art. 6.\n"
    )
    assert _whose(text) == [D231, D231]
    # Without those words the same number says nothing: it may be another act's article,
    # or the document's own. On documents not seen before, a rule that gave it the act
    # of the earlier citation was wrong one time in three.
    text = (
        "Si applicano il GDPR e l'art. 13 della legge 132/2025.\n"
        "L'informativa prevista dall'art. 13 è stata aggiornata."
    )
    assert _whose(text) == ["IT:legge:2025:132", None]
    # Cited with something the check does not know, the doubt is told.
    refs = extract_references(
        "Si applicano il GDPR e l'art. 9 della Procedura Incidenti.\nSi veda ancora l'art. 9."
    )
    assert refs[-1].act is None and refs[-1].maybe_other == "Procedura Incidenti"


def test_a_reference_with_paragraphs_goes_to_the_only_eu_act():
    # "par." is how the acts of the Union are cited: not the civil code named before it.
    text = (
        "Si applicano il GDPR e il Codice privacy.\n"
        "Adempimenti in attuazione dell'art. 2087 del codice civile: obbligo legale (art. 6, "
        "par. 1, lett. c)."
    )
    refs = extract_references(text)
    assert [(r.act.key, r.inferred_by) for r in refs] == [("IT:cc", ""), (GDPR, "only")]
    # The article after it on the line follows it.
    text = (
        "Si applicano il GDPR e il Codice privacy.\n"
        "Il consenso (art. 6, par. 1, lett. a) si revoca come previsto dall'art. 7."
    )
    assert [(r.act.key, r.inferred_by) for r in extract_references(text)] == [
        (GDPR, "only"),
        (GDPR, "only"),
    ]
    # A recital, too, is of an act of the Union.
    text = "Si applicano il GDPR e il Codice privacy.\nSi veda il considerando 47."
    assert _whose(text) == [GDPR]
    # With no act of the Union, or with two, nothing is guessed.
    text = "Si applica il codice civile.\nLa base è un obbligo legale (art. 6, par. 1, lett. c)."
    assert _whose(text) == [None]
    text = (
        "Si applicano il GDPR e l'AI Act.\nLa base è un obbligo legale (art. 6, par. 1, lett. c)."
    )
    assert _whose(text) == [None]


def test_the_items_of_a_list_take_the_act_of_the_line_that_opens_it():
    text = (
        "L'informativa è resa ai sensi del Regolamento UE 2016/679 e del D.Lgs. 196/2003.\n"
        "Puoi esercitare i diritti previsti dagli artt. 15 e seguenti del Regolamento. In "
        "particolare puoi:\n"
        "- sapere quali dati abbiamo su di te (diritto di accesso, art. 15);\n"
        "- farli correggere (art. 16);\n"
        "- chiederne la cancellazione (art. 17).\n"
        "Proteggiamo i dati come richiesto dall'art. 32.\n"
    )
    assert _whose(text) == [GDPR, GDPR, GDPR, GDPR, None]
    refs = extract_references(text)
    assert [r.inferred_by for r in refs[:3]] == ["kind", "list", "list"]
    # Only the articles that go on from those of the opening line: the penalties "ai sensi
    # dell'art. 1218 del Codice Civile" do not make article 3 an article of the code.
    text = (
        "Si applicano il GDPR e il Codice Civile.\n"
        "Le penali sono dovute ai sensi dell'art. 1218 del Codice Civile:\n"
        "a) indisponibilità dello sportello oltre le soglie dell'art. 3: euro 400 per ogni ora;\n"
    )
    assert _whose(text) == ["IT:cc", None]


def test_after_something_the_check_does_not_know_nothing_is_deduced():
    refs = extract_references(
        "Si applica il GDPR.\nLe ferie sono quelle degli artt. 30 e 31 del CCNL applicato; per la "
        "conservazione del posto si veda l'art. 42."
    )
    assert [(r.act, r.other, r.maybe_other) for r in refs] == [
        (None, "CCNL applicato", ""),
        (None, "", "CCNL applicato"),
    ]


def test_acts_named_side_by_side_are_acts_to_choose_from():
    [ref] = extract_references(
        "Si applicano il Codice del Consumo e il codice civile. Restano fermi gli artt. 5 e 6."
    )
    assert ref.act is None


def test_an_article_joined_to_one_with_another_act_does_not_take_the_act_named_before():
    # Until the review of 29 November 2026 article 1218 went to the GDPR, named in the
    # sentence before: the act written at the article joined to it may be its own.
    text = (
        "Il GDPR si applica al trattamento. Il danno si risarcisce ex art. 1218 sulla "
        "responsabilità del debitore e art. 1223 c.c."
    )
    assert _whose(text) == [None, "IT:cc"]
    # The same act at both: nothing stands in the way.
    text = (
        "Il GDPR si applica. L'art. 13 sulla trasparenza e l'art. 14 del GDPR vanno letti insieme."
    )
    assert _whose(text) == [GDPR, GDPR]


def test_a_line_that_opens_a_list_and_names_two_acts():
    text = (
        "Nel rispetto dello Statuto dei lavoratori e in base al GDPR il datore può:\n"
        "- installare impianti audiovisivi previo accordo (art. 4);\n"
        "- trattare i dati per il rapporto di lavoro (art. 6)."
    )
    assert _whose(text) == [None, None]


def test_the_same_number_in_two_acts_with_a_verb_between_them():
    # Article 7 of the decree and article 7 of the workers' statute: a pair of every
    # organisation model.
    text = (
        "Il sistema disciplinare (art. 7, comma 4, lett. b) richiama l'art. 7 dello Statuto "
        "dei Lavoratori. Il Modello è adottato ex d.lgs. 231/2001."
    )
    assert _whose(text) == [None, WORKERS]


def test_the_article_cited_said_after_its_number():
    text = (
        "Lettera di contestazione disciplinare ex art. 7 L. 300/70.\n"
        "Le contestiamo la violazione dell'art. 2104 c.c. e dell'art. 220 del CCNL Terziario. "
        "Ha cinque giorni ex art. 7 cit. per le giustificazioni."
    )
    assert _whose(text) == [WORKERS, "IT:cc", "?CCNL Terziario", WORKERS]


def test_the_act_of_the_article_before_is_not_written_at_the_next_one():
    text = (
        "These Terms are governed by Italian law.\nArticle 1 - Scope\nArticle 3 - Liability\n"
        "Under Article 1229 of the Italian Civil Code, Article 3 does not limit liability for "
        "gross negligence."
    )
    refs = extract_references(text)
    assert [(r.act.key if r.act else None, r.maybe_own) for r in refs] == [
        ("IT:cc", False),
        (None, True),
    ]


def test_the_end_of_a_sentence_before_an_act():
    assert _whose("GDPR, art. 13. AI Act, art. 50.") == [GDPR, AI_ACT]


def test_the_act_right_before_an_article_also_when_it_is_the_last_of_a_list():
    text = (
        "Il Titolare tratta i dati ai sensi del Regolamento (UE) 2016/679 e del d.lgs. 196/2003, "
        "art. 2-ter."
    )
    assert _whose(text) == [PRIVACY]
    # Further on in the sentence, acts named side by side are acts to choose from.
    text = "Under the GDPR or Directive (EU) 2016/680, all the conditions in Article 5 must be met."
    assert _whose(text) == [None]


# ─── In the check and in the report ──────────────────────────────────


def test_an_article_of_an_unknown_act_is_outside_what_the_check_reads():
    check = check_text(
        "Il trattamento segue l'art. 13 del GDPR e l'art. 8 della Carta dei servizi.",
        FakeSource(),
        document="nota.txt",
        today="2026-11-29",
    )
    assert [(f.act_name, f.status) for f in check.findings] == [
        ("GDPR", VALID),
        ("Carta dei servizi", NOT_COVERED),
    ]
    other = check.findings[1]
    assert other.act is None and other.status.group == "non_coperto" and other.url is None
    assert other.messages == [
        "Il controllo non riconosce questo atto o documento: da controllare a mano."
    ]
    # Nothing of it is put under watch.
    assert [d["articolo"] for d in build_lock(check)["dipendenze"]] == ["Art. 13"]
    html = render_html(check)
    assert "Carta dei servizi, art. 8" in html
    assert (
        summary_lines(check)[1]
        == "0 da correggere, 0 da controllare, 1 a posto, 1 fuori copertura."
    )


def test_the_reasons_no_act_was_deduced_are_told():
    check = check_text(CONTRACT, FakeSource(), document="contratto.txt", today="2026-11-29")
    doubts = [f for f in check.findings if f.status is NO_ACT]
    assert [f.reference.raw for f in doubts] == ["art. 6", "art. 3", "art. 32"]
    assert doubts[0].messages == [
        "Il documento non dice di quale atto è questo riferimento.",
        "Può essere un articolo del documento stesso, non di una legge: il controllo non sceglie.",
    ]
    [finding] = check_text(
        "Si applica il GDPR.\nIn base all'art. 9 ALFA potrà recedere.",
        FakeSource(),
        today="2026-11-29",
    ).findings
    assert finding.status is NO_ACT and finding.messages == [
        "Il documento non dice di quale atto è questo riferimento.",
        "Il documento nomina «ALFA», che il controllo non legge: il riferimento può essere suo.",
    ]
    assert doubts[2].messages == ["Il documento non dice di quale atto è questo riferimento."]
    # The document's own articles are listed, not checked.
    html = render_html(check)
    assert "Articoli del documento, non controllati" in html
    assert "<li>Riga 8: successivo art. 5</li>" not in html and "<li>Riga 8: art. 5</li>" in html
    assert {f.act.key for f in check.findings if f.act} == {GDPR, "IT:cc"}


def test_a_provision_missing_in_the_only_act_named_is_not_an_error_of_the_document():
    # The GDPR of the stand-in has article 13 only; the document never says that
    # article 114 is the GDPR's (it is of the Codice privacy).
    check = check_text(
        "Informativa ai sensi del GDPR.\nPer i controlli a distanza si veda l'art. 114.",
        FakeSource(),
        today="2026-11-29",
    )
    [finding] = check.findings
    assert finding.status is NO_ACT and finding.status.group == "controllare"
    assert finding.act is None and finding.article is None and finding.url is None
    assert finding.messages[0] == (
        "Il documento non scrive di quale atto è questo riferimento. Il controllo l'ha cercato "
        "nell'unico atto che legge fra quelli che il documento nomina (GDPR), e lì non c'è: può "
        "essere di un altro atto, oppure il numero è sbagliato."
    )
    assert not any(m.startswith("Atto dedotto") for m in finding.messages)
    assert build_lock(check)["dipendenze"] == []
    # The same for the item of a list, whose act is the one of the line that opens it.
    check = check_text(
        "Si applicano il GDPR e l'art. 6 dell'AI Act.\nCon il GDPR puoi:\n- accedere (art. 114).",
        FakeSource(),
        today="2026-11-29",
    )
    [item] = [f for f in check.findings if f.reference.raw == "art. 114"]
    assert item.status is NO_ACT
    assert "nell'atto nominato dalla riga che apre l'elenco (GDPR)" in item.messages[0]


@pytest.mark.parametrize(
    "text",
    [
        "Per i controlli a distanza si veda l'art. 114 del GDPR.",
        "Il GDPR chiede trasparenza: si veda in particolare l'art. 114.",
        "Informativa ai sensi del GDPR.\nSi veda l'art. 114 del Regolamento.",
    ],
)
def test_a_provision_missing_in_the_act_the_document_points_at_is_to_be_corrected(text):
    [finding] = check_text(text, FakeSource(), today="2026-11-29").findings
    assert finding.status is MISSING and finding.status.group == "correggere"
    assert finding.act is not None and finding.act.key == GDPR


def test_an_article_missing_in_the_act_of_the_article_before_it_is_not_called_an_error():
    # The act was written at another article of the line, and taken from it: when the
    # provision is not there, the deduction is what failed. Found on the documents of the
    # third series: article 113 is the AI Act's, and the GDPR ends at article 99.
    text = (
        "Si applicano il GDPR e l'AI Act.\nNon opera il divieto dell'art. 13 del GDPR, e gli "
        "obblighi sui sistemi ad alto rischio seguono il calendario dell'art. 113."
    )
    refs = extract_references(text)
    assert [(r.act.key, r.inferred_by) for r in refs if r.act] == [(GDPR, ""), (GDPR, "after")]
    check = check_text(text, FakeSource(), today="2026-11-29")
    first, second = check.findings
    assert first.status is VALID
    assert second.status is NO_ACT and second.act is None
    assert second.messages[0] == (
        "Il documento non scrive di quale atto è questo riferimento. Il controllo l'ha cercato "
        "nell'atto nominato prima sulla stessa riga (GDPR), e lì non c'è: può essere di un altro "
        "atto, oppure il numero è sbagliato."
    )
    assert second.read_in is not None and second.read_in.key == GDPR
    # The same when the act was named in another sentence of the line: found by the second
    # review, where "Non esiste nel testo vigente (GDPR)" stood on a right document.
    text = (
        "Si applicano il GDPR e il codice civile.\nIl GDPR chiede trasparenza. Il preavviso di "
        "licenziamento è regolato dall'art. 2118."
    )
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == GDPR and ref.inferred_by == "after"
    [finding] = check_text(text, FakeSource(), today="2026-11-29").findings
    assert finding.status is NO_ACT and finding.read_in is not None


@pytest.mark.parametrize(
    ("text", "how"),
    [
        # The act is written at another article, before or after it, or meant by its kind.
        ("Non opera l'art. 22 del GDPR, e il calendario è quello dell'art. 113.", ["", "after"]),
        ("Ai sensi del GDPR, art. 22, e secondo il calendario dell'art. 113.", ["", "after"]),
        ("Vale l'art. 22 del GDPR; restano l'art. 113 e l'art. 114.", ["", "after", "after"]),
        ("L'art. 13 e l'art. 14 del GDPR, e poi l'art. 113.", ["", "", "after"]),
        ("Si veda l'art. 13 del Regolamento e poi l'art. 114.", ["kind", "after"]),
        # An act named in the sentence, not at an article, is the document's own word: for
        # the article after it, and for the ones that follow.
        ("Il GDPR chiede trasparenza: si veda l'art. 114.", ["line"]),
        ("Il GDPR chiede trasparenza: si vedano l'art. 13 e poi l'art. 114.", ["line", "line"]),
        ("L'art. 13 del GDPR è chiaro. Il GDPR chiede altro: si veda l'art. 114.", ["", "line"]),
        # In another sentence the act was named for something else: a weaker deduction, for
        # the article after it and for the ones that follow.
        ("Il GDPR chiede trasparenza. L'informativa è nell'art. 13.", ["after"]),
        ("Il GDPR chiede trasparenza; si veda l'art. 13 e poi l'art. 14.", ["after", "after"]),
        (
            "Il GDPR chiede trasparenza: si veda l'art. 13; il resto è nell'art. 14.",
            ["line", "after"],
        ),
    ],
)
def test_how_the_act_of_the_line_was_deduced(text, how):
    refs = extract_references("Si applicano il GDPR e il codice civile.\n" + text)
    assert [r.act.key if r.act else None for r in refs] == [GDPR] * len(how)
    assert [r.inferred_by for r in refs] == how


# ─── Found by the second review and the second trial (29 November 2026) ──


@pytest.mark.parametrize(
    ("text", "whose"),
    [
        ("Lo Statuto sociale, all'art. 22, riserva al Consiglio le decisioni.", "?Statuto sociale"),
        (
            "Lo Statuto della Società, all'art. 4, fissa l'oggetto sociale.",
            "?Statuto della Società",
        ),
        ("Il GDPR, all'art. 5, fissa i principi.", GDPR),
        ("Il GDPR nel suo art. 5 e il Codice privacy fissano i principi.", GDPR),
        ("The GDPR, in its Article 5, sets the principles; so does the AI Act.", GDPR),
    ],
)
def test_what_is_named_before_the_article_with_a_word_in_between(text, whose):
    # "Lo Statuto sociale, all'art. 22" was read as an article of the workers' statute
    # named in the sentence before; "Il GDPR nel suo art. 5 e il Codice privacy" as an
    # article of the Codice privacy.
    [ref] = extract_references("Si applicano il GDPR e il codice civile.\n" + text)
    assert (ref.act.key if ref.act else f"?{ref.other}") == whose
    assert not ref.act_inferred


def test_a_bare_kind_of_act_right_before_the_article():
    text = "Si applicano il GDPR e il codice civile.\nIl Regolamento, all'art. 5, fissa i principi."
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == GDPR and ref.inferred_by == "kind"
    assert ref.raw == "Regolamento, all'art. 5"


def test_a_regulation_of_a_company_with_the_gdpr_on_the_line():
    # In a regulation that has an article 3, "all'art. 3 del Regolamento" after the GDPR on
    # the line is its own article or the GDPR's: it was given to the GDPR.
    text = (
        "REGOLAMENTO PER L'UTILIZZO DELLA POSTA ELETTRONICA\n"
        "Il presente Regolamento è adottato da Alfa S.p.A.\n"
        "Art. 1 - Oggetto\nArt. 2 - Caselle\nArt. 3 - Controlli\n"
        "I controlli avvengono nel rispetto del GDPR, con le modalità descritte all'art. 3 del "
        "Regolamento."
    )
    [doubt] = extract_references(text)
    assert doubt.act is None and doubt.maybe_own and doubt.raw == "art. 3 del Regolamento"
    # The document named on the line, and an article past its last heading: its own, in a
    # part not shown, or the GDPR's. It was taken for the document's and not checked.
    text = (
        "Il presente Regolamento vale per tutti.\nArt. 1 - Oggetto\nArt. 2 - Uso\n"
        "Si applica il GDPR.\nLa violazione del presente Regolamento comporta le misure di "
        "sicurezza di cui all'art. 32 del Regolamento."
    )
    [doubt] = extract_references(text)
    assert doubt.act is None and doubt.maybe_own
    assert [r.raw for r in own_articles(text)] == ["Art. 1", "Art. 2"]


def test_words_of_a_law_reported_twice_do_not_make_a_note_a_regulation():
    text = (
        "L'art. 2 del GDPR, in sintesi:\n"
        "1. Il presente regolamento si applica al trattamento automatizzato di dati personali.\n"
        "2. Il presente regolamento non si applica ai trattamenti per attività personali.\n"
        "Ne deriva che l'art. 2 del Regolamento esclude i trattamenti domestici."
    )
    assert _whose(text) == [GDPR, GDPR]
    assert own_articles(text) == []
    # Said twice in a document with articles of its own, it is the document.
    text = (
        "Uso della posta.\nIl presente regolamento vale per i dipendenti. Si applica il GDPR.\n"
        "Art. 1 - Oggetto\nArt. 2 - Caselle\nChi viola il presente regolamento risponde.\n"
        "Si veda l'art. 2 del regolamento."
    )
    assert [r.raw for r in own_articles(text)] == ["Art. 1", "Art. 2", "art. 2 del regolamento"]


def test_words_of_a_law_inside_a_quote_are_not_the_name_of_the_document():
    text = (
        "Nota sul GDPR.\nArt. 1 - Premessa\nArt. 2 - Ambito\n"
        "L'art. 1 del GDPR recita: «Il presente regolamento stabilisce norme relative alla "
        "protezione delle persone fisiche» e «Il presente regolamento protegge i diritti e le "
        "libertà fondamentali delle persone fisiche».\nSi veda l'art. 2 del Regolamento."
    )
    ref = extract_references(text)[-1]
    assert ref.act is not None and ref.act.key == GDPR and ref.inferred_by == "kind"


def test_the_next_article_joined_to_an_article_of_law_is_that_laws():
    # Eight numbers on, but joined to it: the contract's article 26 was taken instead.
    text = (
        "Il presente Contratto vale tra le parti.\nArt. 1 - Oggetto\nArt. 2 - Durata\n"
        "Art. 26 - Foro\nIl Committente adempie agli obblighi di cui all'art. 18 del d.lgs. "
        "81/2008 e al successivo art. 26."
    )
    refs = extract_references(text)
    assert [(r.act.key, r.inferred_by) for r in refs if r.act] == [
        ("IT:dlgs:2008:81", ""),
        ("IT:dlgs:2008:81", "line"),
    ]
    # A few numbers on in the same line, though other words stand in between.
    text = (
        "Il presente Contratto vale tra le parti.\nArt. 1 - Oggetto\nArt. 14 - Foro\n"
        "L'art. 13 del GDPR impone l'informativa; il successivo art. 14 riguarda i dati raccolti "
        "presso terzi."
    )
    assert [r.act.key for r in extract_references(text) if r.act] == [GDPR, GDPR]


def test_an_article_cited_as_a_law_in_the_sentence_of_approval_is_not_a_clause():
    text = (
        "Il Fornitore applica il codice civile e il Codice del consumo.\n"
        "Ai sensi e per gli effetti degli artt. 1341 e 1342 c.c. il Cliente approva "
        "specificamente le clausole 6 (Limitazione di responsabilità) e 9 (Foro competente), "
        "fermo restando che il foro del consumatore è inderogabile ai sensi dell'art. 66-bis."
    )
    assert own_articles(text) == []


def test_a_list_of_articles_each_with_its_act_in_brackets():
    # Both were given to the act in the last brackets, as written.
    text = "Il danno è risarcibile ai sensi degli artt. 2043 (c.c.) e 185 (c.p.)."
    assert _acts(text) == [("art. 2043", "IT:cc"), ("art. 185", "IT:cp")]
    text = "Si applica il GDPR. Valgono gli artt. 32 (Cost.) e 2087 (c.c.)."
    assert _acts(text) == [("art. 32", "IT:cost"), ("art. 2087", "IT:cc")]
    text = "The laws of Italy apply. See Articles 1341 (civil code) and 33 (consumer code)."
    assert _acts(text) == [("art. 1341", "IT:cc"), ("art. 33", "IT:dlgs:2005:206")]


def test_the_title_of_the_last_article_before_the_words_that_say_whose_it_is():
    # With the title of article 11 in between, "del contratto" was not read, and the list
    # went to the only act of the opinion.
    text = (
        "Il vettore risponde ai sensi dell'art. 1693 c.c.\n"
        "Abbiamo esaminato gli artt. 4 (Durata), 5 (Corrispettivi) e 11 (Foro) del contratto."
    )
    refs, own = split_references(text)
    assert [r.raw for r in own] == ["artt. 4 (Durata), 5 (Corrispettivi) e 11 (Foro) del contratto"]
    assert [r.act.key for r in refs if r.act] == ["IT:cc"]
    text = (
        "Si applica il GDPR. Si vedano gli artt. 15 (accesso), 16 e 17 del Regolamento aziendale."
    )
    assert _acts(text) == [("art. 15, art. 16, art. 17", "?Regolamento aziendale")]


def test_a_quote_goes_to_the_article_the_words_give_as_its_source():
    quote = "conservati in una forma che consenta l'identificazione degli interessati"
    # The article of the sentence before took the quote: "Citazione non trovata" on a
    # right document.
    text = (
        f"I dati di fatturazione sono conservati per dieci anni (art. 2220 c.c.). I dati sono "
        f"«{quote}», come chiede l'art. 5, par. 1, lett. e), del GDPR."
    )
    first, second = extract_references(text)
    assert first.quotes == [] and second.quotes == [quote]
    text = f"Vale l'art. 6 del GDPR e i dati sono «{quote}», come dispone l'art. 5 del GDPR."
    first, second = extract_references(text)
    assert first.quotes == [] and second.quotes == [quote]
    # The article that says the words keeps them, however near the next one is.
    text = (
        "L'art. 5 del GDPR dispone che i dati sono «trattati in modo lecito, corretto e "
        "trasparente» e l'art. 6 riguarda la liceità."
    )
    first, second = extract_references(text)
    assert first.quotes == ["trattati in modo lecito, corretto e trasparente"]
    assert second.quotes == []


def test_a_name_between_quotation_marks_is_no_quote():
    # The name of the act in its brackets was looked for in article 13: "Citazione non
    # trovata" on a right document.
    text = (
        "Ai sensi dell'art. 13 del Regolamento (UE) 2016/679 (\"Regolamento generale sulla "
        'protezione dei dati") il Titolare informa.'
    )
    [ref] = extract_references(text)
    assert ref.act is not None and ref.act.key == GDPR and ref.quotes == []
    text = (
        '"Normativa Applicabile in materia di Protezione dei Dati" indica il GDPR. Si veda '
        "l'art. 5 del GDPR."
    )
    [ref] = extract_references(text)
    assert ref.quotes == []
    # A passage of law in brackets is a quote still.
    passage = "Tutti i cittadini hanno pari dignità sociale e sono eguali davanti alla legge"
    [ref] = extract_references(f"Si applica il GDPR. Vale l'art. 3 Cost. («{passage}»).")
    assert ref.quotes == [passage]


def test_initials_of_a_role_and_the_name_of_a_company_say_nothing_of_the_act():
    for text in (
        "Il ruolo è definito dall'art. 37 DPO e dall'art. 35 DPIA.",
        "Ai sensi dell'art. 28 ALFA S.p.A. è nominata responsabile.",
    ):
        refs = extract_references("Si applicano il GDPR e l'AI Act.\n" + text)
        assert refs and all(r.act is None and not r.other and not r.maybe_other for r in refs)
    # With one act in the document, the article is deduced as if nothing stood after it.
    [ref] = extract_references("Si applica il GDPR.\nSi veda l'art. 37 DPO.")
    assert ref.act is not None and ref.act.key == GDPR and ref.inferred_by == "only"


def test_the_title_of_the_document_counts_in_its_first_lines_only():
    head = (
        "CONDIZIONI GENERALI DI VENDITA\nAlfa S.r.l.\nArt. 5 - Durata\nArt. 6 - Recesso\n"
        "Si applica il GDPR."
    )
    assert [r.raw for r in own_articles(head)] == ["Art. 5", "Art. 6"]
    below = (
        "Informazioni\nAlfa S.r.l.\nSi applica il GDPR.\nNote\nCONDIZIONI GENERALI DI VENDITA\n"
        "Art. 5 - Durata\nArt. 6 - Recesso"
    )
    assert own_articles(below) == []


def test_one_heading_is_not_enough_for_an_article_without_act():
    one = (
        "Il presente Contratto vale tra le parti.\nArt. 2 - Durata\n"
        "Si applica il GDPR. Si veda l'art. 2."
    )
    ref = extract_references(one)[-1]
    assert ref.act is not None and ref.act.key == GDPR
    two = one.replace("Art. 2 - Durata\n", "Art. 2 - Durata\nArt. 3 - Recesso\n")
    ref = extract_references(two)[-1]
    assert ref.act is None and ref.maybe_own


def test_how_far_an_act_may_be_from_the_article_it_is_written_for():
    head = "Si applicano il GDPR e l'AI Act.\n"
    # Before the article: forty characters.
    [near] = extract_references(head + "GDPR,     art. 13")
    assert near.act is not None and near.act.key == GDPR and not near.act_inferred
    [far] = extract_references(head + "GDPR," + " " * 42 + "art. 13")
    assert far.act_inferred
    # After it, in the same sentence: ninety.
    [near] = extract_references(
        head + "Secondo l'art. 5, come richiesto dal GDPR, i dati sono esatti."
    )
    assert near.act is not None and near.act.key == GDPR and not near.act_inferred
    [far] = extract_references(
        head + "Secondo l'art. 5, che vale per ogni trattamento di dati personali svolto dalla "
        "società nei propri stabilimenti, GDPR."
    )
    assert far.act is None


def test_where_the_name_of_something_unknown_ends_and_begins():
    # The sentence that goes on with an article is not part of the name.
    text = (
        "Si applica il GDPR.\nAi sensi dell'art. 8 del Codice del Terzo settore il patrimonio è "
        "destinato alle attività statutarie."
    )
    assert _acts(text) == [("art. 8", "?Codice del Terzo settore")]
    # An article after a preposition is inside the name.
    text = (
        "Si applica il GDPR.\nSi veda l'art. 3 del Regolamento per il funzionamento del Consiglio."
    )
    assert _acts(text) == [("art. 3", "?Regolamento per il funzionamento del Consiglio")]
    # Before "il cui", the whole name: it was "Servizi" and "Comune".
    text = (
        "Si applica il GDPR.\nLa Carta della Qualità dei Servizi, il cui art. 4 fissa gli standard, "
        "e il Contratto di servizio con il Comune, il cui art. 9 fissa le penali, sono pubblicati."
    )
    assert _acts(text) == [
        ("art. 4", "?Carta della Qualità dei Servizi"),
        ("art. 9", "?Contratto di servizio con il Comune"),
    ]


def test_an_agreement_with_its_name_is_not_this_agreement():
    text = (
        "Il presente accordo vale tra le parti.\nCome previsto dall'art. 7 dell'Accordo "
        "Stato-Regioni del 21 dicembre 2011 e dall'art. 3 dell'accordo, la formazione dura 16 ore."
    )
    refs, own = split_references(text)
    assert [r.other for r in refs] == ["Accordo Stato-Regioni del 21 dicembre 2011"]
    assert [r.raw for r in own] == ["art. 3 dell'accordo"]


def test_a_list_of_articles_with_what_the_brackets_hold():
    # An act in each: the list was read up to the first one.
    text = "Vedi gli artt. 13 (GDPR), 4 (Statuto dei lavoratori) e 114 (Codice privacy)."
    assert _acts(text) == [("art. 13", GDPR), ("art. 4", WORKERS), ("art. 114", PRIVACY)]
    # After an act, the articles without one follow it.
    text = "Si applicano il GDPR e l'AI Act.\nVedi gli artt. 13 (GDPR) e 14."
    refs = extract_references(text)
    assert [(r.act.key, r.inferred_by) for r in refs if r.act] == [(GDPR, ""), (GDPR, "after")]
    # Capitals the check does not know may be an act: the list ends there.
    text = "Si applica il GDPR.\nVedi gli artt. 5 (CCNL) e 7."
    assert [label for label, _ in _acts(text)] == ["art. 5"]


def test_the_sentence_of_approval_as_far_as_it_speaks_of_the_clauses():
    # "art. 36" was taken for a clause approved, and not checked.
    text = (
        "Il Codice del consumo tutela il consumatore.\nLe clausole di cui agli artt. 5 e 7 sono "
        "state approvate specificamente ai sensi dell'art. 1341 c.c., ma resta ferma la nullità "
        "di protezione dell'art. 36."
    )
    refs, own = split_references(text)
    assert [r.raw for r in own] == ["artt. 5 e 7"]
    assert [r.raw for r in refs] == ["art. 1341 c.c.", "art. 36"]


def test_a_regulation_with_its_title_in_english():
    text = (
        "ACCEPTABLE USE REGULATION\nThis Regulation applies to all staff of Alfa Ltd.\n"
        "Article 1 - Scope\nArticle 2 - Permitted use\nArticle 3 - Monitoring\n"
        "Monitoring is carried out in compliance with the GDPR and as described in Article 3 of "
        "the Regulation."
    )
    [doubt] = extract_references(text)
    assert doubt.act is None and doubt.maybe_own


def test_the_next_row_of_a_table_names_no_act_for_the_row_before():
    # A PDF gives the cells of a table one after the other, and the rows on one line. Until 28
    # December 2026 article 113 below was read as an article of the decree-law of the next row,
    # and paragraph 2 of article 16 as the CSRD's, because the next heading names it.
    text = pdf_lines(
        [
            "2 dicembre 2026 AI Act: nuovi divieti Reg. (UE) 2024/1689, art. 111, par. 4, e art.\n"
            "113\n"
            "22 dicembre 2026 Italia: entra in vigore la legge che converte il D.L. 193/2026\n",
            "2030 CSDDD: comunicazione annuale Dir. (UE) 2024/1760, art. 37, par. 1, e art. 16, par. 2\n"
            "5.3 Italia: a che punto è il recepimento della CSRD\n",
        ]
    )
    assert _acts(text) == [
        ("art. 111, par. 4", AI_ACT),
        ("art. 113", AI_ACT),
        ("art. 37, par. 1", "32024L1760"),
        ("art. 16, par. 2", "32024L1760"),
    ]


def test_an_act_named_far_back_on_a_line_without_full_stops_is_not_surely_the_one_meant():
    far = "Il GDPR chiede trasparenza | " + "una cella della tabella senza punto | " * 6
    [finding] = check_text(far + "si veda l'art. 114", FakeSource(), today="2026-12-28").findings
    assert finding.status is NO_ACT and finding.status.group == "controllare"
    assert finding.messages[0] == (
        "Il documento non scrive di quale atto è questo riferimento. Il controllo l'ha cercato "
        "nell'atto nominato prima sulla stessa riga (GDPR), e lì non c'è: può essere di un altro "
        "atto, oppure il numero è sbagliato."
    )
    # In the same sentence, near it, the act is the one the document means.
    [finding] = check_text(
        "Il GDPR chiede trasparenza: si veda l'art. 114", FakeSource(), today="2026-12-28"
    ).findings
    assert finding.status is MISSING
