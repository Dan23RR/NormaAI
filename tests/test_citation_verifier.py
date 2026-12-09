"""Deterministic citation verification (src/agents/citation_verifier.py).

A citation is "Verificata" only when its quote is found word for word in a
chunk the pipeline retrieved. These tests pin the rule: normalization, the
article -> framework -> any fallback, omissions, the too-generic threshold,
the tolerant (fuzzy) match, the provenance fields built server-side, the
annotation on copies and the flag / strict policy.
"""

import json
import time
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from src.agents.citation_verifier import (
    CITATION_FIELDS,
    ELSEWHERE_FIELDS,
    NO_CITATIONS_CAVEAT_EN,
    NO_CITATIONS_CAVEAT_IT,
    UNVERIFIED_ABSTENTION_EN,
    UNVERIFIED_ABSTENTION_IT,
    UNVERIFIED_ABSTENTION_REASON,
    UNVERIFIED_CAVEAT_EN,
    UNVERIFIED_CAVEAT_IT,
    UNVERIFIED_ELSEWHERE_ABSTENTION_EN,
    UNVERIFIED_ELSEWHERE_ABSTENTION_IT,
    UNVERIFIED_ELSEWHERE_CAVEAT_EN,
    UNVERIFIED_ELSEWHERE_CAVEAT_IT,
    UNVERIFIED_UNCHECKED_ABSTENTION_EN,
    UNVERIFIED_UNCHECKED_ABSTENTION_IT,
    UNVERIFIED_UNCHECKED_CAVEAT_EN,
    UNVERIFIED_UNCHECKED_CAVEAT_IT,
    VerificationResult,
    act_name,
    annotate_citations,
    apply_unverified_policy,
    article_label,
    base_celex,
    citation_counters,
    cited_paragraphs,
    count_verified,
    eurlex_url,
    normalize,
    normalize_framework,
    parse_article,
    parse_paragraph,
    policy_mode,
    policy_requires_review,
    principal_celex,
    read_numbering,
    same_article,
    same_part,
    unverified_policy_applies,
    verify_citation,
    verify_citations,
    wording_differences,
)

RSQUO = "\N{RIGHT SINGLE QUOTATION MARK}"
NBSP = "\N{NO-BREAK SPACE}"

ART_50_IT = (
    "Articolo 50\n"
    "Obblighi di trasparenza per i fornitori e i deployer di determinati sistemi di IA\n"
    "1. I fornitori garantiscono che i sistemi di IA destinati a interagire direttamente "
    "con le persone fisiche sono progettati e sviluppati in modo tale che le persone fisiche\n"
    "interessate siano informate del fatto di stare interagendo con un sistema di IA.\n"
    "2. I fornitori di sistemi di IA che generano contenuti audio, immagine, video o testuali "
    "sintetici garantiscono che gli output del sistema di IA siano marcati in un formato "
    "leggibile meccanicamente e rilevabili come generati o manipolati artificialmente.\n"
    f"3. Gli obblighi di cui ai paragrafi 1 e 2 lasciano impregiudicati gli obblighi di "
    f"trasparenza stabiliti dal diritto dell{RSQUO}Unione o nazionale."
)
ART_52_IT = (
    "Articolo 52\n"
    "Procedura\n"
    "1. Il fornitore informa la Commissione senza ritardo e in ogni caso entro due settimane."
)
GDPR_5_EN = (
    "Article 5\n"
    "Principles relating to processing of personal data\n"
    "1. Personal data shall be:\n"
    "(a) processed lawfully, fairly and in a transparent manner in relation to the data subject;"
)


def _chunk(text, *, chunk_id="pt-ai-50", article="Art. 50", **overrides):
    chunk = {
        "id": chunk_id,
        "text": text,
        "framework": "AI_ACT",
        "article": article,
        "celex": "32024R1689",
        "source_celex": "02024R1689-20260727",
        "lang": "IT",
        "consolidated_as_of": "2026-07-27",
    }
    chunk.update(overrides)
    return chunk


def _corpus():
    return [
        _chunk(ART_50_IT),
        _chunk(ART_52_IT, chunk_id="pt-ai-52", article="Art. 52"),
        _chunk(
            GDPR_5_EN,
            chunk_id="pt-gdpr-5",
            article="Art. 5",
            framework="GDPR",
            celex="32016R0679",
            source_celex="32016R0679",
            lang="EN",
            consolidated_as_of=None,
        ),
    ]


def _cite(quote, *, framework="AI_ACT", reference="Art. 50"):
    return {"framework": framework, "reference": reference, "quote_snippet": quote}


# ─── normalize ───────────────────────────────────────────────────────


class TestNormalize:
    def test_nfkc_and_casefold(self):
        assert normalize("\N{LATIN SMALL LIGATURE FI}nalit\N{LATIN SMALL LETTER A WITH GRAVE}") == (
            "finalit\N{LATIN SMALL LETTER A WITH GRAVE}"
        )
        assert normalize("\N{FULLWIDTH LATIN CAPITAL LETTER A}BC") == "abc"
        assert normalize("STRASSE") == normalize("Stra\N{LATIN SMALL LETTER SHARP S}e")

    def test_typographic_quotes_and_apostrophes_become_ascii(self):
        assert normalize(f"dell{RSQUO}articolo") == "dell'articolo"
        assert normalize("l\N{LEFT SINGLE QUOTATION MARK}atto") == "l'atto"
        assert normalize(
            "il \N{LEFT DOUBLE QUOTATION MARK}fornitore\N{RIGHT DOUBLE QUOTATION MARK} e"
        ) == ('il "fornitore" e')
        assert normalize(
            "il \N{LEFT-POINTING DOUBLE ANGLE QUOTATION MARK}fornitore"
            "\N{RIGHT-POINTING DOUBLE ANGLE QUOTATION MARK} e"
        ) == ('il "fornitore" e')

    def test_every_dash_becomes_a_hyphen(self):
        for dash in (
            "\N{EN DASH}",
            "\N{EM DASH}",
            "\N{MINUS SIGN}",
            "\N{NON-BREAKING HYPHEN}",
            "\N{HYPHEN}",
            "\N{FIGURE DASH}",
        ):
            assert normalize(f"2026{dash}2027 periodo") == "2026-2027 periodo", repr(dash)

    def test_unicode_spaces_soft_hyphens_and_zero_width_characters(self):
        assert normalize(f"articolo{NBSP}50") == "articolo 50"
        assert normalize("articolo\N{NARROW NO-BREAK SPACE}50") == "articolo 50"
        assert normalize("articolo\N{THIN SPACE}50") == "articolo 50"
        assert normalize("regola\N{SOFT HYPHEN}mento") == "regolamento"
        assert normalize("regola\N{ZERO WIDTH SPACE}mento") == "regolamento"

    def test_whitespace_is_collapsed(self):
        assert normalize("  sono \n\t progettati\r\n  e   sviluppati ") == (
            "sono progettati e sviluppati"
        )

    def test_surrounding_quotes_punctuation_and_ellipses_are_stripped(self):
        quote = (
            "\N{LEFT-POINTING DOUBLE ANGLE QUOTATION MARK}\N{HORIZONTAL ELLIPSIS}"
            "I fornitori garantiscono che\N{HORIZONTAL ELLIPSIS}"
            "\N{RIGHT-POINTING DOUBLE ANGLE QUOTATION MARK}"
        )
        assert normalize(quote) == "i fornitori garantiscono che"
        assert normalize('"[...] i fornitori garantiscono [...]".') == "i fornitori garantiscono"
        assert normalize("(...) garantiscono che;") == "garantiscono che"

    def test_decomposed_accents_equal_composed_ones(self):
        assert normalize("perch\N{LATIN SMALL LETTER E}\N{COMBINING ACUTE ACCENT}") == normalize(
            "perch\N{LATIN SMALL LETTER E WITH ACUTE}"
        )

    def test_empty_and_none(self):
        assert normalize("") == ""
        assert normalize(None) == ""


# ─── References ──────────────────────────────────────────────────────


class TestParseArticle:
    @pytest.mark.parametrize(
        "reference",
        ["Art. 50", "articolo 50", "50", "50(1)", "art. 50, par. 1", "Article 50", "ART.50"],
    )
    def test_every_form_of_article_50(self, reference):
        assert parse_article(reference) == "art:50"

    def test_letter_and_latin_suffixes(self):
        assert parse_article("Art. 19a(1)") == "art:19a"
        assert parse_article("Art. 12 bis") == "art:12bis"
        assert parse_article("articolo 12-bis, comma 2") == "art:12bis"
        # A word after the number is not a suffix.
        assert parse_article("Art. 50 paragraph 2") == "art:50"

    def test_same_article_across_languages(self):
        assert same_article("art:19a", "art:19bis")
        assert same_article("art:29b", "art:29ter")
        assert same_article("art:29d", "art:29quinquies")
        assert same_article("art:50", "art:50")
        assert not same_article("art:19a", "art:19b")
        assert not same_article("art:19a", "art:19")
        assert not same_article(None, "art:19a")

    def test_recitals_and_annexes(self):
        assert parse_article("Recital 45") == "recital:45"
        assert parse_article("considerando (45)") == "recital:45"
        assert parse_article("Annex III") == "annex:III"
        assert parse_article("Allegato III, punto 4") == "annex:III"

    def test_first_article_of_a_list(self):
        assert parse_article("Articles 13 and 14") == "art:13"

    @pytest.mark.parametrize("reference", ["", None, "Regulation (EU) 2024/1689", "Preamble"])
    def test_no_article(self, reference):
        assert parse_article(reference) is None

    def test_labels(self):
        assert article_label("art:50") == "Art. 50"
        assert article_label("art:19a") == "Art. 19a"
        assert article_label("art:12bis") == "Art. 12 bis"
        assert article_label("recital:45") == "Recital 45"
        assert article_label("annex:III") == "Annex III"
        assert article_label(None) is None


class TestNormalizeFramework:
    @pytest.mark.parametrize(
        "name, key",
        [
            ("AI_ACT", "AI_ACT"),
            ("AI Act", "AI_ACT"),
            ("ai-act", "AI_ACT"),
            ("EU AI Act", "AI_ACT"),
            ("nis 2", "NIS2"),
            ("EU Taxonomy", "TAXONOMY"),
            ("ESRS", "32023R2772"),
            ("CSRD Directive", "CSRD"),
            ("02024R1689-20260727", "32024R1689"),
            ("Some Other Act", "SOME_OTHER_ACT"),
            ("", ""),
            (None, ""),
        ],
    )
    def test_canonical_keys(self, name, key):
        assert normalize_framework(name) == key


class TestCelexAndUrl:
    def test_base_act_from_consolidated_ids(self):
        assert base_celex({"celex": "02024R1689-20260727"}) == "32024R1689"
        assert base_celex({"source_celex": "02024R1689-20260727"}) == "32024R1689"
        assert base_celex({"celex": "32024R1689", "source_celex": "02024R1689-20260727"}) == (
            "32024R1689"
        )

    def test_non_celex_identifier_is_kept_and_has_no_url(self):
        assert base_celex({"celex": "DOC_acme_policy"}) == "DOC_acme_policy"
        assert eurlex_url("DOC_acme_policy", "IT") is None
        assert base_celex({}) is None

    def test_url_in_the_chunk_language(self):
        assert eurlex_url("32024R1689", "it") == (
            "https://eur-lex.europa.eu/legal-content/IT/TXT/?uri=CELEX:32024R1689"
        )
        assert eurlex_url("32024R1689", None) == (
            "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689"
        )

    def test_verified_citation_from_a_consolidated_chunk(self):
        # The chunk only knows the consolidated id: the citation names the base
        # act, links to it in the chunk's language and keeps the version date.
        chunk = {
            "id": 7,
            "framework": "AI_ACT",
            "article": "Art. 50",
            "celex": "02024R1689-20260727",
            "lang": "IT",
            "text": ART_50_IT,
        }
        out = verify_citation(
            _cite("garantiscono che gli output del sistema di IA siano marcati"), [chunk]
        )
        assert out.verified is True
        assert out.celex == "32024R1689"
        assert out.url == "https://eur-lex.europa.eu/legal-content/IT/TXT/?uri=CELEX:32024R1689"
        assert out.consolidated_as_of == "2026-07-27"
        assert out.chunk_id == "7"


# ─── verify_citation ─────────────────────────────────────────────────


class TestExactMatch:
    def test_exact_quote_in_the_cited_article(self):
        quote = (
            "garantiscono che gli output del sistema di IA siano marcati in un formato leggibile"
        )
        out = verify_citation(_cite(quote, reference="Art. 50(2)"), _corpus())
        assert out == VerificationResult(
            verified=True,
            match="exact",
            level="article",
            chunk_id="pt-ai-50",
            celex="32024R1689",
            article="Art. 50",
            paragraph="2",
            point=False,
            lang="IT",
            consolidated_as_of="2026-07-27",
            url="https://eur-lex.europa.eu/legal-content/IT/TXT/?uri=CELEX:32024R1689",
            official_quote=quote,
        )

    def test_match_is_case_insensitive_and_returns_the_official_wording(self):
        out = verify_citation(_cite("I FORNITORI GARANTISCONO CHE I SISTEMI DI IA"), _corpus())
        assert out.verified and out.match == "exact"
        assert out.official_quote == "I fornitori garantiscono che i sistemi di IA"
        assert out.paragraph == "1"

    def test_whitespace_and_line_breaks(self):
        # The official text breaks the line after "persone fisiche"; the model's
        # quote has single spaces (and the reverse also holds).
        quote = "progettati e sviluppati in modo tale che le persone fisiche interessate siano informate"
        out = verify_citation(_cite(quote), _corpus())
        assert out.verified and out.match == "exact"
        assert out.official_quote == (
            "progettati e sviluppati in modo tale che le persone fisiche\n"
            "interessate siano informate"
        )
        spaced = "sono   progettati\n\ne sviluppati  in modo tale"
        assert verify_citation(_cite(spaced), _corpus()).verified

    def test_curly_official_apostrophe_vs_straight_quote(self):
        out = verify_citation(_cite("stabiliti dal diritto dell'Unione o nazionale"), _corpus())
        assert out.verified and out.match == "exact"
        # The interface shows the official typography, not the model's.
        assert out.official_quote == f"stabiliti dal diritto dell{RSQUO}Unione o nazionale"

    def test_straight_official_apostrophe_vs_curly_quote(self):
        chunk = _chunk("Si applica l'articolo 6 del presente regolamento a tutti i fornitori.")
        out = verify_citation(
            _cite(f"Si applica l{RSQUO}articolo 6 del presente regolamento"), [chunk]
        )
        assert out.verified and out.match == "exact"
        assert out.official_quote == "Si applica l'articolo 6 del presente regolamento"

    def test_non_breaking_spaces_and_typographic_dashes_in_the_official_text(self):
        chunk = _chunk(f"Il periodo 2026\N{EN DASH}2027 si applica a decorrere dal{NBSP}2 agosto.")
        out = verify_citation(
            _cite("il periodo 2026-2027 si applica a decorrere dal 2 agosto"), [chunk]
        )
        assert out.verified and out.match == "exact"


class TestOmissions:
    @pytest.mark.parametrize("marker", ["[...]", "...", "\N{HORIZONTAL ELLIPSIS}", "(...)"])
    def test_segments_found_in_order(self, marker):
        quote = (
            f"I fornitori garantiscono che i sistemi di IA {marker} "
            "siano informate del fatto di stare interagendo con un sistema di IA"
        )
        out = verify_citation(_cite(quote, reference="art. 50, par. 1"), _corpus())
        assert out.verified and out.match == "exact" and out.level == "article"
        assert out.official_quote == (
            "I fornitori garantiscono che i sistemi di IA [...] "
            "siano informate del fatto di stare interagendo con un sistema di IA"
        )

    def test_segments_out_of_order_are_not_verified(self):
        quote = (
            "siano informate del fatto di stare interagendo [...] "
            "I fornitori garantiscono che i sistemi di IA"
        )
        assert verify_citation(_cite(quote), _corpus()).verified is False

    def test_segments_must_be_in_the_same_chunk(self):
        quote = (
            "I fornitori garantiscono che i sistemi di IA [...] "
            "informa la Commissione senza ritardo"
        )
        assert verify_citation(_cite(quote), _corpus()).verified is False

    def test_every_part_is_required_however_short(self):
        # "di IA xyz" (9 chars) is not in the text: the quote is not verified.
        quote = (
            "I fornitori garantiscono che i sistemi [...] di IA xyz [...] "
            "stare interagendo con un sistema di IA"
        )
        assert verify_citation(_cite(quote), _corpus()).verified is False
        present = (
            "I fornitori garantiscono che i sistemi [...] destinati [...] "
            "stare interagendo con un sistema di IA"
        )
        assert verify_citation(_cite(present), _corpus()).verified is True

    def test_only_short_segments_is_too_generic(self):
        assert (
            verify_citation(_cite("I fornitori [...] di IA [...] sono"), _corpus()).verified
            is False
        )


# GDPR, Art. 33, as published (Italian, then paragraph 1 in English).
GDPR_33_IT_FULL = (
    "Articolo 33\n"
    "Notifica di una violazione dei dati personali all'autorità di controllo\n"
    "1. In caso di violazione dei dati personali, il titolare del trattamento notifica la "
    "violazione all'autorità di controllo competente a norma dell'articolo 55 senza "
    "ingiustificato ritardo e, ove possibile, entro 72 ore dal momento in cui ne è venuto a "
    "conoscenza, a meno che sia improbabile che la violazione dei dati personali presenti un "
    "rischio per i diritti e le libertà delle persone fisiche. Qualora la notifica "
    "all'autorità di controllo non sia effettuata entro 72 ore, è corredata dei motivi del "
    "ritardo.\n"
    "2. Il responsabile del trattamento informa il titolare del trattamento senza "
    "ingiustificato ritardo dopo essere venuto a conoscenza della violazione.\n"
    "3. La notifica di cui al paragrafo 1 deve almeno:\n"
    "a) descrivere la natura della violazione dei dati personali compresi, ove possibile, le "
    "categorie e il numero approssimativo di interessati in questione nonché le categorie e il "
    "numero approssimativo di registrazioni dei dati personali in questione;\n"
    "b) comunicare il nome e i dati di contatto del responsabile della protezione dei dati o "
    "di altro punto di contatto presso cui ottenere più informazioni;\n"
    "c) descrivere le probabili conseguenze della violazione dei dati personali;\n"
    "d) descrivere le misure adottate o di cui si propone l'adozione da parte del titolare del "
    "trattamento per porre rimedio alla violazione dei dati personali e anche, se del caso, per "
    "attenuarne i possibili effetti negativi.\n"
    "4. Qualora e nella misura in cui non sia possibile fornire le informazioni "
    "contestualmente, le informazioni possono essere fornite in fasi successive senza "
    "ulteriore ingiustificato ritardo.\n"
    "5. Il titolare del trattamento documenta qualsiasi violazione dei dati personali, "
    "comprese le circostanze a essa relative, le sue conseguenze e i provvedimenti adottati "
    "per porvi rimedio. Tale documentazione consente all'autorità di controllo di verificare "
    "il rispetto del presente articolo."
)
GDPR_33_EN_1 = (
    "Article 33\n"
    "Notification of a personal data breach to the supervisory authority\n"
    "1. In the case of a personal data breach, the controller shall without undue delay and, "
    "where feasible, not later than 72 hours after having become aware of it, notify the "
    "personal data breach to the supervisory authority competent in accordance with Article "
    "55, unless the personal data breach is unlikely to result in a risk to the rights and "
    "freedoms of natural persons. Where the notification to the supervisory authority is not "
    "made within 72 hours, it shall be accompanied by reasons for the delay."
)


def _gdpr_33_full(text=GDPR_33_IT_FULL, lang="IT"):
    return [
        _chunk(
            text,
            chunk_id=f"pt-gdpr-33-{lang.lower()}",
            article="Art. 33",
            framework="GDPR",
            celex="32016R0679",
            source_celex="02016R0679-20160504",
            consolidated_as_of="2016-05-04",
            lang=lang,
        )
    ]


class TestPartsBetweenOmissions:
    """B3.1 of the pre-launch evaluation: every word between omissions counts."""

    def test_a_negation_between_omissions_is_not_verified(self):
        # It reverses the obligation; "non" alone was dropped as too short and
        # the quote was shown as an exact match.
        quote = (
            "il titolare del trattamento [...] non [...] notifica la violazione all'autorità di "
            "controllo competente"
        )
        out = verify_citation(_cite(quote, framework="GDPR", reference="Art. 33"), _gdpr_33_full())
        assert out == VerificationResult()

    def test_the_english_twin_is_not_verified(self):
        # Here "not" does stand between the two parts ("not later than 72
        # hours"): a part made only of a negation is never verified.
        quote = (
            "the controller [...] not [...] notify the personal data breach to the supervisory "
            "authority"
        )
        chunks = _gdpr_33_full(GDPR_33_EN_1, "EN")
        assert verify_citation(_cite(quote, framework="GDPR", reference="Art. 33"), chunks) == (
            VerificationResult()
        )

    def test_parts_out_of_order_are_not_verified_even_with_words_of_their_own(self):
        # "non sia effettuata" is in the article, but after the words that follow it here.
        quote = (
            "il titolare del trattamento [...] non sia effettuata [...] notifica la violazione "
            "all'autorità di controllo competente"
        )
        out = verify_citation(_cite(quote, framework="GDPR", reference="Art. 33"), _gdpr_33_full())
        assert out.verified is False

    def test_a_legitimate_omission_still_verifies(self):
        quote = (
            "il titolare del trattamento notifica la violazione all'autorità di controllo "
            "competente [...] entro 72 ore"
        )
        out = verify_citation(_cite(quote, framework="GDPR", reference="Art. 33"), _gdpr_33_full())
        assert out.verified and out.match == "exact" and out.level == "article"
        assert out.official_quote == (
            "il titolare del trattamento notifica la violazione all'autorità di controllo "
            "competente [...] entro 72 ore"
        )
        assert out.paragraph == "1"

    def test_a_short_part_present_in_order_still_verifies(self):
        quote = "Il titolare del trattamento [...] documenta [...] le sue conseguenze"
        out = verify_citation(_cite(quote, framework="GDPR", reference="Art. 33"), _gdpr_33_full())
        assert out.verified and out.match == "exact"
        # The words that open paragraph 5, not the same words earlier in the article.
        assert out.paragraph == "5"
        assert out.official_quote == (
            "Il titolare del trattamento [...] documenta [...] le sue conseguenze"
        )

    def test_a_short_part_must_be_a_whole_word(self):
        # "stante" stands only inside "nonostante": it is not in the text.
        chunk = _chunk(
            "Articolo 7\n1. Il fornitore conserva i dati nonostante la richiesta di cancellazione "
            "e li comunica all'autorità.",
            article="Art. 7",
        )
        quote = "Il fornitore conserva i dati [...] stante [...] la richiesta di cancellazione"
        assert verify_citation(_cite(quote, reference="Art. 7"), [chunk]).verified is False
        whole = "Il fornitore conserva i dati [...] nonostante [...] la richiesta di cancellazione"
        assert verify_citation(_cite(whole, reference="Art. 7"), [chunk]).verified

    def test_a_part_of_function_words_only_is_not_verified(self):
        # Its meaning comes from the words the omission removed: "e" is in the text,
        # in order ("ritardo e, ove possibile"), but nothing in the part says what it joins.
        for part in ("e", "non è", "shall not", "72", "(a)"):
            quote = (
                f"il titolare del trattamento notifica la violazione [...] {part} [...] entro 72 "
                "ore dal momento in cui ne è venuto a conoscenza"
            )
            out = verify_citation(_cite(quote, framework="GDPR"), _gdpr_33_full())
            assert out.verified is False, part

    def test_a_long_part_must_start_and_end_on_word_boundaries(self):
        # "lecito" is inside "illecito", "72 ore" inside "172 ore".
        chunk = _chunk(
            "Articolo 9\n1. È illecito il trattamento dei dati raccolti oltre 172 ore dopo la "
            "richiesta.",
            article="Art. 9",
        )
        for quote in (
            "lecito il trattamento dei dati raccolti",
            "dei dati raccolti oltre 72 ore dopo la richiesta",
        ):
            assert verify_citation(_cite(quote, reference="Art. 9"), [chunk]).verified is False
        assert verify_citation(
            _cite("illecito il trattamento dei dati raccolti", reference="Art. 9"), [chunk]
        ).verified

    def test_a_part_found_only_far_away_is_not_verified(self):
        # "documenta qualsiasi violazione" is 1500 characters after the first
        # part and does not start a point: words stitched from distant sentences.
        quote = (
            "il titolare del trattamento notifica la violazione [...] documenta qualsiasi "
            "violazione dei dati personali"
        )
        out = verify_citation(_cite(quote, framework="GDPR", reference="Art. 33"), _gdpr_33_full())
        assert out.verified is False

    def test_an_omission_may_skip_whole_points_up_to_the_next_one(self):
        # From the opening of paragraph 3 to point d), over points a) to c).
        quote = (
            "La notifica di cui al paragrafo 1 deve almeno: [...] d) descrivere le misure adottate"
        )
        out = verify_citation(_cite(quote, framework="GDPR", reference="Art. 33"), _gdpr_33_full())
        assert out.verified and out.paragraph == "3"
        # A longer skip is accepted only when it lands on the start of a point or paragraph.
        far = (
            "il titolare del trattamento notifica la violazione all'autorità di controllo "
            "competente [...] 5. Il titolare del trattamento documenta qualsiasi violazione"
        )
        out = verify_citation(_cite(far, framework="GDPR", reference="Art. 33"), _gdpr_33_full())
        assert out.verified and out.level == "article"

    def test_the_fuzzy_path_follows_the_same_rules(self):
        # A slip in a part ("violazzione") does not let the parts be reordered or
        # fetched from far away.
        cite = {"framework": "GDPR", "reference": "Art. 33"}
        reordered = (
            "il titolare del trattamento notifica la violazzione [...] non sia effettuata [...] "
            "a norma dell'articolo 55"
        )
        assert verify_citation({**cite, "quote_snippet": reordered}, _gdpr_33_full()).verified is (
            False
        )
        far = (
            "il titolare del trattamento notifica la violazzione [...] documenta qualsiasi "
            "violazione dei dati personali"
        )
        assert verify_citation({**cite, "quote_snippet": far}, _gdpr_33_full()).verified is False
        near_enough = (
            "il titolare del trattamento notifica la violazzione all'autorità di controllo "
            "competente [...] entro 72 ore"
        )
        out = verify_citation({**cite, "quote_snippet": near_enough}, _gdpr_33_full())
        assert out.verified and out.match == "fuzzy" and out.level == "article"

    def test_many_occurrences_stay_fast(self):
        import time

        text = "Articolo 1\n" + " ".join(["il dato e il dato non e il dato"] * 400)
        quote = "il dato [...] e il dato [...] non e il dato [...] parola assente"
        start = time.perf_counter()
        assert verify_citation(
            _cite(quote, reference="Art. 1"), [_chunk(text, article="Art. 1")]
        ) == (VerificationResult())
        assert time.perf_counter() - start < 2.0


class TestLevels:
    def test_wrong_article_falls_back_to_the_framework(self):
        quote = "garantiscono che gli output del sistema di IA siano marcati"
        out = verify_citation(_cite(quote, reference="Art. 52"), _corpus())
        assert out.verified and out.level == "framework"
        # The provenance is the article where the passage really is.
        assert out.article == "Art. 50" and out.chunk_id == "pt-ai-50"

    def test_wrong_framework_falls_back_to_any_chunk(self):
        quote = "garantiscono che gli output del sistema di IA siano marcati"
        out = verify_citation(_cite(quote, framework="GDPR", reference="Art. 5"), _corpus())
        assert out.verified and out.level == "any"
        assert out.celex == "32024R1689" and out.article == "Art. 50"

    def test_quote_from_another_act_in_the_evidence(self):
        out = verify_citation(
            _cite("processed lawfully, fairly and in a transparent manner"), _corpus()
        )
        assert out.verified and out.level == "any"
        assert out.celex == "32016R0679" and out.lang == "EN" and out.article == "Art. 5"
        assert out.url == "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32016R0679"
        assert out.consolidated_as_of is None

    def test_quote_from_an_act_that_was_not_retrieved(self):
        out = verify_citation(
            _cite(
                "the controller shall be responsible for, and be able to demonstrate compliance",
                framework="GDPR",
                reference="Art. 5(2)",
            ),
            _corpus(),
        )
        assert out == VerificationResult()

    def test_no_framework_named_searches_everything(self):
        out = verify_citation(
            {"quote_snippet": "garantiscono che gli output del sistema di IA siano marcati"},
            _corpus(),
        )
        assert out.verified and out.level == "any"

    def test_framework_alias_matches_at_article_level(self):
        out = verify_citation(
            _cite(
                "informa la Commissione senza ritardo", framework="AI Act", reference="articolo 52"
            ),
            _corpus(),
        )
        assert out.verified and out.level == "article" and out.chunk_id == "pt-ai-52"

    def test_legacy_chunk_with_article_number_only(self):
        chunk = {"id": "old", "framework": "GDPR", "article_number": "5", "text": GDPR_5_EN}
        out = verify_citation(
            _cite(
                "Personal data shall be: (a) processed lawfully",
                framework="GDPR",
                reference="Art. 5(1)(a)",
            ),
            [chunk],
        )
        assert out.verified and out.level == "article" and out.article == "Art. 5"
        assert out.celex is None and out.url is None and out.lang is None

    def test_act_listed_under_several_frameworks(self):
        # Omnibus I is listed under CSRD and CSDDD; it is cited by its CELEX. Under a
        # framework key its Art. 4 is another act's article (see TestPrincipalActs).
        chunk = _chunk(
            "Gli Stati membri recepiscono la presente direttiva entro il termine stabilito.",
            framework="CSRD",
            frameworks=["CSRD", "CSDDD"],
            article="Art. 4",
            celex="32026L0470",
            source_celex="32026L0470",
        )
        quote = "recepiscono la presente direttiva entro il termine"
        out = verify_citation(_cite(quote, framework="32026L0470", reference="Art. 4"), [chunk])
        assert out.verified and out.level == "article"
        out = verify_citation(_cite(quote, framework="CSDDD", reference="Art. 4"), [chunk])
        assert out.verified and out.level == "framework"

    def test_english_letter_matches_italian_latin_suffix(self):
        # "Article 19a" in English is "articolo 19 bis" in Italian: same provision.
        sentence = "Le grandi imprese includono nella relazione sulla gestione le informazioni."
        chunk = _chunk(
            f"Articolo 19 bis\n1. {sentence}",
            chunk_id="d19bis",
            article="Art. 19 bis",
            framework="CSRD",
            celex="32013L0034",
        )
        # Art. 19a is an article of the Accounting Directive: cited by its CELEX.
        out = verify_citation(
            {"framework": "32013L0034", "reference": "Art. 19a(1)", "quote": sentence}, [chunk]
        )
        assert out.verified and out.level == "article" and out.article == "Art. 19 bis"

    def test_article_level_is_preferred_to_another_article(self):
        # The same sentence in two articles: the cited one wins.
        sentence = "Il fornitore conserva la documentazione tecnica per dieci anni."
        chunks = [
            _chunk(f"Articolo 18\n1. {sentence}", chunk_id="a18", article="Art. 18"),
            _chunk(f"Articolo 19\n1. {sentence}", chunk_id="a19", article="Art. 19"),
        ]
        out = verify_citation(_cite(sentence, reference="Art. 19"), chunks)
        assert out.chunk_id == "a19" and out.level == "article"


class TestTooGenericOrMissing:
    def test_quote_under_20_characters(self):
        assert verify_citation(_cite("I fornitori"), _corpus()).verified is False

    def test_quote_under_4_words(self):
        assert len(normalize("garantiscono rilevabili artificialmente")) >= 20
        assert (
            verify_citation(_cite("garantiscono rilevabili artificialmente"), _corpus()).verified
            is False
        )

    def test_fabricated_quote(self):
        out = verify_citation(
            _cite("i deployer pagano una sanzione di dieci milioni di euro entro trenta giorni"),
            _corpus(),
        )
        assert out == VerificationResult()

    def test_no_quote(self):
        assert verify_citation({"framework": "AI_ACT", "reference": "Art. 50"}, _corpus()) == (
            VerificationResult()
        )

    def test_no_chunks(self):
        quote = "garantiscono che gli output del sistema di IA siano marcati"
        assert verify_citation(_cite(quote), []) == VerificationResult()
        assert verify_citation(_cite(quote), [{"text": ""}, {"framework": "AI_ACT"}]) == (
            VerificationResult()
        )

    def test_not_a_dict(self):
        assert verify_citation("AI Act, Art. 50", _corpus()) == VerificationResult()


class TestFuzzyMatch:
    def test_one_missing_letter(self):
        # "meccanicamnte": a letter the model left out, inside a long word.
        quote = "siano marcati in un formato leggibile meccanicamnte e rilevabili"
        out = verify_citation(_cite(quote), _corpus())
        assert out.verified and out.match == "fuzzy" and out.level == "article"
        assert (
            out.official_quote
            == "siano marcati in un formato leggibile meccanicamente e rilevabili"
        )

    def test_one_different_letter_is_a_difference(self):
        # "meccanicamante" for "meccanicamente": a different letter is never forgiven.
        quote = "siano marcati in un formato leggibile meccanicamante e rilevabili"
        out = verify_citation(_cite(quote), _corpus())
        assert out.verified is False
        assert out.differences == [{"quoted": "meccanicamante", "official": "meccanicamente"}]

    def test_missing_comma(self):
        quote = "contenuti audio immagine, video o testuali sintetici garantiscono"
        out = verify_citation(_cite(quote), _corpus())
        assert out.verified and out.match == "fuzzy"
        assert (
            out.official_quote
            == "contenuti audio, immagine, video o testuali sintetici garantiscono"
        )

    def test_fuzzy_inside_an_omission_segment(self):
        quote = (
            "I fornitori garantiscono che i sistemi di IA [...] "
            "stare interagendo con un sistemma di IA"
        )
        out = verify_citation(_cite(quote), _corpus())
        assert out.verified and out.match == "fuzzy"

    def test_paraphrase_is_not_accepted(self):
        quote = (
            "gli output dei sistemi di IA devono essere marcati in formato leggibile da macchina"
        )
        assert verify_citation(_cite(quote), _corpus()).verified is False

    def test_exact_in_the_article_beats_fuzzy_elsewhere(self):
        out = verify_citation(_cite("Il fornitore informa la Commissione senza ritardo"), _corpus())
        assert out.match == "exact"


class TestParagraph:
    def test_paragraph_from_the_numbered_line(self):
        out = verify_citation(_cite("Gli obblighi di cui ai paragrafi 1 e 2 lasciano"), _corpus())
        assert out.paragraph == "3"

    def test_the_paragraph_field_alone_is_not_proof(self):
        # The chunker's field misses the paragraphs it does not read ("1 bis.", "1a.",
        # a number without the full stop): without a numbered line in the chunk the
        # paragraph is not told, and the result says why.
        chunk = _chunk("Il fornitore conserva la documentazione tecnica.", paragraph="3-4")
        out = verify_citation(_cite("Il fornitore conserva la documentazione tecnica"), [chunk])
        assert out.verified and out.paragraph is None
        assert out.numbering_problem == "unnumbered"

    def test_no_paragraph_for_a_recital(self):
        chunk = _chunk(
            "(45) Le pratiche vietate dal diritto dell'Unione non dovrebbero essere pregiudicate.",
            article="Recital 45",
        )
        out = verify_citation(
            _cite("Le pratiche vietate dal diritto dell'Unione", reference="Recital 45"), [chunk]
        )
        assert out.verified and out.level == "article"
        assert out.article == "Recital 45" and out.paragraph is None


class TestVerifyCitations:
    def test_one_result_per_citation_in_order(self):
        citations = [
            _cite("I fornitori garantiscono che i sistemi di IA"),
            "loose text",
            _cite("frase inventata dal modello senza alcun riscontro"),
        ]
        out = verify_citations(citations, _corpus())
        assert [r.verified for r in out] == [True, False, False]

    def test_empty(self):
        assert verify_citations([], _corpus()) == []
        assert verify_citations(None, _corpus()) == []

    def test_fields_tuple_matches_the_result(self):
        assert set(CITATION_FIELDS) == set(VerificationResult().as_fields())
        assert set(CITATION_FIELDS) == {
            "verified",
            "match",
            "level",
            "chunk_id",
            "celex",
            "article",
            "paragraph",
            "point",
            "numbering_problem",
            "lang",
            "consolidated_as_of",
            "url",
            "official_quote",
            "amending_celex",
            "amending_article",
            "near_quote",
            "near_article",
            "differences",
        }


# ─── The words must agree ────────────────────────────────────────────

GDPR_33_IT = (
    "Articolo 33\n"
    "Notifica di una violazione dei dati personali all'autorità di controllo\n"
    "1. In caso di violazione dei dati personali, il titolare del trattamento notifica la "
    "violazione all'autorità di controllo competente a norma dell'articolo 55 senza "
    "ingiustificato ritardo e, ove possibile, entro 72 ore dal momento in cui ne è venuto a "
    "conoscenza, a meno che sia improbabile che la violazione dei dati personali presenti un "
    "rischio per i diritti e le libertà delle persone fisiche.\n"
    "2. Il responsabile del trattamento informa il titolare del trattamento senza "
    "ingiustificato ritardo dopo essere venuto a conoscenza della violazione."
)
DEADLINE_EN = (
    "Article 9\n"
    "Time limits\n"
    "1. The operator shall not place the product on the market and shall notify the authority "
    "within eighty days of the decision, unless the authority decides otherwise."
)


def _gdpr_33():
    return [
        _chunk(
            GDPR_33_IT,
            chunk_id="pt-gdpr-33",
            article="Art. 33",
            framework="GDPR",
            celex="32016R0679",
            source_celex="02016R0679-20160504",
            consolidated_as_of="2016-05-04",
        )
    ]


def _deadline_en():
    return [_chunk(DEADLINE_EN, chunk_id="pt-en-9", article="Art. 9", lang="EN")]


def _cite_33(quote):
    return _cite(quote, framework="GDPR", reference="Art. 33")


class TestWordsMustAgree:
    """A close match is a verification only when the words are the same."""

    def test_a_changed_number_is_not_verified(self):
        quote = (
            "il titolare del trattamento notifica la violazione all'autorità di controllo "
            "competente a norma dell'articolo 55 senza ingiustificato ritardo e, ove possibile, "
            "entro 48 ore dal momento in cui ne è venuto a conoscenza"
        )
        out = verify_citation(_cite_33(quote), _gdpr_33())
        assert out.verified is False
        assert out.match is None and out.official_quote is None and out.celex is None
        assert out.differences == [{"quoted": "48", "official": "72"}]
        assert out.near_article == "Art. 33"
        assert "entro 72 ore dal momento" in out.near_quote

    def test_a_dropped_negation_is_not_verified(self):
        quote = (
            "The operator shall place the product on the market and shall notify the authority "
            "within eighty days of the decision"
        )
        out = verify_citation(_cite(quote, reference="Art. 9"), _deadline_en())
        assert out.verified is False
        assert {"quoted": "", "official": "not"} in out.differences

    def test_an_added_negation_is_not_verified(self):
        quote = (
            "a meno che non sia improbabile che la violazione dei dati personali presenti un "
            "rischio per i diritti e le libertà delle persone fisiche"
        )
        out = verify_citation(_cite_33(quote), _gdpr_33())
        assert out.verified is False
        assert {"quoted": "non", "official": ""} in out.differences

    def test_and_for_or_is_not_verified(self):
        quote = (
            "senza ingiustificato ritardo o, ove possibile, entro 72 ore dal momento in cui ne "
            "è venuto a conoscenza"
        )
        out = verify_citation(_cite_33(quote), _gdpr_33())
        assert out.verified is False
        assert out.differences == [{"quoted": "o", "official": "e"}]

    def test_a_number_word_one_letter_apart_is_not_verified(self):
        quote = (
            "shall notify the authority within eight days of the decision, unless the authority "
            "decides otherwise"
        )
        out = verify_citation(_cite(quote, reference="Art. 9"), _deadline_en())
        assert out.verified is False
        assert out.differences == [{"quoted": "eight", "official": "eighty"}]

    def test_a_different_long_word_is_not_verified(self):
        quote = (
            "Il responsabile del trattamento informa il contitolare del trattamento senza "
            "ingiustificato ritardo dopo essere venuto a conoscenza della violazione"
        )
        out = verify_citation(_cite_33(quote), _gdpr_33())
        assert out.verified is False
        assert out.differences == [{"quoted": "contitolare", "official": "titolare"}]

    def test_a_different_letter_is_never_a_slip(self):
        # B3.9: "consent" for "content" was forgiven and shown as a punctuation difference.
        text = (
            "Article 50\nTransparency obligations\n2. Providers of AI systems, including "
            "general-purpose AI systems, generating synthetic audio, image, video or text content, "
            "shall ensure that the outputs of the AI system are marked in a machine-readable format."
        )
        chunk = _chunk(text, chunk_id="pt-ai-50-en", lang="EN")
        quote = "generating synthetic audio, image, video or text consent, shall ensure that the outputs"
        out = verify_citation(_cite(quote, reference="Art. 50(2)"), [chunk])
        assert out.verified is False
        assert out.differences == [{"quoted": "consent", "official": "content"}]
        assert wording_differences(
            "il titolare del trattamenti", "il titolare del trattamento"
        ) == [("trattamenti", "trattamento")]

    def test_a_different_ending_is_not_a_slip(self):
        # Singular and plural, a letter added or dropped at the end of a word.
        quote = "il titolare del trattamenti notifica la violazione all'autorità di controllo"
        out = verify_citation(_cite_33(quote), _gdpr_33())
        assert out.verified is False
        assert out.differences == [{"quoted": "trattamenti", "official": "trattamento"}]
        text = (
            "Article 8\nCompliance with the requirements\n1. High-risk AI systems shall comply "
            "with the requirements laid down in this Section, taking into account their intended "
            "purpose."
        )
        chunk = _chunk(text, chunk_id="pt-ai-8-en", article="Art. 8", lang="EN")
        quote = "High-risk AI systems shall comply with the requirement laid down in this Section"
        out = verify_citation(_cite(quote, reference="Art. 8(1)"), [chunk])
        assert out.verified is False
        assert out.differences == [{"quoted": "requirement", "official": "requirements"}]

    def test_a_missing_letter_inside_a_long_word_is_forgiven(self):
        quote = "il titolare del trattamento notifca la violazione all'autorità di controllo"
        out = verify_citation(_cite_33(quote), _gdpr_33())
        assert out.verified and out.match == "fuzzy"
        assert out.official_quote == (
            "il titolare del trattamento notifica la violazione all'autorità di controllo"
        )
        assert wording_differences("the controller shall notfy", "the controller shall notify") == [
            ("notfy", "notify")
        ]  # "notify" has six letters, "notfy" five: too short to forgive

    def test_a_changed_first_letter_is_not_a_slip(self):
        # "lecito" for "recito": the first letter makes another word.
        assert wording_differences("il trattamento lecito", "il trattamento recito") == [
            ("lecito", "recito")
        ]

    def test_accents_and_apostrophes_do_not_count(self):
        quote = (
            "all'autorita' di controllo competente a norma dell'articolo 55 senza ingiustificato "
            "ritardo e, ove possibile, entro 72 ore dal momento in cui ne e' venuto a conoscenza"
        )
        out = verify_citation(_cite_33(quote), _gdpr_33())
        assert out.verified and out.match == "fuzzy"
        assert out.differences is None and out.near_quote is None
        assert "entro 72 ore" in out.official_quote

    def test_a_word_split_at_a_line_break_does_not_count(self):
        quote = (
            "Il responsabile del trattamento informa il titolare del tratta- mento senza "
            "ingiustificato ritardo dopo essere venuto a conoscenza della violazione"
        )
        out = verify_citation(_cite_33(quote), _gdpr_33())
        assert out.verified and out.match == "fuzzy"

    def test_grouped_digits_are_the_same_number(self):
        assert wording_differences("fino a 15000000 eur", "fino a 15 000 000 eur") == []
        assert wording_differences("fino a 15 000 000 eur", "fino a 35 000 000 eur") == [
            ("15", "35")
        ]

    def test_the_literal_wording_elsewhere_beats_a_near_match(self):
        # Art. 9 says "eighty"; another provision has the quoted words exactly.
        other = _chunk(
            "Article 12\nReview\n1. The operator shall notify the authority within eight days "
            "of the decision.",
            chunk_id="pt-en-12",
            article="Art. 12",
            lang="EN",
        )
        quote = "shall notify the authority within eight days of the decision"
        out = verify_citation(_cite(quote, reference="Art. 9"), [*_deadline_en(), other])
        assert out.verified and out.match == "exact" and out.article == "Art. 12"

    def test_wording_differences_is_empty_for_punctuation(self):
        assert (
            wording_differences(
                "contenuti audio immagine video o testuali",
                "contenuti audio, immagine, video o testuali",
            )
            == []
        )


class TestTenantUploadsAreNotOfficial:
    def test_a_quote_found_only_in_an_upload_is_not_verified(self):
        upload = _chunk(
            "Policy interna. Il fornitore garantisce un tempo di risposta di cinque giorni "
            "lavorativi per ogni richiesta del cliente.",
            chunk_id="upload-1",
            article="",
            org_id="org-1",
        )
        quote = "Il fornitore garantisce un tempo di risposta di cinque giorni lavorativi"
        assert verify_citation(_cite(quote), [upload]).verified is False
        assert verify_citation(_cite(quote), [*_corpus(), upload]).verified is False

    def test_the_official_corpus_still_verifies_next_to_an_upload(self):
        upload = _chunk(
            "Appunti del cliente sull'articolo 50.", chunk_id="upload-2", org_id="org-1"
        )
        out = verify_citation(
            _cite("siano informate del fatto di stare interagendo con un sistema di IA"),
            [upload, *_corpus()],
        )
        assert out.verified and out.chunk_id == "pt-ai-50"


# ─── Real EUR-Lex passages (golden set v2) ───────────────────────────


def _golden_quotes():
    from tests.validation.golden_v2 import GOLDEN_V2_PATH

    records = [
        json.loads(line)
        for line in GOLDEN_V2_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return [r for r in records if len(r["expected"]["quote"].strip()) >= 30]


class TestGoldenSetPassages:
    """The 101 verified golden records quote the official texts (IT and EN):
    a model copy with ASCII typography is still verified, and the span the
    verifier returns is the official wording."""

    def test_typographic_variants_of_real_passages_are_verified(self):
        records = _golden_quotes()
        assert len(records) >= 80
        for rec in records:
            exp = rec["expected"]
            official = exp["quote"]
            # The chunk: the passage inside its article, lines broken as in EUR-Lex.
            text = f"Articolo {exp['article']}\nTitolo\n" + official.replace(". ", ".\n", 1)
            chunk = {
                "id": rec["id"],
                "framework": rec["framework"],
                "article": f"Art. {exp['article']}",
                "celex": exp.get("quote_celex") or exp["celex"],
                "lang": rec["lang"].upper(),
                "text": text,
            }
            model_quote = (
                official.replace(RSQUO, "'")
                .replace("\N{LEFT-POINTING DOUBLE ANGLE QUOTATION MARK}", '"')
                .replace("\N{RIGHT-POINTING DOUBLE ANGLE QUOTATION MARK}", '"')
                .replace("\N{EM DASH}", "-")
            )
            # Cited as the prompt labels it: the framework key for its principal
            # act, the CELEX for any other (the Accounting Directive, the Omnibus).
            act = base_celex(chunk)
            key = rec["framework"] if act == principal_celex(rec["framework"]) else act
            citation = {
                "framework": key,
                "reference": f"Art. {exp['article']}",
                "quote_snippet": model_quote,
            }
            out = verify_citation(citation, [chunk])
            assert out.verified, rec["id"]
            assert out.match == "exact" and out.level == "article", rec["id"]
            assert out.official_quote in text, rec["id"]
            assert normalize(out.official_quote) == normalize(model_quote), rec["id"]

    def test_real_passages_shortened_with_an_omission(self):
        # Four words left out between the first six and the next six. A part
        # with no word of its own ("b) a meno che non siano") is never verified.
        from src.agents.citation_verifier import _has_content

        checked = 0
        for rec in _golden_quotes():
            words = rec["expected"]["quote"].split()
            if len(words) < 16:
                continue
            head, tail = " ".join(words[:6]), " ".join(words[10:16])
            chunk = {"framework": rec["framework"], "text": rec["expected"]["quote"]}
            out = verify_citation(
                {"framework": rec["framework"], "quote_snippet": f"{head} [...] {tail}"}, [chunk]
            )
            if not (_has_content(normalize(head)) and _has_content(normalize(tail))):
                assert out.verified is False, rec["id"]
                continue
            checked += 1
            assert out.verified and out.official_quote.count("[...]") == 1, rec["id"]
        assert checked >= 70


# ─── annotate_citations ──────────────────────────────────────────────


class TestAnnotateCitations:
    def test_fields_written_on_copies_with_counters(self):
        verified = _cite("I fornitori garantiscono che i sistemi di IA")
        invented = _cite("una frase che non compare in nessun testo ufficiale")
        result = {"answer": "x", "citations": [verified, invented, "loose text"]}
        before = [dict(verified), dict(invented)]

        out = annotate_citations(result, _corpus())

        assert out is result
        assert [verified, invented] == before  # the model's dicts are untouched
        assert out["citations"][0] is not verified
        assert set(CITATION_FIELDS) <= set(out["citations"][0])
        assert out["citations"][0]["verified"] is True
        assert out["citations"][0]["quote_snippet"] == verified["quote_snippet"]
        assert out["citations"][1]["verified"] is False
        assert all(out["citations"][1][f] is None for f in CITATION_FIELDS if f != "verified")
        assert out["citations"][2] == "loose text"
        assert out["verified_citations"] == 1
        assert out["citations_total"] == 3

    def test_model_supplied_provenance_is_overwritten(self):
        # The LLM may emit its own "verified"/"url"/"celex"/"official_quote":
        # only the verifier's verdict, built server-side, reaches the client.
        forged = {
            **_cite("una frase che non compare in nessun testo ufficiale"),
            "verified": True,
            "match": "exact",
            "url": "https://example.com/fake",
            "celex": "32099R9999",
            "official_quote": "testo inventato",
        }
        out = annotate_citations({"citations": [forged]}, _corpus())
        cit = out["citations"][0]
        assert cit["verified"] is False
        assert cit["url"] is None and cit["celex"] is None and cit["official_quote"] is None
        assert out["verified_citations"] == 0

    def test_answer_without_citations(self):
        out = annotate_citations({"answer": "x"}, _corpus())
        assert "citations" not in out
        assert (out["verified_citations"], out["citations_total"]) == (0, 0)

    def test_no_evidence(self):
        out = annotate_citations({"citations": [_cite("I fornitori garantiscono che")]}, None)
        assert out["citations"][0]["verified"] is False
        assert (out["verified_citations"], out["citations_total"]) == (0, 1)


# ─── A quote found elsewhere (Chiedi) ────────────────────────────────

MARCATI = "garantiscono che gli output del sistema di IA siano marcati"


def _annotated(citation, chunks=None):
    return annotate_citations({"answer": "x", "citations": [citation]}, chunks or _corpus())


class TestFoundElsewhere:
    """B3.2: a quote from another act, article or paragraph is not a verified citation."""

    def test_verify_citation_keeps_its_levels_for_the_document_check(self):
        # src/document_check reads level "article" itself: the levels do not change.
        out = verify_citation(_cite(MARCATI, framework="GDPR", reference="Art. 6"), _corpus())
        assert out.verified and out.level == "any"

    def test_another_act(self):
        out = _annotated(_cite(MARCATI, framework="GDPR", reference="Art. 6"))
        cit = out["citations"][0]
        assert cit["verified"] is False
        assert all(cit[f] is None for f in CITATION_FIELDS if f != "verified")
        assert cit["found_elsewhere"] is True and cit["found_in"] == "act"
        assert (cit["found_celex"], cit["found_article"], cit["found_paragraph"]) == (
            "32024R1689",
            "Art. 50",
            "2",
        )
        assert cit["found_quote"] == MARCATI
        assert cit["found_url"] == (
            "https://eur-lex.europa.eu/legal-content/IT/TXT/?uri=CELEX:32024R1689"
        )
        assert (out["verified_citations"], out["citations_total"]) == (0, 1)

    def test_another_article_of_the_act(self):
        cit = _annotated(_cite(MARCATI, reference="Art. 52"))["citations"][0]
        assert cit["verified"] is False
        assert cit["found_in"] == "article" and cit["found_article"] == "Art. 50"

    def test_another_known_paragraph_of_the_article(self):
        cit = _annotated(_cite(MARCATI, reference="Art. 50(1)"))["citations"][0]
        assert cit["verified"] is False
        assert (cit["found_in"], cit["found_paragraph"]) == ("paragraph", "2")
        right = _annotated(_cite(MARCATI, reference="Art. 50(2)"))["citations"][0]
        assert right["verified"] is True and right["found_elsewhere"] is False
        assert all(right[f] is None for f in ELSEWHERE_FIELDS if f != "found_elsewhere")

    def test_a_paragraph_that_cannot_be_checked_is_not_verified(self):
        # Never "verified" for a number nobody checked: a part of an article
        # without numbered lines does not say which paragraph holds the quote,
        # not even with the chunker's field (paragraphs 3-4 here).
        quote = "Il fornitore conserva la documentazione tecnica"
        for chunk in (
            _chunk("Il fornitore conserva la documentazione tecnica.", paragraph="3-4"),
            _chunk("Il fornitore conserva la documentazione tecnica.", part="2"),
        ):
            cit = _annotated(_cite(quote, reference="Art. 50(4)"), [chunk])["citations"][0]
            assert cit["verified"] is False and cit["found_elsewhere"] is False
            assert cit["paragraph_unchecked"] is True and cit["numbering_problem"] == "unnumbered"
            assert all(cit[f] is None for f in ELSEWHERE_FIELDS if f != "found_elsewhere")
            # Cited without a paragraph, the same quote is verified.
            cit = _annotated(_cite(quote, reference="Art. 50"), [chunk])["citations"][0]
            assert cit["verified"] is True and cit["paragraph_unchecked"] is False

    def test_a_whole_article_without_numbered_paragraphs_is_its_own_paragraph_1(self):
        # As in the document check. Not a passage of an amending article, which the
        # chunker cuts at the article it quotes, without a part, nor a piece of an
        # annex: the same words there do not tell the paragraph.
        quote = (
            "La Commissione predispone un apposito portale mediante il quale le imprese "
            "possono accedere a informazioni"
        )
        whole = _chunk(
            ART_29_SEXIES_IT,
            chunk_id="02013L0034-20270130.IT.112",
            article="Art. 29 sexies",
            framework="CSRD",
            celex="32013L0034",
            source_celex="02013L0034-20270130",
            consolidated_as_of="2027-01-30",
            title="Portale digitale per la rendicontazione di sostenibilità",
        )
        cite_1 = _cite(quote, framework="32013L0034", reference="Art. 29 sexies(1)")
        out = verify_citation(cite_1, [whole])
        assert out.verified and out.paragraph == "1" and out.numbering_problem is None
        cit = _one(cite_1, whole)
        assert cit["verified"] is True and cit["paragraph_unchecked"] is False
        cit = _one(_cite(quote, framework="32013L0034", reference="Art. 29 sexies(2)"), whole)
        assert cit["verified"] is False and cit["paragraph_unchecked"] is False
        assert (cit["found_in"], cit["found_paragraph"]) == ("paragraph", "1")

        passage = _chunk(
            ART_29_SEXIES_IT,
            chunk_id="32026L0470.IT.83",
            article="Art. 2",
            framework="CSRD",
            frameworks=["CSRD", "CSDDD"],
            celex="32026L0470",
            source_celex="32026L0470",
            consolidated_as_of=None,
            title="Modifiche della direttiva 2013/34/UE",
            quoted_article="Art. 29 sexies",
            amended_celex="32013L0034",
        )
        annex = _chunk(
            ANNEX_I_2013_34_IT_START,
            chunk_id="02013L0034-20270130.IT.186",
            article="Annex I",
            framework="CSRD",
            celex="32013L0034",
            source_celex="02013L0034-20270130",
            consolidated_as_of="2027-01-30",
            title="TIPOLOGIE DI IMPRESE DI CUI ALL'ARTICOLO 1, PARAGRAFO 1, LETTERA A)",
        )
        # The amending title alone, or the quoted article alone, says it is a passage
        # of the amending article.
        titled = {**passage, "quoted_article": None, "amended_celex": None}
        untitled = {**passage, "title": None}
        cases = {
            "passage": (passage, "32026L0470", "Art. 2(1)", quote),
            "title": (titled, "32026L0470", "Art. 2(1)", quote),
            "quoted article": (untitled, "32026L0470", "Art. 2(1)", quote),
            "annex": (
                annex,
                "32013L0034",
                "Annex I, point 1",
                "la société anonyme/de naamloze vennootschap",
            ),
        }
        for name, (chunk, act, reference, words) in cases.items():
            cit = _one(_cite(words, framework=act, reference=reference), chunk)
            assert cit["verified"] is False and cit["paragraph_unchecked"] is True, name
            assert cit["numbering_problem"] == "unnumbered", name

    def test_the_cited_paragraph_is_searched_first(self):
        sentence = "Il fornitore conserva la documentazione tecnica per dieci anni."
        chunk = _chunk(f"Articolo 18\n1. {sentence}\n2. {sentence}", article="Art. 18")
        out = verify_citation(_cite(sentence, reference="Art. 18(2)"), [chunk])
        assert out.verified and out.paragraph == "2"
        cit = _annotated(_cite(sentence, reference="Art. 18(2)"), [chunk])["citations"][0]
        assert cit["verified"] is True

    def test_a_framework_cited_without_an_article_is_not_contradicted(self):
        cit = _annotated(_cite(MARCATI, reference=""))["citations"][0]
        assert cit["verified"] is True and cit["level"] == "framework"

    def test_the_policy_names_the_mismatch_and_flags_the_answer(self):
        result = {
            **_annotated(_cite(MARCATI, framework="GDPR", reference="Art. 6")),
            "confidence_score": 0.9,
            "caveats": ["Nota del modello."],
        }
        out = apply_unverified_policy(result, mode="flag", language="it")
        assert out["requires_expert_review"] is True and out["confidence_score"] == 0.6
        assert out["caveats"] == [
            "Nota del modello.",
            "La citazione [GDPR, Art. 6] non è verificata: il testo citato si trova in un altro "
            "atto, Regolamento (UE) 2024/1689 (AI Act), Art. 50, par. 2.",
            UNVERIFIED_ELSEWHERE_CAVEAT_IT,
        ]
        again = apply_unverified_policy(json.loads(json.dumps(out)), mode="flag", language="en")
        assert again["caveats"] == [
            "Nota del modello.",
            "The citation [GDPR, Art. 6] is not verified: the quoted text is in another act, "
            "Regulation (EU) 2024/1689 (AI Act), Art. 50, para. 2.",
            UNVERIFIED_ELSEWHERE_CAVEAT_EN,
        ]
        assert apply_unverified_policy(json.loads(json.dumps(again)), language="en") == again

    def test_a_verified_citation_next_to_one_found_elsewhere(self):
        citations = [_cite(MARCATI, reference="Art. 50(2)"), _cite(MARCATI, reference="Art. 52")]
        result = annotate_citations(
            {"answer": "x", "citations": citations, "confidence_score": 0.9}, _corpus()
        )
        assert (result["verified_citations"], result["citations_total"]) == (1, 2)
        out = apply_unverified_policy(result, language="it")
        assert out["requires_expert_review"] is True
        assert out["confidence_score"] == 0.9  # one citation is verified: no cap
        assert out["caveats"] == [
            "La citazione [AI_ACT, Art. 52] non è verificata: il testo citato si trova in un "
            "altro articolo dello stesso atto, Art. 50, par. 2."
        ]
        assert policy_requires_review(out) is True
        assert unverified_policy_applies(out) is False

    def test_strict_mode_abstains_when_every_citation_is_elsewhere(self):
        result = _annotated(_cite(MARCATI, framework="GDPR", reference="Art. 6"))
        out = apply_unverified_policy(result, mode="strict", language="it")
        assert out["abstention_reason"] == "unverified_citations"
        assert out["answer"] == UNVERIFIED_ELSEWHERE_ABSTENTION_IT
        assert out["citations"] == [] and out["caveats"] == []
        english = apply_unverified_policy(json.loads(json.dumps(out)), mode="strict", language="en")
        assert english["answer"] == UNVERIFIED_ELSEWHERE_ABSTENTION_EN

    def test_act_names_and_paragraphs(self):
        assert act_name("32024R1689") == "Regolamento (UE) 2024/1689 (AI Act)"
        assert act_name("32020R0852", english=True) == "Regulation (EU) 2020/852 (Taxonomy)"
        assert act_name("32026R1744", english=True) == "Regulation (EU) 2026/1744"
        assert act_name("32023R2772") == "Regolamento delegato (UE) 2023/2772"
        assert act_name("32024R2956", english=True) == "Implementing Regulation (EU) 2024/2956"
        assert act_name("32013L0034") == "Direttiva 2013/34/UE"
        assert act_name("32013R0575") == "CELEX 32013R0575"
        assert act_name(None) is None
        assert parse_paragraph("Art. 50(2)") == "2"
        assert parse_paragraph("art. 50, par. 2") == "2"
        assert parse_paragraph("articolo 12-bis, comma 2") == "2"
        assert parse_paragraph("Art. 6(1)(f)") == "1"
        assert parse_paragraph("Art. 50") is None
        assert parse_paragraph("Recital 12") is None


# ─── Framework keys name their principal act ─────────────────────────

# The principal act of each framework key: its first basic act in TRACKED_ACTS.
PRINCIPAL_ACTS = {
    "CSRD": "32022L2464",
    "CSDDD": "32024L1760",
    "AI_ACT": "32024R1689",
    "DORA": "32022R2554",
    "NIS2": "32022L2555",
    "TAXONOMY": "32020R0852",
    "GDPR": "32016R0679",
    "CRA": "32024R2847",
}
OMNIBUS_1 = (
    "Articolo 1\nModifiche del regolamento (UE) 2024/1689\nIl regolamento (UE) 2024/1689 è "
    "così modificato: l'articolo 4 è sostituito dal seguente testo."
)


def _omnibus_chunk():
    return _chunk(
        OMNIBUS_1,
        chunk_id="pt-omnibus-1",
        article="Art. 1",
        celex="32026R1744",
        source_celex="32026R1744",
        consolidated_as_of=None,
    )


class TestPrincipalActs:
    """B3.8: a framework key names its principal act, every other act its CELEX."""

    def test_every_framework_has_its_principal_act(self):
        from src.crawler.eurlex.client import FRAMEWORK_ORDER, TRACKED_ACTS

        assert {fw: principal_celex(fw) for fw in FRAMEWORK_ORDER} == PRINCIPAL_ACTS
        for fw, celex in PRINCIPAL_ACTS.items():
            act = next(a for a in TRACKED_ACTS if a.celex == celex)
            assert act.framework == fw and act.kind == "basic"
        assert principal_celex("AI Act") == "32024R1689"
        assert principal_celex("32024R1689") is None  # a CELEX is no framework key
        assert principal_celex("ESRS") is None  # Delegated Regulation 2023/2772 itself
        assert principal_celex("Some other act") is None

    def test_a_framework_key_does_not_cite_the_article_of_another_act(self):
        # "[AI_ACT, Art. 1]" with the Omnibus wording: not an article of the AI Act.
        quote = "Il regolamento (UE) 2024/1689 è così modificato"
        out = verify_citation(_cite(quote, reference="Art. 1"), [_omnibus_chunk()])
        assert out.verified and out.level == "framework" and out.celex == "32026R1744"
        cit = _annotated(_cite(quote, reference="Art. 1"), [_omnibus_chunk()])["citations"][0]
        assert cit["verified"] is False
        assert (cit["found_in"], cit["found_celex"], cit["found_article"]) == (
            "act",
            "32026R1744",
            "Art. 1",
        )
        # Cited by its CELEX, as the prompt labels it, it is verified.
        by_celex = _annotated(
            _cite(quote, framework="32026R1744", reference="Art. 1"), [_omnibus_chunk()]
        )["citations"][0]
        assert by_celex["verified"] is True and by_celex["level"] == "article"

    def test_the_principal_act_its_consolidated_text_and_its_quoted_articles_match(self):
        consolidated = _chunk(ART_50_IT, celex="02024R1689-20260727")
        out = verify_citation(_cite(MARCATI), [consolidated])
        assert out.verified and out.level == "article"
        # Case B of quoted_articles.py: Art. 4 of the AI Act as the Omnibus quotes it.
        quoted = _chunk(
            "Articolo 1\nI fornitori e i deployer adottano misure per l'alfabetizzazione in "
            "materia di IA.",
            article="Art. 1",
            celex="32026R1744",
            citation_celex="32024R1689",
            citation_article="Art. 4",
        )
        quote = "I fornitori e i deployer adottano misure per l'alfabetizzazione"
        out = verify_citation(_cite(quote, reference="Art. 4"), [quoted])
        assert out.verified and out.level == "article" and out.amending_celex == "32026R1744"
        # A chunk without a CELEX cannot be told apart and still matches.
        bare = {"framework": "AI_ACT", "article": "Art. 50", "text": ART_50_IT}
        assert verify_citation(_cite(MARCATI), [bare]).level == "article"


# ─── Policy ──────────────────────────────────────────────────────────


def _unverified_answer(**extra):
    answer = {
        "answer": "Risposta del modello.",
        "citations": [{**_cite("frase inventata"), "verified": False}],
        "verified_citations": 0,
        "citations_total": 1,
        "confidence_score": 0.9,
        "requires_expert_review": False,
        "related_frameworks": ["GDPR"],
        "caveats": ["Nota del modello."],
    }
    answer.update(extra)
    return answer


class TestFlagPolicy:
    def test_flags_caps_and_adds_the_italian_caveat(self):
        out = apply_unverified_policy(_unverified_answer(), mode="flag")
        assert out["requires_expert_review"] is True
        assert out["confidence_score"] == 0.6
        assert out["caveats"] == ["Nota del modello.", UNVERIFIED_CAVEAT_IT]
        assert out["answer"] == "Risposta del modello."
        assert "abstention_reason" not in out
        assert UNVERIFIED_CAVEAT_IT == (
            "Nessuno dei passaggi citati è stato ritrovato testualmente nei testi del corpus: "
            "verifica le fonti prima di usarla."
        )

    def test_english_request_gets_the_english_twin(self):
        out = apply_unverified_policy(_unverified_answer(), mode="flag", language="en")
        assert out["caveats"] == ["Nota del modello.", UNVERIFIED_CAVEAT_EN]

    def test_idempotent_and_language_switch(self):
        out = apply_unverified_policy(_unverified_answer(), mode="flag", language="it")
        out = apply_unverified_policy(out, mode="flag", language="it")
        assert out["caveats"].count(UNVERIFIED_CAVEAT_IT) == 1
        out = apply_unverified_policy(out, mode="flag", language="en")
        assert out["caveats"] == ["Nota del modello.", UNVERIFIED_CAVEAT_EN]

    def test_lower_confidence_is_kept_and_none_is_not_invented(self):
        assert (
            apply_unverified_policy(_unverified_answer(confidence_score=0.4))["confidence_score"]
            == 0.4
        )
        no_score = _unverified_answer()
        del no_score["confidence_score"]
        assert "confidence_score" not in apply_unverified_policy(no_score)
        assert (
            apply_unverified_policy(_unverified_answer(confidence_score="alta"))["confidence_score"]
            == 0.6
        )

    def test_caveats_that_are_not_a_list(self):
        assert apply_unverified_policy(_unverified_answer(caveats="Una nota."))["caveats"] == [
            "Una nota.",
            UNVERIFIED_CAVEAT_IT,
        ]
        assert apply_unverified_policy(_unverified_answer(caveats=None))["caveats"] == [
            UNVERIFIED_CAVEAT_IT
        ]

    def test_one_verified_citation_is_enough(self):
        answer = _unverified_answer(
            citations=[{"verified": True}, {"verified": False}],
            verified_citations=1,
            citations_total=2,
        )
        out = apply_unverified_policy(json.loads(json.dumps(answer)), mode="strict")
        assert out == answer

    def test_an_answer_without_citations_is_flagged(self):
        # It passed silently: nothing in it could be verified.
        answer = {
            "answer": "Nessuna citazione.",
            "citations": [],
            "confidence_score": 0.8,
            "caveats": ["Nota del modello."],
        }
        out = apply_unverified_policy(dict(answer))
        assert out["requires_expert_review"] is True
        assert out["confidence_score"] == 0.8  # nothing contradicted it: no cap
        assert out["caveats"] == ["Nota del modello.", NO_CITATIONS_CAVEAT_IT]
        assert (out["verified_citations"], out["citations_total"]) == (0, 0)
        assert "abstention_reason" not in out
        assert NO_CITATIONS_CAVEAT_IT == (
            "La risposta non cita nessun passaggio dei testi del corpus: verifica le fonti prima "
            "di usarla."
        )
        english = apply_unverified_policy(json.loads(json.dumps(out)), language="en")
        assert english["caveats"] == ["Nota del modello.", NO_CITATIONS_CAVEAT_EN]
        assert apply_unverified_policy(json.loads(json.dumps(english)), language="en") == english
        # No citations key at all is no citation either; strict does not abstain.
        strict = apply_unverified_policy({"answer": "x", "confidence_score": 0.8}, mode="strict")
        assert strict["caveats"] == [NO_CITATIONS_CAVEAT_IT]
        assert strict["requires_expert_review"] is True and "abstention_reason" not in strict
        assert policy_requires_review(out) is True and unverified_policy_applies(out) is False

    def test_an_abstention_without_citations_is_left_alone(self):
        abstention = {
            "answer": "Non posso rispondere con una fonte.",
            "citations": [],
            "requires_expert_review": True,
            "abstention_reason": "no_sources",
        }
        out = apply_unverified_policy(dict(abstention))
        assert out == {**abstention, "verified_citations": 0, "citations_total": 0}
        assert policy_requires_review(out) is False

    def test_abstention_is_left_alone(self):
        answer = _unverified_answer(abstention_reason="snc_low_trust")
        out = apply_unverified_policy(dict(answer), mode="strict")
        assert out == answer

    def test_errors_are_left_alone(self):
        error = {"error": "LLM timed out", "error_code": "llm_timeout", "citations": [{}]}
        assert apply_unverified_policy(dict(error)) == error
        assert apply_unverified_policy("not a dict") == "not a dict"

    def test_answer_without_counters_is_counted_from_its_flags(self):
        # e.g. an answer cached before the verifier existed: nothing verified it.
        legacy = {"answer": "x", "citations": [{"framework": "GDPR"}], "confidence_score": 0.9}
        out = apply_unverified_policy(legacy)
        assert (out["verified_citations"], out["citations_total"]) == (0, 1)
        assert out["requires_expert_review"] is True


class TestStrictPolicy:
    def test_becomes_an_abstention(self):
        out = apply_unverified_policy(_unverified_answer(), mode="strict")
        assert out["abstention_reason"] == UNVERIFIED_ABSTENTION_REASON == "unverified_citations"
        assert out["answer"] == UNVERIFIED_ABSTENTION_IT
        assert out["citations"] == [] and out["caveats"] == []
        assert out["requires_expert_review"] is True
        assert out["confidence_score"] == 0.6
        # The counters keep what was rejected; related frameworks stay as pointers.
        assert (out["verified_citations"], out["citations_total"]) == (0, 1)
        assert out["related_frameworks"] == ["GDPR"]

    def test_english_and_idempotent(self):
        out = apply_unverified_policy(_unverified_answer(), mode="strict", language="EN")
        assert out["answer"] == UNVERIFIED_ABSTENTION_EN
        again = apply_unverified_policy(json.loads(json.dumps(out)), mode="strict", language="en")
        assert again == out
        italian = apply_unverified_policy(json.loads(json.dumps(out)), mode="strict", language="it")
        assert italian["answer"] == UNVERIFIED_ABSTENTION_IT

    def test_flagged_answer_cached_under_flag_becomes_an_abstention(self):
        flagged = apply_unverified_policy(_unverified_answer(), mode="flag")
        out = apply_unverified_policy(json.loads(json.dumps(flagged)), mode="strict")
        assert out["abstention_reason"] == "unverified_citations"
        assert out["caveats"] == []


class TestPolicyHelpers:
    def test_unverified_policy_applies(self):
        assert unverified_policy_applies(_unverified_answer()) is True
        assert unverified_policy_applies(_unverified_answer(verified_citations=1)) is False
        assert unverified_policy_applies(_unverified_answer(citations_total=0)) is False
        assert unverified_policy_applies(_unverified_answer(abstention_reason="x")) is False
        assert unverified_policy_applies(_unverified_answer(error="boom")) is False
        assert unverified_policy_applies(None) is False

    def test_counters(self):
        assert count_verified([{"verified": True}, {"verified": False}, "x"]) == (1, 3)
        assert count_verified(None) == (0, 0)
        assert citation_counters({"verified_citations": 2, "citations_total": 5}) == (2, 5)
        # Booleans are not counters: fall back to the flags.
        assert citation_counters(
            {"verified_citations": True, "citations_total": True, "citations": [{"verified": True}]}
        ) == (1, 1)

    @pytest.mark.parametrize(
        "settings, mode",
        [
            (SimpleNamespace(citation_verification="strict"), "strict"),
            (SimpleNamespace(citation_verification="flag"), "flag"),
            (SimpleNamespace(citation_verification="lenient"), "flag"),
            (SimpleNamespace(), "flag"),
            (MagicMock(), "flag"),
        ],
    )
    def test_policy_mode(self, settings, mode):
        assert policy_mode(settings) == mode


# ─── Paragraph and point numbers, on real texts ──────────────────────
#
# The chunk texts below are those of the Q&A corpus: EURLexHTMLChunker on the
# CELLAR texts (AI Act consolidated at 27 July 2026, in Italian and English;
# CSRD consolidated at 18 March 2026, in English), with the fields the chunker
# gives the parts of a unit it splits. The chunker repeats the heading of the
# unit at the top of each part (for an annex, on one line), and keeps the marks
# of the consolidated text; the rest of each part is one piece of the text.

# 02024R1689-20260727.IT.30: part 1, chunker field paragraph '1-2'.
AI_ACT_6_IT_PART_1 = "\n".join(
    [
        "Articolo 6",
        "Regole di classificazione per i sistemi di IA ad alto rischio",
        "1. A prescindere dal fatto che sia immesso sul mercato o messo in servizio "
        "indipendentemente dai prodotti di cui alle lettere a) e b), un sistema di IA è "
        "considerato ad alto rischio se sono soddisfatte entrambe le condizioni seguenti:",
        "a) il sistema di IA è destinato a essere utilizzato come componente di sicurezza di "
        "un prodotto, o il sistema di IA è esso stesso un prodotto, disciplinato dalla "
        "normativa di armonizzazione dell'Unione elencata nell'allegato I;",
        "b) il prodotto, il cui componente di sicurezza a norma della lettera a) è il "
        "sistema di IA, o il sistema di IA stesso in quanto prodotto, è soggetto a una "
        "valutazione della conformità da parte di terzi ai fini dell'immissione sul mercato "
        "o della messa in servizio di tale prodotto ai sensi della normativa di "
        "armonizzazione dell'Unione elencata nell'allegato I.",
        "▼M1",
        "1 bis.",
        "Ai fini del presente regolamento, compreso il paragrafo 1 del presente articolo, i "
        "sistemi di IA utilizzati esclusivamente per aspetti non legati alla sicurezza come "
        "assistenza agli utenti, ottimizzazione delle prestazioni, efficienza dei servizi, "
        "automazione o praticità o controllo della qualità non sono considerati componenti "
        "di sicurezza.",
        "1 ter.",
        "In deroga al paragrafo 1 bis, i sistemi di IA il cui guasto o malfunzionamento "
        "metterebbe a rischio la salute e la sicurezza sono considerati componenti di "
        "sicurezza.",
        "1 quater.",
        "Un prodotto che deve essere sottoposto a una valutazione della conformità da parte "
        "di terzi esclusivamente a causa di rischi diversi da quelli per la salute e la "
        "sicurezza, in particolare i rischi relativi alla distribuzione dello spettro radio "
        "o alle interferenze elettromagnetiche che non incidono sulla salute e sulla "
        "sicurezza, non è considerato conforme alla condizione di cui al paragrafo 1, "
        "lettera b).",
        "▼B",
        "2. Oltre ai sistemi di IA ad alto rischio di cui al paragrafo 1, sono considerati "
        "ad alto rischio anche i sistemi di IA di cui all'allegato III.",
    ]
)

# 02024R1689-20260727.EN.23: part 4, chunker field paragraph '1'.
AI_ACT_5_EN_PART_4 = "\n".join(
    [
        "Article 5",
        "Prohibited AI practices",
        "(a) the placing on the market or putting into service of an AI system that "
        "generates or manipulates the material or performance referred to in paragraph 1, "
        "first subparagraph, point (ba) or (bb) is only prohibited where:",
        "(i) that generation or manipulation is the intended purpose of the AI system; or",
        "(ii) the system’s design, training, architecture, capabilities or user-facing "
        "functionalities make that generation or manipulation a reasonably foreseeable and "
        "reproducible outcome, without requiring significant technical modification, and the "
        "system does not have reasonable and adequate technical safety measures and other "
        "safeguards to reliably prevent that generation or manipulation, taking into account "
        "reasonably foreseeable misuse, and to correct observed or reported misuse;",
        "(b) the use of an AI system that generates or manipulates the material or "
        "performance referred to in paragraph 1, first subparagraph, points (ba) and (bb) is "
        "only prohibited where the deployer uses the system for the purpose of generating or "
        "manipulating such material or performance.",
        "1b.",
        "For the purposes of paragraph 1, first subparagraph, point (ba), an AI system that "
        "manipulates material in a way that does not increase the exposure of any depicted "
        "intimate parts or alter the nature of any depicted sexually explicit activities "
        "shall not constitute manipulation.",
        "▼B",
    ]
)

# 02024R1689-20260727.EN.275: part 2, chunker field paragraph '4-5'.
ANNEX_III_EN_PART_2 = "\n".join(
    [
        "Annex III - High-risk AI systems referred to in Article 6(2)",
        "4. Employment, workers’ management and access to self-employment:",
        "(a) AI systems intended to be used for the recruitment or selection of natural "
        "persons, in particular to place targeted job advertisements, to analyse and filter "
        "job applications, and to evaluate candidates;",
        "(b) AI systems intended to be used to make decisions affecting terms of "
        "work-related relationships, the promotion or termination of work-related "
        "contractual relationships, to allocate tasks based on individual behaviour or "
        "personal traits or characteristics or to monitor and evaluate the performance and "
        "behaviour of persons in such relationships.",
        "5. Access to and enjoyment of essential private services and essential public "
        "services and benefits:",
        "(a) AI systems intended to be used by public authorities or on behalf of public "
        "authorities to evaluate the eligibility of natural persons for essential public "
        "assistance benefits and services, including healthcare services, as well as to "
        "grant, reduce, revoke, or reclaim such benefits and services;",
        "(b) AI systems intended to be used to evaluate the creditworthiness of natural "
        "persons or establish their credit score, with the exception of AI systems used for "
        "the purpose of detecting financial fraud;",
        "(c) AI systems intended to be used for risk assessment and pricing in relation to "
        "natural persons in the case of life and health insurance;",
        "(d) AI systems intended to evaluate and classify emergency calls by natural persons "
        "or to be used to dispatch, or to establish priority in the dispatching of, "
        "emergency first response services, including by police, firefighters and medical "
        "aid, as well as of emergency healthcare patient triage systems.",
    ]
)

# 02024R1689-20260727.IT.7: part 2, chunker field paragraph None.
AI_ACT_3_IT_PART_2 = "\n".join(
    [
        "Articolo 3",
        "Definizioni",
        "«operatore»: un fornitore, un fabbricante del prodotto, un deployer, un "
        "rappresentante autorizzato, un importatore o un distributore;",
        "9)",
        "«immissione sul mercato»: la prima messa a disposizione di un sistema di IA o di un "
        "modello di IA per finalità generali sul mercato dell'Unione;",
        "10)",
        "«messa a disposizione sul mercato»: la fornitura di un sistema di IA o di un "
        "modello di IA per finalità generali per la distribuzione o l'uso sul mercato "
        "dell'Unione nel corso di un'attività commerciale, a titolo oneroso o gratuito;",
        "11)",
        "«messa in servizio»: la fornitura di un sistema di IA direttamente al deployer per "
        "il primo uso o per uso proprio nell'Unione per la finalità prevista;",
        "12)",
        "«finalità prevista»: l'uso di un sistema di IA previsto dal fornitore, compresi il "
        "contesto e le condizioni d'uso specifici, come dettagliati nelle informazioni "
        "comunicate dal fornitore nelle istruzioni per l'uso, nel materiale promozionale o "
        "di vendita e nelle dichiarazioni, nonché nella documentazione tecnica;",
        "13)",
        "«uso improprio ragionevolmente prevedibile»: l'uso di un sistema di IA in un modo "
        "non conforme alla sua finalità prevista, ma che può derivare da un comportamento "
        "umano o da un'interazione con altri sistemi, ivi compresi altri sistemi di IA, "
        "ragionevolmente prevedibile;",
        "▼M1",
        "14)",
        "«componente di sicurezza»: un componente di un prodotto o di un sistema di IA che "
        "svolge una funzione di sicurezza per tale prodotto o sistema di IA o il cui guasto "
        "o malfunzionamento mette in pericolo la salute e la sicurezza di persone o beni; ai "
        "fini della presente definizione, un componente svolge una funzione di sicurezza se "
        "la sua finalità prevista è prevenire o attenuare i rischi per la salute e la "
        "sicurezza di persone o beni;",
        "▼M1",
        "14 bis)",
        "«microimprese, piccole e medie imprese» o «PMI»: microimprese, piccole o medie "
        "imprese quali definite all'articolo 2 dell'allegato della raccomandazione "
        "2003/361/CE;",
        "14 ter)",
    ]
)

# 02022L2464-20260318.EN.4: part 4, chunker field paragraph '1'.
CSRD_1_EN_PART_4 = "\n".join(
    [
        "Article 1",
        "Amendments to Directive 2013/34/EU",
        "1. Large undertakings, and small and medium-sized undertakings, except micro "
        "undertakings, which are public-interest entities as defined in point (a) of point "
        "(1) of Article 2 shall include in the management report information necessary to "
        "understand the undertaking’s impacts on sustainability matters, and information "
        "necessary to understand how sustainability matters affect the undertaking’s "
        "development, performance and position.",
        "The information referred to in the first subparagraph shall be clearly identifiable "
        "within the management report, through a dedicated section of the management report.",
    ]
)
# Art. 6 of Directive 2013/34/EU as CELLAR gives it (Italian, consolidated text
# of 18 March 2026), paragraphs 3 to 5: the number of paragraph 4 stands alone on
# its line, without the full stop ("4" in the official text, "4." in English).
ART_6_2013_34_IT = "\n".join(
    [
        "Articolo 6",
        "Principi generali di bilancio",
        "3. Gli Stati membri possono esentare le imprese dagli obblighi di cui al paragrafo "
        "1, lettera h).",
        "4",
        "Gli Stati membri possono limitare l'ambito di applicazione del paragrafo 1, lettera "
        "j), alla presentazione e all\N{RIGHT SINGLE QUOTATION MARK}informativa.",
        "5. Oltre agli importi rilevati in conformità del paragrafo 1, lettera c), punto ii), "
        "gli Stati membri possono autorizzare o prescrivere che si tenga conto di tutte le "
        "passività prevedibili e delle potenziali perdite che hanno origine nel corso "
        "dell'esercizio in questione o nel corso di un esercizio precedente, anche se tali "
        "passività o perdite sono note solo tra la data di chiusura del bilancio e la data di "
        "formazione del bilancio stesso.",
    ]
)

# Art. 1-bis of D.Lgs. 152/1997 as the Normattiva API serves it (text in force on
# 7 December 2026), one block a line and without the marks of amended wording
# ("((" and "))"), as the reader of scripts/verify_site_sources.py lays it out:
# comma 1 and the start of comma 2. The wording an amending act inserted at the
# start of comma 1 is a block of its own, so the number "1." stands alone on its line.
ART_1_BIS_152_1997 = "\n".join(
    [
        "Art. 1-bis",
        "1.",
        "Il datore di lavoro o il committente pubblico e privato e le piattaforme digitali "
        "come definite dall'articolo 3, comma 1, lettera a), del decreto legislativo di "
        "attuazione dell'articolo 11 della legge 13 giugno 2025, n. 91, sono tenuti",
        "a informare il lavoratore dell'utilizzo di sistemi decisionali o di monitoraggio "
        "integralmente automatizzati deputati a fornire indicazioni rilevanti ai fini della "
        "assunzione o del conferimento dell'incarico, della gestione o della cessazione del "
        "rapporto di lavoro, dell'assegnazione di compiti o mansioni nonchè indicazioni "
        "incidenti sulla sorveglianza, la valutazione, le prestazioni e l'adempimento delle "
        "obbligazioni contrattuali dei lavoratori. Resta fermo quanto disposto dall'articolo 4 "
        "della legge 20 maggio 1970, n. 300",
        ", e l'adempimento degli obblighi informativi previsti dall'articolo 8 del decreto "
        "legislativo di attuazione dell'articolo 11 della legge 13 giugno 2025, n. 91, per le "
        "piattaforme digitali",
        ".",
        "2. Ai fini dell'adempimento degli obblighi di cui al comma 1, il datore di lavoro o il "
        "committente è tenuto a fornire al lavoratore, unitamente alle informazioni di cui "
        "all' articolo 1, prima dell'inizio dell'attività lavorativa, le seguenti ulteriori "
        "informazioni:",
    ]
)


# Article 29 sexies of Directive 2013/34/EU (text in force on 30 January 2027) and
# the same lines as Article 2 of Directive (EU) 2026/470 inserts them.
ART_29_SEXIES_IT = "\n".join(
    [
        "Articolo 29 sexies",
        "Portale digitale per la rendicontazione di sostenibilità",
        "La Commissione predispone un apposito portale mediante il quale le imprese possono "
        "accedere a informazioni, orientamenti e sostegno, compresi i pertinenti modelli, per "
        "quanto riguarda il quadro vincolante e il quadro volontario in materia di "
        "rendicontazione di sostenibilità di cui alla presente direttiva. Detto portale è "
        "interconnesso con le misure di sostegno online fornite dagli Stati membri, ove "
        "disponibili, al fine di tenere conto dei contesti nazionali.",
    ]
)

# The start of Annex I of Directive 2013/34/EU (text in force on 30 January 2027):
# the first of the two chunks the chunker cuts it in, neither with a part. The
# chunker puts the heading on one line.
ANNEX_I_2013_34_IT_START = "\n".join(
    [
        "Annex I - TIPOLOGIE DI IMPRESE DI CUI ALL'ARTICOLO 1, PARAGRAFO 1, LETTERA A)",
        "— Belgio:",
        "la société anonyme/de naamloze vennootschap, la société en commandite par actions/de "
        "commanditaire vennootschap op aandelen, la société privée à responsabilité limitée/de "
        "besloten vennootschap met beperkte aansprakelijkheid, la société coopérative à "
        "responsabilité limitée/de coöperatieve vennootschap met beperkte aansprakelijkheid;",
    ]
)

# Article 48a of Directive 2013/34/EU (text in force on 18 March 2026), up to the
# start of paragraph 2: the points of paragraph 1 numbered with a bracket.
ART_48A_EN = "\n".join(
    [
        "Article 48a",
        "Definitions relating to reporting on income tax information",
        "1. For the purposes of this Chapter, the following definitions apply:",
        "(1) \N{LEFT SINGLE QUOTATION MARK}ultimate parent undertaking\N{RIGHT SINGLE QUOTATION MARK} means an undertaking which draws up the "
        "consolidated financial statements of the largest body of undertakings;",
        "(2) \N{LEFT SINGLE QUOTATION MARK}consolidated financial statements\N{RIGHT SINGLE QUOTATION MARK} means the financial statements prepared "
        "by a parent undertaking of a group, in which the assets, liabilities, equity, "
        "income and expenses are presented as those of a single economic entity;",
        "(3) \N{LEFT SINGLE QUOTATION MARK}tax jurisdiction\N{RIGHT SINGLE QUOTATION MARK} means a State or non-State jurisdiction which has fiscal "
        "autonomy in respect of corporate income tax;",
        "(4) \N{LEFT SINGLE QUOTATION MARK}standalone undertaking\N{RIGHT SINGLE QUOTATION MARK} means an undertaking which is not part of a group "
        "as defined in Article 2, point (11).",
        "2. For the purposes of Article 48b of this Directive, \N{LEFT SINGLE QUOTATION MARK}revenue\N{RIGHT SINGLE QUOTATION MARK} has the same "
        "meaning as:",
    ]
)


# The start of Article 41 of Directive 2013/34/EU (text in force on 30 January
# 2027): definitions numbered with the full stop after "si intende per:".
ART_41_IT_START = "\n".join(
    [
        "Articolo 41",
        "Definizioni relative alle relazioni sui pagamenti a favore dei governi",
        "Ai fini del presente capo si intende per:",
        "1. «impresa attiva nell'industria estrattiva»: impresa la cui attività comporta "
        "la ricerca, la prospezione, la scoperta, la coltivazione e l'estrazione da "
        "giacimenti di minerali, petrolio, gas naturale o altri materiali nell'ambito "
        "delle attività economiche di cui alla sezione B - divisioni 05-08, dell'allegato "
        "I del regolamento (CE) n. 1893/2006 del Parlamento europeo e del Consiglio, del "
        "20 dicembre 2006, che definisce la classificazione statistica delle attività "
        "economiche NACE Revisione 2 (33);",
        "2. «impresa che utilizza aree forestali primarie»: impresa che svolge attività "
        "di cui alla sezione A - divisione 02, gruppo 02.2, dell'allegato I del "
        "regolamento (CE) n. 1893/2006, in foreste primarie;",
        "3. «governo»: qualsiasi autorità nazionale, regionale o locale di uno Stato "
        "membro o di un paese terzo. Comprende ministeri, organismi governativi o imprese "
        "figlie dalla suddetta autorità secondo le modalità di cui all'articolo 22, "
        "paragrafi da 1 a 6, della presente direttiva;",
    ]
)


# The start of the third chunk of Annex III of Directive 2013/34/EU (text in
# force on 30 January 2027): the last item of section B and the items of
# section C, numbered from 1 again. The chunker puts the heading on one line.
ANNEX_III_2013_34_IT_PART_3 = "\n".join(
    [
        "Annex III - STRUTTURA ORIZZONTALE DELLO STATO PATRIMONIALE DI CUI ALL'ARTICOLO 10",
        "3. Altri fondi.",
        "C. Debiti",
        "(Per ciascuna delle voci seguenti e per l'insieme di tali voci, si specifica "
        "separatamente l'importo dei debiti con durata residua fino ad un anno e "
        "l'importo dei debiti con durata residua superiore ad un anno)",
        "1. Prestiti obbligazionari specificando separatamente quelli convertibili.",
        "2. Debiti verso enti creditizi.",
        "3. Acconti ricevuti per ordinazioni, a meno che non siano dedotti distintamente "
        "dalle rimanenze.",
        "4. Debiti per acquisti e servizi.",
    ]
)


# A chunk of the consolidated CSRD (text in force on 18 March 2026) that the
# chunker labels "Art. 25 quinquies", an article the CSRD quotes in the act it
# amends: the numbered line and the quoted heading are that act's.
CSRD_25_QUINQUIES_IT_PART_3 = "\n".join(
    [
        "Articolo 25 quinquies",
        "Irregolarità",
        "b) contribuiscano a un livello elevato di credibilità e di qualità della "
        "rendicontazione annuale o consolidata di sostenibilità; e",
        "c) siano nell'interesse generale dell'Unione.»;",
        "16)",
        "è inserito l'articolo seguente:",
        "«Articolo 27 bis",
        "Attestazione della conformità della rendicontazione consolidata di sostenibilità",
    ]
)


# Article 37 of Directive 2013/34/EU in Italian (text in force on 18 March
# 2026): one paragraph, and a list of points "1)" to "7)".
ART_37_2013_34_IT = "\n".join(
    [
        "Articolo 37",
        "Esenzioni a favore delle imprese figlie",
        "In deroga alle disposizioni delle direttive 2009/101/CE e 2012/30/UE, gli Stati "
        "membri non sono obbligati ad applicare alle imprese figlie soggette alla loro "
        "legislazione nazionale le disposizioni della presente direttiva concernenti il "
        "contenuto, la revisione legale e la pubblicità dei bilanci d\N{RIGHT SINGLE QUOTATION MARK}esercizio e la "
        "relazione sulla gestione, se sono soddisfatte le seguenti condizioni:",
        "1)",
        "l'impresa madre è soggetta alla legislazione di uno Stato membro;",
        "2)",
        "tutti gli azionisti o i soci dell'impresa figlia si sono dichiarati d'accordo "
        "sull'esenzione di cui sopra per ciascun esercizio finanziario in cui essa si "
        "applica;",
        "3)",
        "l'impresa madre si è dichiarata garante degli impegni assunti dall'impresa figlia;",
        "4)",
        "le dichiarazioni di cui ai punti 2 e 3 del presente articolo sono oggetto di una "
        "pubblicità da parte dell'impresa figlia secondo le modalità previste dalla "
        "legislazione dello Stato membro conformemente al capo 2 della direttiva "
        "2009/101/CE;",
        "5)",
        "l'impresa figlia è inclusa nel bilancio consolidato redatto dall'impresa madre "
        "conformemente alla presente direttiva;",
        "6)",
        "l'esenzione è menzionata nella nota integrativa consolidata redatta dall'impresa madre; e",
        "7)",
        "il bilancio consolidato di cui al punto 5 del presente articolo, la relazione "
        "sulla gestione consolidata e la relazione di revisione sono oggetto di "
        "pubblicità da parte dell'impresa figlia secondo le modalità previste dalla "
        "legislazione dello Stato membro conformemente al capo 2 della direttiva "
        "2009/101/CE.",
    ]
)


# Article 26 of Regulation (EU) No 910/2014 (eIDAS) in Italian (text in force
# on 18 October 2024): a list after "requisiti:", then paragraph "2.".
ART_26_EIDAS_IT = "\n".join(
    [
        "Articolo 26",
        "Requisiti di una firma elettronica avanzata",
        "Una firma elettronica avanzata soddisfa i seguenti requisiti:",
        "a) è connessa unicamente al firmatario;",
        "b) è idonea a identificare il firmatario;",
        "c) è creata mediante dati per la creazione di una firma elettronica che il "
        "firmatario può, con un elevato livello di sicurezza, utilizzare sotto il proprio "
        "esclusivo controllo; e",
        "d) è collegata ai dati sottoscritti in modo da consentire l\N{RIGHT SINGLE QUOTATION MARK}identificazione di "
        "ogni successiva modifica di tali dati.",
        "2. Entro il 21 maggio 2026 la Commissione valuta la necessità di adottare atti "
        "di esecuzione per stabilire un elenco di norme di riferimento e, se necessario, "
        "stabilire specifiche e procedure applicabili alle firme elettroniche avanzate. "
        "Sulla base di tale valutazione, la Commissione può adottare tali atti di "
        "esecuzione. Si presume che i requisiti delle firme elettroniche avanzate siano "
        "stati rispettati ove una firma elettronica avanzata sia conforme a tali norme, "
        "specifiche e procedure. Tali atti di esecuzione sono adottati secondo la "
        "procedura d\N{RIGHT SINGLE QUOTATION MARK}esame di cui all\N{RIGHT SINGLE QUOTATION MARK}articolo 48, paragrafo 2.",
    ]
)


# The start of Article 3 of Delegated Regulation (EU) 2024/1774 in Italian (25
# June 2024): one paragraph; "(1)" and "(2)" are points of point ii) of letter d).
ART_3_2024_1774_IT_START = "\n".join(
    [
        "Articolo 3",
        "Gestione dei rischi informatici",
        "Le entità finanziarie elaborano, documentano e attuano politiche e procedure per "
        "la gestione dei rischi informatici contenenti tutti gli elementi seguenti:",
        "a) l\N{RIGHT SINGLE QUOTATION MARK}indicazione dell\N{RIGHT SINGLE QUOTATION MARK}approvazione del livello di tolleranza per i rischi "
        "informatici stabilito in conformità dell\N{RIGHT SINGLE QUOTATION MARK}articolo 6, paragrafo 8, lettera b), "
        "del regolamento (UE) 2022/2554;",
        "b) una procedura e una metodologia per condurre la valutazione dei rischi "
        "informatici, che identifichino:",
        "i) le vulnerabilità e le minacce che interessano o potrebbero interessare le "
        "funzioni commerciali supportate, i sistemi di TIC e le risorse TIC che "
        "supportano tali funzioni;",
        "ii) gli indicatori quantitativi o qualitativi per misurare l\N{RIGHT SINGLE QUOTATION MARK}impatto e la "
        "probabilità delle vulnerabilità e delle minacce di cui al punto i);",
        "c) la procedura per identificare, attuare e documentare le misure di trattamento "
        "dei rischi informatici per i rischi identificati e valutati, compresa la "
        "determinazione delle misure di trattamento dei rischi informatici necessarie per "
        "far rientrare il rischio informatico nel livello di tolleranza per i rischi di "
        "cui alla lettera a);",
        "d) per i rischi informatici residui ancora presenti dopo l\N{RIGHT SINGLE QUOTATION MARK}attuazione delle "
        "misure di trattamento dei rischi informatici di cui alla lettera c):",
        "i) disposizioni relative all\N{RIGHT SINGLE QUOTATION MARK}identificazione di tali rischi informatici residui;",
        "ii) l\N{RIGHT SINGLE QUOTATION MARK}assegnazione di ruoli e responsabilità per quanto riguarda:",
        "(1) l\N{RIGHT SINGLE QUOTATION MARK}accettazione dei rischi informatici residui che superano il livello di "
        "tolleranza per i rischi dell\N{RIGHT SINGLE QUOTATION MARK}entità finanziaria di cui alla lettera a);",
        "(2) il processo di riesame di cui al punto iv) della presente lettera d);",
    ]
)


# The second part of Article 24 of Delegated Regulation (EU) 2024/1774 in
# Italian (25 June 2024), as the chunker gives it: points of letter b) of
# paragraph 1, and "1)", "2)" under its point vi).
ART_24_2024_1774_IT_PART_2 = "\n".join(
    [
        "Articolo 24",
        "Componenti della politica di continuità operativa delle TIC",
        "iii) l\N{RIGHT SINGLE QUOTATION MARK}elaborazione di piani di continuità operativa TIC per gravi perturbazioni "
        "dell\N{RIGHT SINGLE QUOTATION MARK}attività all\N{RIGHT SINGLE QUOTATION MARK}interno di tali piani, e la definizione delle priorità delle "
        "azioni di continuità operativa delle TIC utilizzando un approccio basato sul "
        "rischio;",
        "iv) l\N{RIGHT SINGLE QUOTATION MARK}elaborazione, il test e il riesame dei piani di risposta e ripristino "
        "relativi alle TIC, conformemente agli articoli 25 e 26 del presente regolamento;",
        "v) il riesame dell\N{RIGHT SINGLE QUOTATION MARK}efficacia degli accordi, dei piani, delle procedure e dei "
        "meccanismi di continuità operativa delle TIC attuati, conformemente all\N{RIGHT SINGLE QUOTATION MARK}articolo "
        "26 del presente regolamento;",
        "vi) l\N{RIGHT SINGLE QUOTATION MARK}allineamento della politica di continuità operativa delle TIC rispetto a:",
        "1)",
        "la politica di comunicazione di cui all\N{RIGHT SINGLE QUOTATION MARK}articolo 14, paragrafo 2, del "
        "regolamento (UE) 2022/2554;",
        "2)",
        "le azioni di comunicazione e gestione delle crisi di cui all\N{RIGHT SINGLE QUOTATION MARK}articolo 11, "
        "paragrafo 2, lettera e), del regolamento (UE) 2022/2554.",
    ]
)


def _part(text, article, part, paragraph, *, lang="IT", **overrides):
    """A part of a unit the chunker split, with the fields it gives it."""
    return _chunk(
        text,
        chunk_id=f"{article}-{lang}-{part}",
        article=article,
        part=part,
        paragraph=paragraph,
        lang=lang,
        **overrides,
    )


def _one(citation, chunk):
    return _annotated(citation, [chunk])["citations"][0]


class TestParagraphNumbers:
    """The paragraph (or point) a quote is in, read from the text: never from a guess."""

    def test_an_inserted_paragraph_alone_on_its_line(self):
        chunk = _part(AI_ACT_6_IT_PART_1, "Art. 6", "1", "1-2")
        quote = (
            "i sistemi di IA utilizzati esclusivamente per aspetti non legati alla sicurezza "
            "come assistenza agli utenti"
        )
        assert verify_citation(_cite(quote, reference="Art. 6"), [chunk]).paragraph == "1 bis"
        for reference in ("articolo 6, paragrafo 1 bis", "Art. 6(1a)", "art. 6, comma 1-bis"):
            cit = _one(_cite(quote, reference=reference), chunk)
            assert cit["verified"] is True and cit["paragraph"] == "1 bis", reference
        # Read as paragraph 1 before: the chunk's field says "1-2".
        cit = _one(_cite(quote, reference="Art. 6(1)"), chunk)
        assert cit["verified"] is False
        assert (cit["found_in"], cit["found_paragraph"]) == ("paragraph", "1 bis")
        assert cit["found_point"] is False
        guasto = "i sistemi di IA il cui guasto o malfunzionamento metterebbe a rischio la salute"
        assert verify_citation(_cite(guasto), [chunk]).paragraph == "1 ter"
        assert _one(_cite(guasto, reference="Art. 6(1b)"), chunk)["verified"] is True
        first = "è soggetto a una valutazione della conformità da parte di terzi"
        assert _one(_cite(first, reference="Art. 6(1)"), chunk)["paragraph"] == "1"

    def test_the_start_of_a_part_that_continues_an_article(self):
        # Part 4 of Art. 5 starts inside paragraph 1a (its point (b)); the chunker's
        # field says paragraph 1, as it does not read "1a." and "1b.".
        chunk = _part(AI_ACT_5_EN_PART_4, "Art. 5", "4", "1", lang="EN")
        lead = (
            "the use of an AI system that generates or manipulates the material or performance "
            "referred to in paragraph 1, first subparagraph, points (ba) and (bb) is only "
            "prohibited where the deployer uses the system"
        )
        out = verify_citation(_cite(lead, reference="Art. 5(1)"), [chunk])
        assert out.verified and out.level == "article"
        assert out.paragraph is None and out.numbering_problem == "lead"
        cit = _one(_cite(lead, reference="Art. 5(1)"), chunk)
        assert cit["verified"] is False and cit["found_elsewhere"] is False
        assert cit["paragraph_unchecked"] is True and cit["numbering_problem"] == "lead"
        assert _one(_cite(lead, reference="Art. 5(1a)"), chunk)["verified"] is False
        assert _one(_cite(lead, reference="Art. 5"), chunk)["verified"] is True
        # Paragraph 1b, opened in this part, is read.
        quote = (
            "an AI system that manipulates material in a way that does not increase the "
            "exposure of any depicted intimate parts"
        )
        cit = _one(_cite(quote, reference="Art. 5(1b)"), chunk)
        assert cit["verified"] is True and cit["paragraph"] == "1b"
        cit = _one(_cite(quote, reference="Art. 5(1)"), chunk)
        assert (cit["found_in"], cit["found_paragraph"]) == ("paragraph", "1b")

    def test_a_number_without_the_full_stop(self):
        chunk = _chunk(
            ART_6_2013_34_IT,
            chunk_id="acc-6",
            article="Art. 6",
            framework="CSRD",
            celex="32013L0034",
            source_celex="02013L0034-20260318",
        )
        quote = (
            "Gli Stati membri possono limitare l'ambito di applicazione del paragrafo 1, "
            "lettera j), alla presentazione"
        )
        out = verify_citation(_cite(quote, framework="32013L0034", reference="Art. 6(4)"), [chunk])
        assert out.verified and out.paragraph is None
        assert out.numbering_problem == "undotted 4"
        # Before, the quote was read in paragraph 3: "Art. 6(3)" verified, "Art. 6(4)" not.
        for reference in ("Art. 6(4)", "Art. 6(3)", "Art. 6(5)"):
            cit = _one(_cite(quote, framework="32013L0034", reference=reference), chunk)
            assert cit["verified"] is False and cit["paragraph_unchecked"] is True, reference
            assert cit["numbering_problem"] == "undotted 4"

    def test_the_points_of_an_annex(self):
        chunk = _part(ANNEX_III_EN_PART_2, "Annex III", "2", "4-5", lang="EN")
        quote = "AI systems intended to be used for the recruitment or selection of natural persons"
        cit = _one(_cite(quote, reference="Annex III, point 4(a)"), chunk)
        assert cit["verified"] is True and cit["paragraph"] == "4"
        # Not read before: any point of the annex was verified.
        cit = _one(_cite(quote, reference="Annex III, point 5"), chunk)
        assert cit["verified"] is False
        assert (cit["found_in"], cit["found_article"], cit["found_paragraph"]) == (
            "paragraph",
            "Annex III",
            "4",
        )
        assert cit["found_point"] is True
        out = apply_unverified_policy({"answer": "x", "citations": [cit]}, language="it")
        assert out["caveats"][0] == (
            "La citazione [AI_ACT, Annex III, point 5] non è verificata: il testo citato si "
            "trova in un altro punto dello stesso allegato, Annex III, punto 4."
        )

    def test_definitions_numbered_with_a_bracket(self):
        chunk = _part(AI_ACT_3_IT_PART_2, "Art. 3", "2", None)
        quote = (
            "microimprese, piccole o medie imprese quali definite all'articolo 2 dell'allegato "
            "della raccomandazione 2003/361/CE"
        )
        for reference in ("Art. 3(14a)", "articolo 3, punto 14 bis"):
            cit = _one(_cite(quote, reference=reference), chunk)
            assert cit["verified"] is True and cit["paragraph"] == "14 bis", reference
            assert cit["point"] is True, reference
        cit = _one(_cite(quote, reference="Art. 3(14)"), chunk)
        assert (cit["found_in"], cit["found_paragraph"]) == ("paragraph", "14 bis")
        assert cit["found_point"] is True
        # A point, as the document check says it. Before (main): verified.
        out = apply_unverified_policy({"answer": "x", "citations": [cit]}, language="it")
        assert out["caveats"][0] == (
            "La citazione [AI_ACT, Art. 3(14)] non è verificata: il testo citato si trova "
            "in un altro punto dello stesso articolo, Art. 3, punto 14 bis."
        )
        out = apply_unverified_policy({"answer": "x", "citations": [cit]}, language="en")
        assert out["caveats"][0] == (
            "The citation [AI_ACT, Art. 3(14)] is not verified: the quoted text is in "
            "another point of the same article, Art. 3, point 14 bis."
        )

    def test_an_article_that_amends_another_act(self):
        # Paragraph 1 of the Article 19a that Article 1 of the CSRD inserts in
        # Directive 2013/34/EU: not paragraph 1 of Article 1. Verified before.
        chunk = _part(
            CSRD_1_EN_PART_4,
            "Art. 1",
            "4",
            "1",
            lang="EN",
            framework="CSRD",
            celex="32022L2464",
            source_celex="02022L2464-20260318",
        )
        quote = (
            "information necessary to understand the undertaking\N{RIGHT SINGLE QUOTATION MARK}s "
            "impacts on sustainability matters"
        )
        cit = _one(_cite(quote, framework="CSRD", reference="Art. 1(1)"), chunk)
        assert cit["verified"] is False and cit["paragraph_unchecked"] is True
        assert cit["numbering_problem"] == "amending"
        assert _one(_cite(quote, framework="CSRD", reference="Art. 1"), chunk)["verified"] is True

    def test_a_comma_whose_number_stands_alone(self):
        numbering = read_numbering(ART_1_BIS_152_1997)
        assert [number for number, _ in numbering.parts] == ["1", "2"]
        assert numbering.problem is None
        chunk = _chunk(
            ART_1_BIS_152_1997,
            chunk_id="dlgs-152-1997-1bis",
            article="Art. 1-bis",
            framework="D.Lgs. 152/1997",
            celex=None,
            source_celex=None,
            consolidated_as_of=None,
        )
        quote = "Resta fermo quanto disposto dall'articolo 4 della legge 20 maggio 1970, n. 300"
        framework = "D.Lgs. 152/1997"
        cit = _one(_cite(quote, framework=framework, reference="art. 1-bis, comma 1"), chunk)
        assert cit["verified"] is True and cit["paragraph"] == "1"
        cit = _one(_cite(quote, framework=framework, reference="art. 1-bis, comma 2"), chunk)
        assert (cit["found_in"], cit["found_paragraph"]) == ("paragraph", "1")

    def test_a_quote_across_two_paragraphs(self):
        chunk = _part(AI_ACT_6_IT_PART_1, "Art. 6", "1", "1-2")
        quote = (
            "sono considerati componenti di sicurezza. [...] Un prodotto che deve essere "
            "sottoposto a una valutazione della conformità da parte di terzi"
        )
        cit = _one(_cite(quote, reference="Art. 6(1 ter)"), chunk)
        assert (cit["found_in"], cit["found_paragraph"]) == ("paragraph", "1 ter-1 quater")
        out = apply_unverified_policy({"answer": "x", "citations": [cit]}, language="en")
        assert out["caveats"][0] == (
            "The citation [AI_ACT, Art. 6(1 ter)] is not verified: the quoted text is across "
            "several paragraphs of the same article, Art. 6, para. 1 ter-1 quater."
        )
        cit = _one(_cite(quote, reference="Art. 6(1 ter)-(1 quater)"), chunk)
        assert cit["verified"] is True and cit["paragraph"] == "1 ter-1 quater"

    def test_a_point_of_an_article_with_paragraphs(self):
        # "Art. 48a, point (3)": a point of paragraph 1, which the reference does not
        # name. Not compared with the paragraphs (before: "in another paragraph").
        chunk = _chunk(
            ART_48A_EN,
            chunk_id="02013L0034-20260318.EN.153",
            article="Art. 48a",
            framework="CSRD",
            celex="32013L0034",
            source_celex="02013L0034-20260318",
            consolidated_as_of="2026-03-18",
            lang="EN",
        )
        quote = (
            "means a State or non-State jurisdiction which has fiscal autonomy in respect of "
            "corporate income tax"
        )
        for reference in ("Art. 48a, point (3)", "Art. 48a(1), point (3)"):
            cit = _one(_cite(quote, framework="32013L0034", reference=reference), chunk)
            assert cit["verified"] is True and cit["paragraph"] == "1", reference
        cit = _one(_cite(quote, framework="32013L0034", reference="Art. 48a(2)"), chunk)
        assert (cit["found_in"], cit["found_paragraph"]) == ("paragraph", "1")

    def test_the_definitions_of_an_article_numbered_with_the_full_stop(self):
        # "si intende per:" and "1.", "2.": the points of an article of definitions,
        # as "(1)" in English. "Art. 41(3)" names its point 3.
        chunk = _part(
            ART_41_IT_START,
            "Art. 41",
            "1",
            "1-4",
            framework="CSRD",
            celex="32013L0034",
            source_celex="02013L0034-20270130",
            consolidated_as_of="2027-01-30",
        )
        quote = (
            "qualsiasi autorità nazionale, regionale o locale di uno Stato membro o di un "
            "paese terzo"
        )
        cit = _one(_cite(quote, framework="32013L0034", reference="Art. 41(3)"), chunk)
        assert cit["verified"] is True and cit["paragraph"] == "3"
        cit = _one(_cite(quote, framework="32013L0034", reference="Art. 41(2)"), chunk)
        assert (cit["found_in"], cit["found_paragraph"]) == ("paragraph", "3")

    def test_numbers_after_a_colon_outside_definitions(self):
        # A list after "requisiti:", then "2.": here a paragraph, which the reader
        # cannot tell from an item of a list, and says so. Main verified it: what
        # the prudent rule costs here.
        chunk = _chunk(
            ART_26_EIDAS_IT,
            chunk_id="02014R0910-20241018.IT.26",
            article="Art. 26",
            framework="EIDAS",
            celex="32014R0910",
            source_celex="02014R0910-20241018",
            consolidated_as_of="2024-10-18",
        )
        quote = "Entro il 21 maggio 2026 la Commissione valuta la necessità di adottare atti"
        cit = _one(_cite(quote, framework="32014R0910", reference="Art. 26(2)"), chunk)
        assert cit["verified"] is False and cit["paragraph_unchecked"] is True
        assert cit["numbering_problem"] == "colon"

    def test_the_points_of_a_list_are_not_paragraphs(self):
        # The article calls them "punti 2 e 3". "Art. 37(3)" may name its point 3, or
        # nothing; "Art. 37(1)" its only paragraph, or its point 1; "Art. 37(9)"
        # neither. Before (main): verified, whatever the number.
        chunk = _chunk(
            ART_37_2013_34_IT,
            chunk_id="02013L0034-20260318.IT.134",
            article="Art. 37",
            framework="CSRD",
            celex="32013L0034",
            source_celex="02013L0034-20260318",
            consolidated_as_of="2026-03-18",
        )
        quote = "l'impresa madre si è dichiarata garante degli impegni assunti dall'impresa figlia"
        for reference in ("Art. 37(1)", "Art. 37(3)", "Art. 37(9)"):
            cit = _one(_cite(quote, framework="32013L0034", reference=reference), chunk)
            assert cit["verified"] is False and cit["paragraph_unchecked"] is True, reference
            assert cit["numbering_problem"] == "points", reference
        cit = _one(_cite(quote, framework="32013L0034", reference="Art. 37"), chunk)
        assert cit["verified"] is True
        assert cit["paragraph"] is None and cit["point"] is None

    def test_points_under_a_letter_in_a_part_of_an_article(self):
        # "1)" and "2)" under point vi) of paragraph 1: a part of the article without
        # a numbered paragraph, which shows nothing. On main the chunk's field "1"
        # was taken as proof: "Art. 24(1)" verified, "Art. 24(2)" found in paragraph
        # 1 (what the rule on such parts costs, as in the 61 real citations).
        chunk = _part(
            ART_24_2024_1774_IT_PART_2,
            "Art. 24",
            "2",
            "1",
            framework="DORA",
            celex="32024R1774",
            source_celex="02024R1774-20240625",
            consolidated_as_of="2024-06-25",
        )
        quote = (
            "le azioni di comunicazione e gestione delle crisi di cui all\N{RIGHT SINGLE QUOTATION MARK}articolo "
            "11, paragrafo 2, lettera e), del regolamento (UE) 2022/2554"
        )
        for reference in ("Art. 24(1)", "Art. 24(2)"):
            cit = _one(_cite(quote, framework="32024R1774", reference=reference), chunk)
            assert cit["verified"] is False and cit["paragraph_unchecked"] is True, reference
            assert cit["numbering_problem"] == "unnumbered", reference
        # The same lines from point vi) on, where a chunk could start: a roman
        # number of two letters is a letter too.
        lines = ART_24_2024_1774_IT_PART_2.split("\n")
        assert lines[5].startswith("vi) ") and lines[6] == "1)"
        assert read_numbering("\n".join([*lines[:2], *lines[5:]])).problem == "unnumbered"

    def test_points_under_a_letter_in_a_whole_article(self):
        # "(1)" and "(2)" are points of a letter: the article is one paragraph, as
        # without them. Before (main): "Art. 3(2)" verified too.
        assert read_numbering(ART_3_2024_1774_IT_START).problem == "unnumbered"
        chunk = _chunk(
            ART_3_2024_1774_IT_START,
            chunk_id="02024R1774-20240625.IT.3",
            article="Art. 3",
            framework="DORA",
            celex="32024R1774",
            source_celex="02024R1774-20240625",
            consolidated_as_of="2024-06-25",
        )
        quote = (
            "la procedura per identificare, attuare e documentare le misure di trattamento dei "
            "rischi informatici"
        )
        cit = _one(_cite(quote, framework="32024R1774", reference="Art. 3(1)"), chunk)
        assert cit["verified"] is True and cit["paragraph"] == "1"
        cit = _one(_cite(quote, framework="32024R1774", reference="Art. 3(2)"), chunk)
        assert (cit["found_in"], cit["found_paragraph"]) == ("paragraph", "1")

    def test_the_title_of_an_article_of_definitions(self):
        # From the chunk's title when the text does not hold it; without it, the
        # numbered lines after "si intende per:" may be a list ("colon").
        lines = ART_41_IT_START.split("\n")
        assert lines[1].startswith("Definizioni ")
        body = "\n".join(lines[2:])
        assert read_numbering(body).problem == "colon"
        read = read_numbering(body, title=lines[1])
        assert read.problem is None and read.points is True
        assert [number for number, _ in read.parts] == ["1", "2", "3"]
        # Definitions that are the points of a paragraph: the paragraphs are read.
        read = read_numbering(ART_48A_EN)
        assert read.problem is None and read.points is False
        assert [number for number, _ in read.parts] == ["1", "2"]
        # The points of an annex.
        assert read_numbering(ANNEX_III_EN_PART_2, annex=True).points is True

    def test_a_number_twice(self):
        # Two items "3." in the chunk: which one holds the quote is not told by its number.
        chunk = _part(
            ANNEX_III_2013_34_IT_PART_3,
            "Annex III",
            "3",
            "3-9",
            framework="CSRD",
            celex="32013L0034",
            source_celex="02013L0034-20270130",
            consolidated_as_of="2027-01-30",
        )
        quote = (
            "Acconti ricevuti per ordinazioni, a meno che non siano dedotti distintamente "
            "dalle rimanenze"
        )
        cit = _one(_cite(quote, framework="32013L0034", reference="Annex III, point 3"), chunk)
        assert cit["verified"] is False and cit["paragraph_unchecked"] is True
        assert cit["numbering_problem"] == "twice 3"

    def test_a_line_that_quotes_an_article(self):
        chunk = _part(
            CSRD_25_QUINQUIES_IT_PART_3,
            "Art. 25 quinquies",
            "3",
            "3",
            framework="CSRD",
            celex="32022L2464",
            source_celex="02022L2464-20260318",
            consolidated_as_of="2026-03-18",
        )
        quote = "Attestazione della conformità della rendicontazione consolidata di sostenibilità"
        cit = _one(_cite(quote, framework="CSRD", reference="Art. 25 quinquies(16)"), chunk)
        assert cit["verified"] is False and cit["paragraph_unchecked"] is True
        assert cit["numbering_problem"] == "quoted"

    def test_an_amending_act_cited_for_the_article_it_quotes(self):
        # Article 29 sexies as Article 2 of Directive (EU) 2026/470 quotes it, presented
        # as the article quoted (case B of src/agents/quoted_articles.py): cut where the
        # quotation ends, the whole article, its own paragraph 1. Cited as Article 2 of
        # the amending act, whose paragraphs are not those of the text it inserts: no.
        chunk = _chunk(
            ART_29_SEXIES_IT,
            chunk_id="32026L0470.IT.83",
            article="Art. 2",
            framework="CSRD",
            frameworks=["CSRD", "CSDDD"],
            celex="32026L0470",
            source_celex="32026L0470",
            consolidated_as_of=None,
            title="Modifiche della direttiva 2013/34/UE",
            quoted_article="Art. 29 sexies",
            amended_celex="32013L0034",
            citation_celex="32013L0034",
            citation_article="Art. 29 sexies",
        )
        quote = (
            "La Commissione predispone un apposito portale mediante il quale le imprese "
            "possono accedere a informazioni"
        )
        cit = _one(_cite(quote, framework="32013L0034", reference="Art. 29 sexies(1)"), chunk)
        assert cit["verified"] is True and cit["paragraph"] == "1"
        cit = _one(_cite(quote, framework="32026L0470", reference="Art. 2(1)"), chunk)
        assert cit["verified"] is False and cit["paragraph_unchecked"] is True
        assert cit["numbering_problem"] == "amending"

    def test_a_number_that_cannot_come_there_opens_no_paragraph(self):
        # Lines built on purpose, from no act: "10 Euro" cannot be paragraph 10 between
        # paragraphs 2 and 3. "4" between "3." and "5." can (Article 6 of Directive
        # 2013/34/EU in Italian; Article 38 of the GDPR in Italian has one too).
        text = "\n".join(
            [
                "Articolo 9",
                "Tariffe",
                "1. Testo del paragrafo uno.",
                "2. Testo del paragrafo due. La tariffa è la seguente.",
                "10 Euro per pagina.",
                "3. Testo del paragrafo tre.",
            ]
        )
        read = read_numbering(text)
        assert read.problem is None
        assert [number for number, _ in read.parts] == ["1", "2", "3"]
        assert read_numbering(ART_6_2013_34_IT).problem == "undotted 4"

    def test_cited_numbers(self):
        assert parse_paragraph("articolo 6, comma 3-bis") == "3 bis"
        assert parse_paragraph("Art. 6(1 bis)") == "1 bis"
        assert parse_paragraph("Art. 5(1b)") == "1b"
        assert parse_paragraph("Art. 29 bis(7 bis)") == "7 bis"
        assert parse_paragraph("art. 6, par. 1-bis") == "1 bis"
        assert parse_paragraph("Annex III, point 4(a)") == "4"
        assert parse_paragraph("allegato III, punto 4, lettera a)") == "4"
        assert parse_paragraph("Annex III") is None
        # The point of an article names no paragraph: it stands in one of them.
        assert parse_paragraph("Art. 3, point (1)") is None
        assert parse_paragraph("articolo 3, punto 14 bis") is None
        assert cited_paragraphs("Art. 6(1 ter)-(1 quater)") == "1 ter-1 quater"
        assert cited_paragraphs("Art. 9(2)-(3)") == "2-3"
        assert same_part("1 bis", "1a") and same_part("14 bis", "14A")
        assert not same_part("1", "1a") and not same_part("1 ter", "1a")

    def test_lines_built_on_purpose_are_read_in_linear_time(self):
        # The texts read are not ours: no line may ask for a time that grows faster
        # than its length (the CI runs CodeQL).
        lines = [
            "Article 1" + " quinquies" * 20_000 + "x",
            "Articolo 1" + "-bis" * 20_000 + " 1",
            "1" + " " * 100_000 + "((" + " " * 100_000 + "!",
            "\N{LEFT SINGLE QUOTATION MARK}" + " " * 100_000 + "1",
            "1." + " " * 200_000,
            "Modifiche" + " x" * 100_000,
            "(1" + "a" * 100_000,
            "\n".join(f"{n % 999 + 1}. x" for n in range(20_000)),
        ]
        started = time.perf_counter()
        for line in lines:
            read_numbering(f"Articolo 1\nModifica della direttiva 2013/34/UE\n{line}")
            read_numbering(line, annex=True, opens_unit=False)
            parse_paragraph(f"Art. 5({line[:50_000]}")
        assert time.perf_counter() - started < 5


class TestUncheckedPolicy:
    """A citation whose paragraph number was not checked: named, flagged, never verified."""

    def _lead(self, reference="Art. 5(1)"):
        quote = (
            "the use of an AI system that generates or manipulates the material or performance "
            "referred to in paragraph 1, first subparagraph, points (ba) and (bb) is only "
            "prohibited where the deployer uses the system"
        )
        return _cite(quote, reference=reference)

    def _chunk(self):
        return _part(AI_ACT_5_EN_PART_4, "Art. 5", "4", "1", lang="EN")

    def test_the_policy_names_it_and_flags_the_answer(self):
        result = {
            **annotate_citations({"answer": "x", "citations": [self._lead()]}, [self._chunk()]),
            "confidence_score": 0.9,
        }
        out = apply_unverified_policy(result, mode="flag", language="it")
        assert out["requires_expert_review"] is True and out["confidence_score"] == 0.6
        assert out["caveats"] == [
            "La citazione [AI_ACT, Art. 5(1)] non è verificata: il testo citato è nella "
            "disposizione indicata, ma il numero del paragrafo o del punto non si può "
            "controllare sul testo ufficiale letto.",
            UNVERIFIED_UNCHECKED_CAVEAT_IT,
        ]
        again = apply_unverified_policy(json.loads(json.dumps(out)), mode="flag", language="en")
        assert again["caveats"] == [
            "The citation [AI_ACT, Art. 5(1)] is not verified: the quoted text is in the "
            "provision named, but its paragraph or point number cannot be checked on the "
            "official text read.",
            UNVERIFIED_UNCHECKED_CAVEAT_EN,
        ]
        assert apply_unverified_policy(json.loads(json.dumps(again)), language="en") == again

    def test_next_to_a_verified_citation(self):
        citations = [self._lead(), self._lead(reference="Art. 5")]
        result = annotate_citations(
            {"answer": "x", "citations": citations, "confidence_score": 0.9}, [self._chunk()]
        )
        assert (result["verified_citations"], result["citations_total"]) == (1, 2)
        assert policy_requires_review(result) is True
        out = apply_unverified_policy(result, language="it")
        assert out["requires_expert_review"] is True and out["confidence_score"] == 0.9
        assert len(out["caveats"]) == 1 and "[AI_ACT, Art. 5(1)]" in out["caveats"][0]

    def test_strict_mode_abstains(self):
        result = annotate_citations({"answer": "x", "citations": [self._lead()]}, [self._chunk()])
        out = apply_unverified_policy(result, mode="strict", language="it")
        assert out["abstention_reason"] == "unverified_citations"
        assert out["answer"] == UNVERIFIED_UNCHECKED_ABSTENTION_IT
        english = apply_unverified_policy(json.loads(json.dumps(out)), mode="strict", language="en")
        assert english["answer"] == UNVERIFIED_UNCHECKED_ABSTENTION_EN
