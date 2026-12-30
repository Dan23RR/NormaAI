"""Find the legal references in a document: acts, provisions, quotes.

Pure functions, no network. The patterns cover how Italian and English
documents usually cite EU and Italian law:

- EU acts: "Regolamento (UE) 2016/679", "Regolamento UE 2016/679", "Reg. UE
  2016/679", "EU Regulation 2016/679", "Regulation (EU) 2024/1689", "Direttiva
  2013/34/UE", "Regolamento (CE) n. 1907/2006", the short names (GDPR, AI Act,
  NIS2, DORA, CSRD, CSDDD, CRA, ...) and the names in full ("Regolamento generale
  sulla protezione dei dati"). The EU treaties, the Charter of Fundamental Rights
  and the ECHR are recognised and reported as outside what the check reads.
- Names a document defines: "Regolamento (UE) 2016/679 (di seguito
  «Regolamento»)" makes "Regolamento" mean that act from there on.
- Italian acts, each resolved to the URN:NIR that Normattiva answers to:
  "d.lgs. 196/2003", "D.Lgs. n. 196 del 2003", "decreto legislativo 30 giugno
  2003, n. 196", "legge 23 settembre 2025, n. 132", "l. 300/1970", "l. 241/90",
  "decreto-legge 21 settembre 2021, n. 127", "D.P.R. 445/2000", "r.d. 267/1942",
  the codes ("art. 2043 c.c.", "cod. civ.", "c.p.", "c.p.c.", "c.p.p."), the
  Constitution ("art. 41 Cost.") and the usual names (Codice privacy, Statuto
  dei lavoratori, Codice del consumo, CAD, TUIR, TUF, TUB, TUEL). Regional laws,
  ministerial decrees, d.P.C.M. and circulars are recognised so that a
  reference next to them is not given to another act, and are reported as
  outside what the check reads.
- Provisions: "art. 13", "artt. 13 e 14", "articolo 50, paragrafo 5",
  "Art. 6(1)(f)", "art. 4 bis", "art. 2-quaterdecies", "art. 4, comma 1-bis",
  "art. 2119, primo comma", "considerando 47", "Allegato III".

Whose a reference is, is read from the words around it (``_link_acts``):

- the document's own: "art. 12 del presente Contratto", "il successivo art. 5",
  "art. 5.3", "Allegato 1", a heading ("Art. 5 - Durata"), a clause approved one
  by one. These are listed apart and not checked;
- the act written right after it ("art. 13 del GDPR", "art. 28 del Regolamento
  DORA") or right before it on the line ("GDPR, art. 13");
- something the check does not know, under the name the document gives it
  ("art. 8 della Carta dei servizi", "art. 30 c.c.n.l."): ``Reference.other``;
- the act meant by a bare kind ("del Regolamento", "del medesimo decreto");
- failing all that, an act deduced and marked as inferred: the article pointed
  back at ("il medesimo art. 6"), the act named earlier on the line or written
  for the article before it, the act of the line that opens a list, the only act
  the document names (the only EU act, for a reference written as only EU acts
  are: "art. 6, par. 1", "considerando 47"). ``Reference.inferred_by`` says
  which, and the check trusts the weaker deductions less: see
  ``check._doubt_the_deduced_act``.

An act is never guessed: "decreto 81/2008" without its type, an article with
two acts to choose from, or one that may be the document's own, stays without
act. A quote («...», “...”, "...") belongs to the nearest reference in its
paragraph.

An act that amends another does not take the article. In "Article 50(2), as
amended by Regulation (EU) 2026/1744", in "Regolamento (UE) 2024/1689, come
modificato dal Regolamento (UE) 2026/1744, articolo 50" and in a paragraph that
names only the amending act, the article is the amended act's, read in its
consolidated text: the words around the act say it amends ("as amended by",
"inserted by", "amending", "come modificato dal", "che modifica"), or ``AMENDS``
knows it does. Acts named side by side ("Regulation (EU) 2016/679, Regulation
(EU) 2018/1725 or Directive (EU) 2016/680") are acts to choose from: a bare
article further on takes none of them, while an article written right after the
last one is that act's.
"""

from __future__ import annotations

import codecs
import math
import re
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass, field, replace
from itertools import pairwise
from string import ascii_lowercase
from typing import TYPE_CHECKING

from src.agents.citation_verifier import MIN_QUOTE_CHARS, MIN_QUOTE_WORDS
from src.crawler.normattiva.urn_validator import URNValidator
from src.document_check.letters import A_NOTE, BRACKET, NO_WORD, OF_THE, SAME
from src.document_check.letters import after as letters_after
from src.document_check.letters import cited as cited_letters
from src.document_check.letters import end_of_list as end_of_letters
from src.document_check.letters import label as letter_label
from src.nlp.article_numbers import AFTER_LATIN, TWO_LETTERS, latin_words
from src.nlp.article_numbers import LATIN as EU_LATIN

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
    from pathlib import Path

# ─── Acts ────────────────────────────────────────────────────────────

# Short names of the acts NormaAI tracks (and SFDR, which CELLAR serves too).
ACT_NAMES: dict[str, str] = {
    "32016R0679": "GDPR",
    "32024R1689": "AI Act",
    "32022L2555": "NIS2",
    "32022R2554": "DORA",
    "32022L2464": "CSRD",
    "32024L1760": "CSDDD",
    "32024R2847": "Cyber Resilience Act",
    "32020R0852": "Tassonomia",
    "32023R2772": "ESRS",
    "32013L0034": "Direttiva contabile",
    "32019R2088": "SFDR",
    "32026R1744": "Omnibus digitale sull'IA",
    "32026L0470": "Omnibus I",
}
# Other acts known by name: their titles were read on EUR-Lex on 28 December 2026.
OTHER_NAMES: dict[str, str] = {
    "32022R2065": "Digital Services Act",
    "32022R1925": "Digital Markets Act",
    "32023R2854": "Data Act",
    "32022R0868": "Data Governance Act",
    "32023R1114": "MiCA",
    "32014R0910": "eIDAS",
    "32019R0881": "Cybersecurity Act",
    "32002L0058": "Direttiva ePrivacy",
}

# Acts that amend others, with the acts they amend as their titles list them, the
# act they are about first. An article cited next to one of them and not written
# as its own ("Article 4 of Regulation (EU) 2026/1744") is an article of an act
# it amends: the one the document names, failing that the first.
AMENDS: dict[str, tuple[str, ...]] = {
    # Digital Omnibus on AI: Articles 1 to 3 amend these acts, Article 4 is its entry into force.
    "32026R1744": ("32024R1689", "32018R1139", "32023R1230"),
}

_SECTOR = {
    "regolamento": "R",
    "reg.": "R",
    "reg.to": "R",
    "regulation": "R",
    "direttiva": "L",
    "dir.": "L",
    "directive": "L",
    "decisione": "D",
    "decision": "D",
}
# Month names and their numbers come from the URN validator of the older
# Normattiva crawler (the English abbreviations it also knows are left out).
_IT_MONTH_NUMBERS = {
    name: number for name, number in URNValidator.ITALIAN_MONTHS.items() if len(name) > 3
}
_IT_MONTHS = "|".join(_IT_MONTH_NUMBERS)

_ORG = r"(?:UE|EU|CE|EC|CEE|EEC)"
_EU_KIND = (
    r"(?P<kind>regolamento|reg\.to|reg\.|direttiva|dir\.|decisione|regulation|directive|decision)"
)
_N = r"(?:n\.|n°|nr\.?|no\.?)"
# The number of an act of the Union as documents write it: "2016/679", "n. 679/2016",
# "n. 679 del 2016", "27 aprile 2016, n. 679".
_EU_NUMBER = (
    rf"(?:(?P<n>{_N}\s*)?(?P<a>\d{{1,4}})\s*/\s*(?P<b>\d{{1,4}})(?!\d)"
    rf"|{_N}\s*(?P<a2>\d{{1,4}})\s+del\s+(?P<b2>\d{{4}})(?!\d)"
    rf"|(?:del\s+)?\d{{1,2}}[°º]?\s+(?:{_IT_MONTHS})\s+(?P<b3>\d{{4}})\s*(?:,\s*)?{_N}\s*"
    r"(?P<a3>\d{1,4})(?!\d|\s*/))"
)
# "Regolamento (UE) 2016/679", and as most documents write it: "Regolamento UE 2016/679",
# "Reg. UE 2016/679", "Regolamento U.E. 2016/679", "Regolamento europeo n. 679/2016",
# "Regolamento Privacy UE 2016/679". The Union is always said: a "Regolamento 2016/679"
# could be anybody's (IVASS, Consob, a municipality).
_EU_ACT_RE = re.compile(
    rf"\b{_EU_KIND}"
    r"(?:\s+(?:delegato|di\s+esecuzione|delegated|implementing))?"
    r"(?:\s+(?-i:[A-Z])[a-zà-ÿ]{2,14})?"
    rf"(?:\s*\(\s*{_ORG}\s*\)|\s+{_ORG}\b|\s+U\.\s?E\.|\s+europe[oa]\b)\s*{_EU_NUMBER}",
    re.IGNORECASE,
)
# In English who adopted the act and what kind it is come before it, and are part of how
# it is written: "Commission Implementing Regulation (EU) 2024/2690", "Council Regulation
# (EC) No 1/2003". Looked for before an act that was found, not at every word of the text.
_EU_ADOPTED_BY_RE = re.compile(
    r"\b(?:(?:commission|council)\s+(?:(?:delegated|implementing)\s+)?"
    r"|(?:delegated|implementing)\s+)$",
    re.IGNORECASE,
)
# The Union first, as in English: "EU Regulation 2016/679", "EC Regulation No 1907/2006".
_EU_PREFIXED_RE = re.compile(
    rf"\b(?:EU|EC|EEC)\s+(?P<kind>regulation|directive|decision)\s+{_EU_NUMBER}", re.IGNORECASE
)
# The Union not said at all: "Regolamento 2016/679", "Regolamento n. 679/2016". Read only
# for the numbers of acts already known: see ``_act_mentions``.
_EU_BARE_RE = re.compile(rf"\b{_EU_KIND}\s+{_EU_NUMBER}(?!\s*/)", re.IGNORECASE)
# The Union last, the older form: "Direttiva 2013/34/UE", "Regolamento 2016/679/UE", and
# cut short: "Dir. 2006/43/CE", "Reg. 2016/679/UE". Until 1998 the year had two digits
# ("direttiva 95/46/CE"), and one word may stand before the number ("direttiva quadro
# 2002/21/CE").
_EU_DIRECTIVE_RE = re.compile(
    rf"\b{_EU_KIND}(?:[\s-]+quadro|\s+(?-i:[A-Z])[a-zà-ÿ]{{2,14}})?\s+"
    rf"(?:(?P<a>\d{{4}})/(?P<b>\d{{1,4}})/{_ORG}"
    r"|(?P<yy>\d{2})/(?P<nn>\d{1,4})/(?:CEE|CE|EEC|EC))\b",
    re.IGNORECASE,
)
_SHORT_NAMES: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        # The name in the regulation's own title, and the ways it is described.
        re.compile(
            r"\b(?:GDPR|RGPD)\b|\bG\.D\.P\.R\b\.?"
            r"|(?i:\bregolamento\s+generale\s+sulla\s+protezione\s+dei\s+dati\b"
            r"|\bgeneral\s+data\s+protection\s+regulation\b"
            r"|\bregolamento\s+(?:\(ue\)|ue|europeo)\s+(?:in\s+materia\s+di|sulla|per\s+la"
            r"|relativo\s+alla)\s+protezione\s+dei\s+dati(?:\s+personali)?\b)"
        ),
        "32016R0679",
    ),
    (
        re.compile(
            r"\bAI\s?Act\b|\b[Rr]egolamento\s+(?:europeo\s+)?(?:sull['’]\s?)?"
            r"(?:IA|intelligenza\s+artificiale)\b|(?i:\bartificial\s+intelligence\s+act\b)"
        ),
        "32024R1689",
    ),
    (re.compile(r"\bNIS\s?2\b"), "32022L2555"),
    (re.compile(r"\bDORA\b|(?i:\bdigital\s+operational\s+resilience\s+act\b)"), "32022R2554"),
    # "CER" alone is also a code for waste, and an energy community.
    (
        re.compile(r"\b[Dd]irettiva\s+CER\b|\bCER\s+Directive\b"),
        "32022L2557",
    ),
    (re.compile(r"\bCSRD\b"), "32022L2464"),
    (re.compile(r"\b(?:CSDDD|CS3D)\b"), "32024L1760"),
    (re.compile(r"\bCRA\b|\bCyber\s+Resilience\s+Act\b"), "32024R2847"),
    (
        re.compile(r"\b(?:[Rr]egolamento\s+)?[Tt]assonomia\b|\bTaxonomy\s+Regulation\b"),
        "32020R0852",
    ),
    (re.compile(r"\bESRS\b"), "32023R2772"),
    (re.compile(r"\bSFDR\b"), "32019R2088"),
    (
        re.compile(r"\b(?:Digital\s+Services\s+Act|[Rr]egolamento\s+sui\s+servizi\s+digitali)\b"),
        "32022R2065",
    ),
    (
        re.compile(r"\b(?:Digital\s+Markets\s+Act|[Rr]egolamento\s+sui\s+mercati\s+digitali)\b"),
        "32022R1925",
    ),
    (re.compile(r"\bData\s+Act\b"), "32023R2854"),
    (re.compile(r"\bData\s+Governance\s+Act\b"), "32022R0868"),
    (re.compile(r"\bMiCAR?\b"), "32023R1114"),
    (re.compile(r"\beIDAS\b"), "32014R0910"),
    (re.compile(r"\b(?:Accounting\s+Directive|[Dd]irettiva\s+contabile)\b"), "32013L0034"),
    (re.compile(r"\b(?:e-?Privacy\s+Directive|[Dd]irettiva\s+e-?[Pp]rivacy)\b"), "32002L0058"),
)
# Names that are something else too (the DSA of a school, the Cybersecurity Act of another
# country): an act of the Union only next to an article.
_SHORT_NAMES_BY_AN_ARTICLE: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bDSA\b"), "32022R2065"),
    (re.compile(r"\bDMA\b"), "32022R1925"),
    (re.compile(r"\bCybersecurity\s+Act\b"), "32019R0881"),
)
# The names in use that are the name of one text. The number of another act of the Union in the
# brackets after one of them is a slip, not a definition: "GDPR (Regolamento (UE) 2018/1725)".
# "CSRD", "CSDDD", "ESRS" and "eIDAS" are used for an act that they amend, or that amends them.
_NAMES_OF_ONE_ACT = frozenset(
    {
        "32016R0679",
        "32024R1689",
        "32022L2555",
        "32022L2557",
        "32022R2554",
        "32024R2847",
        "32020R0852",
        "32019R2088",
        "32022R2065",
        "32022R1925",
        "32023R2854",
        "32022R0868",
        "32023R1114",
    }
)

# ─── Italian acts ────────────────────────────────────────────────────

# How an Italian act is written, by kind; tried in this order ("d.lgs." before
# "d.l.", "legge costituzionale" before "legge"). These are read on Normattiva.
_IT_READ_KINDS: tuple[tuple[str, str], ...] = (
    ("lcost", r"legge\s+costituzionale|l\.\s?cost\."),
    # "d.lg." as the Garante writes it; not "d.lgt.", a lieutenant's decree.
    (
        "dlgs",
        r"decreto\s+legislativo|d\.?\s?lgs\.?\s?vo\.?|d\.?\s?lgs\.?|d\.\s?l\.?\s?vo\.?|d\.\s?lg\.",
    ),
    # "DL 127/2021" without its full stops, in capitals and before a number only.
    ("dl", r"decreto[\s-]legge|d\.\s?l\.|(?-i:DL)(?=\s*(?:n\.?\s*)?\d)"),
    ("dpr", r"decreto\s+del\s+presidente\s+della\s+repubblica|d\.\s?p\.\s?r\.|dpr"),
    ("rd", r"regio\s+decreto|r\.\s?d\."),
    ("legge", r"legge|l\."),
)
# Acts the check recognises but does not read. A bare "decreto" does not say
# which kind of decree it is, and the kind is never guessed.
_IT_OTHER_KINDS: tuple[tuple[str, str], ...] = (
    (
        "lr",
        r"legg[ei]\s+(?:regional[ei]|provincial[ei])|legge\s+della\s+(?:regione|provincia)"
        r"|l\.\s?r\.|l\.\s?p\.",
    ),
    (
        "dpcm",
        r"decreto\s+del\s+presidente\s+del\s+consiglio(?:\s+dei\s+ministri)?"
        r"|d\.\s?p\.\s?c\.\s?m\.|dpcm",
    ),
    ("dm", r"decreto\s+(?:inter)?ministeriale|decreto\s+del\s+ministr[oi]|d\.\s?m\."),
    (
        "decreto",
        r"decreto(?![\s-]+(?:legislativo|legge\b|del\s+presidente|ministeriale|interministeriale"
        r"|del\s+ministr))",
    ),
)
# Kinds whose URN Normattiva answers to (verified on the API), and its act type.
_IT_URN_TYPES = {
    "legge": "legge",
    "dlgs": "decreto.legislativo",
    "dl": "decreto.legge",
    "dpr": "decreto.del.presidente.della.repubblica",
    "rd": "regio.decreto",
    "lcost": "legge.costituzionale",
}
_IT_KIND_LABELS = {
    "legge": "Legge",
    "dlgs": "D.Lgs.",
    "dl": "D.L.",
    "dpr": "D.P.R.",
    "rd": "R.D.",
    "lcost": "Legge costituzionale",
    "lr": "Legge regionale",
    "dm": "D.M.",
    "dpcm": "D.P.C.M.",
}
# Acts with one URN each: the codes are annexes of the decrees that approved them.
_IT_FIXED: dict[str, tuple[str, str]] = {
    "IT:cost": ("Costituzione", "urn:nir:stato:costituzione:1947-12-27"),
    "IT:cc": ("Codice civile", "urn:nir:stato:regio.decreto:1942-03-16;262:2"),
    "IT:cp": ("Codice penale", "urn:nir:stato:regio.decreto:1930-10-19;1398:1"),
    "IT:cpc": ("Codice di procedura civile", "urn:nir:stato:regio.decreto:1940-10-28;1443:1"),
    "IT:cpp": (
        "Codice di procedura penale",
        "urn:nir:stato:decreto.del.presidente.della.repubblica:1988-09-22;447",
    ),
}
# Acts cited by their own number whose articles are those of the text they
# approve: royal decree 267 of 1942 has two articles, the bankruptcy law it
# approves (annex 1) is what "art. 67 r.d. 267/1942" means.
_IT_ANNEXES = {("rd", "1942", "267"): ":1"}
# Names by which an act is usually called, checked against the title Normattiva gives it.
_IT_COMMON_NAMES: dict[tuple[str, str, str], str] = {
    ("dlgs", "2003", "196"): "Codice privacy",
    ("legge", "1970", "300"): "Statuto dei lavoratori",
    ("dlgs", "2005", "206"): "Codice del consumo",
    ("dlgs", "2005", "82"): "CAD",
    ("dpr", "1986", "917"): "TUIR",
    ("dlgs", "1998", "58"): "TUF",
    ("dlgs", "1993", "385"): "TUB",
    ("dlgs", "2000", "267"): "TUEL",
    ("dlgs", "2019", "14"): "Codice della crisi",
    ("legge", "2000", "212"): "Statuto del contribuente",
    ("rd", "1942", "267"): "legge fallimentare",
    # Names in use, not in the acts' titles: checked on article 1 of each (road traffic,
    # safety at work, copyright, administrative procedure) on 29 November 2026.
    ("dlgs", "1992", "285"): "Codice della strada",
    ("dlgs", "2008", "81"): "Testo unico sulla sicurezza",
    ("legge", "1941", "633"): "legge sul diritto d'autore",
    ("legge", "1990", "241"): "legge sul procedimento amministrativo",
}
# Why the check does not read an act of this kind.
_IT_NOT_READ = {
    "lr": "Le leggi regionali non sono tra gli atti che il controllo legge su Normattiva",
    "dm": "I decreti ministeriali non sono ancora tra gli atti che il controllo legge",
    "dpcm": (
        "I decreti del Presidente del Consiglio dei ministri non sono ancora tra gli atti "
        "che il controllo legge"
    ),
    "decreto": (
        "Il documento scrive «decreto» senza dire di che tipo (legislativo, legge, "
        "ministeriale): il controllo non indovina l'atto"
    ),
    "circ": "Le circolari non sono tra gli atti che il controllo legge",
    "dispatt": (
        "Le disposizioni di attuazione dei codici non sono ancora tra gli atti che il "
        "controllo legge"
    ),
}
# The same for the acts keyed "INT:...": see ``_TREATIES``.
_INT_NOT_READ = (
    "I trattati dell'Unione, la Carta dei diritti fondamentali e la Convenzione europea dei "
    "diritti dell'uomo non sono tra gli atti che il controllo legge"
)

_IT_DATE = rf"(?:\d{{1,2}})[°º]?\s+(?:{_IT_MONTHS})\s+\d{{4}}"
# The ways the date, the number and the year of an act are written.
_IT_NUMBERED = (
    # "20.5.1970, n. 300"
    r"(?P<d1>\d{1,2})[./](?P<m1>\d{1,2})[./](?P<y1>\d{4}|\d{2})\s*(?:,\s*)?n[.°]?\s*"
    r"(?P<n1>\d{1,5})"
    # "30 giugno 2003, n. 196"
    rf"|(?:del\s+|dell['’]\s?)?(?P<d2>\d{{1,2}})[°º]?\s+(?P<m2>{_IT_MONTHS})\s+(?P<y2>\d{{4}})"
    r"\s*(?:,\s*)?n[.°]?\s*(?P<n2>\d{1,5})"
    # "n. 196 del 2003", "n. 196 del 30 giugno 2003", "n. 445 del 28/12/2000", "300 del 1970"
    r"|(?:n[.°]?\s*)?(?P<n3>\d{1,5})\s+del(?:l['’])?\s*"
    rf"(?:(?P<d3>\d{{1,2}})[°º]?\s+(?P<m3>{_IT_MONTHS})\s+"
    r"|(?P<d6>\d{1,2})[./](?P<m6>\d{1,2})[./])?(?P<y3>\d{4})(?!\d)"
    # "196/2003", "n. 231/01", "n° 196/2003"
    r"|(?:n[.°]?\s*)?(?P<n4>\d{1,5})\s*/\s*(?P<y4>\d{4}|\d{2})(?!\d|[./]\d)"
)
# "14 gennaio 2008": a decree that has no number.
_IT_DATED = (
    rf"|(?:del\s+|dell['’]\s?)?(?P<d5>\d{{1,2}})[°º]?\s+(?P<m5>{_IT_MONTHS})\s+(?P<y5>\d{{4}})"
)
# Not the tail of a longer abbreviation ("c.c.n.l. 14/2020" is not a law).
_IT_START = r"(?<![A-Za-z]\.)\b"


def _kinds(kinds: tuple[tuple[str, str], ...]) -> str:
    return "|".join(f"(?P<k_{kind}>{pattern})" for kind, pattern in kinds)


_IT_ACT_RE = re.compile(
    rf"{_IT_START}(?:{_kinds(_IT_READ_KINDS)})\s*(?:{_IT_NUMBERED})", re.IGNORECASE
)
_IT_OTHER_ACT_RE = re.compile(
    rf"{_IT_START}(?:{_kinds(_IT_OTHER_KINDS)})"
    # "legge regionale Lombardia", "decreto del Ministro della giustizia": who issued it.
    r"(?:\s+(?!n\.|del\s+\d|d\.|l\.|r\.|legge\b|decreto\b)[A-Za-zÀ-ÿ'’\-]+\.?){0,7}?\s*"
    rf"(?:{_IT_NUMBERED}{_IT_DATED})",
    re.IGNORECASE,
)
_IT_CIRCULAR_RE = re.compile(
    rf"\bcircolar[ei]\b[^.;\n]{{0,80}}?\bn\.?\s*\d+(?:/[A-Z0-9]+)?(?:\s+del\s+(?:{_IT_DATE}|\d{{4}}))?",
    re.IGNORECASE,
)
_IT_IMPLEMENTING_RE = re.compile(
    r"\bdisp(?:osizioni)?\.?\s+(?:di\s+)?att(?:uazione)?\.?(?:\s+e\s+trans(?:itorie)?\.?)?\s+"
    r"(?:del\s+)?(?:c\.\s?p\.\s?c\.|c\.\s?p\.\s?p\.|c\.\s?c\.|c\.\s?p\.|cod(?:ice|\.)[^,;.\n]{0,30})",
    re.IGNORECASE,
)
# An abbreviation of two or three letters means a code only next to an article
# ("art. 2043 c.c."), and never when more letters follow ("c.c.n.l.", "c.p.a.").
_NOT_LONGER = r"(?!\s?[A-Za-z]\.)"
# Not a code whose name goes on after the same words: of the armed forces ("Codice
# penale militare di pace") or of another country ("Codice civile svizzero").
_ANOTHER_CODE = "militare|svizzero|elvetico|francese|tedesco|spagnolo|austriaco|sammarinese"
_NOT_ANOTHER_CODE = rf"(?!\s+(?:{_ANOTHER_CODE}))"
# After a name cut short or initials the full stop may also end the sentence, and the
# next one may begin with "Militare" or "Svizzero": there only a small letter says that
# the name goes on ("c.c. svizzero", "c.p. militare di pace").
_NOT_ANOTHER_SHORT = rf"(?!(?-i:\s+(?:{_ANOTHER_CODE})))"


def _name(pattern: str) -> re.Pattern[str]:
    """A name of an act, read with whatever capitals: "Codice Privacy", "CODICE CIVILE"."""
    return re.compile(pattern, re.IGNORECASE)


def _short(initials: str, cut: str) -> re.Pattern[str]:
    """The initials of a code and its name cut short: "c.c.", "cod. civ."."""
    return _name(rf"(?:\b{initials}{_NOT_LONGER}|\b{cut}){_NOT_ANOTHER_SHORT}")


# The names of acts, in full or cut short ("Statuto dei Lavoratori", "Cod. Civ.", "C.C."),
# are read with whatever capitals. "Cost." and the initials CAD, TUIR, TUF, TUB, TUEL only
# in capitals, or with the first capital alone ("Tuir") where the word has no other
# meaning: in small letters some are common words ("5 euro cad.", "tub"). "Costituzione"
# has rules of its own: see ``_is_the_constitution``.
_IT_NAMES: tuple[tuple[re.Pattern[str], str, bool], ...] = (
    # (pattern, act key, needs an article next to it)
    (_short(r"c\.\s?p\.\s?c\.", r"cod\.\s?proc\.\s?civ\."), "IT:cpc", True),
    (_short(r"c\.\s?p\.\s?p\.", r"cod\.\s?proc\.\s?pen\."), "IT:cpp", True),
    (_short(r"c\.\s?c\.", r"cod\.\s?civ\."), "IT:cc", True),
    (_short(r"c\.\s?p\.", r"cod\.\s?pen\."), "IT:cp", True),
    (re.compile(r"\bCost\."), "IT:cost", True),
    (_name(rf"\bcodice\s+di\s+procedura\s+civile\b{_NOT_ANOTHER_CODE}"), "IT:cpc", False),
    (_name(rf"\bcodice\s+di\s+procedura\s+penale\b{_NOT_ANOTHER_CODE}"), "IT:cpp", False),
    (_name(rf"\bcodice\s+civile\b{_NOT_ANOTHER_CODE}"), "IT:cc", False),
    (_name(rf"\bcodice\s+penale\b{_NOT_ANOTHER_CODE}"), "IT:cp", False),
    (
        _name(
            r"\bcodice\s+(?:della\s+)?privacy\b|\bcodice\s+in\s+materia\s+di\s+protezione"
            r"\s+dei\s+dati\s+personali\b"
        ),
        "IT:dlgs:2003:196",
        False,
    ),
    (_name(r"\bstatuto\s+(?:dei\s+)?lavoratori\b"), "IT:legge:1970:300", False),
    (_name(r"\bcarta\s+costituzionale\b"), "IT:cost", False),
    (_name(r"\bst(?:at)?\.\s?lav\."), "IT:legge:1970:300", True),
    (_name(r"\bcodice\s+del\s+consumo\b"), "IT:dlgs:2005:206", False),
    (_name(r"\bcod\.\s?cons\."), "IT:dlgs:2005:206", True),
    (_name(r"\bcodice\s+dell['’]\s?amministrazione\s+digitale\b"), "IT:dlgs:2005:82", False),
    (re.compile(r"\bCAD\b"), "IT:dlgs:2005:82", True),
    (_name(r"\btesto\s+unico\s+delle\s+imposte\s+sui\s+redditi\b"), "IT:dpr:1986:917", False),
    (re.compile(r"\bT\.?U\.?I\.?R\b\.?|\bTuir\b"), "IT:dpr:1986:917", True),
    (
        _name(
            r"\btesto\s+unico\s+(?:della\s+finanza"
            r"|delle\s+disposizioni\s+in\s+materia\s+di\s+intermediazione\s+finanziaria)\b"
        ),
        "IT:dlgs:1998:58",
        False,
    ),
    (re.compile(r"\bT\.?U\.?F\b\.?|\bTuf\b"), "IT:dlgs:1998:58", True),
    (
        _name(
            r"\btesto\s+unico\s+(?:bancario"
            r"|delle\s+leggi\s+in\s+materia\s+bancaria\s+e\s+creditizia)\b"
        ),
        "IT:dlgs:1993:385",
        False,
    ),
    (re.compile(r"\bT\.?U\.?B\b\.?|\bTub\b"), "IT:dlgs:1993:385", True),
    (_name(r"\btesto\s+unico\s+(?:degli|sugli)\s+enti\s+locali\b"), "IT:dlgs:2000:267", False),
    (re.compile(r"\bT\.?U\.?E\.?L\b\.?|\bTuel\b"), "IT:dlgs:2000:267", True),
    (
        _name(r"\bcodice\s+della\s+crisi(?:\s+d['’]\s?impresa(?:\s+e\s+dell['’]\s?insolvenza)?)?"),
        "IT:dlgs:2019:14",
        False,
    ),
    (re.compile(r"\bC\.?C\.?I\.?I\b\.?"), "IT:dlgs:2019:14", True),
    (_name(r"\bstatuto\s+(?:dei\s+diritti\s+)?del\s+contribuente\b"), "IT:legge:2000:212", False),
    (_name(r"\blegge\s+fallimentare\b"), "IT:rd:1942:267", False),
    (_name(rf"\bl\.\s?fall\.|\bl\.\s?f\.{_NOT_LONGER}"), "IT:rd:1942:267", True),
    (_name(r"\bcodice\s+della\s+strada\b"), "IT:dlgs:1992:285", False),
    (re.compile(r"\bC\.\s?d\.\s?S\.|\bCdS\b"), "IT:dlgs:1992:285", True),
    (
        _name(
            r"\btesto\s+unico\s+(?:sulla|della|per\s+la|in\s+materia\s+di)\s+"
            r"(?:salute\s+e\s+(?:la\s+)?)?sicurezza(?:\s+(?:sul|nei\s+luoghi\s+di)\s+lavoro)?\b"
            r"|\bt\.\s?u\.\s+(?:sulla\s+)?sicurezza\b"
        ),
        "IT:dlgs:2008:81",
        False,
    ),
    (_name(r"\blegge\s+sul\s+diritto\s+d['’]\s?autore\b"), "IT:legge:1941:633", False),
    (_name(r"\bl\.\s?d\.\s?a\.|\bl\.\s?aut\."), "IT:legge:1941:633", True),
    (_name(r"\blegge\s+sul\s+procedimento\s+amministrativo\b"), "IT:legge:1990:241", False),
)
# Acts of the Union and of the Council of Europe that the check knows by name and does
# not read: the two treaties, the Charter of Fundamental Rights, the Convention on Human
# Rights. An article next to them is theirs, never an act named elsewhere. Their initials
# count next to an article only ("la CEDU ha stabilito" is the Court).
_TREATIES: tuple[tuple[re.Pattern[str], str, str, bool], ...] = (
    # (pattern, act key, how the report names it, needs an article next to it)
    (
        _name(
            r"\btrattato\s+sul\s+funzionamento\s+dell['’]\s?unione(?:\s+europea)?\b"
            r"|\btreaty\s+on\s+the\s+functioning\s+of\s+the\s+european\s+union\b"
        ),
        "INT:tfue",
        "TFUE",
        False,
    ),
    (re.compile(r"\bTFUE\b|\bTFEU\b"), "INT:tfue", "TFUE", True),
    (
        _name(r"\btrattato\s+sull['’]\s?unione\s+europea\b|\btreaty\s+on\s+european\s+union\b"),
        "INT:tue",
        "TUE",
        False,
    ),
    (re.compile(r"\bTUE\b|\bTEU\b"), "INT:tue", "TUE", True),
    (
        _name(
            r"\bcarta\s+dei\s+diritti\s+fondamentali(?:\s+dell['’]\s?(?:unione(?:\s+europea)?|UE))?"
            r"|\bcarta\s+di\s+nizza\b"
            r"|\b(?:EU\s+)?charter\s+of\s+fundamental\s+rights"
            r"(?:\s+of\s+the\s+(?:european\s+union|EU))?\b"
        ),
        "INT:carta",
        "Carta dei diritti fondamentali dell'UE",
        False,
    ),
    (
        _name(
            r"\bconvenzione\s+europea\s+(?:dei|per\s+la\s+salvaguardia\s+dei)\s+diritti\s+"
            r"dell['’]\s?uomo(?:\s+e\s+delle\s+libertà\s+fondamentali)?\b"
            r"|\beuropean\s+convention\s+on\s+human\s+rights\b"
        ),
        "INT:cedu",
        "CEDU",
        False,
    ),
    (re.compile(r"\bCEDU\b|\bECHR\b"), "INT:cedu", "CEDU", True),
)
# "Costituzione" is the Constitution when something says so: the words before it ("della
# Costituzione", "in Costituzione"), the words after it ("Costituzione italiana"), or an
# article right next to it ("art. 3 Costituzione", "Costituzione, art. 3"). At the head
# of a title ("Art. 1 - Costituzione e denominazione") or with its object after it
# ("Costituzione in mora", "la Costituzione della Società") it is the setting up of a
# company, of an assembly, of a notice of default.
_CONSTITUTION_RE = re.compile(r"\b(?:Costituzione|COSTITUZIONE)\b")
_CONSTITUTION_WORDS_RE = re.compile(
    r"\b(?:la|della|dalla|alla|nella|sulla|in)[^\S\n]+(?:nostra[^\S\n]+)?$", re.IGNORECASE
)
# "La Società in Costituzione": a company that is being set up.
_BEING_SET_UP_RE = re.compile(
    r"\b(?:societ[àa]|ente|associazione|fondazione|consorzio|cooperativa|impresa|comitato"
    r"|s\.?[^\S\n]?r\.?[^\S\n]?l\.?|s\.?[^\S\n]?p\.?[^\S\n]?a\.?)[^\S\n]+in[^\S\n]+$",
    re.IGNORECASE,
)
# The article right before it: "art. 3", "artt. 3, 41", "artt. 3 e 41". "e" and "ed"
# join two numbers only with spaces around them. Without that rule "1e0e0e0" was also 1,
# 0, 0 and 0 joined by "e": the search tried every way of cutting it, and each "e0" nearly
# doubled its time (CodeQL, 30 November 2026).
_CONSTITUTION_ARTICLE_RE = re.compile(
    r"(?:\bartt?\.?|\barticol[oi])[^\S\n]*\d[\w.]*"
    r"(?:(?:[^\S\n]*,[^\S\n]*|[^\S\n]+(?:e|ed)[^\S\n]+)\d[\w.]*)*"
    r"(?:,[^\S\n]*(?:comma|commi|co\.)[^\S\n]*[\w-]+)?,?[^\S\n]+$",
    re.IGNORECASE,
)
_CONSTITUTION_AFTER_RE = re.compile(
    r"[^\S\n]+(?:italiana|repubblicana|della[^\S\n]+repubblica)\b"
    r"|[^\S\n]*(?:,[^\S\n]*)?\(?(?:artt?\.?|articol[oi])[^\S\n]*\d",
    re.IGNORECASE,
)
_CONSTITUTION_OBJECT_RE = re.compile(
    r"[^\S\n]+(?:(?:di|dello|dei|degli|delle)\b|del\b(?![^\S\n]+\d)|dell['’]"
    r"|della\b(?![^\S\n]+repubblica)|in[^\S\n]+(?:mora|giudizio)\b)",
    re.IGNORECASE,
)


def _is_the_constitution(text: str, start: int, end: int) -> bool:
    """Whether "Costituzione" from ``start`` to ``end`` is the Constitution of the Republic."""
    if _CONSTITUTION_AFTER_RE.match(text, end):
        return True
    if _CONSTITUTION_OBJECT_RE.match(text, end):
        return False
    line_start = text.rfind("\n", 0, start) + 1
    window = max(line_start, start - 80)
    if _BEING_SET_UP_RE.search(text, window, start):
        return False
    if _CONSTITUTION_WORDS_RE.search(text, window, start):
        return True
    article = _CONSTITUTION_ARTICLE_RE.search(text, window, start)
    # An article that opens its line is the document's own, and the word its title:
    # "Art. 1 Costituzione e sede".
    return article is not None and bool(text[line_start : article.start()].strip(" \t>#*•"))


# "(di seguito «Regolamento» o «GDPR»)" right after an act: names the document defines.
# Without quotation marks a name is one only after the words that announce it: "(di
# seguito: Decreto)", "(nel seguito, il Regolamento)", "(hereinafter the Regulation)".
# The act may close a title in quotes: "recante la «Disciplina ..., a norma dell'articolo 11
# della legge 29 settembre 2000, n. 300» (di seguito «Decreto»)" (see ``_defined_for``).
_CLOSES_QUOTE_RE = re.compile(r"\s*[»”\"]")
_DEFINITION_RE = re.compile(rf"(?:{_CLOSES_QUOTE_RE.pattern})?\s*\((?P<body>[^()]{{0,200}})\)")
_DEFINED_NAME_RE = re.compile(
    r"[«“\"]\s*(?P<quoted>[^«»“”\"]{2,40}?)\s*[»”\"]"
    r"|(?i:di\s+seguito|nel\s+seguito|in\s+seguito|d['’]ora\s+in\s+(?:poi|avanti)"
    r"|d['’]ora\s+innanzi|hereinafter(?:\s+referred\s+to\s+as)?)(?i:\s+anche)?\s*[:,]?\s*"
    r"(?i:(?:il|lo|la|l['’]|the)\s*)?(?P<plain>[A-ZÀ-Ý][\w'’-]*(?:\s+[A-ZÀ-Ý][\w'’-]*){0,3})"
)
# Where a defined name can start (not inside a word, not right after a quotation
# mark: the definition itself), and what may not follow it.
_NAME_START_RE = re.compile(r"(?<![\w«“\"])\w+")
_NAME_STOP_RE = re.compile(r"[\w»”\"]")

NORMATTIVA_RESOLVER = "https://www.normattiva.it/uri-res/N2Ls?"


@dataclass(frozen=True)
class Act:
    """An act a reference belongs to."""

    # CELEX of an EU act ("32024R1689"); for Italian law "IT:dlgs:2003:196" (kind,
    # year, number), "IT:cc" for a code, "IT:dm:..." for an act the check does not read;
    # "INT:tfue" for a treaty, known by name and not read.
    key: str
    label: str  # how the report names it
    date: str | None = None  # ISO date of an Italian act, when the document writes it

    @property
    def eu(self) -> bool:
        """An act of the Union that EUR-Lex gives by its CELEX."""
        return not self.key.startswith(("IT:", "INT:"))

    @property
    def source(self) -> str:
        """Where the act's text is read: "eurlex" or "normattiva"."""
        return "eurlex" if self.eu else "normattiva"

    @property
    def urn(self) -> str | None:
        """URN:NIR of an Italian act that Normattiva answers to; None for any other act."""
        if self.eu:
            return None
        if self.key in _IT_FIXED:
            return _IT_FIXED[self.key][1]
        parts = self.key.split(":")
        if len(parts) == 4 and parts[1] in _IT_URN_TYPES and parts[2].isdigit():
            annex = _IT_ANNEXES.get((parts[1], parts[2], parts[3]), "")
            return f"urn:nir:stato:{_IT_URN_TYPES[parts[1]]}:{parts[2]};{parts[3]}{annex}"
        return None

    @property
    def identifier(self) -> str:
        """What names the act at its source: the CELEX, or the URN of an Italian act."""
        return self.urn or self.key

    @property
    def not_read(self) -> str | None:
        """Why the check does not read this act; None when it does."""
        if self.eu or self.urn:
            return None
        if self.key.startswith("INT:"):
            return _INT_NOT_READ
        kind = self.key.split(":")[1] if ":" in self.key else ""
        return _IT_NOT_READ.get(kind, "Questo tipo di atto non è tra quelli che il controllo legge")

    @property
    def normattiva_url(self) -> str | None:
        """Normattiva page of an Italian act; None when Normattiva is not asked for it."""
        return NORMATTIVA_RESOLVER + self.urn if self.urn else None


@dataclass(frozen=True)
class _Mention:
    act: Act
    start: int
    end: int


def eu_act(celex: str, written: str | None = None) -> Act:
    """The Act for a CELEX, labelled with its short name when NormaAI knows it."""
    name = ACT_NAMES.get(celex) or OTHER_NAMES.get(celex)
    written = re.sub(r"\s+", " ", written or "").strip()
    if written and name and name.lower() not in written.lower():
        return Act(celex, f"{written} ({name})")
    return Act(celex, written or name or celex)


def italian_act(kind: str, year: str, number: str, date: str | None = None) -> Act:
    """The Act for an Italian act of a kind ("dlgs", "legge", "dl", "dpr", ...)."""
    number = str(int(number))
    label = f"{_IT_KIND_LABELS.get(kind, 'Decreto')} {number}/{year}"
    name = _IT_COMMON_NAMES.get((kind, year, number))
    if name:
        label += f" ({name})"
    return Act(f"IT:{kind}:{year}:{number}", label, date)


def _named_act(key: str) -> Act:
    """The Act behind a name: a code ("IT:cc") or a numbered act ("IT:dlgs:2003:196")."""
    if key in _IT_FIXED:
        return Act(key, _IT_FIXED[key][0])
    _, kind, year, number = key.split(":")
    return italian_act(kind, year, number)


def _full_year(year: str, kind: str) -> str:
    """ "90" gives "1990", "08" gives "2008": the Republic's acts start in 1946."""
    if len(year) == 4:
        return year
    return f"19{year}" if kind == "rd" or int(year) >= 46 else f"20{year}"


def _italian_mention(m: re.Match[str], kinds: tuple[tuple[str, str], ...]) -> _Mention | None:
    """The act written as kind, date, number and year in a match of an act pattern."""
    groups = m.groupdict()
    kind = next(k for k, _ in kinds if groups.get(f"k_{k}"))
    number = groups.get("n1") or groups.get("n2") or groups.get("n3") or groups.get("n4")
    year = groups.get("y1") or groups.get("y2") or groups.get("y3") or groups.get("y4")
    day = groups.get("d1") or groups.get("d2") or groups.get("d3") or groups.get("d6")
    month: int | str | None = (
        groups.get("m1")
        or groups.get("m6")
        or _IT_MONTH_NUMBERS.get((groups.get("m2") or groups.get("m3") or "").lower())
    )
    if not number:  # a decree cited by its date alone
        day, year = groups.get("d5"), groups.get("y5")
        month = _IT_MONTH_NUMBERS.get((groups.get("m5") or "").lower())
    if not year:
        return None
    year = _full_year(year, kind)
    if not 1861 <= int(year) <= 2100:
        return None
    written: str | None = None
    if day and month and 1 <= int(day) <= 31 and 1 <= int(month) <= 12:
        written = f"{year}-{int(month):02d}-{int(day):02d}"
    if number:
        act = italian_act(kind, year, number, written)
    else:
        label = (
            f"{_IT_KIND_LABELS.get(kind, 'Decreto')} del {int(day or 0)}/{int(month or 0)}/{year}"
        )
        act = Act(f"IT:{kind}:{written or year}", label, written)
    return _Mention(act, m.start(), m.end())


# Italian acts as a document in English writes them: "Legislative Decree No. 196/2003",
# "Law No. 300 of 20 May 1970", "Italian Presidential Decree No. 445/2000". A royal
# legislative decree is Spain's.
_EN_MONTHS = {
    name: number
    for number, name in enumerate(
        "january february march april may june july august september october november "
        "december".split(),
        start=1,
    )
}
_EN_KINDS: tuple[tuple[str, str], ...] = (
    ("dlgs", r"legislative\s+decree"),
    ("dl", r"law[\s-]decree|decree[\s-]law"),
    ("dpr", r"presidential\s+decree|decree\s+of\s+the\s+president\s+of\s+the\s+republic"),
    ("rd", r"royal\s+decree"),
    ("legge", r"law"),
)
_IT_EN_ACT_RE = re.compile(
    rf"(?<!royal\s)\b(?P<it>italian\s+)?(?:{_kinds(_EN_KINDS)})\s+(?:no\.?\s*|n\.\s*)?"
    r"(?P<n>\d{1,5})(?:\s*/\s*(?P<y>\d{4})(?!\d|[./]\d)"
    rf"|\s+of\s+(?:(?P<d>\d{{1,2}})\s+(?P<m>{'|'.join(_EN_MONTHS)})\s+)?(?P<y2>\d{{4}})\b)",
    re.IGNORECASE,
)
# The codes as a document in English names them. Other countries have a civil code, a
# consumer code and a constitution too: see ``_italian``.
_EN_NAMES: tuple[tuple[re.Pattern[str], str], ...] = (
    (_name(r"\b(?P<it>Italian\s+)?Civil\s+Code\b"), "IT:cc"),
    (_name(r"\b(?P<it>Italian\s+)?(?:Criminal|Penal)\s+Code\b"), "IT:cp"),
    (
        _name(r"\b(?P<it>Italian\s+)?(?:Code\s+of\s+Civil\s+Procedure|Civil\s+Procedure\s+Code)\b"),
        "IT:cpc",
    ),
    (
        _name(
            r"\b(?P<it>Italian\s+)?"
            r"(?:Code\s+of\s+Criminal\s+Procedure|Criminal\s+Procedure\s+Code)\b"
        ),
        "IT:cpp",
    ),
    (_name(r"\b(?P<it>Italian\s+)Constitution\b"), "IT:cost"),
    (_name(r"\b(?P<it>Italian\s+)?(?:Privacy|Data\s+Protection)\s+Code\b"), "IT:dlgs:2003:196"),
    (_name(r"\b(?P<it>Italian\s+)?Consumer\s+Code\b"), "IT:dlgs:2005:206"),
    (_name(r"\b(?P<it>Italian\s+)Workers['’]\s+Statute\b"), "IT:legge:1970:300"),
)
_ITALY_RE = re.compile(r"\bItal(?:y|ian)\b")
# Other countries, as a document names them: "In Spain, Article 5 of Royal Decree
# 1720/2007", "Portugal: Law No. 58/2019", "French Law No. 78-17".
_COUNTRY_RE = re.compile(
    r"\b(?:Spain|Spanish|Portugal|Portuguese|France|French|Germany|German|Poland|Polish"
    r"|Romania|Romanian|Slovakia|Slovak|Greece|Greek|Netherlands|Dutch|Belgium|Belgian"
    r"|Austria|Austrian|Ireland|Irish|Sweden|Swedish|Denmark|Danish|Finland|Finnish|Hungary"
    r"|Hungarian|Czech(?:ia)?|Bulgaria|Bulgarian|Croatia|Croatian|Slovenia|Slovenian|Estonia"
    r"|Estonian|Latvia|Latvian|Lithuania|Lithuanian|Luxembourg|Malta|Maltese|Cyprus|Cypriot"
    r"|Switzerland|Swiss|United\s+Kingdom|UK|British|Scotland|Scottish|Norway"
    r"|Norwegian|Iceland|Turkey|Turkish|United\s+States|USA|U\.S\.|American|Canada|Canadian"
    r"|Dubai|UAE|Emirates|China|Chinese|Japan|Japanese|India|Indian|Brazil|Brazilian|Russia"
    r"|Russian|Serbia|Serbian|Albania|Albanian|San\s+Marino|Vatican|Federal)\b"
)
# A word with a capital right before the act that is not the beginning of a sentence
# about it: "Greek Law 4624/2019", "Organic Law 3/2018".
_OTHER_COUNTRY_RE = re.compile(
    r"\b(?!(?:The|This|That|Under|By|Of|In|See|With|And|Or|To|From|Per|As|Pursuant|Said|Such)\b)"
    r"[A-Z][a-z]+(?:ish|ch|an|ese|ek|iss|ian|man|ic)[^\S\n]+$"
)


def _english_mentions(text: str) -> list[_Mention]:
    """Italian acts written in English, where the document says they are Italian.

    "Law No. 300/1970" and "the Civil Code" may be any country's. They are Italian acts
    when "Italian" stands before them, and when the country named last before them on the
    line is Italy ("Italy: Legislative Decree No. 196/2003; Portugal: Law No. 58/2019" is
    one of each). With no country on the line, an act with its number is Italian when the
    document names Italy; a code, which has no number to tell it by, only when the
    document names no other country. An act read as another country's stays so wherever
    it is named again.
    """
    found: list[_Mention] = []
    lines = _Lines(text)
    # Where Italy and the other countries are named, found once: the last one before an
    # act on its line is then a bisection, however long the line.
    italy_at = [c.end() for c in _ITALY_RE.finditer(text)]
    abroad_at = [c.end() for c in _COUNTRY_RE.finditer(text)]
    italy, abroad = bool(italy_at), bool(abroad_at)
    settled: dict[str, bool] = {}  # act -> the document says it is Italian

    def last(named: list[int], low: int, high: int) -> int:
        """Where the last of ``named`` between ``low`` and ``high`` ends; -1 when none is there."""
        k = bisect_right(named, high) - 1
        return named[k] if k >= 0 and named[k] > low else -1

    def italian(m: re.Match[str], key: str, numbered: bool) -> bool:
        if m.group("it"):
            settled[key] = True
            return True
        line_start, _ = lines.bounds(m.start())
        if _OTHER_COUNTRY_RE.search(text, max(line_start, m.start() - 24), m.start()):
            settled[key] = False
            return False
        here = last(italy_at, line_start, m.start())
        there = last(abroad_at, line_start, m.start())
        if here >= 0 or there >= 0:
            settled[key] = here > there
        return settled.get(key, italy and (numbered or not abroad))

    for m in _IT_EN_ACT_RE.finditer(text):
        kind = next(k for k, _ in _EN_KINDS if m.group(f"k_{k}"))
        year = m.group("y") or m.group("y2")
        if not 1861 <= int(year) <= 2100:
            continue
        written: str | None = None
        if m.group("d") and 1 <= int(m.group("d")) <= 31:
            month = _EN_MONTHS[m.group("m").lower()]
            written = f"{year}-{month:02d}-{int(m.group('d')):02d}"
        act = italian_act(kind, year, m.group("n"), written)
        if italian(m, act.key, numbered=True):
            found.append(_Mention(act, m.start(), m.end()))
    for pattern, key in _EN_NAMES:
        for m in pattern.finditer(text):
            if italian(m, key, numbered=False):
                found.append(_Mention(_named_act(key), m.start(), m.end()))
    return found


# "il D.Lgs. 231", "il Decreto 231", "la legge 300": an act cited by its number alone.
_IT_NUMBER_ONLY_RE = re.compile(
    rf"{_IT_START}(?:{_kinds(_IT_READ_KINDS)}|(?P<k_decreto>decreto))\s*(?:n\.?\s*)?"
    r"(?P<num>\d{1,5})(?![\d/]|\.\d|\s*(?:/|del\s+\d|dell['’]))\b",
    re.IGNORECASE,
)
# The kinds a bare "decreto" may stand for.
_DECREES = ("dlgs", "dl", "dpr", "dm", "dpcm")


def _number_only(text: str, mentions: list[_Mention]) -> list[_Mention]:
    """ "il D.Lgs. 81" is the legislative decree 81 that the document names in full before.

    Only when it names one act of that kind with that number: the year is never guessed.
    "Il Decreto 231" is the name in use of the decree of 2001 on the liability of
    companies: it stands for it unless the document has named in full, before, another
    legislative decree 231 and not that one (a note on the decree of 2007 against money
    laundering may mean either: no act is given). "Il D.Lgs. 231" is the decree of 2001
    too, unless the document names in full one other legislative decree 231, which it
    then stands for; with two of them named, no act is given.
    """
    # Each act named in full, by its number, with where it is first named.
    known: dict[str, dict[str, tuple[int, Act]]] = {}
    for mention in mentions:
        parts = mention.act.key.split(":")
        if len(parts) == 4 and parts[0] == "IT" and parts[3].isdigit():
            known.setdefault(parts[3], {}).setdefault(mention.act.key, (mention.start, mention.act))
    ends = [mention.end for mention in mentions]  # in order: the mentions do not overlap
    found: list[_Mention] = []
    for m in _IT_NUMBER_ONLY_RE.finditer(text):
        number = str(int(m.group("num")))
        acts = known.get(number, {})
        kind = next(k for k in (*(k for k, _ in _IT_READ_KINDS), "decreto") if m.group(f"k_{k}"))
        of_kind = {
            key: (first, act)
            for key, (first, act) in acts.items()
            if key.split(":")[1] == kind or (kind == "decreto" and key.split(":")[1] in _DECREES)
        }
        if number == "231" and kind in ("dlgs", "decreto"):
            in_use = "IT:dlgs:2001:231"
            decrees = {key: pair for key, pair in acts.items() if key.split(":")[1] == "dlgs"}
            chosen: str | None = None
            if kind == "decreto":
                before = {key for key, (first, _) in decrees.items() if first < m.start()}
                chosen = in_use if not before or in_use in before else None
            elif len(decrees) <= 1:
                chosen = next(iter(decrees), in_use)
            else:
                # Two of them named: the one written in full before on the line, when it
                # is one ("dagli artt. 24 e seguenti del D.Lgs. 231/2001; [...] dall'art.
                # 25-octies del D.Lgs. 231").
                line_start = text.rfind("\n", 0, m.start()) + 1
                on_line: set[str] = set()
                k = bisect_right(ends, m.start()) - 1
                while k >= 0 and ends[k] > line_start and len(on_line) < 2:
                    if mentions[k].act.key in decrees:
                        on_line.add(mentions[k].act.key)
                    k -= 1
                chosen = next(iter(on_line)) if len(on_line) == 1 else None
            if chosen:
                act = decrees[chosen][1] if chosen in decrees else _named_act(chosen)
                found.append(_Mention(act, m.start(), m.end()))
            continue
        same = [act for first, act in of_kind.values() if first < m.start()]
        if len(same) == 1:
            found.append(_Mention(same[0], m.start(), m.end()))
    return found


def _bare(initials: str) -> re.Pattern[str]:
    """The initials of a code without their full stops, not of another country's code."""
    return re.compile(rf"\b(?:{initials})\b(?!\.?(?-i:\s+(?:{_ANOTHER_CODE})))", re.IGNORECASE)


# The initials of a code without their full stops, right after an article: "art. 2043 cc",
# "art. 595 cp", "art. 2087 cod civ". The same for "Cost" without its full stop ("art. 3
# Cost"), in this capital only.
_IT_BARE_INITIALS: tuple[tuple[re.Pattern[str], str], ...] = (
    (_bare(r"cpc|cod\.?\s?proc\.?\s?civ"), "IT:cpc"),
    (_bare(r"cpp|cod\.?\s?proc\.?\s?pen"), "IT:cpp"),
    (_bare(r"cc|cod\.?\s?civ"), "IT:cc"),
    (_bare(r"cp|cod\.?\s?pen"), "IT:cp"),
    (re.compile(r"\bCost\b(?!\.)"), "IT:cost"),
)
# An article of an Italian act with its number, "615 ter" too, and at most its comma.
_BARE_NUMBER = (
    r"\d[\w.\-]*(?:\s(?:bis|ter|quater|quinquies|sexies|septies|octies|novies|decies"
    r"|undecies|duodecies|terdecies|quaterdecies|quinquiesdecies|sexiesdecies)\b)?"
)
# "e" and "ed" join two numbers only with spaces around them, as before "Costituzione".
_ARTICLE_RIGHT_BEFORE_RE = re.compile(
    rf"(?:\bartt?\.?|\barticol[oi])\s*{_BARE_NUMBER}"
    rf"(?:(?:\s*,\s*|\s+(?:e|ed)\s+){_BARE_NUMBER})*"
    r"(?:\s*(?:,\s*)?(?:comm[ai]|co\.)\s*[\w-]+)?\s+$",
    re.IGNORECASE,
)


def _next_to_an_article(text: str, start: int, end: int) -> bool:
    """True when an abbreviation stands by an article: "art. 2043 c.c.", "c.c., art. 2043".

    Also between brackets after the name in full: "Codice dell'amministrazione digitale
    (CAD), artt. 20 e 24".
    """
    before = text[max(0, start - 70) : start]
    if re.search(
        r"(?:\bartt?\.?|\barticol[oi]|\barticles?)\s*\d[^;\n]{0,60}$", before, re.IGNORECASE
    ):
        return True
    return bool(
        re.match(
            r"[\s)\]]*,?\s*(?:artt?\.?|articol[oi]|articles?)\s*\d",
            text[end : end + 18],
            re.IGNORECASE,
        )
    )


def _settle_bare_decrees(mentions: list[_Mention]) -> list[_Mention]:
    """ "il decreto 138/2024" is the decree with that number the document names in full."""
    known: dict[tuple[str, str], set[str]] = {}
    for mention in mentions:
        parts = mention.act.key.split(":")
        if len(parts) == 4 and parts[1] in ("dlgs", "dl", "dpr"):
            known.setdefault((parts[2], parts[3]), set()).add(mention.act.key)
    settled: list[_Mention] = []
    for mention in mentions:
        parts = mention.act.key.split(":")
        same = known.get((parts[2], parts[3]), set()) if len(parts) == 4 else set()
        if len(parts) == 4 and parts[1] == "decreto" and len(same) == 1:
            _, kind, year, number = next(iter(same)).split(":")
            mention = _Mention(italian_act(kind, year, number), mention.start, mention.end)
        settled.append(mention)
    return settled


def _eu_celex(kind: str, a: str, b: str, number_first: bool) -> str | None:
    """CELEX of "Regolamento (UE) 2016/679" (year/number) or "(CE) n. 1907/2006".

    Until 2014 the number came first ("n. 1907/2006"), since 2015 the year does
    ("2016/679"), and documents write "n." before either. After "n." the second
    number is the year when it can be one, unless the first is a year from 2015 on
    ("n. 2019/2088" is number 2088 of 2019). A year of two digits is one of the 1900s,
    from 50 on: "(CEE) n. 2913/92".
    """
    sector = _SECTOR[kind.lower()]
    year_a = len(a) == 4 and 1950 <= int(a) < 2050  # "(CEE) n. 2092/91" is number 2092
    year_b = len(b) == 4 and 1950 <= int(b) < 2050
    if number_first and year_b and not (year_a and int(a) >= 2015):
        number, year = a, b
    elif year_a:
        year, number = a, b
    elif year_b:
        number, year = a, b
    elif len(b) == 2 and int(b) >= 50:
        number, year = a, f"19{b}"
    elif len(b) == 2:
        # "Reg. UE 679/16": the year cut short, read only for the acts NormaAI follows.
        celex = f"3{2000 + int(b)}{sector}{int(a):04d}"
        return celex if celex in ACT_NAMES else None
    else:
        return None
    return f"3{year}{sector}{int(number):04d}"


def _celex_written(m: re.Match[str]) -> str | None:
    """CELEX of a match of ``_EU_NUMBER`` after a kind of act, however the number is written."""
    kind = m.group("kind")
    if m.group("a2"):  # "n. 679 del 2016"
        return _eu_celex(kind, m.group("a2"), m.group("b2"), number_first=True)
    if m.group("a3"):  # "27 aprile 2016, n. 679"
        return _eu_celex(kind, m.group("a3"), m.group("b3"), number_first=True)
    return _eu_celex(kind, m.group("a"), m.group("b"), bool(m.group("n")))


def _act_mentions(text: str) -> list[_Mention]:
    mentions: list[_Mention] = []
    for pattern in (_EU_ACT_RE, _EU_PREFIXED_RE):
        for m in pattern.finditer(text):
            celex = _celex_written(m)
            if celex:
                lead = _EU_ADOPTED_BY_RE.search(text, max(0, m.start() - 36), m.start())
                start = lead.start() if lead else m.start()
                mentions.append(_Mention(eu_act(celex, text[start : m.end()]), start, m.end()))
    for m in _EU_DIRECTIVE_RE.finditer(text):
        kind, year = m.group("kind"), m.group("yy")
        if year is None:
            celex = _eu_celex(kind, m.group("a"), m.group("b"), number_first=False)
        elif _SECTOR[kind.lower()] == "R":  # the number first: "Regolamento 17/62/CEE"
            celex = _eu_celex(kind, year, m.group("nn"), number_first=True)
        else:  # "Direttiva 95/46/CE"; below 50 it is no year ("direttiva 13/93/CE")
            celex = _eu_celex(kind, f"19{year}", m.group("nn"), False) if year >= "50" else None
        if celex:
            mentions.append(_Mention(eu_act(celex, m.group(0)), m.start(), m.end()))
    # "Regolamento 2016/679" without the Union: an act only when its number is that of an
    # act NormaAI follows, or of one the document names in full.
    known = set(ACT_NAMES) | {mention.act.key for mention in mentions}
    for m in _EU_BARE_RE.finditer(text):
        celex = _celex_written(m)
        if celex in known:
            mentions.append(_Mention(eu_act(celex, m.group(0)), m.start(), m.end()))
    for pattern, kinds in ((_IT_ACT_RE, _IT_READ_KINDS), (_IT_OTHER_ACT_RE, _IT_OTHER_KINDS)):
        for m in pattern.finditer(text):
            mention = _italian_mention(m, kinds)
            if mention is not None:
                mentions.append(mention)
    for m in _IT_CIRCULAR_RE.finditer(text):
        mentions.append(_Mention(Act("IT:circ", "Circolare"), m.start(), m.end()))
    for m in _IT_IMPLEMENTING_RE.finditer(text):
        act = Act("IT:dispatt", "Disposizioni di attuazione")
        mentions.append(_Mention(act, m.start(), m.end()))
    for pattern, key, by_an_article in _IT_NAMES:
        for m in pattern.finditer(text):
            if not by_an_article or _next_to_an_article(text, m.start(), m.end()):
                mentions.append(_Mention(_named_act(key), m.start(), m.end()))
    for pattern, key in _IT_BARE_INITIALS:
        for m in pattern.finditer(text):
            if _ARTICLE_RIGHT_BEFORE_RE.search(text, max(0, m.start() - 60), m.start()):
                mentions.append(_Mention(_named_act(key), m.start(), m.end()))
    for m in _CONSTITUTION_RE.finditer(text):
        if _is_the_constitution(text, m.start(), m.end()):
            mentions.append(_Mention(_named_act("IT:cost"), m.start(), m.end()))
    for pattern, key, label, by_an_article in _TREATIES:
        for m in pattern.finditer(text):
            if not by_an_article or _next_to_an_article(text, m.start(), m.end()):
                mentions.append(_Mention(Act(key, label), m.start(), m.end()))
    mentions.extend(_english_mentions(text))
    for pattern, celex in _SHORT_NAMES:
        for m in pattern.finditer(text):
            mentions.append(_Mention(eu_act(celex), m.start(), m.end()))
    for pattern, celex in _SHORT_NAMES_BY_AN_ARTICLE:
        found = [m for m in pattern.finditer(text) if _next_to_an_article(text, m.start(), m.end())]
        if found and not _stands_for_something_else(text, found[0].group()):
            mentions.extend(_Mention(eu_act(celex), m.start(), m.end()) for m in found)
    mentions = _settle_bare_decrees(_drop_overlaps(mentions))
    mentions = _drop_overlaps(mentions + _number_only(text, mentions))
    defined, written = _defined_names(text, mentions)
    # A name the document defines for an act is that act, also when it is the name in use
    # of another: "il d.lgs. 231/2007 (di seguito «Decreto 231»)".
    theirs = {(m.start, m.end): m.act.key for m in defined}
    theirs.update(written)
    mentions = [m for m in mentions if theirs.get((m.start, m.end), m.act.key) == m.act.key]
    # "UK GDPR" is the law of another country, not the regulation of the Union.
    mentions = [m for m in mentions if not _UK_BEFORE_RE.search(text, max(0, m.start - 4), m.start)]
    return _without_replaced_standards(text, _drop_overlaps(mentions + defined))


_UK_BEFORE_RE = re.compile(r"\bUK[\s-]$")
_ESRS = "32023R2772"
# The delegated regulations whose annex replaces the standards in annex I of 2023/2772:
# 2026/1563, art. 1, point 1, read on EUR-Lex.
_ESRS_REPLACED_BY = frozenset({"32026R1563"})
# The number of a standard: "ESRS 1", "ESRS 2", "ESRS E1" to "E5", "S1" to "S4", "G1".
_STANDARD_NUMBER_RE = re.compile(r"[^\S\n]?(?:[12]|E[1-5]|S[1-4]|G1)\b")


def _without_replaced_standards(text: str, mentions: list[_Mention]) -> list[_Mention]:
    """``mentions`` without "ESRS 1", "ESRS E1" after a regulation that replaces the ESRS.

    "Regolamento delegato (UE) 2026/1563: considerando 2, articoli da 1 a 3, allegato I
    (ESRS 1, punto 2)": the standard is one of that regulation's annex, not regulation
    2023/2772 that it amends. Alone, or after another act, "ESRS 1" stays 2023/2772,
    whose annex I holds it.
    """
    kept: list[_Mention] = []
    replaced = False  # a regulation that replaces the ESRS named on the line so far
    last = 0
    for m in mentions:
        if text.find("\n", last, m.start) != -1:
            replaced = False
        last = m.start
        if (
            replaced
            and m.act.key == _ESRS
            and m.end - m.start == 4
            and _STANDARD_NUMBER_RE.match(text, m.end)
        ):
            continue
        replaced = replaced or m.act.key in _ESRS_REPLACED_BY
        kept.append(m)
    return kept


def _drop_overlaps(mentions: list[_Mention]) -> list[_Mention]:
    """Keep the longest mention where two overlap ("Regolamento (UE) 2016/679" over "GDPR")."""
    kept: list[_Mention] = []
    for m in sorted(mentions, key=lambda x: (x.start, -(x.end - x.start))):
        if kept and m.start < kept[-1].end:
            continue
        kept.append(m)
    return kept


# Between an act and the bracket that defines its name, the words of its title at most:
# "Regulation (EU) 2024/1689 laying down harmonised rules on artificial intelligence (the
# "AI Act" or the "Regulation")". The words must begin as a title does, and a name read
# across them must look like the name of an act: "il Regolamento (UE) 2016/679 si applica
# al fornitore (di seguito «Fornitore»)" defines no name for the regulation. The numbers
# of the acts that a title amends have brackets of their own: "(CE) n. 300/2008".
_ORG_CLOSED = r"(?-i:UE|EU|CE|EC|CEE|EEC|Euratom|PESC|CFSP)(?:,[^\S\n]?Euratom)?\)"
_TITLE_GAP_RE = re.compile(
    r",?[^\S\n]*(?:del[^\S\n]+parlamento|of[^\S\n]+the[^\S\n]+european[^\S\n]+parliament"
    r"|del[^\S\n]+\d|of[^\S\n]+\d|laying[^\S\n]+down|relativ[oa][^\S\n]+a|concerning\b"
    r"|on[^\S\n]+|recante\b|che[^\S\n]+(?:stabilisce|istituisce|fissa)\b|establishing\b"
    r"|sul(?:l[ao'’]|lo)?[^\S\n]*|in[^\S\n]+materia[^\S\n]+di\b|per[^\S\n]+quanto[^\S\n]+riguarda\b"
    r"|as[^\S\n]+regards\b)"
    rf"(?:[^();\n]|\({_ORG_CLOSED}){{0,900}}?(?=\((?!{_ORG_CLOSED}))",
    re.IGNORECASE,
)
_REPEALS_RE = re.compile(
    r"(?:abroga|sostituisce|modifica|repealing|replacing|amending)\s+"
    r"(?:(?:la|il|lo|l['’]|del(?:la|lo|l['’])?|the)\s*)?$",
    re.IGNORECASE,
)
# A name a document defines stands for an act only when it can be the name of one: it has
# a word for an act ("Regolamento", "Decreto 231", "Codice Privacy", "the Act", "Normativa
# Privacy") or is made of initials ("GDPR", "TUF", "NIS 2"). "(di seguito «Modello»)",
# "(di seguito, il «Gestore»)", "(the "Supplier")" after an act define what the sentence is
# about, not the act: read as its names, every "Gestore" of the document became the decree.
_ACT_WORD_RE = re.compile(
    r"(?<![^\W\d_])(?:regolament[oi]|regulations?|direttiv[ae]|directives?|decret[oi]|decrees?"
    r"|codic[ei]|codes?|legg[ei]|laws?|statut[oi]|statutes?|testo\s+unico|acts?|normativa"
    r"|disciplina|ordinanz[ae]|trattat[oi]|treat(?:y|ies)|convenzion[ei]|conventions?|carta"
    r"|charter)(?![^\W\d_])"
    r"|(?<![^\W\d_])(?:reg|dir|d\.\s?lgs|d\.\s?l|d\.\s?p\.\s?r|t\.\s?u|l)\.",
    re.IGNORECASE,
)
_INITIALS_NAME_RE = re.compile(r"[a-z]?[A-Z][A-Z0-9]{1,7}(?:[\s-]?\d{1,2})?")
# A name for several acts together is the name of none of them: "il Regolamento (UE)
# 2016/679 e il d.lgs. 196/2003 (di seguito, congiuntamente, la «Normativa Privacy»)".
_TOGETHER_RE = re.compile(
    r"\b(?:congiuntamente|collettivamente|nel\s+(?:loro\s+)?complesso|insieme|collectively"
    r"|together|jointly)\b",
    re.IGNORECASE,
)
# Words that initials leave out: "Organismo di Vigilanza" is "OdV" or "ODV".
_SMALL_WORDS = frozenset(
    "di del dello della dei degli delle e ed il lo la i gli le per in a da su con of the and "
    "for to on in".split()
)
# A name defined before its act: '"Regulation" means Regulation (EU) 2016/679', "per
# «Regolamento» si intende il Regolamento (UE) 2016/679", "«GDPR»: il Regolamento ...".
_MEANS_BEFORE_RE = re.compile(
    r"[«“\"](?P<name>[^«»“”\"\n]{2,40})[»”\"][^\S\n]*"
    r"(?:means|shall[^\S\n]+mean|refers[^\S\n]+to|indica|significa|si[^\S\n]+intende|è|:)"
    r"[^\S\n]*(?:(?:the|il|lo|la|l['’])[^\S\n]*)?$",
    re.IGNORECASE,
)


def _names_an_act(name: str, before: str) -> bool:
    """Whether a name a document defines next to an act can be the name of that act.

    ``before`` is the text before the act, on its line. Initials that spell the first
    letters of words written there are the short form of those words ("Data Processing
    Agreement ... (the "DPA")"), unless those words name an act ("Digital Services Act").
    Initials already written there are somebody's name: "ACME S.p.A., titolare ai sensi
    del Regolamento (UE) 2016/679 (di seguito «ACME»)". The initials of a role or of a
    paper are no act's: "under Article 35 of the GDPR (the "DPIA")".
    """
    if _ACT_WORD_RE.search(name):
        return True
    if not _INITIALS_NAME_RE.fullmatch(name) or name in _NOT_CAPITALS:
        return False
    if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", before, re.IGNORECASE):
        return False
    letters = [c.lower() for c in name if c.isalpha()]
    words = [w for w in re.findall(r"[^\W\d_]+", before[-240:]) if w.lower() not in _SMALL_WORDS]
    firsts = [w[0].lower() for w in words]
    for at in range(len(firsts) - len(letters) + 1):
        if len(letters) > 1 and firsts[at : at + len(letters)] == letters:
            return bool(_ACT_WORD_RE.search(" ".join(words[at : at + len(letters)])))
    return True


_SPELLED_AFTER_RE = re.compile(r"[»”\"]?[^\S\n]*\((?P<words>[^()\n]{5,80})\)")
_SPELLED_BEFORE_RE = re.compile(r"(?P<words>[^()\n]{5,90})\([^()\n]{0,40}$")
_CLOSED_RE = re.compile(r"[»”\"]?[^\S\n]*\)")
_AGREEMENT_RE = re.compile(
    r"\b(?:agreement|contract|accordo|contratto)\b[^()\n]{0,40}\b(?:dati|data)\b", re.IGNORECASE
)


def _stands_for_something_else(text: str, initials: str) -> bool:
    """Whether the document says that the initials of an act are those of something else.

    "Data Sharing Agreement (DSA)", "DMA (Direct Marketing Agreement)": from then on, and
    before, the DSA of the document is not the Digital Services Act. The words are those the
    initials spell, or are an agreement on data in another language ("accordo sui dati (DSA)"),
    not "DSA (accordo politico del 23 aprile 2022)".
    """
    if not initials.isupper():
        return False
    letters = list(initials.lower())
    for m in re.finditer(rf"(?<!\w){re.escape(initials)}(?!\w)", text):
        after = _SPELLED_AFTER_RE.match(text, m.end())
        before = None
        if after is None and _CLOSED_RE.match(text, m.end()):
            before = _SPELLED_BEFORE_RE.search(text, max(0, m.start() - 140), m.start())
        if after is None and before is None:
            continue
        words = re.findall(r"[^\W\d_]+", (after or before).group("words"))  # type: ignore[union-attr]
        words = [w for w in words if w.lower() not in _SMALL_WORDS]
        words = words[:6] if after else words[-6:]
        firsts = [w[0].lower() for w in words]
        spelled = firsts[: len(letters)] if after else firsts[-len(letters) :]
        named = " ".join(words)
        if (spelled == letters or _AGREEMENT_RE.search(named)) and not _ACT_WORD_RE.search(named):
            return True
    return False


# A name for several acts: "the GDPR and the Italian Privacy Code (the "Data Protection
# Laws")" names both, and is the name of neither.
_COLLECTIVE_NAME_RE = re.compile(
    r"\b(?:laws|regulations|rules|acts|directives|codes|decrees|statutes|legislation|leggi"
    r"|regolamenti|decreti|direttive|norme|normativ[ae]|disposizioni|codici|disciplina)\b",
    re.IGNORECASE,
)
# A name alone in the brackets after an act, without the words that announce it: "d.P.R.
# 380/2001 (TUE)", "d.lgs. 138/2024 (decreto NIS)". It has a capital somewhere: "(testo
# unico)" and "(antiriciclaggio)" say what the act is, not how the document calls it.
_BARE_NAME_RE = re.compile(r"[^\W\d_][\w'’.-]*(?:[^\S\n]+[\w'’.-]+){0,3}")
# Initials right before the brackets an act stands in: "TUE (d.P.R. 380/2001)".
_INITIALS_BEFORE_RE = re.compile(r"(?<![\w.])(?P<name>[A-Z][A-Z0-9]{1,7})[^\S\n]*\([^\S\n]*$")
# The name in words before those brackets: "il Codice dei contratti pubblici (d.lgs.
# 36/2023)", "Decreto Whistleblowing (d.lgs. 24/2023)", "the Whistleblowing Decree
# (Legislative Decree No. 24/2023)". It begins, or in English ends, with a word for an act
# written with its capital.
_NAMED_KIND_RE = re.compile(
    r"(?<![\w.])(?:Codice|Decreto|Legge|Regolamento|Direttiva|Statuto|Testo[^\S\n]+[Uu]nico)\b"
)
_NAME_TAIL_RE = re.compile(r"(?:[^\S\n]+[^\s,;:.()\[\]«»“”\"]+){1,6}?[^\S\n]*\([^\S\n]*")
_ENGLISH_NAME_BEFORE_RE = re.compile(
    r"(?<![\w.])(?P<name>(?:[A-Z][\w'’-]*[^\S\n]+){1,4}"
    r"(?:Code|Act|Law|Decree|Regulation|Directive|Statute))[^\S\n]*\([^\S\n]*$"
)


def _name_before_brackets(text: str, low: int, start: int) -> tuple[str, int] | None:
    """The name in words written right before the brackets that open before ``start``."""
    if not text[max(low, start - 3) : start].rstrip(" \t").endswith("("):
        return None  # no bracket opens there: nothing to read back
    low = max(low, start - 90)
    for kind in reversed(list(_NAMED_KIND_RE.finditer(text, low, start))):
        if _NAME_TAIL_RE.fullmatch(text, kind.end(), start):
            return text[kind.start() : text.rindex("(", kind.end(), start)].rstrip(), kind.start()
    english = _ENGLISH_NAME_BEFORE_RE.search(text, low, start)
    if english is None:
        return None
    # "The Whistleblowing Decree (...)" at the head of a sentence: the name is without it.
    lead = re.match(r"(?:The|This|That|Under|See|In|Of|By)\s+", english.group("name"))
    skip = lead.end() if lead else 0
    name = english.group("name")[skip:]
    return (name, english.start("name") + skip) if " " in name else None


# The first word of a name that says whose it is, when the name is defined right after the
# law that converts a decree-law: the decree-law's ("Decreto Cura Italia", "D.L. Rilancio")
# or the law's ("Legge di conversione", "Conversion Law").
_DECREE_OR_LAW_RE = re.compile(
    r"\b(?:(?P<decree>decret[oi]|decree|d\.[^\S\n]?l\.|dl)|legge|law|conversione|conversion)"
    r"(?!\w)",
    re.IGNORECASE,
)


# How far back the act may be whose title names the one next to the brackets.
_TITLE_CHARS = 900
# The kind of act that the first of a name's words for one says: "Regolamento", "Decreto NIS".
# A "Legge" may be any Italian act.
_SAID_KIND_RE = re.compile(
    r"\b(?:(?P<regulation>regolamento|regulation)|(?P<directive>direttiva|directive)"
    r"|(?P<decree>decreto|decree)|(?P<code>codice|testo\s+unico|code)|(?P<law>legge|law))\b",
    re.IGNORECASE,
)
_SAID_KINDS = {
    "regulation": ("R",),
    "directive": ("L",),
    "decree": ("dlgs", "dl", "dpr", "dm", "dpcm", "rd"),
    "code": ("dlgs", "dpr", "rd"),
}


def _is_a(act: Act, kinds: tuple[str, ...]) -> bool:
    """Whether the act is of one of the kinds: a letter of the CELEX, or an Italian kind."""
    kind = act.key.split(":")[1] if act.key.startswith("IT:") else act.key[5:6]
    return kind in kinds


def _title_after(text: str, mentions: list[_Mention], i: int) -> tuple[int, list[int]] | None:
    """Where the title of act ``i`` ends, at a bracket, and which mentions it names.

    A title names the acts that it amends or repeals: "Direttiva (UE) 2022/2464 ..., che
    modifica il regolamento (UE) n. 537/2014, la direttiva 2004/109/CE e la direttiva
    2013/34/UE per quanto riguarda ...". None when no title follows the act, or when an
    act is named there for another reason.
    """
    act = mentions[i].act
    gap = _TITLE_GAP_RE.match(text, mentions[i].end)
    if gap is None or re.search(r"[.!?]\s+[A-ZÀ-Ý]", gap.group()):
        return None
    named: list[int] = []
    for j in range(i + 1, len(mentions)):
        other = mentions[j]
        if other.start >= gap.end():
            break
        if other.act.key == act.key:
            continue
        listed = named == [*named[:-1], j - 1] and _LIST_GAP_RE.fullmatch(
            text, mentions[j - 1].end, other.start
        )
        if not listed and not _REPEALS_RE.search(text, mentions[i].end, other.start):
            return None
        named.append(j)
    return gap.end(), named


def _act_with_the_title(text: str, mentions: list[_Mention], i: int) -> _Mention | None:
    """The act of the Union whose title names mention ``i``, an older act that it amends or
    repeals: "la Direttiva (UE) 2022/2555 ..., che abroga la direttiva (UE) 2016/1148"."""
    key = mentions[i].act.key
    for j in range(i - 1, -1, -1):
        before = mentions[j]
        if mentions[i].start - before.end > _TITLE_CHARS or not key.startswith("3"):
            break
        if not before.act.key.startswith("3") or before.act.key[1:5] < key[1:5]:
            continue
        title = _title_after(text, mentions, j)
        if title and i in title[1]:
            return before
    return None


# What stands between "repealing" and the act or its number: "la precedente direttiva", "the 1995
# Data Protection Directive". Not "alcune norme della direttiva", "parts of Directive".
_TO_ITS_NUMBER = (
    r"\s{1,3}(?:(?:la|il|lo|del(?:la|lo)?|the)\s{1,3}|(?:del)?l['’]\s?)?"
    r"(?:(?!(?:of|in|to|by|with|from|and|or|di|da|con|per|e|ed|o|(?:a|da|de|ne|su)(?:l|llo|lla|i|gli|lle?))\b)"
    r"[^\W\d_]{2,20}\s{1,3}|\d{4}\s{1,3}){0,4}"
)
_ENDED = r"(?:abroga(?:to)?|sostitui(?:sce|to)|repeal(?:s|ed)|replace[sd]|supersede[sd])"
# "abroga", "ha abrogato e sostituito", "has formally repealed".
_HAS_ENDED = (
    rf"(?:(?:ha|has)\s{{1,3}})?(?:[^\W\d_]{{3,20}}(?:mente|ly)\s{{1,3}})?{_ENDED}"
    rf"(?:\s{{1,3}}(?:e|and)\s{{1,3}}{_ENDED})?"
)
_ENDS = rf"(?:modifica\s{{1,3}}e\s{{1,3}})?{_HAS_ENDED}"
_THAT_ENDED = (
    rf"(?:che|which|that)\s{{1,3}}{_HAS_ENDED}"
    r"|(?<!without\s)(?<!not\s)(?:repealing|replacing|superseding)|(?<!non\s)(?:abrogando|sostituendo)"
    r"|recante\s{1,3}(?:modifica\s{1,3}e\s{1,3}(?:successiva\s{1,3})?)?abrogazione"
)
# What can stand right after an act: the bracket it is in, or its name in brackets.
_ITS_BRACKET = r"\)?(?:\s?\([^()]{1,80}\))?\s{0,3}"
# Who adopted it and when: "del Parlamento europeo e del Consiglio, del 20 febbraio 2008".
_ADOPTED = (
    r"(?:del|della|of\s{1,3}the)\s{1,3}(?:parlamento|consiglio|commissione|european|council"
    r"|commission)\b[^.;:()]{0,80}?\b\d{4}\s?,?"
)
# Words right before an act that another one ends, in its title: "Regulation (EU) 2016/679
# [...], repealing Directive 95/46/EC", "il GDPR, che ha sostituito la direttiva 95/46/CE".
_ENDED_BY_A_TITLE_RE = re.compile(rf"\b(?:{_THAT_ENDED}){_TO_ITS_NUMBER}$", re.IGNORECASE)
# Or all the words between the two: "il GDPR, che disciplina i dati e abroga la direttiva".
_WHICH_ENDED_IT_RE = re.compile(
    rf"{_ITS_BRACKET}(?:{_ADOPTED}[^;:]{{1,500}}?|,?\s{{1,3}}(?:che|which|that)\s[^.;:]{{1,200}}?)"
    rf"\s(?:e|ed|and)\s{{1,3}}(?:{_ENDS}|(?P<effect>attua|recepisce|implements|transposes))"
    rf"{_TO_ITS_NUMBER}",
    re.IGNORECASE,
)
# The same after an act that the title has already named: "che modifica la direttiva
# 70/156/CEE e abroga la direttiva 71/127/CEE".
_AND_ENDS_RE = re.compile(
    rf"[^.;:]{{0,200}}?\s(?:e|ed|and)\s{{1,3}}{_ENDS}{_TO_ITS_NUMBER}", re.IGNORECASE
)
# Right after an act that repeals another one by itself, also at the end of a list: "[...] che
# modifica la direttiva 2000/31/CE, e il regolamento (UE) 2016/679, che abroga la direttiva
# 95/46/CE", or "che disciplina i dati e abroga". The title of the first one would say "e che
# abroga", or have a comma: "la direttiva (UE) 2018/1972, che istituisce il codice, e abroga".
_THAT_REPEALS_RE = re.compile(
    rf"{_ITS_BRACKET}(?:,\s{{0,3}})?(?:(?:{_THAT_ENDED})\b|(?:che|which|that)\s[^.;:]{{1,200}}?[^\s,]"
    rf"\s{{1,3}}(?:e|and)\s{{1,3}}{_HAS_ENDED}\b)",
    re.IGNORECASE,
)
# What says that a law of a State puts an act of the Union into effect: "la legge 52/1996,
# recante attuazione della direttiva 93/13/CEE", "il D.Lgs. 138/2024 (recepimento della
# direttiva NIS2)". Only right after that law, or after a clause between commas: "il D.Lgs.
# 138/2024 fissa le modalità di attuazione della direttiva NIS2, art. 21" is about the
# directive, and so is "applica il D.Lgs. 138/2024 in attuazione della direttiva".
_PUTS_INTO_EFFECT = (
    r"(?:che\s{1,3}(?:ha\s{1,3}(?:recepito|attuato)|recepisce|attua)"
    r"|(?:which|that)\s{1,3}(?:has\s{1,3})?(?:transpose[sd]|implement(?:s|ed))"
    r"|transposing|implementing\s{1,3}the|attuativo"
    r"|(?:(?:di|recante(?:\s[^.,;:()]{1,40}?)?)\s{1,3}(?:l['’])?)?(?:attuazione|recepimento))"
)
# The first word of the title of such a law: "Regolamento recante norme di attuazione della".
_ITS_HEAD = r"(?:regolamento|testo\s{1,3}unico|norme|disposizioni|modalità|misure)"
_PUT_INTO_EFFECT_RE = re.compile(
    rf"{_ITS_BRACKET}(?:(?:(?P<clause>,\s[^,;:()]{{1,80}}),|[,(–-])?\s{{0,3}}{_PUTS_INTO_EFFECT}"
    rf"|[,(–-]\s{{0,3}}{_ITS_HEAD}(?:\s[^.,;:()]{{1,40}}?)?\s{{1,3}}(?:l['’])?{_PUTS_INTO_EFFECT}"
    r"|[,(]\s{0,3}(?:(?:(?:come\s{1,3})?modificat|emanat|adottat|approvat)[oa]\s{1,3})?in\s{1,3}(?:attuazione|recepimento))"
    rf"{_TO_ITS_NUMBER}",
    re.IGNORECASE,
)
_THAT_PUTS_INTO_EFFECT_RE = re.compile(rf"\b{_PUTS_INTO_EFFECT}{_TO_ITS_NUMBER}$", re.IGNORECASE)
# The name of a law before "che abroga": "la legge che abroga", "il decreto in vigore, che
# abroga", "the ePrivacy Regulation replacing", "the national rules replacing". Not in "... il
# codice doganale dell'Unione e che abroga": there the title goes on.
_ITS_ADJECTIVES = (
    r"(?:(?:nuov[oa]|new|general[ei]?|eu|ue|europe[oa]|european|italian[oa]?)\s{1,3}){0,2}"
)
_A_LAW_THAT_RE = re.compile(
    r"(?P<the>\b(?:(?:il|lo|la|i|gli|le|una?|the|an?|(?:a|da|de|ne|su)(?:l|llo|lla|i|gli|lle))\s{1,3}"
    rf"|(?:(?:a|da|de|ne|su)ll|l|un)['’]\s?){_ITS_ADJECTIVES}"
    r"(?P<name>(?:(?!(?:and|dire)\b)[^\W\d_]{2,20}\s{1,3}){0,3}))?"
    rf"(?:{_SAID_KIND_RE.pattern}|\b(?:normativa|disciplina|provvedimento|norma|atto|testo"
    r"|strumento|regolamentazione|misura|quadro|riforma|laws|rules|act|statute|text|legislation"
    r"|framework|instrument|measure|reform)\b)"
    r"(?(the)(?:[^;:]{0,60}[^\s,;:](?<!\se)(?<!\sand))?|(?:\s{1,3}(?!and\b)[^\W\d_]{2,20}){0,3})"
    r"\s{0,3}(?P<comma>,)?\s{0,3}$",
    re.IGNORECASE,
)
_PROPOSAL_RE = re.compile(r"\b(?:propost[ae]|proposals?)\b", re.IGNORECASE)
# That name is the act's own after these words: "il GDPR è la legge che ha sostituito", "il
# GDPR, cioè il regolamento che", "Regulation (EU) 2023/1230, the Machinery Regulation, which".
_CALLED_RE = re.compile(
    r"[\s,(]{0,4}(?P<verb>(?:(?:è|e['’])(?:\s{1,3}(?:diventat[oa]|stat[oa]|ora))?|is|was|became"
    r"|costituisce|rappresenta|cioè|ossia|vale\s{1,3}a\s{1,3}dire|not[oa]\s{1,3}come"
    r"|known\s{1,3}as|namely),?\s{1,3})?"
    rf"{_ITS_ADJECTIVES}",
    re.IGNORECASE,
)
# Not after "oltre" or "visti": "oltre al GDPR, il regolamento ePrivacy che sostituisce".
_BESIDES_RE = re.compile(
    r"\b(?:oltre|accanto|insieme|vist[ie]|alongside|besides|in\s{1,3}addition|together\s{1,3}with)\b"
    r"[^.;,]{0,20}$",
    re.IGNORECASE,
)
# An act that a title amends, or that another law repeals.
_AMENDED_BY_A_TITLE_RE = re.compile(
    rf"\b(?:modifica|amending|abroga|sostituisce|repealing|replacing){_TO_ITS_NUMBER}$",
    re.IGNORECASE,
)
# A line break in a title: not an empty line, that ends a paragraph.
_LINE_BREAK_RE = re.compile(r"(?<!\n)\n(?![^\S\n]*\n)")


def _in_the_title_of(text: str, before: _Mention, between: str, *, inside: bool) -> bool:
    """Whether ``between``, the words from act ``before`` to the next act, say that its title
    names that one: it repeals it, or it is a law that puts it into effect. ``inside``: a title
    has already named ``before``.

    Not when they speak of another law: "oltre al GDPR, la legge che attua la direttiva
    2002/58/CE, art. 5, par. 3", "Implementing Regulation (EU) 2024/2690, implementing the NIS2
    Directive, Article 21(5)".
    """
    of_a_state = before.act.key.startswith("IT:")
    put = _PUT_INTO_EFFECT_RE.fullmatch(between) if of_a_state else None
    if put and not _SAID_KIND_RE.search(put.group("clause") or ""):
        return True
    last = max(0, len(between) - 80)
    ended = _ENDED_BY_A_TITLE_RE.search(between, last)
    tie = ended or (_THAT_PUTS_INTO_EFFECT_RE.search(between, last) if of_a_state else None)
    if tie is None:
        also = _WHICH_ENDED_IT_RE.fullmatch(between)
        if also is None:
            return inside and bool(_AND_ENDS_RE.fullmatch(between))
        return of_a_state or not also.group("effect")
    law = _A_LAW_THAT_RE.search(between, max(0, tie.start() - 100), tie.start())
    if law is None:
        return ended is not None and not _PROPOSAL_RE.search(between, 0, tie.start())
    kinds = next((kinds for name, kinds in _SAID_KINDS.items() if law.group(name)), ())
    if of_a_state and law.group("regulation"):
        kinds = ("dpr", "dm", "dpcm")  # "D.P.R. 357/1997, il regolamento che attua"
    called = _CALLED_RE.fullmatch(between, 0, law.start())
    if called is None or (kinds and not _is_a(before.act, kinds)):
        return False
    if kinds and law.group("name") and not (called.group("verb") or law.group("comma")):
        return False  # "the GDPR, the ePrivacy Regulation replacing"
    return not _BESIDES_RE.search(text, max(0, before.start - 40), before.start)


def _named_by_titles(text: str, mentions: list[_Mention]) -> dict[_Mention, _Mention]:
    """The acts that the title of another act names, each with that other act.

    "Il regolamento (UE) 2016/679, che abroga la direttiva 95/46/CE, all'art. 33": the article
    is of the regulation, and a document that names no other act is about the regulation. An
    article is of an act that a title names only when it says so ("art. 7 della direttiva
    95/46/CE"). The acts that a title amends count when it repeals one too: "recante modifica
    del regolamento (UE) n. 910/2014 [...] e che abroga la direttiva (UE) 2016/1148". Alone they
    do not: an article after an act that amends is of the act amended (see ``_link_acts``).
    """
    named: dict[_Mention, _Mention] = {}
    amended: dict[_Mention, _Mention] = {}
    for before, act in pairwise(mentions):
        between = text[before.end : min(act.start, before.end + _TITLE_CHARS + 1)]
        between = _LINE_BREAK_RE.sub(" ", between)
        if len(between) > _TITLE_CHARS or _crosses_sentence(between):
            amended.clear()
            continue
        whole = named.get(before) or amended.get(before) or before
        if _THAT_REPEALS_RE.match(text, act.end) and _LIST_GAP_RE.fullmatch(between):
            amended.clear()
        elif _in_the_title_of(
            text, before, between, inside=before in named or before in amended
        ) or (
            # Its own name after it: "la direttiva (UE) 2022/2555 (NIS2)".
            before in named
            and act.act.key == before.act.key
            and _OWN_NAME_GAP_RE.fullmatch(between)
        ):
            named[act] = whole
            named.update(amended)
            amended.clear()
        elif _AMENDED_BY_A_TITLE_RE.search(between, max(0, len(between) - 80)) or (
            before in amended and _AMENDED_TOO_RE.fullmatch(between)
        ):
            amended[act] = whole
        else:
            amended.clear()
    return named


def _of_before_1999(act: Act) -> bool:
    """Whether it is an act of the Union with a year of two digits: "95/46/CE"."""
    return act.key.startswith("3") and act.key[1:5] < "1999"


def _with_another(text: str, mentions: list[_Mention]) -> tuple[set[_Mention], set[_Mention]]:
    """The acts of the Union of before 1999 that a sentence names with another act: those
    after it and those before it.

    "Il GDPR, a differenza della direttiva 95/46/CE, prevede all'art. 20 la portabilità",
    "Rispetto alla direttiva 95/46/CE, il GDPR introduce [...]": they are named, most often, to
    say something of the other act. Not two acts side by side ("il GDPR e la direttiva
    95/46/CE"), where nothing says which one an article is of. One in brackets is not at the
    side of the act before them: "D.Lgs. 206/2005 (direttiva 93/13/CEE)".
    """
    groups: list[list[_Mention]] = []
    for act in mentions:
        last = groups[-1][-1] if groups else None
        if (
            last is not None
            and _LIST_GAP_RE.fullmatch(text, last.end, act.start)
            and not _A_BRACKET_RE.search(text, last.end, act.start)
            and not (_of_before_1999(last.act) and _A_COMMA_RE.fullmatch(text, last.end, act.start))
        ):
            groups[-1].append(act)
        else:
            groups.append([act])
    after: set[_Mention] = set()
    before: set[_Mention] = set()
    for found, order in ((after, groups), (before, groups[::-1])):
        other: list[_Mention] | None = None
        for group in order:
            if not all(_of_before_1999(m.act) for m in group):
                other = group
            elif other is not None:
                start, end = sorted((other, group), key=lambda acts: acts[0].start)
                gap = text[start[-1].end : min(end[0].start, start[-1].end + _TITLE_CHARS) + 1]
                if len(gap) <= _TITLE_CHARS and not _crosses_sentence(_LINE_BREAK_RE.sub(" ", gap)):
                    found.update(group)
    return after, before


def _defined_for(text: str, mentions: list[_Mention], i: int, name: str) -> Act | None:
    """The act that ``name``, defined in the brackets after mention ``i``, is defined for.

    "D.Lgs. 196/2003, come modificato dal D.Lgs. 101/2018 (di seguito «Codice Privacy»)":
    the name is the amended act's, not the amending one's. After the law that converts a
    decree-law the name's words say whose it is: "(di seguito «Decreto Cura Italia»)" is the
    decree-law's, "(la «Legge di conversione»)" the law's; a name that says neither ("(di
    seguito «DCI»)") is defined for no act: None. After a title the name is that of the act
    with the title, not of the last act named in it; and a "Decreto" is not a law or a
    directive: "D.Lgs. 231/2001, recante ..., a norma dell'articolo 11 della legge
    300/2000 (di seguito «Decreto»)".
    """
    mention = mentions[i]
    # The name after a title in quotes is not that of an act named inside the quotes.
    alone = None if _CLOSES_QUOTE_RE.match(text, mention.end) else mention.act
    if not i:
        return alone
    before = mentions[i - 1]
    titled = _act_with_the_title(text, mentions, i) or mention
    said = _SAID_KIND_RE.search(name)
    kinds = _SAID_KINDS.get((said.lastgroup if said else None) or "", ())
    if not kinds or _is_a(titled.act, kinds):
        if titled is not mention:
            return titled.act
    elif not _is_a(mention.act, kinds):
        for other in reversed(mentions[:i]):
            if _SENTENCE_CROSSED_RE.search(text, other.end, mention.start):
                break
            if _is_a(other.act, kinds):
                return other.act
    if (
        alone is None
        or before.end < mention.start - 120
        or "\n" in text[before.end : mention.start]
    ):
        return alone
    low = max(0, mention.start - 120)
    if _AMENDING_BEFORE_RE.search(text, low, mention.start):
        return before.act
    if _CONVERTING_BEFORE_RE.search(text, low, mention.start):
        says = _DECREE_OR_LAW_RE.search(name)
        if says is None:
            return None
        return before.act if says.group("decree") else mention.act
    return mention.act


def _act_of_the_name(name: str) -> str | None:
    """The act of the Union that ``name`` is the name in use of, when it is of one only."""
    for pattern, celex in (*_SHORT_NAMES, *_SHORT_NAMES_BY_AN_ARTICLE):
        if celex in _NAMES_OF_ONE_ACT and pattern.fullmatch(name):
            return celex
    return None


def _definitions_after(text: str, mentions: list[_Mention], i: int) -> list[tuple[str, int, int]]:
    """The names defined for mention ``i``: (name, where it is written, where it holds from).

    In the brackets after the act ("(di seguito «Regolamento»)", "(TUE)"), before it
    ('"Regulation" means Regulation (EU) 2016/679'), or before the brackets it stands in
    ("TUE (d.P.R. 380/2001)", "il Codice dei contratti pubblici (d.lgs. 36/2023)").
    """
    mention = mentions[i]
    position = mention.end
    across_title = False
    found: list[tuple[str, int, int]] = []
    low = max(text.rfind("\n", max(0, mention.start - 400), mention.start) + 1, mention.start - 400)
    before = text[low : mention.start]
    # The act is one of a list: "the GDPR and the Italian Privacy Code".
    joined = i > 0 and bool(_LIST_GAP_RE.fullmatch(text, mentions[i - 1].end, mention.start))
    means = _MEANS_BEFORE_RE.search(before)
    if means and means.group("name")[:1].isupper():
        # '"Data Protection Laws" means the GDPR and the Italian Privacy Code': a name for
        # the acts of a list is the name of none of them. The act's own name in brackets
        # after its number is no second act: "«Codice» indica il D.Lgs. 30 giugno 2003, n.
        # 196 (Codice in materia di protezione dei dati personali), come modificato ...".
        k = i + 1
        if (
            k < len(mentions)
            and mentions[k].act.key == mention.act.key
            and _OWN_NAME_GAP_RE.fullmatch(text, mention.end, mentions[k].start)
        ):
            k += 1
        listed = k < len(mentions) and bool(
            _LIST_GAP_RE.fullmatch(text, mentions[k - 1].end, mentions[k].start)
        )
        if not listed and _names_an_act(means.group("name").strip(), before[: means.start()]):
            found.append((means.group("name").strip(), low + means.start("name"), mention.end))
    # Looked for in the few characters it can stand in, not in the whole line.
    initials = _INITIALS_BEFORE_RE.search(text, max(low, mention.start - 16), mention.start)
    settled = _act_of_the_name(initials.group("name")) if initials and mention.act.eu else None
    if settled not in (None, mention.act.key):
        pass  # "GDPR (Regolamento (UE) 2018/1725)": a wrong number, see _note_two_acts
    elif initials and _names_an_act(initials.group("name"), text[low : initials.start()]):
        where = initials.start("name")
        found.append((initials.group("name"), where, where))
    in_words = None if initials else _name_before_brackets(text, low, mention.start)
    # Not the name of another act the check knows: "il Codice civile (r.d. 262/1942)".
    if in_words and not (i and mentions[i - 1].end > in_words[1]):
        found.append((in_words[0], in_words[1], in_words[1]))
    while True:
        bracket = _DEFINITION_RE.match(text, position)
        if bracket is None and not found and not across_title:
            title = _title_after(text, mentions, i) if position == mention.end else None
            if title is None:
                break
            across_title = True
            position = title[0]
            continue
        if bracket is None:
            break
        body = bracket.group("body")
        if _TOGETHER_RE.search(body):
            break
        defined = [
            (
                (m.group("quoted") or m.group("plain") or "").strip(),
                bracket.start("body") + m.start("quoted" if m.group("quoted") else "plain"),
            )
            for m in _DEFINED_NAME_RE.finditer(body)
        ]
        # "eIDAS" has a small letter first, as initials may.
        defined = [
            (name, where)
            for name, where in defined
            if name[:1].isupper() or _INITIALS_NAME_RE.fullmatch(name)
        ]
        if len(defined) > 1 and not all(_names_an_act(name, before) for name, _ in defined):
            # "(di seguito «BSP» o «Titolare»)": the brackets name a party, and initials
            # there are the party's. A word for an act is still the act's: "(di seguito
            # «Titolare» o «Regolamento»)".
            defined = [(name, where) for name, where in defined if _ACT_WORD_RE.search(name)]
        bare = None if defined else _BARE_NAME_RE.fullmatch(body, *_bare_span(body))
        named_inside = i + 1 < len(mentions) and mentions[i + 1].start < bracket.end()
        if bare and named_inside and _INITIALS_NAME_RE.fullmatch(bare.group()):
            # "d.P.R. 380/2001 (TUE)": initials that next to an article are a treaty's
            # stand here for the act they follow.
            inside = mentions[i + 1]
            at = bracket.start("body") + bare.start()
            named_inside = not (
                (inside.start, inside.end) == (at, at + len(bare.group()))
                and inside.act.key.startswith("INT:")
                and inside.act.key != mention.act.key
            )
        if bare and not named_inside and any(c.isupper() for c in bare.group()):
            # "(TUE)", "(c.d. decreto NIS)": a name alone, when no act is named there.
            defined = [(bare.group(), bracket.start("body") + bare.start())]
        for name, where in defined:
            if joined and _COLLECTIVE_NAME_RE.search(name):
                continue
            if _names_an_act(name, before):
                found.append((name, where, bracket.end()))
        position = bracket.end()
    return found


_BARE_LEAD_RE = re.compile(
    r"\s*(?:(?:c\.\s?d\.|cd\.|cosiddett[oa]|so-called|il|lo|la|the)\s+)?", re.IGNORECASE
)


def _bare_span(body: str) -> tuple[int, int]:
    """Where a name alone in brackets starts and ends: "(c.d. decreto NIS)" names "decreto NIS"."""
    lead = _BARE_LEAD_RE.match(body)
    return (lead.end() if lead else 0, len(body.rstrip()))


def _defined_names(
    text: str, mentions: list[_Mention]
) -> tuple[list[_Mention], dict[tuple[int, int], str]]:
    """Mentions of the names the document defines for an act, after the definition.

    A name stands for the act of its latest definition before it. The text is
    read once, whatever the number of definitions: at each word that starts a
    defined name, the names written there are tried, longest first, and one mention is
    kept per place. With them, where each name is written in its definition, and the key
    of the act it is defined for: what stands there is that act's name, not another's.
    """
    definitions: dict[str, tuple[list[int], list[Act]]] = {}
    written: dict[tuple[int, int], str] = {}
    defined: dict[str, list[tuple[int, Act]]] = {}
    for i in range(len(mentions)):
        names = _definitions_after(text, mentions, i)
        if not names:
            continue
        for name, where, end in names:
            # A name written before the act is that act's own: "as amended by the
            # Corporate Sustainability Reporting Directive (Directive (EU) 2022/2464)".
            if where < mentions[i].end:
                act: Act | None = mentions[i].act
            else:
                act = _defined_for(text, mentions, i, name)
            if act is None:
                continue  # after a converting law, a name that says neither act
            defined.setdefault(name, []).append((end, act))
            written[(where, where + len(name))] = act.key
    if not defined:
        return [], written
    for name, pairs in defined.items():
        pairs.sort(key=lambda pair: pair[0])
        definitions[name] = ([end for end, _ in pairs], [act for _, act in pairs])
    index = _NameIndex(definitions)
    # A name that is a kind of act ("Regolamento") is not the act defined when more words
    # make it another name: "Regolamento interno", "Regolamento DORA".
    kinds = {name for name in definitions if _KIND_RE.fullmatch(name)}
    found: list[_Mention] = []
    start = min(positions[0] for positions, _ in definitions.values())
    for m in _NAME_START_RE.finditer(text, start):
        for name in index.at(text, m.start()):
            end = m.start() + len(name)
            if _NAME_STOP_RE.match(text, end):
                continue
            if name in kinds:
                kind = _KIND_RE.match(text, m.start())
                if kind and _SPECIFIC_RE.match(text, kind.end()):
                    continue
            positions, acts = definitions[name]
            latest = bisect_right(positions, m.start()) - 1
            if latest >= 0:
                found.append(_Mention(acts[latest], m.start(), end))
                break
    return found, written


# ─── Provisions ──────────────────────────────────────────────────────

# Articles and commi inserted between two others take a Latin adverb: 2-bis,
# 2-ter, ... 2-quaterdecies, and past the twentieth "vicies semel", "vicies bis".
_LATIN_UNITS = {
    "semel": 1,
    "bis": 2,
    "ter": 3,
    "quater": 4,
    "quinquies": 5,
    "sexies": 6,
    "septies": 7,
    "octies": 8,
    "novies": 9,
    "nonies": 9,
}
_LATIN_TEENS = {
    "decies": 10,
    "undecies": 11,
    "duodecies": 12,
    "terdecies": 13,
    "quaterdecies": 14,
    "quinquiesdecies": 15,
    "quindecies": 15,
    "sexiesdecies": 16,
    "sedecies": 16,
    "septiesdecies": 17,
    "octiesdecies": 18,
    "duodevicies": 18,
    "noviesdecies": 19,
    "undevicies": 19,
}
_LATIN_TENS = {"vicies": 20, "tricies": 30, "quadragies": 40, "quinquagies": 50}
_LATIN = (
    rf"(?:{'|'.join(_LATIN_TENS)})(?:[\s-]?(?:{'|'.join(_LATIN_UNITS)}))?|"
    + "|".join(
        sorted((w for w in (*_LATIN_TEENS, *_LATIN_UNITS) if w != "semel"), key=len, reverse=True)
    )
    # The acts of the Union have their own: "428 sexdecies", "325 octovicies".
    + f"|{EU_LATIN}"
)


def latin_ordinal(suffix: str) -> int | None:
    """Place of an inserted article: "bis" is 2, "quaterdecies" 14, "vicies semel" 21."""
    word = re.sub(r"[\s-]+", "", suffix.lower())
    if word in _LATIN_TEENS:
        return _LATIN_TEENS[word]
    if word in _LATIN_UNITS:
        return _LATIN_UNITS[word] if word != "semel" else None
    for tens, value in _LATIN_TENS.items():
        if word == tens:
            return value
        if word.startswith(tens) and word[len(tens) :] in _LATIN_UNITS:
            return value + _LATIN_UNITS[word[len(tens) :]]
    return None


_ORDINALS = (
    "primo secondo terzo quarto quinto sesto settimo ottavo nono decimo undicesimo dodicesimo"
).split()
_ORDINAL = "|".join(_ORDINALS)
_EN_ORDINALS = "first second third fourth fifth sixth seventh eighth ninth tenth".split()
# "2° comma", "1° e 9° comma".
_NTH_COMMA = r"\d{1,2}(?:\s?[°º]|o)(?:\s*(?:,|e|ed)\s*\d{1,2}(?:\s?[°º]|o)){0,5}\s*(?:comm[ai]|paragraf[oi])\b"
# A number that is not the first half of an act number ("2016/679").
# "29 quater bis" and "29ca": inserted after an inserted one, in an act of the Union.
_LETTERS = rf"(?:[a-z]|{TWO_LETTERS})"
_NUM = (
    rf"\d{{1,4}}(?!\d|\s*/|\s?[°º]\s*(?:comm|paragraf|capovers|period))(?:\s?[°º])?"
    rf"(?:[\s-]?(?:{_LATIN})\b(?:[\s-]{AFTER_LATIN}\b)?|{_LETTERS}(?![a-z]))?"
)
# After the number of a list, how long, how many or how much: "gli articoli 33 e seguenti, 72
# ore dopo", "par. 1 o 72 ore dopo", "Article 83(5) or 4 % of the turnover", "par. 5 o
# 20.000.000 di euro", "or 72h after the breach", "o 30 (trenta) giorni". It is not one more
# article or paragraph.
_NOT_A_QUANTITY = (
    r"(?!\s*(?:\([a-zà-ù-]{3,20}\)\s*)?(?:(?:ore|ora\s+(?:dopo|prima|di)|giorn[oi]|settiman[ae]|mes[ei]|ann[oi]|euro|eur"
    r"|per\s+cento|minut[oi]|volt[ae](?!\s+(?:ad?|al(?:la|lo|le)?|agli|ai|all['’])(?!\w))|copi[ae]"
    r"|dipendent[ei]|person[ae]|consulent[ei]|hours?|days?|weeks?|months?|years?|minutes?|times"
    r"|copies|employees|people|percent|(?:working|calendar|business)\s+days|mila|milion[ei]"
    r"|million|miliard[oi]|billion|ml[nd]|punt[oi]\s+percentual[ei]|percentage\s+points?"
    r"|gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre"
    r"|dicembre|january|february|march|april|june|july|august|september|october|november"
    r"|december)\b|[€%])|\s+h\b(?!\s?\))|\.\d{3}\b|[\s,]000\b"
    r"|(?:(?<=\d)h|(?<=\dh))\s+(?:after|before|from|since|deadline|notice|dopo|prima|dal(?:la|le)?)\b)"
)
# "(1)", and the paragraphs after it: "Article 13(1), (2) and (3)", "Article 5(1) to (4)".
_SUB_PARAGRAPHS = (
    r"\(\s*\d{1,3}\s*\)(?:\s*(?:,(?:\s*(?:and|or|e|ed|o)\b)?|\b(?:and|or|to|e|ed|o)\b|-|–)"
    r"\s*\(\s*\d{1,3}\s*\))*"
)
# "(1)(h)", "(h)(iii)": a letter, and the roman number of a point under it.
_SUBDIV = rf"(?:\s*{_SUB_PARAGRAPHS})?(?:\s*\(\s*(?:[a-z]{{1,2}}|[ivx]{{3,5}})\s*\))*"
# A paragraph or comma: "1", "1-bis", and "1180" of the budget laws, in one article. Not the
# number of an act after a comma: "art. 5, par. 1, 2016/679".
_PAR = (
    r"(?:\d{1,2}(?!\d|\s?/\s?\d{4})|\d{3,4}(?!\d|\s?/\s?\d))"
    rf"(?:\s?[°º])?(?:[\s-]?(?:{_LATIN})\b)?"
)
# A comma between spaces is "\s*(?:,\s*)?", never "\s*,?\s*": without a comma the
# second form can split a run of spaces in as many ways as it is long, and a
# document with a long run of spaces made the match take minutes.
_PAR_WORD = (
    r"(?:paragrafi|paragrafo|parr\.|par\.|paragraphs|paragraph|paras\b\.?|para\b\.?"
    r"|commi|comma|co\.|cc?\.(?=\s*\d)|§§?)"
)
_OF_ARTICLE = rf"(?:{OF_THE}(?:articolo|article|art\b\.?))"
# After the word: "1", "1, 2 e 5", "1-3", "da 1 a 3 e 5", "1 to 3", "1, 2, and 5". Not "par. 7, e
# 50": in "artt. 5, 26, par. 7, e 50" the last one is an article.
_PAR_LIST = (
    rf"(?:(?:da(?:l|ll['’])?|from)\s+{_PAR}\s+(?:al?|all['’]|to)\s*{_PAR}"
    rf"|{_PAR}(?:\s+to\s+{_PAR})?)"
    rf"(?:(?:\s*,\s*{_PAR})+\s*,\s*(?:e|ed|and)\s+{_PAR}{_NOT_A_QUANTITY}"
    rf"|(?:\s*(?:,|e|ed|and|-|–)\s*{_PAR}{_NOT_A_QUANTITY}(?:\s+to\s+{_PAR})?)*)"
)
# The word again: "comma 1 e comma 2" (not "comma 1 e comma 2 dell'art. 6", where the second
# belongs to another article). Only after the article: before it, a long document of "e
# comma 2" would be read to its end from each one.
_PAR_AGAIN = (
    rf"(?:\s*(?:,\s*)?(?:e|ed|and)\s+(?:(?:il|i|the)\s+)?{_PAR_WORD}\s*{_PAR_LIST}"
    rf"(?![\d\s,andeto–-]{{0,40}}\s{_OF_ARTICLE}))*"
)
_PARA = (
    r"(?:\s*(?:,\s*)?(?:"
    rf"{_PAR_WORD}\s*{_PAR_LIST}{_PAR_AGAIN}"
    # "primo comma", "commi primo e secondo": how the codes are cited.
    rf"|comm[ai]\s+(?:{_ORDINAL})\b(?:\s*(?:,(?:\s*(?:e|ed)\b)?|e|ed)\s*(?:{_ORDINAL})\b)*"
    rf"|(?:{_ORDINAL})(?:\s*(?:,(?:\s*(?:e|ed)\b)?|e|ed)\s*(?:{_ORDINAL}))*\s+comm[ai]\b"
    # "art. 1341, 9° comma, c.c.": the 9 is not one more article of the list. "1° comma e 2°
    # comma" are both of it.
    rf"|{_NTH_COMMA}(?:\s*(?:,\s*)?(?:e|ed)\s+{_NTH_COMMA})*"
    r"))?"
)
# "n. 27" is the point of a list, the number of an act ("n. 5 del 2020", "n. 24/2023") or how
# many things there are ("n. 2 copie"): a point only where what follows is not a year or a day,
# and is a sign, an act, an "e" or the end ("$": it is read once more with the reference cut
# out of the text).
_NOT_OF_AN_ACT = r"(?!\d|\s?/|\.\d|\s*(?:,\s*)?(?:del|of|dell['’]anno)\s+\d)"
_AFTER_A_NUMBER = (
    r"(?=\s*(?:$|[,;.:)\]»”\"–-]|\((?!\d)|(?-i:[A-Z])|dell['’]"
    r"|(?:del(?:la|lo)?|of|e|ed|o|and|or|legge|decreto|regolamento|direttiva|codice)\b"
    r"|(?:cod|reg|dir|[dlct])\.))"
)
# A letter, or the point of a list: "lett. f)", "punto 27", "point (27)", "punto iv)", "n. 8)",
# "n. 27, del GDPR".
_POINT = (
    rf"(?:\s*(?:,\s*)?(?:(?:lettera|lett\.|litt?\.|{NO_WORD})\s*[a-z0-9]{{1,3}}\)?"
    r"|(?:letter|point|punto)\b\s*(?:\(\s*(?:\d{1,3}|[ivx]{1,5})\s*\)|[a-z0-9]{1,3}\)?|[ivx]{4,5}\))"
    r"|sub\s*\(?\s*(?:\d{1,3}|[ivx]{1,5})\s*\)"
    rf"|(?:n\.|num\.|numero|no\.?(?=\s*\d))\s*\d{{1,3}}(?:[\s-]?(?:{_LATIN})\b)?"
    rf"(?:\s*\)|{_NOT_OF_AN_ACT}{_AFTER_A_NUMBER})"
    r"))?"
)
_ITEM = rf"{_NUM}{_SUBDIV}{_PARA}{_POINT}{_POINT}"
_SEP = r"\s*(?:,|\be\b|\bed\b|\band\b|-|–)\s*"
_ARTICLE_RE = re.compile(
    r"\b(?:artt?\.|art\b|arts\b\.?|articol[oi]|articles?)\s*"
    rf"(?P<items>{_ITEM}(?:{_SEP}{_ITEM}{_NOT_A_QUANTITY})*)",
    re.IGNORECASE,
)
# After the plural a list is expected, and is read further: past a comma before the last
# "e" ("artt. 5, 26, par. 7, e 50") and past what stands between brackets after an article:
# its title ("artt. 4 (Durata e rinnovo), 5 (Corrispettivi) e 11 (Foro competente)") or
# its act ("artt. 2043 (c.c.) e 185 (c.p.)"). ``_pieces`` tells them apart.
_AND_WORDS = r"(?:e|ed|and|nonché)\b"
# Each run of spaces can go to one "\s*" only. Before, the spaces right after the comma
# (in ", ") or after the "e" (in ", e ") could be shared between two, one way more for each
# space: no harm while the list ends the match, but a pattern that had to fail after the
# list ("\s+$" at the end, a fullmatch) tried them all, at least twice the time per item.
_SEP_PLURAL = rf"\s*(?:,(?:\s*{_AND_WORDS})?|\b{_AND_WORDS}|-|–)\s*"
_TITLE_BETWEEN = r"(?:\s*\([^()\n]{1,60}\))?"
# "artt. 44 ss. e 49", "Articles 44ff and 49": the list goes on after the words "and following".
_FOLLOWING = r"(?:\s*(?:(?:e|and)\s+)?(?:(?:ss|segg|sgg|ff?)\.|(?:seguenti|following|ff)\b))?"
# Capitals or a number between brackets may be an act the check does not know.
_ACT_LIKE_RE = re.compile(r"(?-i:[A-Z]{2})|\d")
_ARTICLES_RE = re.compile(
    r"\b(?:artt\.|arts\b\.?|articoli|articles)\s*"
    rf"(?P<items>{_ITEM}(?:{_FOLLOWING}{_TITLE_BETWEEN}{_SEP_PLURAL}{_ITEM}{_NOT_A_QUANTITY})*)",
    re.IGNORECASE,
)
_BRACKETED_RE = re.compile(r"\([^()]*\)")
_SUBDIVISION_RE = re.compile(r"\(\s*\d{1,3}\s*\)")
# A range in words: "artt. da 15 a 22", "Articles 15 to 22". Only after "da" or after the
# English plural: "l'art. 2 a 30 giorni dalla firma" is not one.
_RANGE_SEP = r"\s+(?:al?|all['’]|to)\s*"
_ARTICLE_RANGE_RE = re.compile(
    r"\b(?:(?:artt\.|articoli)\s+da(?:l|ll['’])?\s*|(?:articles|arts\b\.?)\s+(?:from\s+)?)"
    rf"(?P<items>{_ITEM}{_RANGE_SEP}{_ITEM}(?:(?:{_SEP}|{_RANGE_SEP}){_ITEM})*)",
    re.IGNORECASE,
)
_RANGE_RE = re.compile(r"[-–]|\b(?:al?|to)\b|\ball['’]", re.IGNORECASE)
_ITEM_RE = re.compile(
    rf"(?P<num>{_NUM})(?P<sub>{_SUBDIV})(?P<para>{_PARA})(?P<point>{_POINT}{_POINT})",
    re.IGNORECASE,
)
# The number of a point in what ``point`` holds: "27" in ", punto 27", "2-bis" in ", n. 2-bis".
_POINT_NUMBER_RE = re.compile(
    rf"\b(?:point|punto|sub|n\.|num\.|numero|no\.?)\s*\(?\s*(\d{{1,3}})(?:[\s-]?({_LATIN})\b)?",
    re.IGNORECASE,
)
# A roman point: "lett. d), punto ix)", "(h), point (iv)", "(h)(iii)". In English "point (i)"
# with no letter before it is the letter i. The mark in "Article 6(1) (x)" is none.
_ROMAN_POINT_RE = re.compile(
    r"\b(?:punto|sub)\s*\(?\s*([ivx]{1,5})\s*\)"
    r"|\)(?!\s+\(x\))\s*(?:,\s*)?(?:point\s*)?\(\s*([ivx]{1,5})\s*\)\s*$",
    re.IGNORECASE,
)
# More points, or a list of them: "punti 7 e 27", "nn. 1) e 2)", "points (1) to (3)", "punti i)
# e iv)", and after a point "e punto 27", "e n. 27".
_ONE_POINT = (
    rf"(?:\(?\s?\d{{1,3}}(?!\d|\s?/|\.\d)(?:[\s-]?(?:{_LATIN})\b)?(?:\s?\))?"
    r"|\(?\s?[ivx]{1,5}\s?\))"
)
_POINT_LIST = (
    rf"(?:punti|points|nn\.|numeri|nos\.)\s*(?:(?:da[li]?|from)\s+)?{_ONE_POINT}"
    rf"(?:\s*(?:,(?:\s*(?:e|ed|and|o|or)\b)?|\b(?:e|ed|and|o|or|al?|to)\b|[-–])\s*{_ONE_POINT})*"
)
_MORE_POINTS_RE = re.compile(
    rf"\s*(?:,\s*)?(?:(?P<list>{_POINT_LIST})"
    rf"|(?P<more>(?:e|ed|and|nonché)\s+(?:punto|point|n\.|num\.|numero)\s*{_ONE_POINT}))",
    re.IGNORECASE,
)
# "(h)(i) and (iv)", after a roman point.
_ONE_MORE_ROMAN_RE = re.compile(
    r"\s*(?:,(?:\s*(?:and|or|e|o)\b)?|\b(?:and|or|to|e|o)\b)\s*\(\s*[ivx]{1,5}\s*\)", re.IGNORECASE
)
_POINT_IN_LIST_RE = re.compile(
    rf"(\d{{1,3}})(?:[\s-]?({_LATIN})\b)?|\b([ivx]{{1,5}})(?=\s?\))", re.IGNORECASE
)
# What a roman point stands under: "(h), points (i) and (iv)", "lett. h), punti i) e iv)". In
# "Article 5(1), points (i) and (j)" they are letters.
_ENDS_WITH_A_LETTER_RE = re.compile(r"(?<![a-z])[a-z]\s?\)?\s*$", re.IGNORECASE)
# The number of an act, not a point ("n. 24 del 10 marzo 2023"), and the point of something
# else: "punto 5 dell'allegato III", "point 5 of Annex III", "punto 2 dell'art. 9".
_OF_SOMETHING_ELSE_RE = re.compile(
    r"\s*(?:,\s*)?(?:(?:del|of|dell['’]anno)\s+\d"
    rf"|{OF_THE}(?:allegat|annex|articol|article|art\b))",
    re.IGNORECASE,
)
# The same before the article: "punto 27 dell'articolo 4", "points (7) and (27) of Article 4".
_POINT_OF_ARTICLE_RE = re.compile(
    rf"\b(?P<points>(?:point|punto|numero|n\.)\s*{_ONE_POINT}|{_POINT_LIST})"
    rf"\s*(?:,\s*)?{OF_THE}$",
    re.IGNORECASE,
)
# After a letter, one more paragraph of the same article: "art. 30, par. 2, lett. a), e par.
# 9, lett. a)", "Article 6(1)(a) and (3)(b)". Not the next item of a list: "(4) comply with
# Article 32(1)(d), (5) train its staff".
_ONE_MORE_PARAGRAPH_RE = re.compile(
    r"\s*(?:(?:,\s*)?(?:(?:e|ed|and|nonché)\s+(?:(?:il|i|the)\s+)?)?"
    rf"{_PAR_WORD}\s*(?P<para>{_PAR_LIST})"
    r"|(?:,(?:\s*\b(?:and|e|ed)\b)?|\b(?:and|e|ed)\b)\s*\(\s*(?P<sub>\d{1,3})\s*\)"
    r"(?=(?:\s*\(\s*[a-z]{1,2}\s*\))*\s*(?:$|[,;.:)\]]|dell['’]|(?-i:[A-Z]{2})"
    r"|(?:of|del(?:la|lo)?|and|or|e|ed|o|regulation|directive|regolamento|direttiva)\b)))"
    rf"(?P<point>(?:\s*\(\s*[a-z]{{1,2}}\s*\))*{_POINT}{_POINT})",
    re.IGNORECASE,
)
# What follows gives a paragraph or a point to something: to the act ("e par. 9 del GDPR", "e
# par. 9 del Regolamento"), or to another text, whatever it is ("e comma 2 dell'art. 6", "e
# par. 14 della nomina", "and paragraph 14 of the DPA").
_OWNER_RE = re.compile(
    r"\s*(?:,\s*)?(?:dell['’]\s?|(?:del(?:la|lo)?|dei|degli|delle|di|of|to)\s+(?:(?:il|the)\s+)?)"
    r"(?:(?:nuov[oaie]|new)\s+)?"
    # "dello stesso", "di tale regolamento": what the sentence speaks of already.
    r"(?P<again>(?:(?:(?:medesim|stess|citat|predett|suddett|dett)[oaie]|tal[ei]|same|said|such|that)\b\s*)+)?",
    re.IGNORECASE,
)
# A text of the document itself, or of somebody who is not the law.
_A_DOCUMENT_RE = re.compile(
    r"(?:(?:present[ei]|nostr[oaie]|vostr[oaie]|su[oa]|this|our|your|its|the)\s+)?(?:[\w'’]+\s+){0,2}?"
    r"(?:accord|contratt|convenzion|nomin|letter|informativ|relazion|parer|condizion|clausol|line[ae]\s+guida"
    r"|guideline|allegat|appendic|annex|schedule|capitolat|offert|manual|polic|procedur|regist|dpia|dpa\b"
    r"|valutazion|assessment|document|not[ae]\b|memo|report|rapport|pian[oi]|plan|handbook|agreement"
    r"|contract|notice|terms|statement|opinion|sentenz|judgment|ruling|circolar|modul|questionari"
    r"|checklist|addendum|sla\b)",
    re.IGNORECASE,
)
_A_KIND_OF_ACT_RE = re.compile(
    r"(?:regolamento|regulation|direttiva|directive|decisione|decision|decreto|decree|legge|law"
    r"|codice|code|statuto|statute|testo\s+unico|act)\b"
    r"|(?:d\.\s?lgs|d\.\s?l|d\.\s?p\.\s?r|reg|dir|t\.\s?u|l|c\.\s?[cp]|cod)\.",
    re.IGNORECASE,
)
_NUM_PARTS_RE = re.compile(
    rf"^(\d{{1,4}})(?:\s?[°º])?(?:[\s-]?((?:{_LATIN})(?:[\s-]{AFTER_LATIN})?)|({_LETTERS}))?$",
    re.IGNORECASE,
)
# "paragrafo 9 dell'articolo 50", "commi 1 e 2 dell'art. 13", "primo e terzo comma
# dell'articolo 18", "paragraph 2 of Article 5": the paragraph first, also with its letter
# ("comma 2, lett. a), dell'art. 24", "paragraph 2(h) of Article 9") and its point. In
# "paragraph 2 of Article 5(1)" the paragraph is the one between brackets.
_PARAGRAPH_FIRST_RE = re.compile(
    rf"\b(?:{_PAR_WORD}\s*(?P<para>{_PAR_LIST}(?:\s*,\s*(?:e|ed|and)\s+{_PAR})?)"
    rf"|(?P<word>(?:{_ORDINAL})(?:\s*(?:,|e|ed)\s*(?:il\s+)?(?:{_ORDINAL})){{0,5}}\s+comm[ai]"
    rf"|{_NTH_COMMA}))",
    re.IGNORECASE,
)
_POINT_BETWEEN_RE = re.compile(
    rf"\s*(?:,\s*)?(?P<points>(?:punto|point|n\.|num\.|numero)\s*{_ONE_POINT}|{_POINT_LIST})",
    re.IGNORECASE,
)
_THEN_ITS_ARTICLE_RE = re.compile(
    rf"\s*(?:,\s*)?{_OF_ARTICLE}\s*(?P<num>{_NUM})(?!\s?\(\s*\d)", re.IGNORECASE
)
_PAR_TOKEN_RE = re.compile(
    rf"(\d{{1,4}})(?:[\s-]?({_LATIN})\b)?"
    rf"(?:\s*(?:[-–]|\b(?:al?|to)\b|\ball['’])\s*(\d{{1,4}})(?![\s-]?(?:{_LATIN})\b))?"
    rf"|\b({_ORDINAL})\b",
    re.IGNORECASE,
)
_RECITAL_RE = re.compile(
    r"\b(?:considerand[oi]|recitals?)\s*(?:n\.\s*|(?:dal?|from)\s+)?"
    r"(?P<items>\(?\d{1,3}(?!\d)\)?(?:\s*(?:,(?:\s*(?:e|ed|and)\b)?|\b(?:e|ed|and|al?|to)\b|-|–)"
    rf"\s*\(?\d{{1,3}}(?!\d)\)?{_NOT_A_QUANTITY})*)",
    re.IGNORECASE,
)
# An annex with a number, Arabic or Roman up to XXXIX: "Allegato C" and "Allegato L" are
# letters, as "Allegato A" is. One inserted between two others is "allegato II bis",
# "Annex IIa": until 28 December 2026 the first was read as annex II, the second as none.
_ANNEX_RE = re.compile(
    r"\b(?i:allegat[oi]|annex(?:es)?)\s+"
    r"(?P<num>X{0,3}(?:IX|IV|V?I{0,3})(?<=[IVX])|\d{1,2})"
    rf"(?:[\s-]?(?P<latin>(?i:{EU_LATIN}(?:[\s-]{AFTER_LATIN})?))|(?P<letter>[a-z]))?\b"
)
# One more annex of the list: "allegati III e IV", "Annexes I, II and III", "Annexes I to III" (of
# a range the two ends are read). In capitals, and with the end of the list or the act after it:
# not "Annex III and I will send it".
_ONE_MORE_ANNEX_RE = re.compile(
    r"\s*(?:,(?:\s*(?:e|ed|and)\b)?|\b(?:e|ed|and|al?|to)\b|[-–/])\s*"
    r"(?P<num>X{0,3}(?:IX|IV|V?I{0,3})(?<=[IVX]))"
    rf"(?:[\s-]?(?P<latin>(?i:{EU_LATIN}(?:[\s-]{AFTER_LATIN})?))|(?P<letter>[a-z]))?\b"
    r"(?=\s*(?:$|[,;:()\]»”]|\.(?!\s?\w)|\.\s+[A-Z]|(?:e|ed|and|al?|to|del(?:la|lo)?|of)\b|dell['’]"
    r"|[A-Z]{2}|AI\s))"
)


# "allegato III, punto 9", "Annex III(9)", "point 5 of Annex III".
_ANNEX_POINT_RE = re.compile(
    r"\s*(?:,\s*)?(?:(?:punt[oi]|points?)\s*\(?(?P<a>\d{1,2})(?![\d/]|\.\d)\)?"
    rf"|(?:n\.|num\.|numero|no\.)\s*(?P<n>\d{{1,2}}){_NOT_OF_AN_ACT}\)?)|\s?\(\s*(?P<b>\d{{1,2}})\s*\)",
    re.IGNORECASE,
)
_ANNEX_POINTS_RE = re.compile(rf"\s*(?:,\s*)?{_POINT_LIST}", re.IGNORECASE)
_POINT_OF_ANNEX_RE = re.compile(
    r"\b(?:punto|point)\s*(?P<a>\d{1,2})\)?(?P<sub>(?:\s?\([a-z]\)|,?\s*(?:lettera|lett\.|letter)"
    r"\s*[a-z]\)?)?),?\s*(?:del?l['’]|of)\s*$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Provision:
    """One provision a reference names: an article, a recital or an annex."""

    key: str  # parse_article key: "art:13", "art:4bis", "recital:47", "annex:III"
    paragraphs: tuple[str, ...] = ()  # "1", "2", and for a comma also "1bis"
    commi: bool = False  # the document calls them commi, not paragraphs
    # The letters cited with it ("lett. b) e f)": "b", "f"). They do not make another
    # provision: what is read, and compared, is the paragraph.
    letters: tuple[str, ...] = field(default=(), compare=False)
    # The point of an annex or of an article: "9" in "allegato III, punto 9", "27" in "art.
    # 4, n. 27)".
    point: str = field(default="", compare=False)

    @property
    def label(self) -> str:
        kind, _, number = self.key.partition(":")
        if kind == "recital":
            return f"considerando {number}"
        if kind == "annex":
            m = re.match(rf"^([IVX]+|\d+)({EU_LATIN})({AFTER_LATIN})?$", number)
            named = f"allegato {' '.join(filter(None, m.groups())) if m else number}"
            return f"{named}, punto {self.point}" if self.point else named
        m = re.match(rf"^(\d+)({_LATIN})({AFTER_LATIN})?$", number)
        base = f"art. {' '.join(filter(None, m.groups()))}" if m else f"art. {number}"
        if self.paragraphs:
            one = len(self.paragraphs) == 1
            word = ("comma" if one else "commi") if self.commi else ("par." if one else "parr.")
            return f"{base}, {word} {', '.join(paragraph_label(p) for p in self.paragraphs)}"
        return base

    @property
    def cited(self) -> str:
        """The label with the letters and the point: "art. 6, par. 1, lett. b), f)"."""
        named = ", ".join(letter_label(x) for x in self.letters)
        label = f"{self.label}, lett. {named}" if named else self.label
        if self.point and not self.key.startswith("annex:"):
            label += f", punto {paragraph_label(self.point)}"
        return label


def paragraph_label(paragraph: str) -> str:
    """ "1bis" and "1 bis" as they are written: "1-bis"; "1a" (an English one) stays."""
    m = re.match(rf"^(\d+(?:\.\d+)?)[\s-]?({_LATIN})$", paragraph)
    return f"{m.group(1)}-{m.group(2)}" if m else paragraph


@dataclass(frozen=True)
class Part:
    """A part of a document outside its body, where the text of the document holds it.

    A footnote, a header, a text box: ``label`` names it as Word does ("nota a piè di
    pagina 2", "intestazione della prima pagina"), for a reference found there to say
    where it is. Word has no line numbers.
    """

    first_line: int  # the 1-based lines of the text that hold it
    last_line: int
    label: str
    kind: str = ""  # footnote, endnote, textbox, header or footer
    mark: str = ""  # a note's number or sign, as Word writes it
    page: str = ""  # a header's or footer's pages: first, even, odd; "" for every page
    anchor: int = 0  # the line of the body that calls the note or holds the text box
    # Where in that line: after its first ``column`` characters; None, after the line.
    column: int | None = None


@dataclass
class Reference:
    """A reference to one or more provisions of an act, as written in the document."""

    start: int
    end: int
    provisions: list[Provision]
    act: Act | None = None
    act_inferred: bool = False
    # How the act was deduced, when it was: "line" (the act named earlier on the line),
    # "after" (the act of the article cited before it on the line), "only" (the only act
    # the document names), "kind" ("art. 13 del Regolamento": the only regulation the
    # document names), "introduced" ("art. 13 del Codice": the code the document
    # introduced with its name and its number), "same" (the article already cited with
    # that act), "list" (the act of the line that opens the list), "amending" (the act
    # amended by the one named).
    inferred_by: str = ""
    # The name of the act or document the reference belongs to, when the check does not
    # know it: "art. 8 della Carta dei servizi", "art. 30 c.c.n.l.". ``act`` is None then.
    other: str = ""
    # Why no act was deduced, when something stood in the way: the document has an
    # article of its own with this number, or names next to the reference something the
    # check does not know (``maybe_other`` is its name; empty when it is just words that
    # may name an act or not). ``maybe_act`` is the act the reference may belong to as
    # well: "art. 7 dello Statuto" where the document names the workers' statute, and may
    # mean the statute of the company.
    maybe_own: bool = False
    maybe_other: str = ""
    maybe_act: Act | None = None
    quotes: list[str] = field(default_factory=list)
    # For each quote, the words of the document just before it ("i dati non").
    leads: dict[str, str] = field(default_factory=dict)
    # The quotes that the document does not present as words of the law, and what they look
    # like (``OWN_TITLE``, ``OWN_WORDS``, ``AUTHORITY_WORDS``). They are looked for all the
    # same: one that is not in the text goes to ``set_aside``, and is no mistake.
    own_words: dict[str, str] = field(default_factory=dict)
    set_aside: dict[str, str] = field(default_factory=dict)
    # The numbers after a letter that may be paragraphs or articles, from the end of the item
    # before: they are in no provision (see ``_doubtful_numbers``).
    doubts: list[tuple[int, int]] = field(default_factory=list)
    raw: str = ""  # the reference with its act, as written: "art. 13 del GDPR"
    line: int = 0  # 1-based line (paragraph) of the document
    context: str = ""  # the text around the reference
    # The act named next to the reference that amends ``act``, when the article was
    # given to the act amended: "Article 50(2), as amended by Regulation (EU) 2026/1744".
    amended_by: Act | None = None
    part: Part | None = None  # where it is, when not in the body: a footnote, a header
    # The decree-law and the law that converts it, when "art. 1" is written after the law
    # and may be the article of either: "D.L. 18/2020, convertito dalla L. 27/2020, art.
    # 1". ``act`` is None then.
    conversion: tuple[Act, Act] | None = None
    # The name the document gives to the act and the number it writes next to it, when they
    # are of two acts: "Article 26 of the AI Act (Regulation (EU) 2024/1698)".
    two_acts: tuple[str, str] | None = None
    # The parts written with it that no rule has read, in the words of the document: "nono
    # paragrafo", "secondo periodo". The outcome names them, and says nothing of them.
    unread: list[str] = field(default_factory=list)


def _numbers(text: str) -> list[str]:
    """The recitals in "47", "47 e 48", "(47) to (50)"; of a long range the two ends."""
    found: list[str] = []
    for m in re.finditer(
        r"(\d{1,3})(?:\)?\s*(?:[-–]|\b(?:al?|to)\b)\s*\(?(\d{1,3}))?", text, re.IGNORECASE
    ):
        first, last = int(m.group(1)), int(m.group(2) or m.group(1))
        found.extend(str(n) for n in _from_to(first, last))
    return found


def _from_to(first: int, last: int) -> list[int]:
    """The numbers of a range; of a long one ("commi da 1 a 50") the two ends."""
    if last < first:
        return [first, last]
    return list(range(first, last + 1, 1 if last - first <= 20 else last - first))


def _paragraphs(text: str) -> list[str]:
    """Paragraphs or commi in "par. 1", "commi 1-3", "comma 1-bis", "primo e secondo comma"."""
    found: list[str] = []
    for m in _PAR_TOKEN_RE.finditer(text):
        if m.group(4):
            found.append(str(_ORDINALS.index(m.group(4).lower()) + 1))
        elif m.group(2):
            found.append(m.group(1) + re.sub(r"[\s-]+", "", m.group(2).lower()))
        else:
            first, last = int(m.group(1)), int(m.group(3) or m.group(1))
            found.extend(str(n) for n in _from_to(first, last))
    return found


def _article_key(number: str) -> str | None:
    """Key of an article number as written: "13", "4 bis", "2-quaterdecies", "19a"."""
    m = _NUM_PARTS_RE.match(number.strip())
    if not m:
        return None
    suffix = re.sub(r"[\s-]+", "", (m.group(2) or m.group(3) or "").lower())
    return f"art:{m.group(1)}{suffix}"


def _annex_key(m: re.Match[str]) -> str:
    """Key of an annex: "annex:III", "annex:IIbis", "annex:IIa"."""
    inserted = "".join(latin_words(m.group("latin") or "")) or m.group("letter") or ""
    return f"annex:{m.group('num')}{inserted}"


def _are_commi(words: str) -> bool:
    """Whether the document says "comma" ("commi", "co.", "c."), not "paragrafo"."""
    return bool(re.search(r"comm|co\.|\bcc?\.", words, re.IGNORECASE))


def _point_number(words: str) -> str:
    """The number of the point in ", punto 27" or ", lett. a), n. 2-bis)"; "" for a letter."""
    m = _POINT_NUMBER_RE.search(words or "")
    return m.group(1).lstrip("0") + (m.group(2) or "").lower() if m else ""


def _points_listed(words: str) -> list[str]:
    """The points of a list: "7" and "27" in "punti 7 e 27", its two ends in "punti da 1 a 5"."""
    found = _POINT_IN_LIST_RE.findall(words)
    return [roman.lower() or number.lstrip("0") + latin.lower() for number, latin, roman in found]


def _may_be_points(points: Sequence[str], text: str, start: int, end: int) -> bool:
    """Whether ``points`` are points and not letters: a roman number is one under a letter,
    where ``text[start:end]`` ends with it."""
    return all(p[0].isdigit() for p in points) or bool(
        _ENDS_WITH_A_LETTER_RE.search(text, start, end)
    )


def _of_another_text(text: str, at: int, acts: Collection[int]) -> bool:
    """Whether the words at ``at`` give what is before them to a text that is no act.

    ``acts`` are the places where an act that the check knows is named.
    """
    owner = _OWNER_RE.match(text, at)
    if owner is None or owner.end() in acts or _A_KIND_OF_ACT_RE.match(text, owner.end()):
        return False
    return owner.group("again") is None or _A_DOCUMENT_RE.match(text, owner.end()) is not None


def _with_more_points(text: str, ref: Reference, acts: Collection[int] = ()) -> Reference:
    """``ref`` with each point of a list as a provision of its own: "art. 4, punti 7 e 27".

    Not the points of an annex: "Article 6(2) and points 1 and 5 of Annex III".
    """
    last = ref.provisions[-1]
    if not last.key.startswith("art:"):
        return ref
    points, end = [last.point] if last.point else [], ref.end
    while True:
        roman = bool(points) and points[-1][0] in "ivx"
        m = _ONE_MORE_ROMAN_RE.match(text, end) if roman else None
        m = m or _MORE_POINTS_RE.match(text, end)
        if m is None:
            break
        listed = _points_listed(m.group())
        if (
            (m.groupdict().get("more") and not points)
            or _OF_SOMETHING_ELSE_RE.match(text, m.end())
            or _of_another_text(text, m.end(), acts)
            or not (roman or _may_be_points(listed, text, ref.start, end))
        ):
            break
        points += listed
        end = m.end()
    if not points and len(ref.provisions) == 1:
        before = _POINT_OF_ARTICLE_RE.search(text[max(0, ref.start - 60) : ref.start])
        points = _points_listed(before.group("points")) if before else []
        if not _may_be_points(points, text, ref.start, ref.end):
            points = []
        # "point (iv) of Article 5(1)(h)": the letter is h, and iv is no second one.
        last = replace(last, letters=tuple(x for x in last.letters if x not in points))
    points = list(dict.fromkeys(points))
    if points in ([], [last.point]):
        return ref
    each = [replace(last, point=point) for point in points]
    return Reference(ref.start, end, [*ref.provisions[:-1], *each])


def _with_more_paragraphs(text: str, ref: Reference, acts: Collection[int] = ()) -> Reference:
    """``ref`` with the paragraphs written after a letter: "par. 2, lett. a), e par. 9"."""
    last = ref.provisions[-1]
    if not (last.letters or last.point) or not last.key.startswith("art:"):
        return ref
    provisions, end = list(ref.provisions), ref.end
    while m := _ONE_MORE_PARAGRAPH_RE.match(text, end_of_letters(text, end)):
        after = end_of_letters(text, m.end())
        if _of_another_text(text, after, acts) or _BELOW_RE.match(text, after):
            break
        paragraphs = tuple(dict.fromkeys(_paragraphs(m.group("para") or m.group("sub"))))
        numbers_end = m.end("para") if m.group("para") else m.start("point")
        provisions.append(
            Provision(
                last.key,
                paragraphs,
                bool(m.group("para")) and _are_commi(m.group()),
                cited_letters(text, None, numbers_end),
                _point_number(m.group("point")),
            )
        )
        end = m.end()
    if end == ref.end:
        return ref
    return Reference(ref.start, end, provisions)


def _article_provisions(
    text: str, start: int, items: int, end: int, doubts: Sequence[tuple[int, int]] = ()
) -> list[Provision]:
    """The provisions of ``text[items:end]``, the numbers of a reference that starts at ``start``.

    Not of those in ``doubts`` (see ``_doubtful_numbers``)."""
    provisions: list[Provision] = []
    previous_end = items
    for m in _ITEM_RE.finditer(text, items, end):
        if _within(m.start(), doubts):
            continue
        sub = re.match(rf"\s*{_SUB_PARAGRAPHS}", m.group("sub"), re.IGNORECASE)
        # "(1) to (4)" and "(1), (2)" are read as "1 to 4" and "1, 2".
        paragraphs = _paragraphs(re.sub("[()]", " ", sub.group()) if sub else m.group("para"))
        commi = not sub and _are_commi(m.group("para"))
        key = _article_key(m.group("num"))
        if key is None:
            continue
        # "artt. 15-22", "artt. da 15 a 22": a range between two plain article numbers
        # (not a hyphen or an "a" in a title between brackets).
        between = _BRACKETED_RE.sub(" ", text[previous_end : m.start()])
        if provisions and _RANGE_RE.search(between):
            first = re.fullmatch(r"art:(\d+)", provisions[-1].key)
            last = re.fullmatch(r"art:(\d+)", key)
            if first and last and 0 < int(last.group(1)) - int(first.group(1)) <= 30:
                for n in range(int(first.group(1)) + 1, int(last.group(1))):
                    provisions.append(Provision(f"art:{n}"))
        if m.group("para"):
            numbers_end = m.end("para")
        else:
            numbers_end = m.start("sub") + sub.end() if sub else m.end("num")
        letters = cited_letters(text, None if provisions else start, numbers_end)
        point = _point_number(m.group("point"))
        if point and _OF_SOMETHING_ELSE_RE.match(text, m.end()):
            point = ""
        roman = None if point else _ROMAN_POINT_RE.search(text[m.end("num") : m.end()])
        if roman:
            point = (roman.group(1) or roman.group(2)).lower()
        provisions.append(Provision(key, tuple(dict.fromkeys(paragraphs)), commi, letters, point))
        previous_end = m.end()
    return provisions


_ONLY_PARTS_RE = re.compile(rf"\(\s*{_PARA}{_POINT}{_POINT}\s*\)", re.IGNORECASE)


_PLURAL_PARAGRAPHS_RE = re.compile(r"\b(?:commi|paragrafi|parr|paragraphs|paras)\b", re.IGNORECASE)
_A_PARAGRAPH_RE = re.compile(r"\s*\(\s*\d")
_THEN_A_LETTER_RE = re.compile(r"\(\s*[a-z]", re.IGNORECASE)


def _doubtful_numbers(text: str, items: int, end: int) -> tuple[list[tuple[int, int]], int]:
    """The numbers of one "art." that are not read, and where the last one that is read ends.

    After a letter a number alone may be one more paragraph, or one more article. It is an
    article when it has a paragraph of its own ("e 14, par. 2"), or when it is higher than the
    article before and has no letter ("art. 6, par. 1, lett. b) e 9 GDPR"). The others are not
    read, and ``_parts_not_read`` names them: before, "e 2, lett. f)" was article 2. Each goes
    from the end of the item before it to its own.
    """
    doubts: list[tuple[int, int]] = []
    lettered: re.Match[str] | None = None  # the last article with a paragraph and a letter
    at = items
    for m in _ITEM_RE.finditer(text, items, end):
        letters = m.group("point") or _THEN_A_LETTER_RE.search(m.group("sub"))
        if m.group("para") or _A_PARAGRAPH_RE.match(m.group("sub")):
            lettered = m if letters else None
        elif doubts and doubts[-1][1] == at and _RANGE_RE.search(text, at, m.start()):
            doubts[-1] = (doubts[-1][0], m.end())  # "28(3)(h), 24-32"
        elif lettered:
            words = lettered.group("para")
            article, number = (int(re.split(r"\D", x.group("num"))[0]) for x in (lettered, m))
            if number <= article or (words and (letters or _PLURAL_PARAGRAPHS_RE.search(words))):
                doubts.append((at, m.end()))
            else:
                lettered = None
        at = m.end()
    read_to = at
    for first, last in reversed(doubts):
        read_to = first if last == read_to else read_to
    return doubts, read_to if read_to < at else end


def _pieces(text: str, m: re.Match[str], named: Sequence[int]) -> list[tuple[int, int, int]]:
    """A list of articles with brackets between them, cut where a bracket names an act.

    "artt. 2043 (c.c.) e 185 (c.p.)" is an article of each code, not two of the second:
    (start of the reference, start of its numbers, end) for each piece. A bracket with
    the title of the article ("artt. 4 (Durata), 5 (Corrispettivi)") cuts nothing. One with
    a paragraph ("artt. 13 (par. 1) e 14 (par. 2)") cuts too, and the list goes on. One
    with capitals or a number that is no act the check knows ("artt. 5 (CCNL) e 7") may
    be an act all the same: the list ends there, and what follows is not read.
    ``named`` are the places where an act is named, in order.
    """
    low, high = m.start("items"), m.end()
    pieces: list[tuple[int, int, int]] = []
    at = low
    for bracket in [*_BRACKETED_RE.finditer(text, low, high), None]:
        cut_start, cut_end = (bracket.start(), bracket.end()) if bracket else (high, high)
        holds = False  # the bracket names an act the check knows
        if bracket is not None:
            k = bisect_left(named, cut_start)
            holds = k < len(named) and named[k] < cut_end
            if not holds and not _ACT_LIKE_RE.search(text, cut_start, cut_end):
                continue  # the title of the article
            if _SUBDIVISION_RE.fullmatch(text, cut_start, cut_end):
                continue  # the paragraph, not an act: "Articles 13(1) and 14(2)"
            # "artt. 13 (par. 1) e 14 (par. 2)": the list goes on, and each has its own.
            holds = holds or bool(_ONLY_PARTS_RE.fullmatch(text, cut_start, cut_end))
        items = list(_ITEM_RE.finditer(text, at, cut_start))
        if items:
            start = m.start() if at == low else items[0].start()
            pieces.append((start, items[0].start(), items[-1].end()))
        if bracket is not None and not holds:
            break
        at = cut_end
    return pieces


# "Article 6.1(f) GDPR", "art. 6.1, lett. f), del GDPR", "art. 6.1.f GDPR": paragraph 1, when the
# act is named right after. Without an act it is the numbering of a contract (see
# _DOTTED_NUMBER_RE).
_DOTTED_PARAGRAPH_RE = re.compile(r"\.(?P<par>\d{1,2})(?![\d.]*\d)")
_DOTTED_LETTER_RE = re.compile(r"\.?(?P<letter>[a-z])\b\)?", re.IGNORECASE)
_THEN_OF_RE = re.compile(
    r"(?:\s?\(\s*[a-z]{1,3}\s*\))*(?P<of>,?\s+(?:of\s+(?:the\s+)?|del(?:la|lo)?\s+|dell['’]\s?)?)",
    re.IGNORECASE,
)


def _with_dotted_paragraph(text: str, ref: Reference, acts: frozenset[int]) -> Reference:
    """``ref`` with the paragraph written after a full stop, when an act follows it."""
    [provision, *others] = ref.provisions
    m = _DOTTED_PARAGRAPH_RE.match(text, ref.end)
    if others or not m or provision.paragraphs or provision.letters:
        return ref
    letters, end = letters_after(text, m.end())
    dotted = None if letters else _DOTTED_LETTER_RE.match(text, end)
    if dotted:
        letters, end = (dotted.group("letter").lower(),), dotted.end()
    then = _THEN_OF_RE.match(text, end)
    if not then or then.end() not in acts:
        return ref
    paragraph = (str(int(m.group("par"))),)
    return Reference(
        ref.start, then.start("of"), [Provision(provision.key, paragraph, False, letters)]
    )


# The parts of an article after its act: "art. 33 GDPR, par. 9", "art. 640 c.p., comma 2, n. 1)".
_PARA_RE = re.compile(_PARA, re.IGNORECASE)
_POINT_RE = re.compile(_POINT, re.IGNORECASE)
# After a letter, the roman number of a point under it: "(h)(iv)", "lett. h), punto iv)".
_ROMAN_UNDER_RE = re.compile(
    r"\s*(?:,\s*)?(?:(?:punto|point|sub)\b\s*)?\(?\s?(?P<roman>[ivx]{1,5})\s?\)", re.IGNORECASE
)
# Between the act and those parts: its number or its name in use, "GDPR (Regolamento (UE)
# 2016/679)", "Regolamento (UE) 2016/679 (GDPR)".
_ACT_ASIDE_RE = re.compile(r"[^\S\n]*\((?:[^()\n]|\([^()\n]{1,30}\)){1,120}\)")
# After those parts, the words that give them to something else: "comma 2 dell'art. 5",
# "paragrafo 3 del presente contratto", "paragrafo 14 (Subfornitori) dell'accordo", "par. 12 e
# seguenti della relazione", "par. 4.2", "paragraph 5 below". Not "par. 9, di cui ...", "par.
# 9, in caso di ...", "par. 9, che impone ...".
_BEFORE_ITS_OWNER = (
    r"(?:[^\S\n]*(?:\([^()\n]{1,60}\)|[-–][^-–\n]{1,60}[-–]|(?:e\s+|et\s+)?(?:ss|segg|sgg|ff?)\."
    r"|(?:e\s+)?seguenti\b|and\s+following\b))?\s*(?:,\s*)?"
)
_BEFORE_ITS_OWNER_RE = re.compile(_BEFORE_ITS_OWNER, re.IGNORECASE)
_NOT_ITS_PARTS_RE = re.compile(
    rf"\.\d|{_BEFORE_ITS_OWNER}"
    r"(?:(?:del(?:la|lo)?|dei|degli|delle|of)\s|di\s+(?!cui\b)|dell['’]"
    r"|(?:in|to)\s+(?:(?:this|our|its|the\s+same)\b|the\s+(?:\w+\s+){0,2}(?:policy|notice|contract"
    r"|agreement|annex|schedule|register|document|handbook|plan|dpa|report)\b)"
    r"|ne(?:l|llo|lla|i|gli|lle)\s+(?:present[ei]|nostr[oaie])\b"
    r"|(?:below|above|infra|supra|sopra|sotto|seguent[ei]|precedent[ei])\b|che\s+(?:segue|precede)\b)",
    re.IGNORECASE,
)
# "e il par. 14 che segue": a paragraph of the document, before the act is written.
_BELOW_RE = re.compile(
    r"\s*(?:,\s*)?(?:(?:below|above|infra|supra|seguent[ei]|precedent[ei])\b"
    r"|che\s+(?:segue|precede)\b)",
    re.IGNORECASE,
)
# After those parts, what may be the name or the number of a judgment: "paragraph 134 (Schrems
# II)", "punto 38 (causa C-210/16)". Whose part it is is not told: it is not looked for, and
# the outcome says so (see ``_parts_not_read``).
_A_JUDGMENT_RE = re.compile(
    r"[^\S\n]*(?:,[^\S\n]*)?(?:\([^\S\n]*(?:causa|cause|case|joined|sentenza|judgment)\b"
    r"|C[-‑–]\d{1,4}/\d{2}\b)",
    re.IGNORECASE,
)
_A_NAME_IN_BRACKETS_RE = re.compile(r"[^\S\n]*(?:,[^\S\n]*)?\([^\S\n]*[A-Z]")
# In "par. 9, e par. 8 dell'informativa" the last one only is of the other text. Without the
# comma both may be, and the first one is not judged.
_AND_ONE_MORE_PART_RE = re.compile(
    rf"\s*,\s*(?:e|ed|and|nonché)\s+(?:(?:il|i|la|the)\s+)?(?={_PAR_WORD}|lett|punt|point|n\.)",
    re.IGNORECASE,
)


# "art. 33 (par. 9) del GDPR", "art. 33 GDPR (par. 9)": the same parts between brackets.
_OPENS_RE = re.compile(r"[^\S\n]{0,3}\([^\S\n]{0,3}")
_CLOSES_RE = re.compile(r"[^\S\n]{0,3}\)")
_CLOSED_LATER_RE = re.compile(r"[^()\n]{1,80}\)")


def _with_parts_at(text: str, ref: Reference, at: int) -> Reference | None:
    """``ref`` with the paragraph, the letters and the points written at ``at``, if any."""
    last = ref.provisions[-1]
    if not last.key.startswith("art:") or last.letters or last.point:
        return None
    m = _PARA_RE.match(text, at)
    para, end = (m.group(), m.end()) if m else ("", at)
    if last.paragraphs and para:
        return None
    letters, end_of = letters_after(text, end)
    # "(b)" alone after the act opens the next item of a list: "(a) art. 6 GDPR (b) art. 7".
    if letters and (para or not text[end:end_of].lstrip().startswith("(")):
        end = end_of
    else:
        letters = ()
    roman = _ROMAN_UNDER_RE.match(text, end) if letters else None
    if roman:
        number, end = roman.group("roman").lower(), roman.end()
    else:
        point = _POINT_RE.match(text, end)
        number = _point_number(point.group()) if point else ""
        end = point.end() if point and number else end
    part = replace(last, letters=letters, point=number)
    if para:
        paragraphs = tuple(dict.fromkeys(_paragraphs(para)))
        part = replace(part, paragraphs=paragraphs, commi=_are_commi(para))
    whole = Reference(ref.start, end, [*ref.provisions[:-1], part])
    whole = _with_more_paragraphs(text, _with_more_points(text, whole))
    return whole if whole.end > at else None


def _with_points_of_the_annex(text: str, ref: Reference, at: int) -> tuple[list[Provision], int]:
    """The provisions of ``ref``, whose last one is an annex, with the points written at
    ``at``, and where they end: "punti 4 e 9", "point 5(a)"."""
    annex = ref.provisions[-1]
    listed = _ANNEX_POINTS_RE.match(text, at)
    points = _points_listed(listed.group()) if listed else []
    more = len(points) > 1 and all(p.isdigit() for p in points)
    if listed and more and not _OF_SOMETHING_ELSE_RE.match(text, listed.end()):
        each = [replace(annex, point=str(int(p))) for p in dict.fromkeys(points)]
        return [*ref.provisions[:-1], *each], listed.end()
    one = _ANNEX_POINT_RE.match(text, at)
    number = one and (one.group("a") or one.group("n"))
    if not one or not number:
        return ref.provisions, at
    letters, end = letters_after(text, one.end())
    return [*ref.provisions[:-1], replace(annex, point=str(int(number)), letters=letters)], end


def _with_parts_in_brackets(text: str, ref: Reference) -> Reference:
    """``ref`` with the parts that a bracket right after it holds, and nothing else."""
    opens = _OPENS_RE.match(text, ref.end)
    if opens is None:
        return ref
    if ref.provisions[-1].key.startswith("annex:"):
        read, end = _with_points_of_the_annex(text, ref, opens.end())
        if end == opens.end() or ref.provisions[-1].point:
            return ref
    else:
        whole = _with_parts_at(text, ref, opens.end())
        if whole is None:
            return ref
        end, read = end_of_letters(text, whole.end), whole.provisions
    closes = _CLOSES_RE.match(text, end)
    # "(par. 1, lett. a)": the bracket of the letter is the one that closes. Not in "(lettera
    # z) del capitolato)", where the words after it say whose it is.
    if closes is None and (
        text.count("(", opens.start(), end) > text.count(")", opens.start(), end)
        or (_NOT_ITS_PARTS_RE.match(text, end) and _CLOSED_LATER_RE.match(text, end))
    ):
        return ref
    return Reference(ref.start, closes.end() if closes else end, read)


def _with_parts_after_the_act(text: str, ref: Reference, end: int, limit: int) -> int:
    """Give ``ref`` the paragraph, the letters and the points written after its act.

    ``end`` is where the act ends; the end of what was read is returned. On the same line
    only, and not beyond ``limit``, where the next reference starts.
    """
    last = ref.provisions[-1]
    if last.letters or last.point:
        return end
    bracket = _with_parts_in_brackets(text, Reference(ref.start, end, ref.provisions))
    if bracket.end > end:
        if bracket.end > limit or "\n" in text[end : bracket.end]:
            return end
        ref.provisions = bracket.provisions
        return bracket.end
    aside = _ACT_ASIDE_RE.match(text, end)
    at = aside.end() if aside else end
    if last.key.startswith("annex:"):
        read, point_end = _with_points_of_the_annex(text, ref, at)
        if point_end == at or point_end > limit or "\n" in text[end:point_end]:
            return end
        ref.provisions = read
        return point_end
    whole = _with_parts_at(text, ref, at)
    if whole is None or whole.end > limit or "\n" in text[end : whole.end]:
        return end
    after = end_of_letters(text, whole.end)
    if _NOT_ITS_PARTS_RE.match(text, after):
        joints = list(_AND_ONE_MORE_PART_RE.finditer(text, at, whole.end))
        if not joints:
            return end
        own = text[at : joints[-1].start()]
        part = _with_parts_at(own, Reference(0, 0, ref.provisions), 0)
        if part is None:
            return end
        ref.provisions = part.provisions
        return at + part.end
    if _may_be_of_a_judgment(text, after, whole.provisions):
        return end
    ref.provisions = whole.provisions
    return whole.end


def _may_be_of_a_judgment(text: str, at: int, provisions: Sequence[Provision]) -> bool:
    """Whether what is written at ``at`` may name a judgment, and ``provisions`` be a passage
    of it: "paragraph 134 (Schrems II)". Not "par. 1 (Liceità del trattamento)"."""
    if _A_JUDGMENT_RE.match(text, at):
        return True
    numbers = [int(n) for p in provisions for n in (*p.paragraphs, p.point) if n.isdigit()]
    return max(numbers, default=0) > 9 and _A_NAME_IN_BRACKETS_RE.match(text, at) is not None


# A part of a provision, however it is written: "par. 9", "9° comma", "nono paragrafo", "the
# ninth paragraph", "second sentence", "lett. h)", "point (h)(iv)", "punti i) e iv)", "n. 9)".
_NTH = (
    rf"(?:{_ORDINAL}|ultimo|penultimo|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth"
    r"|tenth|last|\d{1,2}(?:\s?[°º]|o|st|nd|rd|th))"
)
_IN_BRACKETS = rf"(?:{BRACKET}|\s?\(\s?[ivx]{{3,5}}\s?\))*"
_BY_NUMBER = rf"(?:\(\s?\d{{1,3}}\s?\)|\d{{1,3}}(?!\d|\s?/|\.\d)(?:[\s-]?(?:{_LATIN})\b)?\s?\)?){_IN_BRACKETS}"
_BY_LETTER = (
    rf"(?:\(?\s?(?:[a-z]{{1,2}}(?:[\s-]?(?:{_LATIN}))?|[ivx]{{3,5}})\s?\)"
    # "lett. a, b e h": not the "n" of "lett. a), n. 9", nor the "e" of "lett. c), e dell'art. 9".
    r"|(?:[b-df-np-z]|(?<!\)\s)(?<!\),\s)[aeo])(?=\s*(?:$|[,;)]|\.\s*$|(?:e|ed|and)\s+[a-z]\b|(?:del(?:la|lo)?|of)\b|dell['’])))"
    rf"{_IN_BRACKETS}"
)
_AND_MORE = r"\s*(?:,(?:\s*(?:e|ed|and|o|or)\b)?|\b(?:e|ed|and|o|or|al?|to)\b|[-–])\s*"
_ANY_PART = (
    rf"(?P<para>{_PAR_WORD}\s*{_PAR_LIST}){_IN_BRACKETS}"
    rf"|{_PAR_WORD}\s*\d{{1,3}}(?:/\d{{1,3}})+(?![\d/])"  # "par. 1/9"
    rf"|(?P<nth>{_NTH}(?:\s*(?:,|e|ed|and)\s*{_NTH}){{0,3}})\s+(?P<unit>comm[ai]|paragraf[oi]"
    r"|paragraphs?|sub-?paragraphs?|period[oi]|capovers[oi]|alinea|trattin[oi]|indents?|sentences?)\b"
    rf"|(?:lettere|lettera|lett\.|letters|letter|litt?\.|punti|punto|points|point|nn\.|sub|{NO_WORD})\s*"
    rf"(?:(?:da(?:lla)?|from)\s+)?(?:{_BY_NUMBER}(?:{_AND_MORE}{_BY_NUMBER})*"
    rf"|{_BY_LETTER}(?:{_AND_MORE}{_BY_LETTER})*)"
    rf"|(?:n\.|num\.|numero|no\.)\s*\d{{1,3}}(?:[\s-]?(?:{_LATIN})\b)?"
    rf"(?:\s?\)|{_NOT_OF_AN_ACT}{_AFTER_A_NUMBER})"
    rf"|\(\d{{1,2}}\){BRACKET}"  # "Article 6 GDPR (1)(h)"
    r"|capoverso\b|cpv\b\.?"  # "art. 640 cpv. c.p."
)
_ONE_PART_RE = re.compile(rf"(?:\b|(?={NO_WORD}))(?P<part>{_ANY_PART})", re.IGNORECASE)
# One more part after the reference: ", par. 9", "- par. 9", ": par. 9", "e la lett. h)".
_NEXT_PART_RE = re.compile(
    r"[^\S\n]{0,3}(?:[,:(–-][^\S\n]{0,3}){0,2}(?P<joint>(?:come[^\S\n]+pure|in[^\S\n]+combinato"
    r"[^\S\n]+disposto[^\S\n]+con|(?:read[^\S\n]+)?in[^\S\n]+conjunction[^\S\n]+with"
    r"|(?:e|ed|and|nonché)(?:[^\S\n]+(?:anche|pure|eventualmente|also))?)[^\S\n]+)?"
    r"(?:(?:in[^\S\n]+(?:particolare|particular)|segnatamente|namely|specifically)[^\S\n]*,?[^\S\n]+)?"
    r"(?:(?:il|la|i|le|al|alla|ai|alle|the|its)[^\S\n]+(?:su[oa][^\S\n]+)?)?"
    rf"(?P<part>{_ANY_PART})",
    re.IGNORECASE,
)
# The parts right before the article: "nono paragrafo dell'art. 33", "paragraph 2 of Articles
# 13 and 14", "the second sentence of Article 5(3)".
_PARTS_BEFORE_RE = re.compile(
    rf"(?:\s*(?:,\s*)?(?:dell['’]\s?|de(?:l|lla|llo|gli|i|lle)\s+{SAME}?|di\s+{SAME}"
    rf"|of\s+(?:the\s+)?{SAME}?))$",
    re.IGNORECASE,
)
_LETTER_NAMED_RE = re.compile(
    rf"\b([a-z]{{1,2}}(?:[\s-]?(?:{_LATIN}))?|[ivx]{{3,5}})\s?\)|\s([a-z])(?=\s*(?:$|,|e\b|ed\b|and\b))",
    re.IGNORECASE,
)


def _named_by(part: re.Match[str]) -> set[str] | None:
    """What a part names: {"9"} for "nono paragrafo", {"h", "iv"} for "point (h)(iv)"; None
    where it is of a kind that no rule reads ("second sentence")."""
    unit = (part.group("unit") or "").lower()
    if unit and not unit.startswith(("comm", "paragra")):
        return None
    if unit:
        nth = part.group("nth").lower()
        words = re.findall(rf"\d+|{_ORDINAL}|[a-z]+", nth)
        words = [w for w in words if w not in ("e", "ed", "and", "o", "st", "nd", "rd", "th")]
        if not all(w.isdigit() or w in _ORDINALS or w in _EN_ORDINALS for w in words):
            return None  # "ultimo comma"
        return {
            w if w.isdigit() else str((_ORDINALS if w in _ORDINALS else _EN_ORDINALS).index(w) + 1)
            for w in words
        }
    if part.group("para"):
        found = set(_paragraphs(part.group("para")))
    else:
        found = set(_points_listed(part.group()))
    for bracketed, bare in _LETTER_NAMED_RE.findall(part.group()[len(part.group("para") or "") :]):
        found.add(re.sub(r"[\s-]+", "", bracketed or bare).lower())
    return found or None  # "capoverso"


def _given_to_an_act(text: str, at: int, acts: Collection[int]) -> bool:
    """Whether the words at ``at`` give what is before them to an act: "par. 9 del
    Regolamento". Which one it is is not told, so nobody has looked for it."""
    aside = _BEFORE_ITS_OWNER_RE.match(text, at)
    start = aside.end() if aside else at
    return bool(_OWNER_RE.match(text, start)) and not _of_another_text(text, start, acts)


# One more number of a list that no rule has read, before the act: "art. 33, par. 1, e 9, del
# GDPR", "artt. 13; 14 del GDPR", "Article 5, 6, and 7 GDPR".
_ITS_BRACKETS = r"(?:\((?:\d{1,3}|[a-z]{1,2})\)){0,3}"
_ONE_MORE_NUMBER_RE = re.compile(
    r"[^\S\n]{0,3}(?:,[^\S\n]{0,3}|(?=(?:e|ed|and|nonché)\b|[;+/]))"
    r"(?P<part>(?:(?:e|ed|and|nonché)[^\S\n]+|[;+/][^\S\n]{0,3})?"
    rf"\(?\d{{1,3}}(?!\d|\s?/|\.\d)(?:[\s-]?(?:{_LATIN})\b)?\)?{_ITS_BRACKETS}){_NOT_A_QUANTITY}"
    r"(?=\s*(?:[,;(]|(?:e|ed|and|del(?:la|lo)?|of)\b|dell['’]|(?-i:[A-Z])|(?:d|c|l|t|reg|dir|cod)\.))",
    re.IGNORECASE,
)
_ANY_JOINT = r"(?:e/o|and/or|as\s+well\s+as|nonché|oppure|ovvero|ed|od|and|or|e|o|&)"
# After the act, one more number with its act: "art. 13 GDPR e 14 GDPR", "art. 13 GDPR, 14 GDPR".
_A_NUMBER_AND_ITS_ACT_RE = re.compile(
    rf"[^\S\n]{{0,3}}(?:[,;][^\S\n]{{0,3}}(?=\d)|(?:,[^\S\n]{{0,3}})?(?={_ANY_JOINT}))"
    rf"(?P<part>(?:{_ANY_JOINT}[^\S\n]{{1,3}})?\d{{1,3}}"
    rf"(?:[\s-]?(?:{_LATIN})\b)?)[^\S\n]{{1,3}}"
    r"(?:del(?:la|lo)?[^\S\n]{1,3}|dell['’][^\S\n]{0,3}|of[^\S\n]{1,3}(?:the[^\S\n]{1,3})?)?",
    re.IGNORECASE,
)
# Right after what was read, a number that may be one more item or a quantity: "l'art. 13 o 140
# prevede", "artt. 13 e 14 o 120 interessati" (see ``_with_e``, which leaves up to ten spaces
# after "e"); and one more article with its parts after ";": "artt. 13, par. 1; 33, par. 9".
_ITS_PART_FOLLOWS = rf"(?=,?[^\S\n]{{0,3}}(?:{_PAR_WORD}|(?:lett|lettera|points?|punto)\b|\(\d))"
_PERHAPS_ONE_MORE_RE = re.compile(
    rf"[^\S\n]{{0,3}}(?:;[^\S\n]{{0,3}}(?=\d{{1,3}}{_ITS_PART_FOLLOWS})"
    rf"|,[^\S\n]{{0,3}}(?=\d{{1,3}}[^\S\n]{{0,3}}(?:[,;]|\.(?!\s+(?-i:[a-zà-ù]))|$|\((?:\d|[a-z]\))"
    rf"|{_ANY_JOINT}[^\S\n]))"
    rf"|(?:,[^\S\n]{{0,3}})?(?=(?:{_ANY_JOINT}|/)[^\S\n]))"
    rf"(?P<part>(?:(?:{_ANY_JOINT}|/)[^\S\n]{{1,12}})?\d{{1,3}}(?!\d|\s?/|\.\d|-(?!(?:{_LATIN})\b)[a-z])(?:[\s-]?(?:{_LATIN})\b)?"
    rf"{_ITS_BRACKETS}){_NOT_A_QUANTITY}(?=[^\S\n]+\(?[a-z]|[^\S\n]{{0,3}}(?:[,.;]|$|\((?:\d|[a-z]{{1,2}}\))))",
    re.IGNORECASE,
)

# The end of "lett. s-bis)", when "s" was read.
_A_LATIN_LETTER_ENDS_RE = re.compile(rf"[\s-]?(?:{_LATIN})\s?\)", re.IGNORECASE)
# A letter or a number with its bracket that no rule has read: one more part, or the next point of the
# document's list, as in "g) GDPR, art. 6, par. 1, lett. f) e h) per tutti".
_A_PART_OR_A_POINT_RE = re.compile(
    rf"(?P<comma>,)?[^\S\n]{{1,3}}(?P<part>(?:{_ANY_JOINT}[^\S\n]{{1,3}})?\(?(?:[a-z]|\d{{1,3}})\))",
    re.IGNORECASE,
)


def _parts_not_read(
    text: str,
    written: str,
    ref: Reference,
    line: int,
    act_end: int,
    limit: int,
    acts: Collection[int],
) -> list[str]:
    """The parts written with ``ref`` that are in none of its provisions, as ``written``.

    ``text`` is what was read, with one joint for every list (see ``_one_joint``).

    Before the article, from the start of its ``line``; in the reference and after it, up to
    its act (one of ``acts``, where the acts are named); and after ``act_end``, where the act
    ends with what was read there, up to ``limit``, where the next reference starts. Those
    that the next words give to something else ("paragrafo 12 del contratto") are not the
    article's.
    """
    read = {name for p in ref.provisions for name in (*p.paragraphs, *p.letters, p.point) if name}
    missed: list[str] = []
    # Where the last thing read is a number or a letter, not the name of the act.
    end = max([ref.end, *(last for _, last in ref.doubts)])
    latin = _A_LATIN_LETTER_ENDS_RE.match(text, end)  # "lett. s-bis)" is read up to the "s"
    end = latin.end() if latin else end
    open_ends = {end}
    near = max(ref.end, act_end - 60)
    if any(m.end() == act_end for m in _ONE_PART_RE.finditer(text, near, act_end)):
        open_ends.add(act_end)

    def look_at(part: re.Match[str]) -> None:
        names = _named_by(part)
        if names is None or not names <= read:
            as_written = written[part.start("part") : part.end("part")]
            missed.append(_SPACES_RE.sub(" ", as_written).strip())

    def after(at: int, before_its_act: bool) -> None:
        """The parts one after the other from ``at`` on, and the numbers: "(f), 5 and 140"."""
        after_a_part = at in open_ends
        aside = _ACT_ASIDE_RE.match(text, at)
        if aside and not _NEXT_PART_RE.match(text, at):
            at = aside.end()
        in_doubt = False
        while True:
            chain: list[re.Match[str]] = []
            while (m := _NEXT_PART_RE.match(text, at)) and m.start("part") < limit:
                chain.append(m)
                at = m.end()
            letters_end = end_of_letters(text, at)
            if chain or letters_end > at:
                open_ends.add(letters_end)
            if in_doubt and letters_end > at:  # "b) e c)": the "c)" was not read either
                missed.append(_SPACES_RE.sub(" ", written[at:letters_end]).strip(" ,;"))
            at = letters_end
            if before_its_act:
                others = _of_another_text(text, at, acts)
            else:
                others = bool(_NOT_ITS_PARTS_RE.match(text, at))
                others = others and not _given_to_an_act(text, at, acts)
            if others:
                # "par. 9, e par. 8 dell'informativa": the last one only is of the other text.
                joints = [n for n, part in enumerate(chain) if n and part.group("joint")]
                chain = chain[: joints[-1]] if joints else []
            for part in chain:
                look_at(part)
            if before_its_act:
                number = _ONE_MORE_NUMBER_RE.match(text, at)
            else:
                number = _A_NUMBER_AND_ITS_ACT_RE.match(text, at)
                number = number if number and number.end() in acts else None
            if number is None and at in open_ends:
                number = _PERHAPS_ONE_MORE_RE.match(text, at)
            if number is None and after_a_part:
                number = _A_PART_OR_A_POINT_RE.match(written, at)
                if number and number.group("comma"):  # "b), ove previsto", not "b) l'avviso"
                    number = number if _PERHAPS_GOES_ON_RE.match(written, number.end()) else None
            if number is None or number.end() > limit or others:
                return
            first, at = number.span("part")
            missed.append(_SPACES_RE.sub(" ", written[first:at]))
            open_ends.add(at)
            in_doubt = True

    before = _PARTS_BEFORE_RE.search(text, max(line, ref.start - 30), ref.start)
    if before:
        # The last part that ends where those words start.
        for m in _ONE_PART_RE.finditer(text, max(line, before.start() - 60), before.start()):
            if m.end() == before.start():
                look_at(m)
    # Up to ``limit``: "punti 5(a) e 6(b)" may begin in the reference and end after it.
    for m in _ONE_PART_RE.finditer(text, ref.start, limit):
        if m.start() >= ref.end:
            break
        if _within(m.start(), ref.doubts):
            continue
        if not _OF_SOMETHING_ELSE_RE.match(text, m.end()):
            look_at(m)
    for first, last in ref.doubts:
        missed.append(_SPACES_RE.sub(" ", written[first:last]).strip(" ,;"))
    after(end, before_its_act=act_end > ref.end)
    if act_end > ref.end and limit >= act_end:
        after(act_end, before_its_act=False)
    return list(dict.fromkeys(missed))


# What a list has before and after the word that joins its last items: a number, a letter with
# its bracket, an ordinal, a roman number; and after it also a part ("o par. 9").
_IN_A_LIST = (
    rf"(?:\d(?:\s?[°º]|[\s-]?(?:{_LATIN})|[a-z]{{1,2}})?|\)|\b(?:[a-z]|(?-i:[IVX]{{1,5}})|{_ORDINAL}"
    rf"|{'|'.join(_EN_ORDINALS)}))"
)
_A_NAMED_PART = (
    rf"(?:(?:il|la|i|le|al|alla|ai|alle|the|its)\s{{1,3}})?(?:{_PAR_WORD}|(?:{_ORDINAL}|ultimo|penultimo"
    rf"|{'|'.join(_EN_ORDINALS)}|last)\b|(?:lettera|lettere|letters?|lit|punti|punto|points?|numer[oi]|sub"
    r"|capoverso|cpv)\b|(?:lett|litt?|nn?|num)\.)"
)
_GOES_ON = (
    rf"(?:\(?\s?\d{{1,4}}(?!\d|\s?/\s?\d|\.\d){_NOT_A_QUANTITY}"
    rf"|\(?\s?(?:[a-z]{{1,2}}(?:[\s-]?(?:{_LATIN}))?|[ivx]{{3,5}})\s?\)"
    r"|[a-z](?=\s*(?:$|[,;.)]|(?:del(?:la|lo)?|of)\b|dell['’]))|(?-i:[IVX]{1,5})\b"
    rf"|{_A_NAMED_PART})"
)
_JOINT_RE = re.compile(
    rf"(?P<before>{_IN_A_LIST}(?:[^\S\n]{{0,3}},)?[^\S\n]{{0,3}})"
    r"(?P<joint>&|(?<=\s)(?:e/o|and/or|as\s+well\s+as|nonché|oppure|ovvero|od|or|o"
    r"|(?:e|ed|o|and|or)\s{1,3}(?:anche|pure|also))(?=\s)"
    rf"|/(?=[^\S\n]{{0,3}}(?:{_PAR_WORD}|lett)))"
    rf"(?=[^\S\n]{{0,3}}{_GOES_ON})",
    re.IGNORECASE,
)
# After ";" an item is read only on the same line, and only if the act, or "of this contract",
# comes right after the list: "artt. 13; 14 GDPR", "lett. a); z), GDPR". Elsewhere it is the next
# item of the document's own list: "artt. 13, 14; 2. registro", "lett. f); g) codice etico".
_WHOSE = rf"(?:del(?:la|lo)?[^\S\n]|dell['’][^\S\n]?|of[^\S\n](?:the[^\S\n])?){SAME}?"
_A_KIND = r"(?:regolamento|regulation|direttiva|directive|decreto|legge|law|codice|code)[^\S\n]"
_OF_THIS_ONE_RE = re.compile(r"(?:present[ei]|this|these)\b", re.IGNORECASE)
_AND_ONE = r"(?:e|ed|o|and|or)[^\S\n]"
# "Art. 13/14 GDPR", "artt. 13; 14 GDPR", "par. 1 / 2": two of them. Not "art. 5/2020" and not
# a date.
_NUMBERS_WITH_SIGNS_RE = re.compile(
    rf"\b(?:artt?\.|art\b|arts\b\.?|articol[oi]|articles?|{_PAR_WORD})\s*\d{{1,3}}"
    r"(?:[^\S\n]?/[^\S\n]?\d{1,3})+(?!\d|[^\S\n]?/)"
    r"|\b(?:artt\b\.?|arts\b\.?|articoli|articles)[^\S\n]*\d{1,4}"
    rf"(?:[^\S\n]?[,;][^\S\n]?(?:{_AND_ONE})?\d{{1,4}}(?!\d|\s?[/)]|\.\d))+"
    rf"(?:[^\S\n]{_AND_ONE}\d{{1,4}}(?!\d))?"
    rf"(?:[^\S\n]?,)?[^\S\n]?\(?(?P<of>{_WHOSE})?(?P<kind>{_A_KIND})?",
    re.IGNORECASE,
)
_A_LETTER = rf"\(?[a-z]{{1,2}}(?:[ -]?(?:{_LATIN}))?\)"
_LETTERS_WITH_SIGNS_RE = re.compile(
    rf"(?<=[a-z]\))(?:[^\S\n]?[,;][^\S\n]?(?:{_AND_ONE})?{_A_LETTER}){{1,20}}"
    rf"(?:[^\S\n]{_AND_ONE}{_A_LETTER})?"
    rf"(?:[^\S\n]?,[^\S\n]?{_WHOSE}|[^\S\n]?,[^\S\n]?|[^\S\n]?{_WHOSE})(?P<kind>{_A_KIND})?",
    re.IGNORECASE,
)
# "Art. 6, par. 1, b) GDPR": a letter without its word, right after the number, is of that
# paragraph if another is joined to it ("b) e c)"), if whose it is comes next, or nothing of its
# own: a sign, "e", the end. Not "a) art. 6, par. 1, b) art. 9", where it opens the next item of
# the document's own list. After _JOINT_RE, so "e" stands for every word and has spaces after it.
_OF_AN_ACT = (
    rf"{_WHOSE}(?=(?:present[ei]|this|these|regolamento|regulation|direttiva|directive|decreto|legge"
    r"|law|codice|code)\b)"
)
_LETTER_WITHOUT_WORD_RE = re.compile(
    rf"(?:(?<=\d)|(?<=\d\))|(?<=\dbis)|(?<=[- ]bis)|(?<=[- ]ter)|\b{_NTH}[^\S\n]comma)"
    r"(?:[^\S\n]?,)?[^\S\n]"
    rf"(?P<letters>(?!\(?{A_NOTE}\)|\((?:(?-i:[A-Z])|x)\)){_A_LETTER}(?:(?:[^\S\n]?[,/–-][^\S\n]?|[^\S\n])"
    rf"(?P<joined>(?:e|ed|o|a|and|or|to)[^\S\n]{{1,14}})?{_A_LETTER}){{0,20}})"
    r"(?P<gap>(?:[^\S\n]?,)?[^\S\n]?)(?:(?P<then>[.,;:()\]»”\"|/–-]|\s*$|\n(?!\s{0,14}(?-i:[a-zà-ù]))"
    r"|(?:e|ed|o|od|and|or|nonché|oppure|ovvero|as[^\S\n]well)\b"
    rf"|{_OF_AN_ACT})|(?P<of>{_WHOSE})?)",
    re.IGNORECASE,
)
# A number after a joint, and what follows the item of a list: the next one, a part of it, whose
# it is, the end of the phrase, or a word that a quantity seldom has after it ("Article 55 or 56
# shall"). Not what is counted ("o 120 interessati", "or 12 standard clauses", "or 12-month
# periods") nor a preposition ("or 100 at most", "o 120 al giorno"): in the texts of 357 acts it
# follows an article joined in this way six times.
_NOT_WHAT_IS_COUNTED = (
    r"(?:e|ed|o|od|che|se|ove"
    r"|quando|qualora|purché|salvo|ma|anche|non|si|è|sono|siano?|ha|hanno|può|possono|dev(?:e|ono)|va|vanno"
    r"|val(?:e|gono)|preved(?:e|ono)|dispon(?:e|gono)|impon(?:e|gono)|richied(?:e|ono)|stabilis(?:ce|cono)"
    r"|consent(?:e|ono)|riguardan?o?|disciplinan?o?|regolan?o?|applican?o?|rispettivamente|separatamente"
    r"|and|or|if|unless|when|where|which|that|but|not"
    r"|only|also|shall|is|are|was|were|be|may|must|can(?:not)?|could|should|will|would|do(?:es)?|has|have"
    r"|appl(?:y|ies)|provides?|requires?|respectively|separately)\b"
)
_THE_NUMBER_RE = re.compile(
    rf"[^\S\n]{{0,3}}\(?\s?\d{{1,4}}(?:\s?[°º])?(?:[\s-]?(?:{_LATIN})\b|[a-z]{{1,2}}(?![a-z]))?\s?\)?",
    re.IGNORECASE,
)
_AFTER_AN_ITEM_RE = re.compile(
    r"\s*(?:$|[,;:.)\]»”\"]|\(\s?(?:\d{1,3}|[a-z]{1,2}|[ivx]{1,5})\s?\)|[-–]\s?\d|\s[-–]\s"
    rf"|{_ANY_JOINT}\s*\(?\d|(?:del(?:la|lo)?|of|di\s+(?:tale|detto|detta|cui))\b|dell['’]|(?:d|c|l|t|reg|dir|cod)\."
    rf"|{_PAR_WORD}|(?:lett|litt?|punt[oi]|points?|letter[ae]?s?|nn?\.|cpv|capovers[oi]|ss|segg?|et\s+seq)\b"
    rf"|{_NOT_WHAT_IS_COUNTED})",
    re.IGNORECASE,
)
# "gli artt. 13 o": after a plural and one item the next number is an item, whatever follows it.
_A_PLURAL_AND_ONE_RE = re.compile(
    r"\b(?:artt\b\.?|articoli|arts\b\.?|articles|parr\b\.?|paragrafi|paragraphs|paras\b\.?|commi)"
    rf"\s{{0,3}}\(?\d{{1,4}}(?:\s?[°º])?(?:[\s-]?(?:{_LATIN})\b|[a-z]{{1,2}})?\)?(?:\(\d{{1,3}}\))?"
    r"\s{0,3}(?:,\s{0,3})?$",
    re.IGNORECASE,
)

# One more article of a list, each with its own parts: "dell'articolo 6, paragrafo 1, lettera
# a), dell'articolo 9, paragrafo 2, lettera a), del GDPR". The comma closes the parts of article
# 6, where the two articles have the same preposition. Not in "l'art. 5, lettera a) dell'art. 6"
# and "l'art. 5, par. 1, e par. 2, dell'art. 6": the parts are of the next one.
_AN_ARTICLE_RE = re.compile(
    r"\b(?:artt?\.|art\b|arts\b\.?|articol[oi]|articles?)\s{0,3}(?=\d)", re.IGNORECASE
)
_THEN_ANOTHER_RE = re.compile(
    rf",\s{{0,3}}(?:dell['’]\s?|of\s{{1,3}}(?:the\s{{1,3}})?)(?={_AN_ARTICLE_RE.pattern})",
    re.IGNORECASE,
)
_SAME_WORDS_RE = re.compile(r"(?:dell['’]\s?|degli\s|dei\s|of\s(?:the\s)?)$", re.IGNORECASE)
_PARTS_AGAIN_RE = re.compile(rf"\b(?:e|ed|and|or)\s+{_PAR_WORD}", re.IGNORECASE)
# The words a paragraph, a letter and a point are written with. Not "il", "la", "i": in "l'art.
# 6, i commi 1 e 2, dell'art. 7" the commi are of the next one.
_PART_WORD_RE = re.compile(
    rf"\(?\d{{1,4}}(?:[-–]\d{{1,4}})?[°º]?(?:-?(?:{_LATIN}))?(?:\([a-z0-9]{{1,4}}\))*\)?"
    rf"|(?:{_LATIN})|\(?(?:[a-z]{{1,2}}(?:-(?:{_LATIN}))?|[ivx]{{1,5}})\)|[a-hj-z]|ed|and|or|to|da"
    r"|parr?|paragraf[oi]|comm[ai]|co|capovers[oi]|cpv|lett|letter[ae]|lit|punt[oi]|nn?|num|numer[oi]"
    rf"|period[oi]|fras[ei]|paras?|(?:sub)?paragraphs?|points?|letters?|sentences?|{_ORDINAL}"
    rf"|{'|'.join(_EN_ORDINALS)}|ultim[oa]|penultim[oa]|last",
    re.IGNORECASE,
)


# The labels of the document's own lists, in their order: "a", "b"; without j and k, as in Italian,
# up to "z", "aa", "bb"; "i", "ii"; "1", "2".
_LABELS = (
    [*ascii_lowercase],
    [*"abcdefghilmnopqrstuvz", *(2 * x for x in "abcdefghilmnopqrstuvz")],
    "i ii iii iv v vi vii viii ix x xi xii xiii xiv xv".split(),
    [str(n) for n in range(1, 100)],
)
_ONE_AFTER_THE_OTHER = frozenset(two for labels in _LABELS for two in pairwise(labels))
_A_NAME = rf"(?:\d{{1,3}}|[a-z]{{1,2}}(?:[\s-]?(?:{_LATIN}))?|[ivx]{{3,5}})"
# "(a)", "a)", "(ii)", "9)", and "9." before a word or a bracket. Not the "(1)" of "6(1)(a)".
_LABEL_RE = re.compile(
    rf"(?<![\w()])(?P<open>\(\s?|)(?P<name>{_A_NAME})"
    r"(?:\s?\)|(?<=\d)\.(?=[^\S\n]+[(\[\"«“]?(?:(?P<capital>(?-i:[A-ZÀ-Ù]))|[a-zà-ù])))",
    re.IGNORECASE,
)
# Before a label: the word of a part ("lett. a)"), or the end of a reference ("Article 33(1), ").
_BEFORE_A_LABEL_RE = re.compile(
    rf"(?:(?P<word>\b(?:{_PAR_WORD}|(?:lett|litt?|let|nn?|num|sub|artt?|articol[oi]|articles?|letter[ae]?s?"
    rf"|punt[oi]|points?|numer[oi]|sections?|clauses?|clausol[ae])\b\.?))|[\d)°º]|\b(?:{_LATIN}))"
    rf"(?P<gap>\s*(?:[,/–-]\s*)?(?:(?:{_ANY_JOINT}|to|a)\b\s*)?)$",
    re.IGNORECASE,
)
# What is left of a list after one of its letters: "(c) or (f)", in "Article 6(1)(a), (b), (c) or (f)".
_THE_REST_OF_ITS_LIST_RE = re.compile(
    rf"(?:\s{{0,3}}(?:[,–-]\s{{0,3}})?(?:(?:{_ANY_JOINT}|to|a)\s{{1,3}})?\(?\s?{_A_NAME}\s?\)){{0,20}}",
    re.IGNORECASE,
)
# "lettere a) e", "points (a) and": after a plural and one letter, the next one is of the reference.
_A_PLURAL_AND_ONE_LETTER_RE = re.compile(
    r"\b(?:lettere|letters|punti|points|commi|paragrafi|parr|paragraphs|paras)\b\.?\s{0,3}"
    rf"(?:(?:da|from)\s{{1,3}})?\(?\s?{_A_NAME}\s?\)?\s{{0,3}}(?:,\s{{0,3}})?(?:(?:{_ANY_JOINT}|to|a)\s{{1,3}})?$",
    re.IGNORECASE,
)
# After a label that is of the reference before it: the end, a sign that closes, "and" with a part
# or an article, whose it is.
_GOES_ON_WITH_IT_RE = re.compile(
    r"(?:\"|\s*(?:$|[;|\])»”]|\.(?!\.))"
    rf"|\s*(?:,\s*)?{_ANY_JOINT}\b\s*{_A_NAMED_PART}"
    rf"|\s*(?:,\s*(?:{_ANY_JOINT}\b\s*)?|{_ANY_JOINT}\b\s*)(?:{_WHOSE})?{_AN_ARTICLE_RE.pattern}"
    rf"|\s{{1,3}}{_WHOSE}(?:{_A_KIND}|{_AN_ARTICLE_RE.pattern}|{_OF_THIS_ONE_RE.pattern}|{_PAR_WORD}))",
    re.IGNORECASE,
)
# And what may follow the next point of a list as well: a comma, a colon, one more letter, a note
# between brackets, "to", what an article does. "(z), as amended", but "b), ove previsto, avviso";
# "(z) (consent)", but "b) (ove previsto)"; "(z) applies", but "(b) apply the policy".
_PERHAPS_GOES_ON_RE = re.compile(
    rf"(?:\s*(?:[,:]|\.\.|[(\"](?=[a-z]{{3}}))"
    rf"|\s*(?:[-–]|(?:{_ANY_JOINT}|to|a)\b)\s*(?:{_GOES_ON}|{_AN_ARTICLE_RE.pattern})"
    r"|\s{1,3}(?:(?:non\s)?si\sapplican?o?|preved(?:e|ono)|appl(?:y|ies)|(?:shall|do(?:es)?)\s(?:not\s)?apply)\b)",
    re.IGNORECASE,
)
# After the next point the line goes on: after "art. 6, par. 1, h)" the next one starts with "h)", or
# with an article.
_THE_ROW_ENDS_RE = re.compile(
    rf"[^\S\n]*\n\s*(?:\n|[-–•*·]|\(?\w{{1,4}}\s?[).]|{_AN_ARTICLE_RE.pattern})", re.IGNORECASE
)
_MORE_BRACKETS_RE = re.compile(rf"(?:\s?\(\s?{_A_NAME}\s?\)){{0,3}}", re.IGNORECASE)
_WHOSE_IT_IS_RE = re.compile(rf"\s{{0,3}}(?:,\s{{0,3}})?(?P<of>{_WHOSE})?", re.IGNORECASE)
_AN_ITEM_IS_LONG = 1000
_A_ROW_RE = re.compile(r"^[^\S\n]*\((?P<number>\d{1,3})\)", re.MULTILINE)
_A_LONG_ITEM = 5000  # with a list of its own


def _is_of_the_reference(
    text: str,
    start: int,
    end: int,
    acts: Collection[int],
    ends: Collection[int],
    comes_next: bool,
) -> bool:
    """Whether the label in ``text[start:end]`` is of the reference before it, by what follows.

    ``comes_next``: after the last label of the document's own list."""
    joined = text.startswith("(", end)  # "Article 6", and on the next line "(1)(f)"
    more = _MORE_BRACKETS_RE.match(text, end)
    end = more.end() if more else end
    rest = _THE_REST_OF_ITS_LIST_RE.match(text, end)
    last = rest.end() if rest else end
    if joined or _GOES_ON_WITH_IT_RE.match(text, last):
        return True
    if not comes_next and _PERHAPS_GOES_ON_RE.match(text, end):
        return True
    if comes_next and _A_PLURAL_AND_ONE_LETTER_RE.search(text, max(0, start - 40), start):
        return True
    then = _WHOSE_IT_IS_RE.match(text, last)
    if then is None or then.end() not in acts:
        return False
    article = [*_AN_ARTICLE_RE.finditer(text, max(0, start - 60), start)][-1:]
    return bool(then.group("of") or not article or not _has_its_act(text, article[0].start(), ends))


def _closes_a_bracket(text: str, m: re.Match[str], gap_at: int) -> bool:
    """Whether the ")" of the label closes a bracket opened before it: "GDPR (artt. 5 e 6)".

    After a plural and one number, that ends at ``gap_at``, it is looked for further back.
    """
    if m.group("open") or text[m.end() - 1] != ")":
        return False
    far = 400 if _A_PLURAL_AND_ONE_RE.search(text, max(0, gap_at - 60), gap_at) else 80
    still_open = 0
    for sign in re.findall(r"[()]", text[max(0, m.start() - far) : m.start()]):
        still_open = still_open + 1 if sign == "(" else max(0, still_open - 1)
    return still_open > 0


def _is_its_paragraph(m: re.Match[str], rows: Mapping[int, Sequence[int]]) -> bool:
    """Whether the "(9)" that starts a line is of the "Article 33" at the end of the line before.

    It is, when no other line near it starts with "(8)" or "(10)": then it is no point of a list.
    """
    number = m.group("name")
    if not (m.group("open") and number.isdigit()):
        return False
    first, far = m.start() - _A_LONG_ITEM, m.end() + _A_LONG_ITEM
    beside = (rows.get(int(number) + one, ()) for one in (-1, 1))
    return not any(bisect_left(at, first) < bisect_left(at, far) for at in beside)


def _without_labels(text: str, acts: Collection[int], ends: Collection[int]) -> str:
    """``text`` with ";" for the labels of the document's own lists that follow a reference.

    "(i) act on instructions, Article 28(3)(a), (ii) keep the data confidential": "(ii)" is no
    letter of the article. A label is of the document's list when it starts a line, or when it
    comes next after the last one, unless what follows it goes on with the reference. The last
    one of each list: in "(f) ...: (i) ..., (ii) ..., (g) ..." the "(g)" comes after "(f)".
    """
    pieces: list[str] = []
    done = 0
    lists: list[tuple[str, str, int]] = []  # of each list still open: its sign, its last label
    rows: defaultdict[int, list[int]] = defaultdict(list)
    for row in _A_ROW_RE.finditer(text):
        rows[int(row.group("number"))].append(row.start())
    for m in _LABEL_RE.finditer(text):
        sign, name = m.group("open").strip(), m.group("name").lower()
        inner = len(lists) - 1
        of = [
            n
            for n, (its_sign, last, end) in enumerate(lists)
            if sign == its_sign
            and (last, name) in _ONE_AFTER_THE_OTHER
            and m.start() - end < (_AN_ITEM_IS_LONG if n == inner else _A_LONG_ITEM)
        ]
        comes_next = bool(of)
        before = _BEFORE_A_LABEL_RE.search(text, max(0, m.start() - 40), m.start())
        if before:
            gap = before.group("gap")
            if "\n" in gap:  # "commi 6 e", and on the next line "7. Il", ends a sentence
                more = _PLURAL_PARAGRAPHS_RE.search(text, before.start() - 20, m.start())
                a_point = not m.group("capital") or (comes_next and not more)
            else:
                a_point = comes_next and "/" not in gap and not m.group("capital")
                a_point = a_point and not _THE_ROW_ENDS_RE.match(text, m.end())
            if before.group("word") or not a_point:
                continue
            if _closes_a_bracket(text, m, before.start("gap")):
                continue
            if _is_of_the_reference(text, m.start(), m.end(), acts, ends, comes_next):
                continue
            if "\n" in gap and not comes_next and _is_its_paragraph(m, rows):
                continue
            pieces += [text[done : m.start()], ";".ljust(m.end() - m.start())]
            done = m.end()
        if any(name in labels for labels in _LABELS):
            lists = [*(lists[: of[-1]] if of else lists[-7:]), (sign, name, m.end())]
    return "".join([*pieces, text[done:]])


def _is_an_item(text: str, end: int, acts: Collection[int]) -> bool:
    """Whether the number that ends at ``end`` is an item, by what follows it: not a quantity."""
    aside = _ACT_ASIDE_RE.match(text, end)  # "o 14 (dati non raccolti) del GDPR"
    at = aside.end() if aside else end
    then = _SPACES_RE.match(text, at)
    return bool(_AFTER_AN_ITEM_RE.match(text, at)) or (then.end() if then else at) in acts


def _has_its_act(text: str, start: int, ends: Collection[int]) -> bool:
    """Whether an act ends right before ``start``: "GDPR, artt. 82"."""
    before = text[max(0, start - 6) : start]
    return start - len(before) + len(before.rstrip(" ,:(")) in ends


def _with_commas(m: re.Match[str], acts: Collection[int], ends: Collection[int]) -> str:
    """``m`` with a comma for "/" and ";"; for ";" only before one of ``acts``, or "of this"."""
    if "/ " in m.group() and not _is_an_item(m.string, m.end(), acts):
        return m.group()  # "par. 1 / 120 interessati"
    if ";" in m.group():
        if _has_its_act(m.string, m.start(), ends):
            return m.group()  # "GDPR, artt. 82, 83; 20 e 21 NIS2": the first two have their act
        if m.end() not in acts and m.start("kind") not in acts:
            if "of" not in m.re.groupindex or not m.group("of"):
                return m.group()
            if not _OF_THIS_ONE_RE.match(m.string, m.end()):
                return m.group()
    return re.sub("[/;]", ",", m.group())


def _with_the_word(m: re.Match[str], acts: Collection[int], ends: Collection[int]) -> str:
    """``m`` with the sign for "lett." before its letter, where the letter is the paragraph's."""
    if m.group("joined") is None and m.group("then") is None and "," not in m.group("gap"):
        if m.end() not in acts:
            return m.group()
        article = [*_AN_ARTICLE_RE.finditer(m.string, max(0, m.start() - 60), m.start())][-1:]
        if not m.group("of") and article and _has_its_act(m.string, article[0].start(), ends):
            return m.group()  # "f) GDPR, art. 6, par. 1, g) GDPR, art. 9": the next item
    at = m.start("letters") - m.start()
    return m.group()[: at - 1] + NO_WORD + m.group()[at:]


def _with_e(m: re.Match[str], acts: Collection[int]) -> str:
    """``m`` with "e" for its joint; with a comma for "&" where there is no space: "13&14".

    As it is before a number that may be a quantity (``_parts_not_read`` names it)."""
    text, number = m.string, _THE_NUMBER_RE.match(m.string, m.end())
    if number and not _is_an_item(text, number.end(), acts):
        joint_at = m.start("joint")
        if not _A_PLURAL_AND_ONE_RE.search(text, max(0, joint_at - 60), joint_at):
            return m.group()
    before, joint = m.group("before"), m.group("joint")
    between_spaces = before[-1:].isspace() and text[m.end() : m.end() + 1].isspace()
    return before + ("e" if between_spaces else ",").ljust(len(joint))


def _another_article(text: str, m: re.Match[str]) -> str:
    """``m`` (", dell'" before an article): the comma alone, if an article and its parts end there."""
    before = [*_AN_ARTICLE_RE.finditer(text, max(0, m.start() - 120), m.start())]
    if not before or not _SAME_WORDS_RE.search(
        text, max(0, before[-1].start() - 8), before[-1].start()
    ):
        return m.group()
    parts = text[before[-1].end() : m.start()]
    words = re.findall(r"[^\s,.]+", parts)
    if _PARTS_AGAIN_RE.search(parts) or not all(_PART_WORD_RE.fullmatch(word) for word in words):
        return m.group()
    return ",".ljust(len(m.group()))


def _one_joint(text: str, named: Sequence[tuple[int, int]]) -> str:
    """``text`` with one word, "e", between the items of every list, in as many characters.

    ``named`` are the places where an act is named.

    A list is joined in many ways: "13 o 14", "5 and/or 6", "b) oppure c)", "1 nonché 2", "13 &
    14", "par. 1, o par. 9", "13/14", "13; 14". The rules read "e", "ed", "and" and the comma:
    until 29 December 2026 the last item of the others was lost, and nobody said so. Not before
    a quantity: "par. 1 o 72 ore dopo". So ", dell'articolo 9" after another article.
    """
    acts, ends = frozenset(at for at, _ in named), frozenset(end for _, end in named)
    text = text.replace(NO_WORD, " ")  # it stands for a word only where it is put here
    text = _without_labels(text, acts, ends)
    text = _NUMBERS_WITH_SIGNS_RE.sub(lambda m: _with_commas(m, acts, ends), text)
    text = _LETTERS_WITH_SIGNS_RE.sub(lambda m: _with_commas(m, acts, ends), text)
    text = _JOINT_RE.sub(lambda m: _with_e(m, acts), text)
    text = _LETTER_WITHOUT_WORD_RE.sub(lambda m: _with_the_word(m, acts, ends), text)
    return _THEN_ANOTHER_RE.sub(lambda m: _another_article(m.string, m), text)


def _references(text: str, named: Sequence[tuple[int, int]] = ()) -> list[Reference]:
    """The references to provisions in ``text``; ``named`` are the places where an act is
    named, in order (a list of articles is cut at a bracket that holds one). ``text`` has one
    joint for every list (see ``_one_joint``)."""
    refs: list[Reference] = []
    for m in _PARAGRAPH_FIRST_RE.finditer(text):
        letters, end = letters_after(text, m.end())
        listed = _POINT_BETWEEN_RE.match(text, end)
        points = _points_listed(listed.group("points")) if listed else []
        of = _THEN_ITS_ARTICLE_RE.match(text, listed.end() if listed else end)
        key = _article_key(of.group("num")) if of else None
        paragraphs = _paragraphs(m.group("para") or m.group("word"))
        if of is not None and key is not None and paragraphs:
            commi = _are_commi(m.group())
            letters = letters or cited_letters(text, m.start(), of.end())
            provision = Provision(key, tuple(dict.fromkeys(paragraphs)), commi, letters)
            provisions = [replace(provision, point=point) for point in points or [""]]
            refs.append(Reference(m.start(), of.end(), provisions))
    for m in _ARTICLE_RANGE_RE.finditer(text):
        provisions = _article_provisions(text, m.start(), m.start("items"), m.end("items"))
        if provisions:
            refs.append(Reference(m.start(), m.end(), provisions))
    taken = sorted((r.start, r.end) for r in refs)
    acts = [start for start, _ in named]
    for pattern in (_ARTICLES_RE, _ARTICLE_RE):
        for m in pattern.finditer(text):
            if _within(m.start(), taken):
                continue
            pieces = [(m.start(), m.start("items"), m.end())]
            doubts: list[tuple[int, int]] = []
            if pattern is _ARTICLES_RE and "(" in m.group("items"):
                pieces = _pieces(text, m, acts)
            elif pattern is _ARTICLE_RE:
                doubts, stop = _doubtful_numbers(text, m.start("items"), m.end())
                pieces = [(m.start(), m.start("items"), stop)]
            for start, numbers, end in pieces:
                provisions = _article_provisions(text, start, numbers, end, doubts)
                if provisions:
                    refs.append(Reference(start, end, provisions, doubts=doubts))
        taken = sorted((r.start, r.end) for r in refs)
    places = frozenset(acts)
    refs = [_with_dotted_paragraph(text, ref, places) for ref in refs]
    refs = [
        _with_more_paragraphs(text, _with_more_points(text, ref, places), places) for ref in refs
    ]
    refs = [_with_parts_in_brackets(text, ref) for ref in refs]
    for m in _RECITAL_RE.finditer(text):
        provisions = [Provision(f"recital:{n}") for n in dict.fromkeys(_numbers(m.group("items")))]
        refs.append(Reference(m.start(), m.end(), provisions))
    for m in _ANNEX_RE.finditer(text):
        key, start, end = _annex_key(m), m.start(), m.end()
        annexes = [Provision(key)]
        while one_more := _ONE_MORE_ANNEX_RE.match(text, end) if key[6] in "IVX" else None:
            annexes.append(Provision(_annex_key(one_more)))
            end = one_more.end()
        if len(annexes) > 1:
            refs.append(Reference(start, end, annexes))
            continue
        point, letters = "", ()
        after = _ANNEX_POINT_RE.match(text, end)
        before = _POINT_OF_ANNEX_RE.search(text[max(0, start - 60) : start])
        bare = Reference(start, end, [Provision(key)])
        each_point, points_end = _with_points_of_the_annex(text, bare, end)
        if len(each_point) > 1:
            refs.append(Reference(start, points_end, each_point))
            continue
        if after:
            number = after.group("a") or after.group("n") or after.group("b")
            point, end = str(int(number)), after.end()
            letters = cited_letters(text, None, end)
        elif before:
            point = str(int(before.group("a")))
            letters = cited_letters(before.group("sub"), None, 0) if before.group("sub") else ()
        annex = Reference(start, end, [Provision(key, (), False, letters, point)])
        refs.append(_with_parts_in_brackets(text, annex))
    return sorted(refs, key=lambda r: r.start)


# ─── Linking references, acts and quotes ─────────────────────────────

# The longest quote that is compared, and the shortest: see citation_verifier.
MAX_QUOTE_CHARS = 1500


def _specific(quote: str) -> bool:
    """Whether a quote has enough words to be looked for in an official text."""
    return len(quote) >= MIN_QUOTE_CHARS and len(quote.split()) >= MIN_QUOTE_WORDS


_ABBREVIATIONS = re.compile(
    r"\b(?:artt?|parr?|n|lett|co|cfr|es|ecc|d\.lgs|lgs|l|reg|dir|no|para)\.", re.IGNORECASE
)
# The spaces just inside the marks are part of the quote, stripped where it is
# used: "«\s*...\s*»" could split a run of spaces in too many ways. Straight marks are
# paired in the order they come, the short pairs too ("short": a name, not a quote), or
# in 'the "GDPR") and Article 28 of this Agreement (the "DPA")' the words between the two
# names would be read as a quote. A quote between «» or “” may take more lines: the
# paragraphs of an article, one below the other. In ‘...’ an apostrophe before a letter is
# not the end.
_QUOTE_RE = re.compile(
    r"«(?P<a>[^«»]{20,1500}?)»|“(?P<b>[^“”]{20,1500}?)”|„(?P<d>[^„“”\n]{20,1500}?)[“”]"
    r"|(?<![^\W_])‘(?P<e>(?:[^‘’\n]|’(?=[^\W\d_])){20,1500}?)’(?![^\W\d_])"
    r"|(?<!['\w])''(?P<f>(?:[^'\n]|'(?!')){20,1500}?)''(?!')"
    r"|\"(?P<c>[^\"\n]{20,1500}?)\"|\"(?P<short>[^\"\n]{0,19})\""
)
# Any words between marks, however few or many, to say which ones are not compared.
_ANY_QUOTE_RE = re.compile(
    r"«([^«»]+)»|“([^“”]+)”|„([^„“”\n]+)[“”]"
    r"|(?<![^\W_])‘((?:[^‘’\n]|’(?=[^\W\d_]))+)’(?![^\W\d_])"
    r"|(?<!['\w])''((?:[^'\n]|'(?!'))+)''(?!')|\"([^\"\n]*)\""
)


# A name between quotation marks is no quote of law, however long: the name of an act
# alone in its brackets ('Regolamento (UE) 2016/679 ("Regolamento generale sulla protezione
# dei dati")', "(di seguito, la «Normativa in materia di protezione dei dati»)"), and a
# name being defined ('"Normativa Applicabile in materia di Protezione dei Dati" indica').
_NAME_IN_BRACKETS_RE = re.compile(
    r"\([^\S\n]*(?:(?:(?:di|nel|in)[^\S\n]+seguito|d['’]ora[^\S\n]+in[^\S\n]+(?:poi|avanti)"
    r"|hereinafter|c\.[^\S\n]?d\.|cosiddett[oaie]|ossia|cioè|anche|congiuntamente|collectively"
    r"|together)[,:]?[^\S\n]*)?(?:(?:il|lo|la|i|gli|le|l['’]|the)[^\S\n]*)?$",
    re.IGNORECASE,
)
_DEFINES_RE = re.compile(
    r"[^\S\n]*(?:means|shall[^\S\n]+mean|refers[^\S\n]+to|indica(?:no)?|significa"
    r"|si[^\S\n]+intend(?:e|ono)|ha[^\S\n]+il[^\S\n]+significato)\b",
    re.IGNORECASE,
)


# The title of an act between quotation marks, right after the act or after "recante": 'd.lgs.
# 30 aprile 1992, n. 285, "Nuovo codice della strada"', 'D.Lgs. 30 giugno 2003, n. 196,
# recante «Codice in materia di protezione dei dati personali»'. It begins with the name of a
# kind of act, the act before it is one the check recognises, and the check reads that act's
# name in the title too ("codice della strada"), and nothing else (see ``_says_more``): after
# words it does not read ("decr. legisl. ... n. 285, "Nuovo codice della strada""), words that
# name no act ('l'art. 2 del GDPR, "Regolamento che si applica al trattamento ..."') and a
# title that says more stay a quote, as on main: checked with the reference of its line that
# takes it, if one does; if none does, the articles written in it are read as references.
_TITLE_START_RE = re.compile(
    r"(?:nuov[oa][^\S\n]+)?(?:codice|code|testo[^\S\n]+unico|regolamento|regulation|direttiva"
    r"|directive|decreto|decree|legge|law|statuto|statute)\b",
    re.IGNORECASE,
)
_QUOTED_TITLE_GAP_RE = re.compile(r"[^\S\n]?[,:]?[^\S\n]?(?:recante[^\S\n]+)?\(?", re.IGNORECASE)


def _says_more(text: str, q: re.Match[str], names: Sequence[_Mention]) -> bool:
    """Whether the title ``q`` says more than the act's ``names`` written in it.

    A reference ("a norma dell'articolo 7", "considerando 3", "allegato 1"), or a word for
    a kind of act outside those names ("che richiama la Direttiva 95/46/CE", "Dir.
    95/46/CE"). Read as a name, a title gives the document all it says, also where a
    reference on its line would take it as a quote: a reference made of its words, or an
    act the check does not read, which takes the article written after the title ("e l'art.
    13 dello stesso") or leaves it without an act. A word alone is enough, also where it
    names no act ("in attuazione della legge delega") or begins the title ("Regolamento
    sulla tassonomia", whose name is "tassonomia"): such a title stays a quote, as on main.
    """
    start, end = q.start(), q.end()
    if any(
        p.search(text, start, end) for p in (_ARTICLE_RE, _ARTICLE_RANGE_RE, _RECITAL_RE, _ANNEX_RE)
    ):
        return True
    words = [(w.start("noun"), w.end("noun")) for w in _KIND_RE.finditer(text, start, end)]
    words += [(w.start(), w.end()) for w in _SHORT_EU_UNREAD_RE.finditer(text, start, end)]
    return not all(any(n.start <= a and b <= n.end for n in names) for a, b in words)


def _is_a_name(text: str, q: re.Match[str], acts: Sequence[_Mention] = ()) -> bool:
    """Whether the words between the marks of ``q`` are a name, not a passage of law.

    ``acts`` are the acts the check recognises, in order: a title right after one of them,
    that names it again and says nothing else, is a name.
    """
    words = next(g for g in q.groups() if g).strip()
    if not words[:1].isupper():
        return False
    k = bisect_right(acts, q.start(), key=lambda m: m.end) - 1
    if (
        k >= 0
        and q.start() - acts[k].end <= 12
        and _QUOTED_TITLE_GAP_RE.fullmatch(text, acts[k].end, q.start())
        and _TITLE_START_RE.match(words)
        and len(words.split()) <= 25
    ):
        # The title names the act again ("codice della strada"), and nothing else: a title
        # that also names the law it comes from ("Codice del consumo, a norma dell'articolo
        # 7 della legge 29 luglio 2003, n. 229") stays a quote, as on main, or that law
        # would take the articles written after the title; so does one that cites an
        # article, or has a word for a kind of act outside the act's name, also where that
        # word names no act (see ``_says_more``). A few mentions and words to look at, as
        # the title has a few words.
        inside = [
            m
            for m in acts[k + 1 : bisect_left(acts, q.end(), key=lambda m: m.start)]
            if m.end <= q.end()
        ]
        if (
            inside
            and all(m.act.key == acts[k].act.key for m in inside)
            and not _says_more(text, q, inside)
        ):
            return True
    if len(words) > 80:
        return False
    if _DEFINES_RE.match(text, q.end()):
        return True
    return (
        len(words.split()) <= 8
        and text[q.end() : q.end() + 1] == ")"
        and bool(_NAME_IN_BRACKETS_RE.search(text, max(0, q.start() - 40), q.start()))
    )


def _quotes(text: str, acts: Sequence[_Mention] = ()) -> Iterator[re.Match[str]]:
    """The quotes of ``text`` («...», “...”, "..." and the like), of twenty characters or more.

    ``acts``: the acts the check recognises, in order (see ``_is_a_name``).
    """
    return (
        q
        for q in _QUOTE_RE.finditer(text)
        if q.lastgroup != "short" and not _is_a_name(text, q, acts)
    )


def _without_quotes(text: str, acts: Sequence[_Mention] = ()) -> str:
    """``text`` with its quotes blanked: the document's own words, each where it was."""
    return _QUOTE_RE.sub(
        lambda q: (
            q.group()
            if q.lastgroup == "short" or _is_a_name(text, q, acts)
            else re.sub(r"[^\n]", " ", q.group())
        ),
        text,
    )


_AFTER_WINDOW = 90
# An act named further back than this, on the same line and with no full stop in between, is
# no longer the act of the sentence: a PDF gives the cells of a table one after the other.
_SAME_SENTENCE = 200
# The next row of a table, or the next heading, which a PDF gives on the line of the article:
# "Reg. (UE) 2024/1689, art. 113 22 dicembre 2026 Italia: entra in vigore la legge che converte
# il D.L. 193/2026", "art. 16, par. 2 5.3 Italia: a che punto è il recepimento della CSRD".
_NEW_ROW_RE = re.compile(
    r"[^\S\n]*\)?[^\S\n]+(?:\d{1,2}°?[^\S\n]+(?:gennaio|febbraio|marzo|aprile|maggio|giugno|luglio"
    r"|agosto|settembre|ottobre|novembre|dicembre|January|February|March|April|May|June|July"
    r"|August|September|October|November|December)[^\S\n]+\d{4}\b"
    r"|\d{1,2}\.\d{1,2}[^\S\n]+(?-i:[A-ZÈ]))",
    re.IGNORECASE,
)
_BEFORE_WINDOW = 40

# Words before an act that say it amends another: "as amended by", "following the
# amendment by", "(inserted by", "the amending act,", "come modificato dal", "le
# modifiche introdotte dal", "inserito dal"; the act's name may stand in between:
# "as amended by the Digital Omnibus on AI (Regulation (EU) 2026/1744".
_DA = r"(?:da|dal|dalla|dallo|dai|dagli|dalle|dall['’]|con)"
_AMENDING_BEFORE_RE = re.compile(
    r"(?:\bamended\s+by|\bamendments?\s+(?:(?:introduced|made)\s+)?by|\b(?:inserted|added)\s+by"
    r"|\b(?:the|an?|this)\s+amending(?:\s+(?:act|regulation|directive))?"
    rf"|\bmodificat[oaie]\s+{_DA}|\bmodifich?[ea]\s+(?:introdott|apportat)[ae]\s+{_DA}"
    rf"|\b(?:inserit|aggiunt)[oaie]\s+{_DA}"
    r"|\b(?:atto|regolamento|direttiva)\s+(?:modificativ[oa]|di\s+modifica))"
    r"(?:\s*[^\s.,;:()]+(?:\s+[^\s.,;:()]+){0,6}\s*[(,])?(?:\s+the)?[\s(]*$",
    re.IGNORECASE,
)
# Words right before the law that converts a decree-law: "D.L. 17 marzo 2020, n. 18,
# convertito, con modificazioni, dalla L. 24 aprile 2020, n. 27", "conv. in l. n. 27/2020",
# "converted into law by". An article cited after the law is the decree-law's, as after an
# amending act ("come modificato dal ..."); the law converts it, it does not amend it.
_CONVERTING_BEFORE_RE = re.compile(
    r"(?:\b(?:convertit[oa]|conv\.)(?:\s+in\s+legge)?"
    r"(?:\s*(?:,\s*)?(?:con|senza)\s+(?:modificazioni|modifiche|modif\.)\s*,?)?"
    rf"\s+(?:{_DA}|in|nella|nel)"
    r"|\bconv\."
    r"|\bconverted(?:\s*(?:,\s*)?with(?:out)?\s+amendments\s*,?)?\s+(?:into\s+law\s+)?(?:by|into)"
    r"(?:\s+the)?)\s*$",
    re.IGNORECASE,
)
# Words right after an act that say it amends another: "Regulation (EU) 2026/1744
# amending", "(the Digital Omnibus on AI), which amended", "che modifica".
_AMENDING_AFTER_RE = re.compile(
    r"\s*(?:\([^()\n]{0,80}\)\s*)?(?:,\s*)?(?:(?:which|that)\s+(?:has\s+)?(?:amended|amends)\b"
    r"|amending\b|amends\b|che\s+(?:ha\s+)?modific|recante\s+modific|di\s+modifica\b)",
    re.IGNORECASE,
)
# Between an act and its own name in brackets: "n. 196 (Codice in materia di ...)".
_OWN_NAME_GAP_RE = re.compile(r"[^\S\n]*\([^\S\n]*")
_A_BRACKET_RE = re.compile(r"[(\[]")
# Between two acts that no word joins: "Rispetto alla direttiva 95/46/CE, il GDPR".
_A_COMMA_RE = re.compile(
    r"[^\S\n]*(?:,[^\S\n]*)?(?:(?:the|il|lo|la|i|gli|le|l['’])[^\S\n]*)?", re.IGNORECASE
)
# What stands between acts named side by side: "Regulation (EU) 2016/679 [GDPR],
# Regulation (EU) 2018/1725, or Directive (EU) 2016/680", "al GDPR e alla Direttiva".
_LIST_GAP_RE = re.compile(
    r"[^\S\n]*(?:[\[\]()][^\S\n]*)*(?:[,;/][^\S\n]*)?"
    r"(?:(?:and/or|e/o|and|or|e|ed|o|od|nonché|as\s+well\s+as)[^\S\n]+)?"
    r"(?:(?:the|il|lo|la|i|gli|le|l['’]|(?:a|da|de|ne|su)(?:l|llo|lla|i|gli|lle|ll['’]))"
    r"[^\S\n]*)?",
    re.IGNORECASE,
)


# A full stop, or a question or exclamation mark, that ends a sentence: before a capital or
# an opening quote, past the abbreviations ("art.", "d.lgs."). A sentence ends at a new line
# too, and for most rules at a semicolon (see ``_crosses_sentence`` and
# ``_Doc.in_one_sentence``).
_FULL_STOP_RE = re.compile(r"[.!?]\s+[A-ZÀ-Ý«“\"]")
# The next act of a list of acts amended: "Council Regulation (EEC) No 3820/85 and Council
# Directive 91/439/EEC", "la direttiva 91/439/CEE del Consiglio e la direttiva".
_AMENDED_TOO_RE = re.compile(
    r"(?:\s{1,3}(?:del|della|of\s{1,3}the)\s{1,3}(?:consiglio|commissione|council|commission"
    r"|parlamento\s{1,3}europeo\s{1,3}e\s{1,3}del\s{1,3}consiglio"
    r"|european\s{1,3}parliament\s{1,3}and\s{1,3}of\s{1,3}the\s{1,3}council))?"
    rf"{_LIST_GAP_RE.pattern}(?:(?:council|commission)\s{{1,3}})?",
    re.IGNORECASE,
)
_SENTENCE_CROSSED_RE = re.compile(rf"[\n;]|{_FULL_STOP_RE.pattern}")
_SPACES_RE = re.compile(r"\s+")
_ARTICLE_NUMBER_RE = re.compile(r"art:(\d+)")


def _crosses_sentence(gap: str) -> bool:
    gap = _ABBREVIATIONS.sub(" ", gap)
    return bool(_SENTENCE_CROSSED_RE.search(gap))


def _article_numbers(ref: Reference) -> list[int]:
    """The article numbers of ``ref``; empty when it has a recital or an annex."""
    found = [_ARTICLE_NUMBER_RE.match(p.key) for p in ref.provisions]
    return [int(m.group(1)) for m in found if m] if all(found) else []


def _line_bounds(text: str, position: int) -> tuple[int, int]:
    start = text.rfind("\n", 0, position) + 1
    end = text.find("\n", position)
    return start, len(text) if end == -1 else end


class _Lines:
    """The lines of a text: which line a position is on, and where that line starts and ends.

    Found by bisection on the line breaks, so that asking for every reference
    of a long text costs a logarithm each, not a scan of the text.
    """

    def __init__(self, text: str) -> None:
        self.breaks = [m.start() for m in re.finditer("\n", text)]
        self.size = len(text)

    def index(self, position: int) -> int:
        """0-based line of ``position``."""
        return bisect_left(self.breaks, position)

    def bounds(self, position: int) -> tuple[int, int]:
        """Like ``_line_bounds``: start of the line of ``position`` and its line break."""
        i = bisect_left(self.breaks, position)
        start = self.breaks[i - 1] + 1 if i else 0
        return start, self.breaks[i] if i < len(self.breaks) else self.size


def _context(text: str, start: int, end: int, width: int = 160, lines: _Lines | None = None) -> str:
    line_start, line_end = lines.bounds(start) if lines else _line_bounds(text, start)
    left = max(line_start, start - width)
    right = min(line_end, end + width)
    snippet = text[left:right].strip()
    return ("… " if left > line_start else "") + snippet + (" …" if right < line_end else "")


def _listed(
    text: str,
    mentions: list[_Mention],
    stands_for: dict[str, str],
    names: Sequence[tuple[int, int, str]] = (),
) -> set[_Mention]:
    """The mentions of acts named side by side with another act.

    ``names`` are the places (start, end, name) of what the document names that the check
    does not know: "copia dello Statuto, del CCNL e del Regolamento aziendale" names three
    things to choose from, though the check reads one.
    """
    items: list[tuple[int, int, str, _Mention | None]] = [
        (m.start, m.end, stands_for[m.act.key], m) for m in mentions
    ]
    items.extend((start, end, f"?{name}", None) for start, end, name in names)
    items.sort(key=lambda item: item[0])
    groups: list[list[tuple[int, int, str, _Mention | None]]] = []
    for item in items:
        if groups and _LIST_GAP_RE.fullmatch(text, groups[-1][-1][1], item[0]):
            groups[-1].append(item)
        else:
            groups.append([item])
    return {
        m
        for group in groups
        if len({key for _, _, key, _ in group}) > 1
        for _, _, _, m in group
        if m is not None
    }


def _last_before(flags: list[bool]) -> list[int]:
    """For each index, the last index up to it whose flag is set (-1 when none)."""
    out: list[int] = []
    last = -1
    for i, flag in enumerate(flags):
        if flag:
            last = i
        out.append(last)
    return out


# ─── What the words around an article say ────────────────────────────

# What may stand between an article and the words that say whose it is: "artt. 15 e
# seguenti del Regolamento", "art. 13 ss. GDPR", "art. 1341, II comma, c.c.", "art. 1341
# u.c. c.c.", "art. 640 cpv. c.p.".
_TAIL_RE = re.compile(
    r"(?:[^\S\n]*,)?[^\S\n]*(?:(?:(?:e|and)[^\S\n]+)?(?:ss\.|segg\.|sgg\.|seguenti\b|following\b)"
    r"|et[^\S\n]+seq\b\.?|u\.[^\S\n]?c\.|ultimo[^\S\n]+comma\b|cpv\.|capoverso\b"
    r"|(?-i:[IVX]{1,4})[^\S\n]+comma\b)",
    re.IGNORECASE,
)
# Words right after an article that say whose it is: "art. 8 della Carta", "Article 8 of
# the Charter", with a comma in between at most ("art. 13, del Regolamento").
# The space after "del" and "of the" may be the break of a line cut short: "Article 28 of
# the\nGDPR" in a text with wrapped lines, or where a link stood.
_WRAP = r"(?:[^\S\n]*\n[^\S\n]*|[^\S\n]+)"
_OF_RE = re.compile(
    r"[^\S\n]*(?:,[^\S\n]*)?"
    rf"(?:dell['’][^\S\n]?|d(?:el|ello|ella|ei|egli|elle){_WRAP}"
    rf"|of{_WRAP}(?:(?:the|that|such){_WRAP})?)",
    re.IGNORECASE,
)
# An annex is also annexed "to" something: "Allegato 2 alla Procedura Incidenti", "Annex I
# to the Machinery Regulation".
_TO_RE = re.compile(
    r"[^\S\n]*(?:,[^\S\n]*)?"
    rf"(?:all['’][^\S\n]?|a(?:l|llo|lla|i|gli|lle){_WRAP}"
    rf"|to{_WRAP}(?:(?:the|that|such){_WRAP})?)",
    re.IGNORECASE,
)
_POINTS_BACK_RE = re.compile(r"\b(?:that|such)\b", re.IGNORECASE)
# "Article 28 thereof": of the act just named.
_THEREOF_RE = re.compile(r"[^\S\n]+thereof\b", re.IGNORECASE)
# "al suo art. 1", "its Article 5": an article of what was just named, not of the document.
_POSSESSIVE_BEFORE_RE = re.compile(
    r"\b(?:su[oa]|suoi|sue|loro|relativ[oaie]|its|their)[^\S\n]+$", re.IGNORECASE
)
# Documents a text names with a capital, which are no acts: "Condizioni generali di
# vendita", "Procedura Incidenti", "Contratto di Servizi", and the collective agreements.
_DOCUMENT_RE = re.compile(
    r"(?<![^\W_])(?:Condizioni[^\S\n]+[Gg]enerali|Contratt[oi]|Accord[oi]|Policy|Procedur[ae]"
    r"|Modell[oi]|Capitolato|Disciplinare|Bando|Listino|Protocollo|Manuale|Patto|Agreement"
    r"|Contract|Handbook|CCNL|CCNQ|CCNI|CCRL|CCPL)(?![^\W_])"
    r"|(?<![^\W_])c\.[^\S\n]?c\.[^\S\n]?n\.[^\S\n]?l\."
)
# Words that begin with a kind of act and name no document: "il codice fiscale", "la legge
# applicabile", "il decreto ingiuntivo", "any act of God".
_COMMON_PHRASE_RE = re.compile(
    r"codice[^\S\n]+(?:fiscale|iban|bic|swift|cliente|fornitore|identificativo|univoco"
    r"|destinatario|postale|ateco|prodotto|articolo|sconto|promozionale|otp|pin|utente|segreto"
    r"|sorgente|a[^\S\n]+barre|qr)\b"
    r"|legge[^\S\n]+(?:applicabile|italiana|nazionale|straniera|vigente|regolatrice)\b"
    r"|decreto[^\S\n]+(?:ingiuntivo|penale|di[^\S\n]+(?:citazione|nomina|fissazione"
    r"|archiviazione))\b"
    r"|law[^\S\n]+(?:applicable|governing)\b|act[^\S\n]+of[^\S\n]+god\b"
    r"|code[^\S\n]+(?:number|no\.)",
    re.IGNORECASE,
)
# An article cited with what follows: "l'art. 4 del", "Article 7 of the".
_ARTICLE_OF_RE = re.compile(
    r"(?:\bartt?\.?|\barticol[oi]|\barticles?)[^\S\n]*\d[^;:\n]{0,30}?[^\S\n]+"
    r"(?:dell['’][^\S\n]?|d(?:el|ello|ella|ei|egli|elle)[^\S\n]+|of[^\S\n]+(?:the[^\S\n]+)?)$",
    re.IGNORECASE,
)
_WORD_RE = re.compile(r"\w+")
_LETTERS_RE = re.compile(r"[^\W\d_]+")
# Words that point back at an act or an article already named: "del citato Regolamento",
# "of the said Regulation", "il medesimo art. 6", "del più volte citato Regolamento".
_BACK = (
    r"(?:(?:già|più[^\S\n]+volte)[^\S\n]+)?(?:(?:sopra[^\S\n]?|soprac|succ?|sum)?"
    r"(?:citat|menzionat|richiamat|indicat|ricordat)|predett|suddett|anzidett|stess|medesim)"
    r"[oaie]\b|(?:afore)?said\b|same\b|afore-?mentioned\b|above[- ]?mentioned\b|above\b"
)
_BACK_RE = re.compile(rf"(?:{_BACK})[^\S\n]*", re.IGNORECASE)
# Words between "del" and an act that describe it and name no other: "del novellato Codice
# privacy", "of the EU AI Act", "del testo consolidato del Regolamento (UE) 2024/1689",
# and a mark that opens before it ("del «GDPR»").
_LEAD_RE = re.compile(
    r"(?:(?:testo|versione)[^\S\n]+(?:consolidat[oa]|vigente|coordinat[oa]|aggiornat[oa])"
    r"[^\S\n]+d(?:el(?:l[oa])?[^\S\n]+|ell['’][^\S\n]?)"
    r"|consolidated[^\S\n]+(?:version|text)[^\S\n]+of[^\S\n]+(?:the[^\S\n]+)?"
    r"|(?:nuov[oa]|novellat[oa]|vigente|attuale|riformat[oa]|modificat[oa]|new|amended|recast"
    r"|current|consolidated|cosiddett[oaie]|so-called|europe[oa]|european(?:[^\S\n]+union['’]s)?"
    r"|(?:UE|EU)(?:['’]s)?)\b[^\S\n]*"
    r"|(?:c\.[^\S\n]?d\.|cd\.)[^\S\n]*"
    r"|[«“\"(][^\S\n]*)",
    re.IGNORECASE,
)
_UNION_LEAD_RE = re.compile(r"(?:UE|EU|europe[oa]|european)\b", re.IGNORECASE)
# Whose the act is said to be, before an act the check knows: "del nostro Codice civile".
_POSSESSIVE_LEAD_RE = re.compile(r"(?:nostr[oaie]|our)[^\S\n]+", re.IGNORECASE)
# Words for the law in general, which name no act and no document: "l'art. 15 della
# normativa privacy" is an article of the law the document is about.
_GENERIC_LAW_RE = re.compile(
    r"(?:normativa|disciplina|legislazione|regolamentazione|legislation)\b", re.IGNORECASE
)
# A kind of act written in place of an act: "del Regolamento", "del Decreto", "of the
# Act". "europeo" or "(UE)" after it still names no act, and says it is one of the Union.
_OF_THE_UNION = (
    r"(?P<eu>[^\S\n]+(?:europe[oa]|comunitari[oa]|\((?:UE|EU)\)|UE\b|EU\b|U\.[^\S\n]?E\.))?"
)
_KIND_RE = re.compile(
    r"\b(?P<noun>regolamento|regulation|direttiva|directive|decisione|decision"
    r"|decreto(?:[^\S\n]+legislativo|(?:[^\S\n]|-)legge)?|decree|legge|law|codice|code|statuto"
    rf"|statute|testo[^\S\n]+unico|act)\b{_OF_THE_UNION}",
    re.IGNORECASE,
)
_KINDS = {
    "regolamento": "regulation",
    "regulation": "regulation",
    "direttiva": "directive",
    "directive": "directive",
    "decisione": "decision",
    "decision": "decision",
    "decreto": "decree",
    "decreto legislativo": "decree",
    "decreto legge": "decree",
    "decree": "decree",
    "legge": "law",
    "law": "law",
    "codice": "code",
    "code": "code",
    "statuto": "statute",
    "statute": "statute",
    "testo unico": "consolidated",
    "act": "act",
}
# The same cut short, which stands for an act only with a word that points back: "d.lgs.
# cit.", "del reg. citato".
_KIND_ABBR_RE = re.compile(
    r"(?P<noun>d\.[^\S\n]?lgs\.|d\.[^\S\n]?l\.|d\.[^\S\n]?p\.[^\S\n]?r\.|reg\.|dir\.|t\.[^\S\n]?u\.|l\.)"
    # Not the head of longer initials: "l.d.a.".
    rf"(?![^\W\d_]){_OF_THE_UNION}",
    re.IGNORECASE,
)
# An act of the Union cut short, with a number the check does not read as an act's: "Dir.
# 13/93/CE", with no year in it. It is a document the check does not know, as "Direttiva
# 13/93/CE" is (see ``_Doc._named_things``).
_SHORT_EU_UNREAD_RE = re.compile(
    rf"\b(?P<noun>reg\.|dir\.)[^\S\n]*\d{{1,4}}/\d{{1,4}}/{_ORG}\b", re.IGNORECASE
)
_KIND_ABBRS = {
    "d.lgs.": "decree",
    "d.l.": "decree",
    "d.p.r.": "decree",
    "reg.": "regulation",
    "dir.": "directive",
    "t.u.": "consolidated",
    "l.": "law",
}
# For a code, a consolidated text and a statute, a bare "del Codice" means an act only if
# the document itself calls that act so ("Codice privacy", not "d.lgs. 196/2003" alone).
_KIND_WORDS = {
    "code": re.compile(r"\bcod(?:ice|e)\b", re.IGNORECASE),
    "consolidated": re.compile(r"\btesto\s+unico\b|\bt\.\s?u\.", re.IGNORECASE),
    "statute": re.compile(r"\bstatut[oe]\b", re.IGNORECASE),
}
# After a kind of act, words that still point back at an act already named: "del
# Regolamento stesso", "del decreto in parola", "d.lgs. cit.".
_BACK_AFTER_RE = re.compile(
    r"[^\S\n]+(?:(?:sopra[^\S\n]?)?(?:citat|menzionat|richiamat|indicat)[oaie]\b|predett[oaie]\b"
    r"|suddett[oaie]\b|stess[oaie]\b|medesim[oaie]\b|cit\.|vigente\b|attuale\b"
    r"|in[^\S\n]+(?:parola|esame|questione|oggetto|commento)\b|di[^\S\n]+cui[^\S\n]+sopra\b"
    r"|de[^\S\n]+qu[oa]\b)",
    re.IGNORECASE,
)
# What makes a kind of act the name of another act: a number ("Regolamento n. 5/2019"), a
# name ("Regolamento Consob", "Codice Etico", "Regolamento eIDAS"), words that say which one
# ("Codice della strada", "legge sul diritto d'autore") or an adjective ("Regolamento aziendale",
# "Regolamento assembleare"). "di cui sopra" points back and says none; verbs that end
# like adjectives ("vale", "indica") are told apart by the list of ``_CARRY_ON``.
_ADJECTIVE = (
    r"(?:intern|estern|etic|deontologic|organic|didattic|tecnic|scolastic|urbanistic|giuridic"
    r"|informatic|ediliz|italian|urban|metropolitan|vatican|svizzer|elvetic|frances|tedesc"
    r"|spagnol|austriac|sammarines|ingles|american)[a-z]{1,2}\b"
    r"|(?!(?:vale|prevale|equivale|pare|appare|compare|priva|deriva|arriva|attiva|motiva)\b)"
    r"[a-zà-ÿ]{2,}(?:ale|ali|are|ari|ile|ili|ivo|iva|ivi|ive|ario|aria|arie|orio|oria|istico"
    r"|istica|oso|osa|ato|ata|ito|ita|uto|uta)\b"
    r"|antimafia\b|quadro\b|delega\b|privacy\b"
)
_SPECIFIC_RE = re.compile(
    r"[^\S\n]+(?:n\.|nr\.|numero\b|\d|[A-ZÀ-Ý]|[a-z]{1,3}-?[A-Z]|[«“\"]"
    r"|d(?:i(?![^\S\n]+cui\b)|el|ello|ella|ei|egli|elle)\b|dell['’]|d['’]"
    r"|su(?:l|llo|lla|i|gli|lle)\b(?![^\S\n]+base\b)|sull['’]|in[^\S\n]+(?:materia|tema)\b"
    r"|per[^\S\n]+(?:la|il|lo|i|gli|le)\b|per[^\S\n]+l['’]|on\b|of\b|for\b|concerning\b"
    rf"|{_ADJECTIVE})"
)
# The name of an act in words, then the act the check reads at the head of a bracket:
# "del Codice dei contratti pubblici (d.lgs. 36/2023)". A bracket that begins with other
# words says something else: "(recepita con d.lgs. 24/2023)".
_APPOSITION_RE = re.compile(
    r"[^,;:.()\n]{1,80}\([^\S\n]*(?:(?:c\.d\.|ossia|cioè|i\.e\.)[^\S\n]+)?", re.IGNORECASE
)
# Initials right after an article, with no "del": "art. 30 c.c.n.l.", "art. 7 CCNL
# Commercio", with a name after them at most.
_DOTTED_RE = re.compile(
    r"[^\S\n]+(?P<name>(?:[^\W\d_]{1,5}\.){2,6})"
    r"(?:[^\S\n]+[A-ZÀ-Ý][^\s,;:.()\[\]«»“”\"]+){0,2}"
)
_CAPITALS_RE = re.compile(
    r"[^\S\n]+(?P<name>[A-Z][A-Z0-9]{1,9})(?![^\W_])"
    r"(?P<more>(?:[^\S\n]+[A-ZÀ-Ý][^\s,;:.()\[\]«»“”\"]+){0,2})"
)
# Abbreviations with full stops that are not the initials of an act.
_NOT_INITIALS = frozenset(
    "c.d. s.m.i. ss.mm.ii. n.d.r. p.es. e.g. i.e. u.c. u.s. a.c. c.m. p.v. s.p.a. s.r.l. "
    "s.a.s. s.n.c. s.r.l.s. s.c.a.r.l. p.a. p.i. c.f.".split()
)
# Collective agreements: named by their initials, never one act the check could read.
_AGREEMENTS = frozenset({"CCNL", "CCNQ", "CCNI", "CCRL", "CCPL"})
# Capitals after an article that are no initials of an act.
_NOT_CAPITALS = frozenset(
    "NON SI NO E ED O È IL LO LA I GLI LE UN UNA DI DEL DELLA DEI CHE PER CON IN SU AL DA "
    "NOT THE OF AND OR IS ARE SHALL MAY MUST AI IA UE EU CE UK IT "
    # Roles and papers a document names by their initials, which are no acts.
    "DPO DPIA RPD RSPP RLS ODV CDA CEO CISO PEC IVA PMI HR".split()
)
_ROMAN_RE = re.compile(r"[IVXLCDM]+")
# The words that carry a sentence on after the name of an act: "la Carta dei servizi
# prevede ...", "the Code requires ...". The words a name is made with ("dei", "della",
# "on", "of") are not among them.
_VERBS = frozenset(
    "è sono era erano sarà saranno ha hanno aveva avrà deve devono dovrà può possono potrà va "
    "vanno fa fanno dà danno prevede prevedono stabilisce stabiliscono dispone dispongono "
    "sancisce sanciscono tutela tutelano impone impongono vieta vietano consente consentono "
    "riconosce riconoscono garantisce garantiscono disciplina disciplinano regola regolano "
    "richiede richiedono prescrive prescrivono elenca elencano individua individuano "
    "attribuisce attribuiscono obbliga obbligano definisce definiscono indica indicano precisa "
    "contempla esclude escludono ammette permette permettono limita introduce fissa detta reca "
    "riguarda riguardano concerne protegge assicura afferma chiarisce specifica descrive "
    "enuncia conferisce estende subordina legittima autorizza esige demanda rinvia rimanda "
    "trova resta rimane vale prevale opera entra parla tratta dice recita menziona cita "
    "richiama considera qualifica vincola incide comporta implica applica applicano modifica "
    "notifica verifica esonera esonerano classifica classificano reprime reprimono punisce "
    "puniscono sanziona sanzionano attua attuano recepisce abroga sostituisce istituisce "
    "distingue assegna pone pongono ricorda aggiunge conferma dedica contiene contengono "
    "riporta fornisce offre costituisce rappresenta risponde rispondono viola violano "
    "affida demanda riserva mantiene conserva impedisce giustifica fonda regge governa copre "
    "comprende include interessa decorre scade produce determina crea elimina sopprime completa "
    "esegue identifica spiega dichiara vuole chiede "
    "is are was were has have had does do did provides provide states state requires require "
    "sets set establishes establish applies apply prohibits prohibit protects protect lays lay "
    "governs govern defines define lists list covers cover allows allow permits permit imposes "
    "impose grants grant contains contain concerns concern regulates regulate specifies "
    "specify classifies bans obliges mandates introduces gives makes says creates forbids "
    "restricts entitles empowers exempts excludes includes addresses deals reads describes "
    "clarifies shall may must will would can could should".split()
)
_NAME_STOP_WORDS = _VERBS | frozenset(
    "si ne ci vi non che cui quale quali come ove laddove qualora nonché ovvero oppure ma mentre "
    "perché poiché "
    "approvato approvata approvati approvate adottato adottata emanato emanata pubblicato "
    "pubblicata sottoscritto sottoscritta stipulato stipulata allegato allegata firmato firmata "
    "siglato siglata concluso conclusa redatto redatta predisposto predisposta depositato "
    "depositata registrato registrata datato datata richiamato richiamata menzionato menzionata "
    "indicato indicata citato citata sopra disponibile consultabile reperibile accessibile "
    "which that as but adopted approved attached signed dated executed entered concluded issued "
    "published available referred mentioned".split()
)
# What may follow a bare kind of act: "del Regolamento e", "del Regolamento in quanto".
_CARRY_ON = _NAME_STOP_WORDS | frozenset(
    "e ed o od né chi cui quando se altresì anche già solo soltanto inoltre infatti pertanto "
    "quindi dunque così ivi qui ora poi sempre mai ancora però tuttavia invece bensì cioè "
    "ossia a al allo alla ai agli alle da dal dallo dalla dai dagli dalle con col in nel nello "
    "nella nei negli nelle su tra fra senza secondo mediante entro verso presso salvo fermo "
    "ferma per di il lo la i gli le l un uno una ne ci vi li dell all nell sull dall "
    "and or who whose where when if unless whereas while because since not also only to by "
    "with under at from into within without the a an this these those it its their".split()
)
# A verb the list does not have, by its ending: "(gli artt. 13 e 14 del Regolamento)
# precisano", "chiariscono".
_VERB_ENDING_RE = re.compile(r"[a-zà-ÿ]+(?:isce|iscono|ono|ano|ando|endo|mente)")
_WORD_AFTER_RE = re.compile(r"[^\S\n]+([^\W\d_]+)")
_WRAPPED_RE = re.compile(r"[^\S\n]*\n[^\S\n]*[a-zà-ÿ]")
# Words that are no name at all after "del": "l'art. 5 dei quali", "art. 4 della presente
# Policy" (an article of the document itself).
_NOT_A_NAME = frozenset(
    "quale quali cui presente presenti this these stesso stessa stessi stesse medesimo medesima "
    "medesimi medesime".split()
)
_NAME_ANDS = frozenset({"e", "ed", "o", "od", "and", "or"})
# After an "e", what goes on with the same name: a capital ("Salute e Sicurezza", "Terms
# and Conditions") or "di" ("Codice Etico e di Condotta", "Condizioni generali di vendita e
# di fornitura"). Anything else is another part of the sentence: "del Codice Etico e il
# modello organizzativo", "della Carta dei servizi e al successivo art. 9", "del CCNL
# Commercio e si rispetta".
_NAME_AND_GOES_ON_RE = re.compile(r"[^\S\n]+(?:[A-ZÀ-Ý]|di[^\S\n]+[^\W\d_]|d['’][^\W\d_])")
# A word that begins another reference is never part of a name: "... l'art. 2087 c.c.".
_NAME_REFERENCE_RE = re.compile(
    r"(?:[^\W\d_]{1,6}['’])?(?:artt?\.?|articol[oi]|articles?|comm[ai]|par\.|paragraf[oi]"
    r"|paragraphs?|considerand[oi]|recitals?|allegat[oi]|annex(?:es)?)",
    re.IGNORECASE,
)
# A participle with who did it or when: "del Contratto Quadro firmato dalle parti il 3 marzo
# 2026", "del CCNL applicato dalla Società", "del Protocollo siglato in data ...". The
# name ends before it. Without those words it may be the name's own ("CCNL applicato").
_NAME_PARTICIPLE_RE = re.compile(
    r"[^\S\n]+[a-zà-ÿ]{2,}(?:[aui]t|tt|ss|[eu]s|[oe]st|[ue]nt|[oe]rt)[oaie]"
    r"[^\S\n]+(?:d(?:al|allo|alla|ai|agli|alle)\b|dall['’]|da[^\S\n]+[A-ZÀ-Ý]"
    r"|il[^\S\n]+\d|in[^\S\n]+data\b)"
)
# Words that begin another part of the sentence: "del Contratto di Servizi in materia di
# corrispettivi", "della Carta dei servizi ai sensi ...".
_NAME_BREAK_RE = re.compile(
    r"[^\S\n]+(?:in[^\S\n]+(?:materia|tema|quanto|caso|base|forza|conformità|relazione|merito"
    r"|ordine|particolare|vigore|data|accordance|relation|respect|force)|per[^\S\n]+quanto"
    r"|ai[^\S\n]+(?:sensi|fini)"
    r"|a[^\S\n]+(?:norma|seguito|condizione|partire|decorrere|pena)|pursuant|according)\b",
    re.IGNORECASE,
)
# Whose document it is, said before its name: "del Vostro Codice Etico", "of our Code of
# Conduct". The name begins after it.
_NAME_POSSESSIVES = frozenset(
    "nostro nostra nostri nostre vostro vostra vostri vostre suo sua suoi sue loro proprio "
    "propria propri proprie our your their its his her".split()
)
_GAP_RE = re.compile(r"[^\S\n]+")
_NAME_TOKEN_RE = re.compile(r"[^\S\n]*([^\s,;:()\[\]«»“”\"]+)")
# Initials written with full stops: "c.c.n.l.", "c.p.a.", "D.M.".
_NAME_DOTTED_RE = re.compile(r"(?:[^\W\d_]{1,5}\.){2,}")
# After a full stop, what says the sentence ended there: nothing more on the line, or
# a capital.
_NAME_NEW_SENTENCE_RE = re.compile(r"[^\S\n]*(?:$|\n|[A-ZÀ-Ý«“\"(])")
_NAME_MAX_WORDS = 9
# A name between quotation marks that ends the name of a document.
_NAME_QUOTED_RE = re.compile(r"[^\S\n]*[«“\"][^«»“”\"\n]{1,60}[»”\"]")


_DETERMINERS = frozenset(
    "il lo la i gli le l un uno una del dello della dei degli delle dell al allo alla ai agli "
    "alle all dal dallo dalla dai dagli dalle dall nel nello nella nei negli nelle nell sul "
    "sullo sulla sui sugli sulle sull con col di da a in su per tra fra "
    "the an of by under to with from".split()
)
# Words a name does not end with: "del CCNL Commercio e", "of the Regulation on".
_NAME_WEAK = (
    _DETERMINERS | _NAME_ANDS | frozenset("on for at about that such which this these".split())
)
# A verb by its ending, where the list does not have it: "... 2016/679 informiamo che".
_NAME_VERB_RE = re.compile(
    r"[a-zà-ÿ]+(?:isce|iscono|iamo|[aei]rà|rrà|[aei]ranno|rranno)|[a-z]{3,}ed"
)
# After initials with their full stops, a name that goes on: "T.U. Edilizia", "c.c.n.l.
# Commercio". An article or a pronoun with a capital begins a sentence instead.
_NAME_AFTER_INITIALS_RE = re.compile(
    r"[^\S\n]+(?!(?:Il|Lo|La|I|Gli|Le|Un|Uno|Una|The|An?|This|These|In|Per|Con|Ai|Al|Se|Si|Ne"
    r"|È)\b|L['’])[A-ZÀ-Ý][a-zà-ÿ]"
)


def _name_after(text: str, start: int, limit: int | None = None) -> tuple[str, int]:
    """The name of the act or document that starts at ``start``, and where it ends.

    It runs to the first mark of punctuation, to the full stop that ends the sentence, to
    the words that carry the sentence on ("... tutela i dati", "... in materia di", "...
    firmato dalle parti"), to an "e" that brings something else ("... e dell'art. 5", "...
    e il modello organizzativo"), to another reference, to ``limit`` (where the next act
    the check knows is named), or for nine words at most. A word that says whose the
    document is does not belong to the name ("del Vostro Codice Etico"), and a name does
    not end with "e" or "del". Empty when what starts there is no name ("dei quali").
    """
    first = _NAME_TOKEN_RE.match(text, start)
    if first and first.group(1).lower() in _NAME_POSSESSIVES:
        start = first.end()
    ends: list[int] = []  # where each word of the name ends
    weak = 0  # how many of the last words cannot end a name ("e", "del")
    previous = ""  # the word before, in small letters
    for count in range(_NAME_MAX_WORDS):
        end = ends[-1] if ends else start
        m = _NAME_TOKEN_RE.match(text, end)
        if not m or (limit is not None and m.end() > limit):
            break
        token = m.group(1)
        word = token.lower().rstrip(".")
        if not count and word in _NOT_A_NAME:
            return "", start
        if not _WORD_RE.search(token):
            break  # a mark that is no word: "| Contratto | art. 6 |"
        if count and (word in _NAME_STOP_WORDS or _NAME_REFERENCE_RE.fullmatch(token)):
            break
        if count and token.islower() and _NAME_VERB_RE.fullmatch(word):
            break
        if count and word in _NAME_ANDS and not _NAME_AND_GOES_ON_RE.match(text, m.end()):
            break
        if count and _NAME_PARTICIPLE_RE.match(text, end):
            break
        if count > 1 and _NAME_BREAK_RE.match(text, end):
            break
        if count and token in _ARTICLES and previous not in _NAME_JOINS:
            # "del Codice del Terzo settore il patrimonio è destinato": the sentence goes
            # on. Inside a name an article follows a preposition: "per il funzionamento".
            break
        previous = word
        ends.append(m.end())
        weak = weak + 1 if token.islower() and word in _NAME_WEAK else 0
        if _ABBREVIATIONS.fullmatch(token):
            continue  # "reg. Consob": the full stop cuts a word short
        if token.endswith(".") and _NAME_NEW_SENTENCE_RE.match(text, ends[-1]):
            initials = bool(_NAME_DOTTED_RE.fullmatch(token))
            if initials and not count and _NAME_AFTER_INITIALS_RE.match(text, ends[-1]):
                continue
            if not initials:
                ends[-1] -= 1  # the full stop ends the sentence, it is not the name's
            break
    if weak:
        del ends[-weak:]  # "del CCNL Commercio e": the name is "CCNL Commercio"
    if not ends:
        return "", start
    end = ends[-1]
    quoted = None if weak else _NAME_QUOTED_RE.match(text, end)
    if quoted:
        end = quoted.end()  # "Regolamento «Carta Beta»"
    return text[start:end].strip(), end


_BEFORE_TOKEN_RE = re.compile(r"[^\s,;:.()\[\]«»“”\"]+")
# An article alone, small: in a sentence it begins something new ("... settore il
# patrimonio"), in a name it comes after one of the words below ("per il funzionamento").
_ARTICLES = frozenset("il lo la i gli le un uno una the a an".split())
_NAME_JOINS = frozenset(
    "per con su tra fra in di da a e ed o od del della dello dei degli delle for of on with to "
    "and or by between".split()
)


def _name_before(text: str, low: int, end: int) -> tuple[str, int]:
    """The name with a capital that ends at ``end``, read back to the article before it.

    "... può essere inserita nel Regolamento aziendale" gives "Regolamento aziendale",
    "(di seguito, il «Regolamento»), il cui art. 9" gives "Regolamento" (the name ends
    with its last word), "La Carta della Qualità dei Servizi" the whole of it (a "dei"
    with a capital before it is inside the name). Empty when the words before ``end`` are
    no such name. Eight words at most are read, in the 160 characters before ``end``.
    """
    start = stop = end
    low = max(low, end - 160)
    tokens = list(_BEFORE_TOKEN_RE.finditer(text, low, end))[-8:]
    for at in range(len(tokens) - 1, -1, -1):
        m = tokens[at]
        named = start != end
        if not named:
            stop = m.end()
        elif re.search(r"[,;:.()\[\]«»“”\"]", text[m.end() : start]):
            break
        word = m.group()
        cut = re.match(r"([^\W\d_]+)['’](?=.)", word)
        if cut and cut.group(1).lower() in _DETERMINERS:
            start = m.start() + cut.end()  # "dell'Accordo": the name begins after the apostrophe
            break
        if named and text[start].isupper() and word.lower() in _DETERMINERS:
            before = tokens[at - 1] if at else None
            inside = (
                before is not None
                and before.group()[:1].isupper()
                and not text[before.end() : m.start()].strip()
                and before.group().lower() not in _DETERMINERS
            )
            if not inside:
                break
        start = m.start()
    name = text[start:stop]
    return (name, start) if name[:1].isupper() else ("", end)


def _kinds_of(act: Act) -> frozenset[str]:
    """What a document may call ``act`` without naming it: "the Regulation", "il Codice"."""
    if act.eu:
        sector = act.key[5:6]
        kinds = {"R": "regulation", "L": "directive", "D": "decision"}.get(sector)
        names = f"{ACT_NAMES.get(act.key, '')} {act.label}"
        called_act = re.search(r"\bact\b", names, re.IGNORECASE)
        return frozenset(([kinds] if kinds else []) + (["act"] if called_act else []))
    if act.key in ("IT:cc", "IT:cp", "IT:cpc", "IT:cpp"):
        return frozenset({"code"})
    parts = act.key.split(":")
    if parts[0] != "IT" or len(parts) < 3:
        return frozenset()
    if parts[1] in ("legge", "lcost", "lr"):
        kinds_it = {"law"}
    elif parts[1] in ("dlgs", "dl", "dpr", "rd", "dm", "dpcm", "decreto"):
        kinds_it = {"decree"}
    else:
        return frozenset()
    if len(parts) != 4:
        return frozenset(kinds_it)  # a decree cited by its date alone
    name = _IT_COMMON_NAMES.get((parts[1], parts[2], parts[3]), "").lower()
    if name.startswith("codice") or name == "cad":
        kinds_it.add("code")
    elif name.startswith("statuto"):
        kinds_it.add("statute")
    elif name in ("tuir", "tuf", "tub", "tuel") or name.startswith("testo unico"):
        kinds_it.add("consolidated")
    elif name.startswith("legge"):
        kinds_it.add("law")
    return frozenset(kinds_it)


def _after_kind(text: str, end: int) -> str:
    """What follows a kind of act that ends at ``end``.

    - "back": words that point back ("del Regolamento stesso", "d.lgs. cit.");
    - "specific": words that make it the name of another act ("Regolamento aziendale");
    - "bare": the sentence goes on, or ends ("del Regolamento prevede", "del Decreto.");
    - "unsure": a word that may be either ("della direttiva whistleblowing").
    """
    if _BACK_AFTER_RE.match(text, end):
        return "back"
    if _SPECIFIC_RE.match(text, end):
        word = _WORD_AFTER_RE.match(text, end)
        if word is None or word.group(1).lower() not in _VERBS:
            return "specific"
    word = _WORD_AFTER_RE.match(text, end)
    if word is None:
        # A mark of punctuation, a bracket, the end of the line. A line cut short may go
        # on with the name: "del Regolamento\naziendale".
        return "unsure" if _WRAPPED_RE.match(text, end) else "bare"
    lowered = word.group(1).lower()
    if lowered in _CARRY_ON or _VERB_ENDING_RE.fullmatch(lowered):
        return "bare"
    return "unsure"


# ─── What a document calls itself ────────────────────────────────────

# "il presente Regolamento", "la presente Policy", "this Agreement": the document names
# itself, and may define a short name for itself ("(di seguito «Accordo»)").
_SELF_NAME_RE = re.compile(
    r"\b(?:present[ei]|this|these)[^\S\n]+(?P<noun>[^\W\d_]+)"
    r"(?P<more>(?:[^\S\n]+(?-i:[A-ZÀ-Ý])[^\W\d_]+){0,3})"
    r"(?P<bracket>[^\S\n]*\([^()\n]{0,120}\))?",
    re.IGNORECASE,
)
# Parts of a document, not the document: "il presente articolo", "this Section".
_PARTS = frozenset(
    "articolo art comma paragrafo clausola punto sezione capo titolo allegato parte "
    "article clause section paragraph annex schedule part chapter".split()
)
# What a document calls itself when it is a notice, a letter or an opinion: its articles
# without an act are more often the law's than its own.
_NOTICES = frozenset(
    "informativa notice lettera letter nota memo parere opinion comunicazione relazione report "
    "verbale avviso".split()
)
# Words that say a document is a contract or terms with articles of its own
# ("presente documento" is not one: a privacy notice calls itself that too). A statute
# and a regulation are told by ``_Doc.self_kinds``.
_SELF_RE = re.compile(
    r"\bpresent[ei]\s+(?:contratt[oi]|accord[oi]|disciplinare|condizioni)\b"
    r"|\bthis\s+(?:agreement|contract|addendum)\b|\bthese\s+terms\b"
    r"|\bhere(?:of|in|under|to)\b(?!after)",
    re.IGNORECASE,
)
# The same said by the head of the document: "CONDIZIONI GENERALI DI VENDITA", "Terms and
# Conditions". Named further down ("l'utente accetta le Condizioni Generali del sito"),
# they are another document's.
_SELF_TITLE_RE = re.compile(
    r"(?:condizioni\s+generali|terms\s+and\s+conditions|terms\s+of\s+(?:use|service|sale))\b",
    re.IGNORECASE,
)
# Words right after an article that say it is an article of the document itself: "art. 12
# del presente Contratto", "art. 3 della presente", "art. 7 delle Condizioni Generali",
# "Article 4 of this Agreement", "Article 6 hereof". "del Contratto di Servizi" and "del
# contratto collettivo" are other documents. Only "del" and "of" say whose the article is:
# "l'art. 7 nella presente fattispecie", "Article 6 in this respect" say something else.
# After "presente" or "this", the name the document gives itself. Not a word for the law
# in general or for a kind of thing: "della presente disciplina", "of this kind".
_OWN_NAME = (
    r"(?![^\S\n]+(?:disciplina|normativa|legislazione|materia|fattispecie|sede|tipo|genere"
    r"|kind|sort|type|nature|case|matter|respect|regard)\b)"
    r"(?:[^\S\n]+[^\W\d_]+(?:[^\S\n]+(?-i:[A-ZÀ-Ý])[^\W\d_]+){0,3})?"
)
_OWN_AFTER_RE = re.compile(
    r"[^\S\n]*(?:,[^\S\n]*)?(?:"
    r"(?:de(?:l|llo|lla|i|gli|lle)[^\S\n]+|dell['’][^\S\n]?)"
    rf"(?:(?:medesim|stess)[oaie][^\S\n]+)?present[ei]\b{_OWN_NAME}"
    r"|delle[^\S\n]+condizioni[^\S\n]+generali"
    r"(?:[^\S\n]+(?:di[^\S\n]+(?:contratto|servizio|vendita|fornitura)|d['’][^\S\n]?uso))?\b"
    r"|del[^\S\n]+contratto\b(?![^\S\n]+(?:collettiv|(?:di[^\S\n]+)?(?-i:[A-ZÀ-Ý])))"
    r"|dell['’][^\S\n]?accordo\b(?![^\S\n]+(?:(?:di|sul|sulla|tra|fra|quadro)\b|(?-i:[A-ZÀ-Ý])))"
    rf"|of[^\S\n]+(?:this|these)\b{_OWN_NAME}"
    r"|of[^\S\n]+the[^\S\n]+(?:agreement|contract|addendum)\b"
    r"|of[^\S\n]+the[^\S\n]+terms"
    r"(?:[^\S\n]+(?:and[^\S\n]+conditions|of[^\S\n]+(?:use|service)))?\b"
    r"|here(?:of|in|under|to)\b(?!after)"
    r")",
    re.IGNORECASE,
)
# An annex is annexed "to" the document: "Allegato II al presente Contratto", "Annex I to
# this Agreement".
_OWN_ANNEX_AFTER_RE = re.compile(
    r"[^\S\n]*(?:,[^\S\n]*)?(?:"
    rf"(?:a(?:l|llo|lla|i|gli|lle)[^\S\n]+|all['’][^\S\n]?)present[ei]\b{_OWN_NAME}"
    rf"|to[^\S\n]+(?:this|these)\b{_OWN_NAME}"
    r")",
    re.IGNORECASE,
)
# Words right before an article that say the same: "il presente art. 6", "this Article 6".
_OWN_BEFORE_RE = re.compile(r"\b(?:present[ei]|this)[^\S\n]+$", re.IGNORECASE)
# "il successivo art. 5", "the next Article 5": the article after the one just cited, of
# the same act ("l'art. 13 del GDPR e il successivo art. 14") or of the document. "I
# seguenti artt. 15, 16 e 17" and "the following Articles 15 to 22" announce a list and say
# nothing of where the articles are.
_NEXT_BEFORE_RE = re.compile(
    r"\b(?:(?P<forward>successiv[oi]|seguente|following|next)"
    r"|(?P<back>precedent[ei]|preceding|previous))[^\S\n]+$",
    re.IGNORECASE,
)
_PLURAL_ARTICLES_RE = re.compile(r"artt\.|articoli\b|articles\b", re.IGNORECASE)
# "il medesimo art. 6", "the said Article 6": the article already cited.
_SAME_BEFORE_RE = re.compile(rf"(?:{_BACK})[^\S\n]+$", re.IGNORECASE)
# The same words in a reference that starts with its paragraph: "comma 5 dello stesso art. 6".
_SAME_INSIDE_RE = re.compile(rf"(?:{_BACK})\s+(?:articolo|article|art\b)", re.IGNORECASE)
# "il Regolamento aziendale, il cui art. 12": the article of what is named just before.
_WHOSE_RE = re.compile(r"(?:\b(?:il|la|i|le)[^\S\n]+cui|\bwhose)[^\S\n]+$", re.IGNORECASE)
# "art. 5.3", "Art. 6.1": the numbering of a contract or a policy, never of a law.
_DOTTED_NUMBER_RE = re.compile(r"(?:\.\d{1,3})+(?!\d)")
# A reference with paragraphs as only EU acts have them, in Italian: "art. 6, par. 1".
_PARAGRAPH_WORD_RE = re.compile(r"\bpar(?:agraf[oi]|r?\.)", re.IGNORECASE)
# A line that starts with an article of the document and its title: "Art. 5 - Durata",
# "Articolo 5 (Durata)", "Art. 5. Durata", "Art. 5) Durata", "Art. 5 Durata", "ART. 5
# DURATA", "Article 5 - Term", or with the article alone, its title on the next line.
_HEADING_BEFORE_RE = re.compile(r"[ \t>#*•]*")
_HEADING_INDENT = 20  # characters of spaces or markup a heading may have before it
_HEADING_AFTER_RE = re.compile(
    r"[^\S\n]*(?:[.:)][^\S\n]*)?(?=\n|\Z)"
    r"|[^\S\n]*(?:[-–—:.)]|\()[^\S\n]*[^\W\d_]"
    r"|[^\S\n]+[A-ZÀ-Ý]"
)
# The clauses a party approves one by one, as articles 1341 and 1342 of the Italian civil
# code require: "dichiara di approvare specificamente gli artt. 5, 7 e 12", "Customer
# specifically approves Articles 3 and 8". The articles listed are the document's. The
# words of approval alone do not say so ("accetta espressamente il trattamento dei dati di
# cui all'art. 9"): with them, the sentence cites article 1341 or 1342, or the articles
# are what is approved.
_APPROVAL_RE = re.compile(
    r"\bapprov\w*[^\S\n]+(?:specificamente|specificatamente|espressamente|separatamente)\b"
    r"|\b(?:specificamente|specificatamente|espressamente|separatamente)[^\S\n]+(?:approv|accett)"
    r"\w*"
    r"|\baccett\w*[^\S\n]+(?:specificamente|specificatamente|espressamente)\b"
    r"|\bspecifica[^\S\n]+(?:approvazione|accettazione)\b|\bapprovazione[^\S\n]+specifica\b"
    r"|\bspecifically[^\S\n]+(?:approv|accept)\w*|\b(?:approv|accept)\w*[^\S\n]+specifically\b"
    r"|\bspecific[^\S\n]+approval\b",
    re.IGNORECASE,
)
_CLAUSES_1341_RE = re.compile(
    r"(?:\bartt?\.?|\barticol[oi]|\barticles?)[^\n]{0,24}?\b134[12]\b", re.IGNORECASE
)
# From the words of approval to the articles approved: "... gli artt. 5 e 7", "... le
# seguenti clausole: art. 5", "..., ai sensi degli artt. 1341 e 1342 c.c., le clausole di
# cui agli artt. 4 e 6".
_APPROVAL_OBJECT_RE = re.compile(
    r"[^\S\n]*(?:,[^.;:\n]{0,80}?,)?[^\S\n]*(?:(?:of|de(?:l|lla|lle|i|gli))[^\S\n]+)?"
    r"(?:(?:le|i|gli|il|la|the|seguenti|following|clausole|articoli|pattuizioni|condizioni"
    r"|disposizioni|previsioni|clauses|articles|provisions|contenut[ei]|di|cui|a|al|agli|ai|alle"
    r"|negli|nelle|nei|in|set|out)\b[^\S\n]*|(?:l|all|dell|nell)['’][^\S\n]?){0,8}:?[^\S\n]*"
    r"(?:[-–•*][^\S\n]*)?",
    re.IGNORECASE,
)
# Words before an article that give it as the ground of something, as a law is cited: "ai
# sensi dell'art. 66-bis", "ex art. 33", "pursuant to Article 33". In the sentence that
# approves the clauses one by one, such an article is not one of them.
_GROUND_BEFORE_RE = re.compile(
    r"(?:\bai[^\S\n]+sensi(?:[^\S\n]+e[^\S\n]+per[^\S\n]+gli[^\S\n]+effetti)?|\bex|\ba[^\S\n]+norma"
    r"|\bin[^\S\n]+(?:forza|base|virtù|applicazione)|\bpursuant[^\S\n]+to|\bunder"
    r"|\bin[^\S\n]+accordance[^\S\n]+with)[^\S\n]+"
    r"(?:(?:de|a)(?:l|llo|lla|i|gli|lle)[^\S\n]+|(?:de|a)ll['’][^\S\n]?|the[^\S\n]+)?$",
    re.IGNORECASE,
)
# Where the sentence that approves the clauses turns to something else: "..., ma resta
# ferma la nullità di protezione dell'art. 36", "fermo restando che", "but".
_TURN_RE = re.compile(
    r"[,;][^\S\n]*(?:ma|però|tuttavia|ferm[oaie][^\S\n]+restando|resta(?:no)?[^\S\n]+ferm[oaie]"
    r"|fatt[oaie][^\S\n]+salv[oaie]|salv[oaie]|but|however|provided[^\S\n]+that"
    r"|without[^\S\n]+prejudice)\b",
    re.IGNORECASE,
)
# Where a sentence ends inside a line: a full stop and a capital. Not a semicolon, which
# also parts the clauses of a list ("art. 5 (Durata); art. 7 (Recesso)").
_SENTENCE_END_RE = re.compile(r"[.!?][^\S\n]+(?=[A-ZÀ-Ý«“\"])")
# A line of a list: "- ...", "a) ...", "1. ..." ("5.1 ..." is a numbered clause).
_LIST_ITEM_RE = re.compile(r"[ \t]*(?:[-–—•*·]|\(?[a-z0-9]{1,3}[.)])[ \t]+", re.IGNORECASE)
# The words that introduce an article after another: "e", "e dell'", "or under the".
_JOINED = (
    r"(?:(?:(?:de|a|da|ne|su)(?:l|llo|lla|i|gli|lle)|il|lo|la|i|gli|le|the|of|di|ex|to|in|under"
    r"|by|with)[^\S\n]+|(?:(?:de|a|da|ne|su)ll|l)['’][^\S\n]?)?"
)
_AND = r"(?:e|ed|o|od|and|or|nonché|oppure|ovvero)"
# What may stand between two articles that share the act written after the second:
# "l'art. 13 e l'art. 14 del GDPR", "all'art. 15 (accesso), all'art. 16 e all'art. 17".
_COORDINATION_RE = re.compile(
    r"(?:[^\S\n]*\([^()\n]{1,60}\))?[^\S\n]*(?:,[^\S\n]*)?"
    rf"(?:(?:{_AND}|as[^\S\n]+well[^\S\n]+as)[^\S\n]+)?{_JOINED}",
    re.IGNORECASE,
)
# The same article twice in a sentence, joined by "and" with at most an aside between
# commas: "Article 6(1)(b) and, for service improvement, Article 6(1)(f) of the GDPR". A
# verb between them says they are two things: "(art. 7, comma 4) richiama l'art. 7 dello
# Statuto dei lavoratori".
_SAME_TWICE_GAP_RE = re.compile(
    rf"[^\S\n]*(?:,[^\S\n]*)?{_AND}\b[^\S\n]*(?:,[^,.;:()\n]{{1,60}},[^\S\n]*)?{_JOINED}",
    re.IGNORECASE,
)
# An article and, after other words, another one joined to it: "ex art. 2043 cc e art. 2050
# c.c.", "art. 1218 sulla responsabilità del debitore e art. 1223 c.c.". The act written
# at the second may be the first's as well: an act named earlier is not deduced over it.
_LOOSELY_JOINED_RE = re.compile(
    rf"[^.;:\n]{{0,80}}?(?:,|\b{_AND}\b)[^\S\n]*{_JOINED}", re.IGNORECASE
)
# "ex art. 7 cit.": the article already cited, said after its number.
_SAME_AFTER_RE = re.compile(
    r"[^\S\n]*(?:,[^\S\n]*)?(?:cit\.|(?:sopra[^\S\n]?)?citat[oi]\b|predett[oi]\b|suddett[oi]\b)",
    re.IGNORECASE,
)
# What may stand between an act and the article written right after it: "GDPR, art. 13",
# "Codice dell'amministrazione digitale (CAD), artt. 20 e 24", "lo Statuto, all'art. 21",
# "il GDPR nel suo art. 5", "the GDPR, in its Article 5". On the same line.
_BEFORE_GAP = (
    r"(?:[^\S\n]|[,(:)\]\-–])*"
    r"(?:(?:(?:a|ne)(?:l|i|gli)[^\S\n]+|(?:a|ne)ll['’][^\S\n]?|(?:in|at)[^\S\n]+)"
    r"(?:(?:su[oa]|suoi|sue|its|their)[^\S\n]+)?)?"
)
_BEFORE_GAP_RE = re.compile(_BEFORE_GAP, re.IGNORECASE)
_A_BRACKET_ENDS_RE = re.compile(r"[)\]]")
_ALONE_IN_IT_RE = re.compile(r"[^\S\n]*[)\]]")
_A_LIST_OPENS_RE = re.compile(r"[:\-–]")
# Not a comma, a dash or a bracket that opens: "D.P.R. 357/1997 (Regolamento recante attuazione
# della direttiva 92/43/CEE), art. 5" has the article after the bracket the directive is in.
_NOT_TIED_RE = re.compile(r"[:)\]\w]")
# A kind of act with its capital, right before the article: "Lo Statuto, all'art. 21", "Il
# Regolamento (art. 5)". Read as "art. 21 dello Statuto" is.
_KIND_BEFORE_RE = re.compile(
    r"\b(?P<noun>(?-i:Statuto|Regolamento|Codice|Decreto|Direttiva|Testo[^\S\n]+[Uu]nico"
    rf"|Regulation|Directive|Code|Statute|Decree)){_BEFORE_GAP}$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class _Thing:
    """Something a document calls by a kind of act: an act, another document, or itself."""

    start: int
    end: int
    act: Act | None = None  # an act the check knows ("Regolamento (UE) 2016/679", "GDPR")
    name: str = ""  # a name the check does not know ("Regolamento aziendale")
    own: bool = False  # the document itself ("il presente Regolamento")
    kind: str = ""  # the kind of act the name is made with ("regulation"), when it is


class _NameIndex:
    """Names looked up where they are written: the ones that start at a place, longest first.

    Kept by the word they start with and by their length, so that a document with
    thousands of names that begin alike ("Contratto Alfa", "Contratto Beta", ...) costs
    each lookup the number of different lengths, not the number of names.
    """

    def __init__(self, names: Iterable[str], lower: bool = False) -> None:
        self.lower = lower  # the names are in small letters, the text is read so too
        self.by_word: dict[str, dict[int, set[str]]] = {}
        for name in names:
            word = _WORD_RE.match(name)
            if word:
                self.by_word.setdefault(word.group(), {}).setdefault(len(name), set()).add(name)
        self.lengths = {word: sorted(sizes, reverse=True) for word, sizes in self.by_word.items()}

    def at(self, text: str, position: int) -> Iterator[str]:
        """The names written in ``text`` at ``position``, longest first."""
        word = _WORD_RE.match(text, position)
        if word is None:
            return
        key = word.group().lower() if self.lower else word.group()
        sizes = self.by_word.get(key)
        if sizes is None:
            return
        for length in self.lengths[key]:
            written = text[position : position + length]
            if self.lower:
                written = written.lower()
            if written in sizes[length]:
                yield written


# Between the names of one act written side by side, as a document introduces it: "Codice in
# materia di protezione dei dati personali (d.lg. 30 giugno 2003, n. 196)", "D.Lgs.
# 196/2003 (di seguito «Codice privacy»)", 'D.Lgs. 30 giugno 2003, n. 196, "Codice in
# materia di ..."', "D.Lgs. 30 aprile 1992, n. 285 (Nuovo codice della strada)".
_SIDE_BY_SIDE_RE = re.compile(
    r"[^\S\n]*[,:\-–—]?[^\S\n]*\(?[^\S\n]*"
    r"(?:(?:(?:di|nel|in)[^\S\n]+seguito|d['’]ora[^\S\n]+in[^\S\n]+(?:poi|avanti)|hereinafter"
    r"|c\.d\.|cosiddett[oaie]|ossia|cioè|anche)[^\S\n]*[,:]?[^\S\n]*)?"
    r"(?:(?:il|lo|la|the)[^\S\n]+|l['’][^\S\n]?)?[«“\"]?[^\S\n]*(?:nuov[oa][^\S\n]+)?",
    re.IGNORECASE,
)
# Between a code's name and its number in the other ways of writing them together: 'd.lgs.
# 30 aprile 1992, n. 285, recante «Nuovo codice della strada»', "il Nuovo codice della
# strada, approvato con d.lgs. ...", "il Codice della strada di cui al d.lgs. ...", the
# name on one line and the number in brackets on the next (not a line that begins with
# the number: "D.Lgs. 285/1992, art. 142" is another line of a list). They give the reader
# one more code to choose from, but do not introduce the first one (see
# ``_Doc._introduce``).
_ALSO_SIDE_BY_SIDE_RE = re.compile(
    r"[^\S\n]*[,:]?[^\S\n]*"
    r"(?:(?:recante|(?:approvat|emanat|adottat)[oa][^\S\n]+(?:con|da)|di[^\S\n]+cui[^\S\n]+a)"
    r"(?:l|lo|la|ll['’])?|\n(?=[^\S\n]*\())" + _SIDE_BY_SIDE_RE.pattern,
    re.IGNORECASE,
)
# Between a reference and the act it cites, right after it: "art. 615-ter del codice
# penale", "artt. 82, 85-87, d.lg. 30 aprile 1992, n. 285".
_CITED_AFTER_REFERENCE_RE = re.compile(
    r"[^\S\n]*(?:,[^\S\n]*)?(?:dell['’][^\S\n]?|d(?:el|ello|ella|ei|egli|elle)[^\S\n]+"
    r"|of[^\S\n]+(?:the[^\S\n]+)?)?",
    re.IGNORECASE,
)
# Between an act and the reference right after it: "D.Lgs. 81/2008, art. 18", "(art. 5)".
_CITED_BEFORE_REFERENCE_RE = re.compile(r"[^\S\n]*(?:,[^\S\n]*)?\(?[^\S\n]*")


class _Doc:
    """A document's text, its acts and what it calls itself, indexed once for the linking."""

    def __init__(
        self,
        text: str,
        mentions: list[_Mention],
        lines: _Lines,
        refs: Sequence[tuple[int, int]] = (),
    ) -> None:
        self.text = text
        self.lines = lines
        self.mentions = mentions
        self.starts = [m.start for m in mentions]
        self.ends = [m.end for m in mentions]
        self.spans = [(m.start, m.end) for m in mentions]
        self.first: dict[str, Act] = {}
        for mention in mentions:
            self.first.setdefault(mention.act.key, mention.act)
        self.stands_for = {key: (self.amended(act) or act).key for key, act in self.first.items()}
        # The acts that the title of another names, each with that one.
        self.in_titles = _named_by_titles(text, mentions)
        # With these, the acts that do not take the articles near them, and those that the
        # document is not about.
        after, before = _with_another(text, mentions)
        self.passed_over = self.in_titles.keys() | after
        self.aside = self.passed_over | before
        # The document's own words: what stands in a quoted passage of law is the law's.
        self.plain = _without_quotes(text, mentions)
        self._kinds: dict[str, frozenset[str]] = {}
        # The kinds of act in the names an act is written with: "Codice dei contratti
        # pubblici", defined for a decree, is a code.
        self._called: dict[str, frozenset[str]] = {}
        for mention in mentions:
            word = _KIND_RE.match(text, mention.start, mention.end)
            if word:
                noun = re.sub(r"[\s-]+", " ", word.group("noun").lower())
                self._called[mention.act.key] = self._called.get(mention.act.key, frozenset()) | {
                    _KINDS[noun]
                }
        # The head of the document: its first three lines with something written.
        head: list[str] = []
        for line in re.finditer(r"[^\n]+", self.plain):
            if line.group().strip():
                head.append(line.group().strip(" \t>#*•"))
                if len(head) == 3:
                    break
        # What the document calls itself: its names in small letters, and the kinds of act
        # among them ("il presente Regolamento" makes "Regolamento" the document).
        self.self_names: set[str] = set()
        self.self_spans: list[tuple[int, int]] = []  # where the document says what it is
        # The kinds of act the document takes as its own name in so many words: "Il presente
        # regolamento (di seguito «Regolamento»)".
        self.own_kinds: set[str] = set()
        said_kinds: dict[str, int] = {}  # kind -> how many times the document calls itself so
        self.notice = False
        for m in _SELF_NAME_RE.finditer(self.plain):
            words = [w.lower() for w in (m.group("noun"), *m.group("more").split())]
            if words[0] in _PARTS or words[0] in _CARRY_ON:
                continue
            names = {words[0], words[-1], " ".join(words)}
            for defined in _DEFINED_NAME_RE.finditer(m.group("bracket") or ""):
                name = (defined.group("quoted") or defined.group("plain") or "").strip().lower()
                names.add(name)
                if name in _KINDS:
                    self.own_kinds.add(_KINDS[name])
            names.discard("")
            self.self_names |= names
            self.self_spans.append((m.start(), m.end()))
            for kind in {_KINDS[name] for name in names if name in _KINDS}:
                said_kinds[kind] = said_kinds.get(kind, 0) + 1
            if _NOTICES & set(words) or "privacy" in words or "cookie" in words:
                self.notice = True
        # A memo that reports the words of a law says "il presente decreto", "this
        # Regulation" too. The document is one itself when it says so more than once, when
        # its head does ("REGOLAMENTO AZIENDALE", "Il presente Regolamento disciplina"), or
        # when it names no act of that kind that the words could be about. Said more than
        # once and nothing else is weak evidence (``weak_kinds``): a note may report two
        # paragraphs of a regulation, and then it counts only in a document that has
        # articles of its own.
        self.self_kinds: set[str] = set()
        self.weak_kinds: set[str] = set()
        for kind, times in said_kinds.items():
            words_of_kind = "|".join(
                re.escape(word).replace(r"\ ", r"\s+") for word, k in _KINDS.items() if k == kind
            )
            # A title among the first lines ("REGOLAMENTO AZIENDALE"), or the first line
            # saying what the document is ("Il presente Regolamento disciplina").
            title = re.compile(rf"(?:{words_of_kind})\b", re.IGNORECASE)
            opening = re.compile(
                rf"(?:(?:il|lo|la|the)\s+)?(?:present[ei]|this|these)\s+(?:{words_of_kind})\b",
                re.IGNORECASE,
            )
            # In English the word comes last in a title, with its capital: "ACCEPTABLE USE
            # REGULATION", "Acceptable Use Regulation".
            ending = re.compile(rf"(?:\S+\s+){{1,5}}(?:{words_of_kind})", re.IGNORECASE)
            headed = (
                any(title.match(line) for line in head)
                or bool(head and opening.match(head[0]))
                or any(ending.fullmatch(line) and line.split()[-1][:1].isupper() for line in head)
            )
            named = any(kind in self.kinds_of(mention.act) for mention in mentions)
            if headed or not named or kind in self.own_kinds:
                self.self_kinds.add(kind)
            elif times > 1:
                self.self_kinds.add(kind)
                self.weak_kinds.add(kind)
        # The names that are only a kind of act stand for the document as far as the kind
        # does: see ``meant``.
        self.self_names -= {name for name in self.self_names if name in _KINDS}
        self.contract = bool(
            _SELF_RE.search(self.plain)
            or any(_SELF_TITLE_RE.match(line) for line in head)
            or (self.self_kinds - self.weak_kinds) & {"statute", "regulation"}
        )
        # The names the document defines between quotation marks: «Contratto di Servizi».
        defined_names: set[str] = set()
        for bracket in re.finditer(r"\(([^()\n]{0,200})\)", self.plain):
            for defined in _DEFINED_NAME_RE.finditer(bracket.group(1)):
                name = (defined.group("quoted") or "").strip()
                if name[:1].isupper():
                    defined_names.add(name)
        self.defined = _NameIndex(defined_names)
        # Of those, the ones that are no name of an act: "il regolamento interno di tesoreria
        # (di seguito, il «Regolamento»)" makes "Regolamento" that document from there on.
        of_acts = {text[m.start : m.end] for m in mentions}
        self.defined_other = defined_names - of_acts
        self._things: dict[str, tuple[list[_Thing], list[int]]] = {}
        self._named: dict[str, tuple[set[str], list[str]]] = {}
        self._union: dict[str, tuple[list[int], list[Act], set[str]]] = {}
        self._sentence_ends: tuple[list[int], list[int], list[int]] | None = None
        self._own_names = _NameIndex(self.self_names, lower=True)
        self._intro: dict[int, int] = {}
        # The names in words the document gives an act, cut short: "il Codice delle
        # assicurazioni private (d.lgs. 209/2005)" and then "del Codice delle
        # assicurazioni". The first words of one name only, two at least, never ending
        # with "del" or "di".
        self.shortened: dict[str, int] = {}
        for k, mention in enumerate(mentions):
            written = text[mention.start : mention.end]
            words = written.lower().split()
            if len(words) < 3 or not _KIND_RE.match(written) or re.search(r"[0-9()]", written):
                continue
            for n in range(2, len(words)):
                if words[n - 1] in _NAME_JOINS or words[n - 1] in _ARTICLES:
                    continue
                prefix = " ".join(words[:n])
                known = self.shortened.get(prefix)
                if known is None:
                    self.shortened[prefix] = k
                elif known >= 0 and mentions[known].act.key != mention.act.key:
                    self.shortened[prefix] = -1  # the first words of two acts
        self.bare_codes: list[int] = []  # where "Codice" stands alone, with its capital
        self.names = self._named_things()
        self.name_ends = [thing.end for thing in self.names]
        self._introduce(refs)

    def _named_things(self) -> list[_Thing]:
        """What the document names that is no act the check knows, in the document's order.

        A kind of act with the words that make it a name ("Regolamento aziendale", "Codice
        Etico"), a document with its capital ("Condizioni generali di vendita", "Procedura
        Incidenti"), a collective agreement ("CCNL"), and the document itself ("il presente
        Regolamento"). They are not acts, but an article written next to one of them is
        its own, and an act named side by side with one of them is one of two to choose from.

        A kind of act in small letters is such a name only where an article is cited with
        it ("l'art. 4 del regolamento interno"): "il codice fiscale", "la legge italiana",
        "il decreto ingiuntivo", "the regulation of data flows" name no document.
        """
        things: list[_Thing] = []
        for m in _KIND_RE.finditer(self.plain):
            if _within(m.start(), self.spans):
                continue
            noun = m.group("noun")
            kind = _KINDS[re.sub(r"[\s-]+", " ", noun.lower())]
            if _OWN_BEFORE_RE.search(self.plain, max(0, m.start() - 12), m.start()):
                # "ai fini del presente decreto" in a note that reports the words of a
                # decree is not the document: see ``self_kinds``.
                if kind in self.self_kinds:
                    things.append(_Thing(m.start(), m.end(), own=True, kind=kind))
            elif noun.isupper():
                continue  # a title in capitals: its words are not told apart
            elif noun in self.defined_other:
                things.append(_Thing(m.start(), m.end("noun"), name=noun, kind=kind))
            elif _COMMON_PHRASE_RE.match(self.plain, m.start()):
                continue
            elif _after_kind(self.plain, m.end()) == "specific" and (
                noun[0].isupper()
                or _ARTICLE_OF_RE.search(self.plain, max(0, m.start() - 60), m.start())
            ):
                name, end = self.name_after(m.start())
                things.append(_Thing(m.start(), end, name=name, kind=kind))
            elif kind == "code" and noun[:1].isupper():
                self.bare_codes.append(m.start())
        # "la Dir. 13/93/CE, art. 6, e la dir. 2002/21/CE, art. 2": the article is that of
        # the act written before it, which the check does not read, not of the one after.
        for m in _SHORT_EU_UNREAD_RE.finditer(self.plain):
            if not _within(m.start(), self.spans):
                kind = _KIND_ABBRS[m.group("noun").lower()]
                things.append(_Thing(m.start(), m.end(), name=m.group(), kind=kind))
        for m in _DOCUMENT_RE.finditer(self.plain):
            if _within(m.start(), self.spans):
                continue
            own_end = self.own_name_at(m.start())
            if own_end >= 0:
                things.append(_Thing(m.start(), own_end, own=True))
            else:
                name, end = self.name_after(m.start())
                things.append(_Thing(m.start(), max(end, m.end()), name=name or m.group()))
        things.sort(key=lambda thing: (thing.start, -thing.end))
        kept: list[_Thing] = []
        for thing in things:
            if not kept or thing.start >= kept[-1].end:
                kept.append(thing)
        return kept

    def _introduce(self, refs: Sequence[tuple[int, int]]) -> None:
        """Find the code the document introduces with its name and its number.

        "VISTO il Codice in materia di protezione dei dati personali (d.lg. 30 giugno 2003,
        n. 196)": the names of one act side by side, one with the word "codice", one with
        its number, not cited by a reference (in "artt. 82, 85-87, d.lg. 30 aprile 1992, n.
        285, "Nuovo codice della strada"" the code is only cited). Only an act that is a
        code counts: "Codice Etico (D.Lgs. 231/2001)" introduces the company's code, not
        the decree.

        After it, a bare "Codice" with its capital is that code (see ``introduced``), unless
        the reader is given another one to choose from: another code introduced, also in the
        other ways of ``_ALSO_SIDE_BY_SIDE_RE`` ("d.lgs. ... n. 285, recante «Nuovo codice
        della strada»", which do not introduce the first one), a code the check does not
        know ("Codice Etico"), an act that is no code called "codice", or another code
        named without an article before the first bare "Codice". Named after that, another
        code leaves the reader a choice only in the sentence of a reference, before it, also
        right before it, as if the reference cited an article of its own ("dal Codice della
        strada, artt. 7 e 142 del Codice", see ``meant``); cited with an article of its own
        ("l'art. 7 del Codice della strada"), it does not stop the rule: the Garante
        names the highway code after its first "del Codice", in sentences of its own, and it
        is the code of privacy there too. A bare "Codice" meant for such a code is read as
        the introduced one (see the known limits in docs/DOCUMENT_CHECK.md). A code named by
        its number alone ("d.lgs. 206/2005") introduces none and stops nothing: it leaves
        the reader a choice only on the line of the reference, before it.
        """
        text, mentions, stands_for = self.text, self.mentions, self.stands_for
        word = _KIND_WORDS["code"]
        ends = sorted(end for _, end in refs)
        starts = sorted(start for start, _ in refs)
        self._intro_start = self._intro_second = -1
        self._intro_key = ""
        # The codes named without an article: (start, end, act).
        free: list[tuple[int, int, str]] = []
        numbered_codes: list[tuple[int, str]] = []  # the same, named by their number alone
        # The codes named right before a reference, as if it cited an article of theirs:
        # (start of the reference, act).
        cited_before: list[tuple[int, str]] = []

        def number_of(m: _Mention) -> bool:
            """Whether ``m`` is the act's number, not a name with the word "codice"."""
            return any(ch.isdigit() for ch in text[m.start : m.end]) and not word.search(
                text, m.start, m.end
            )

        k = 0
        while k < len(mentions):
            key = stands_for[mentions[k].act.key]
            j = k
            while (
                j + 1 < len(mentions)
                and stands_for[mentions[j + 1].act.key] == key
                and mentions[j + 1].start - mentions[j].end <= 60
                and _SIDE_BY_SIDE_RE.fullmatch(text, mentions[j].end, mentions[j + 1].start)
            ):
                j += 1
            group = mentions[k : j + 1]
            before, after = k - 1, j + 1
            k = j + 1
            start, end = group[0].start, group[-1].end
            # A code named by its number alone ("d.lgs. 206/2005") introduces none, and it is
            # another code to choose from only on its line (see ``meant``).
            worded = any(word.search(text, m.start, m.end) for m in group)
            if not worded and "code" not in _kinds_of(self.first.get(key) or group[0].act):
                continue
            numbered = worded and any(number_of(m) for m in group)
            loose = False  # the number written next to the name in one of the other ways
            for n in () if numbered or not worded else (before, after):
                if not 0 <= n < len(mentions) or stands_for[mentions[n].act.key] != key:
                    continue
                gap = (mentions[n].end, start) if n == before else (end, mentions[n].start)
                if (
                    gap[1] - gap[0] <= 60
                    and number_of(mentions[n])
                    and _ALSO_SIDE_BY_SIDE_RE.fullmatch(text, *gap)
                ):
                    start, end = min(start, mentions[n].start), max(end, mentions[n].end)
                    numbered = loose = True
                    break
            r = bisect_right(ends, start) - 1
            if (
                r >= 0
                and start - ends[r] <= 20
                and _CITED_AFTER_REFERENCE_RE.fullmatch(text, ends[r], start)
            ):
                continue
            r = bisect_left(starts, end)
            if (
                r < len(starts)
                and starts[r] - end <= 6
                and _CITED_BEFORE_REFERENCE_RE.fullmatch(text, end, starts[r])
            ):
                cited_before.append((starts[r], key))
                continue
            if not worded:
                numbered_codes.append((start, key))
                continue
            free.append((start, end, key))
            if not numbered or "code" not in _kinds_of(self.first.get(key) or group[0].act):
                continue
            if self._intro_start < 0:
                if not loose:
                    self._intro_start, self._intro_key = start, key
            elif key != self._intro_key and self._intro_second < 0:
                self._intro_second = start
        self._intro_blocked = False
        self._numbered_others: list[int] = []
        self._other_codes: list[int] = []
        self._named_before: set[int] = set()
        if self._intro_start < 0:
            return
        self._numbered_others = [start for start, key in numbered_codes if key != self._intro_key]
        self._other_codes = sorted(end for _, end, key in free if key != self._intro_key)
        self._named_before = {start for start, key in cited_before if key != self._intro_key}
        named, names = self.called("code")
        b = bisect_left(self.bare_codes, self._intro_start)
        first_bare = self.bare_codes[b] if b < len(self.bare_codes) else len(text)
        self._intro_blocked = (
            bool(names)
            or any("code" not in _kinds_of(act) for key in named if (act := self.first.get(key)))
            or any(start < first_bare and key != self._intro_key for start, _, key in free)
        )

    def introduced(self, start: int) -> str | None:
        """The code a bare "Codice" at ``start`` stands for, as the document introduced it.

        None when the document introduced no code before ``start``; "" when it introduced
        one, but gives the reader another to choose from (see ``_introduce``).
        """
        if self._intro_start < 0 or self._intro_start >= start:
            return None
        if self._intro_blocked or 0 <= self._intro_second < start:
            return ""
        return self._intro_key

    def in_one_sentence(self, start: int, end: int) -> bool:
        """Whether no sentence ends between ``start`` and ``end``: no new line, no full stop
        (nor a question or exclamation mark) before a capital or an opening quote, past the
        abbreviations (as ``_crosses_sentence`` reads them). As
        there, a capital at ``end``, where the reference begins, is not read: "Si applica il
        Codice della strada. Articolo 142 del Codice" is one sentence. Unlike there, a
        semicolon does not end it: "Si applica il Codice della strada; l'art. 142 del Codice
        fissa i limiti di velocità" leaves the reader the choice a comma leaves.
        Where sentences end is read once for the whole text: a rule that asks at each
        reference does not read the text again each time."""
        if self._sentence_ends is None:
            blank = _ABBREVIATIONS.sub(lambda m: " " * len(m.group()), self.text)
            full = list(_FULL_STOP_RE.finditer(blank))
            self._sentence_ends = (
                [m.start() for m in re.finditer("\n", blank)],
                [m.start() for m in full],
                [m.end() for m in full],
            )
        stops, full_starts, full_ends = self._sentence_ends
        if bisect_left(stops, start) < bisect_left(stops, end):
            return False
        k = bisect_right(full_ends, end) - 1
        return k < 0 or full_starts[k] < start

    def named_before(self, start: int, line_start: int) -> _Thing | None:
        """What the check does not know that is named right before ``start``, on the line.

        "previsto dalle Condizioni generali di vendita (art. 8)", "Codice Etico, art. 3".
        Not where the document says what it is ("il presente Accordo sul trattamento dei
        dati (art. 28)", "This Data Processing Agreement (Art. 28)"): the article in the
        brackets is the law it is made under.
        """
        j = bisect_right(self.name_ends, start) - 1
        if j < 0 or self.name_ends[j] < max(line_start, start - _BEFORE_WINDOW):
            return None
        thing = self.names[j]
        if not _BEFORE_GAP_RE.fullmatch(self.text, thing.end, start):
            return None
        if _within(thing.start, self.self_spans):
            return None
        return thing

    def amended(self, act: Act) -> Act | None:
        """The act an article cited next to ``act`` belongs to, when ``act`` amends others."""
        targets = AMENDS.get(act.key, ())
        named = [t for t in targets if t in self.first]
        target = named[0] if len(named) == 1 else next(iter(targets), None)
        return (self.first.get(target) or eu_act(target)) if target else None

    def mention_at(self, position: int) -> int:
        """Index of the mention that starts at ``position``; -1 when none does."""
        k = bisect_left(self.starts, position)
        return k if k < len(self.starts) and self.starts[k] == position else -1

    def names_an_act(self, start: int, end: int) -> bool:
        """Whether an act the check knows is named between ``start`` and ``end``."""
        k = bisect_left(self.starts, start)
        return k < len(self.starts) and self.starts[k] < end

    def name_after(self, start: int) -> tuple[str, int]:
        """The name that starts at ``start``: one the document defines, or as far as it reads.

        A name never runs over an act the check knows: "art. 13 Reg. UE 679/16 e del GDPR".
        """
        if _NAME_START_RE.match(self.text, start):
            for name in self.defined.at(self.text, start):
                end = start + len(name)
                if _NAME_STOP_RE.match(self.text, end):
                    continue
                # "Regolamento" defined, then "Regolamento interno": another name.
                if _KIND_RE.fullmatch(name) and _after_kind(self.text, end) == "specific":
                    break
                return name, end
        k = bisect_right(self.starts, start)
        limit = self.starts[k] if k < len(self.starts) else len(self.text)
        return _name_after(self.text, start, limit)

    def own_name_at(self, position: int) -> int:
        """Where the name the document calls itself by ends, when it starts at ``position``.

        "del Codice Etico" in a document that says "il presente Codice Etico"; -1 when the
        words there are not such a name, or go on as the name of something else ("della
        Policy di uso accettabile"). A name that is only a kind of act ("del Regolamento")
        is not read here: see ``meant``.
        """
        best = -1
        for name in self._own_names.at(self.text, position):
            if not _NAME_STOP_RE.match(self.text, position + len(name)):
                best = position + len(name)
                break
        if best < 0 or _after_kind(self.text, best) in ("specific", "unsure"):
            return -1
        return best

    def kinds_of(self, act: Act) -> frozenset[str]:
        """What the document may call ``act`` without naming it: by what it is, and by the
        names the document gives it ("il Codice dei contratti pubblici (d.lgs. 36/2023)"
        makes that decree a code)."""
        if act.key not in self._kinds:
            self._kinds[act.key] = _kinds_of(act) | self._called.get(act.key, frozenset())
        return self._kinds[act.key]

    def things_of(self, kind: str) -> tuple[list[_Thing], list[int]]:
        """What the document calls by ``kind``, in its order, and where each one ends."""
        if kind not in self._things:
            things = [
                _Thing(m.start, m.end, act=m.act)
                for m in self.mentions
                if kind in self.kinds_of(m.act)
                # "La direttiva 2011/83/UE, che abroga la direttiva 97/7/CE": "la direttiva" is
                # the first of the two.
                and not (m in self.in_titles and kind in self.kinds_of(self.in_titles[m].act))
            ]
            things.extend(thing for thing in self.names if thing.kind == kind)
            things.sort(key=lambda thing: thing.start)
            self._things[kind] = (things, [thing.end for thing in things])
        return self._things[kind]

    def called(self, kind: str) -> tuple[set[str], list[str]]:
        """The acts a bare ``kind`` may stand for in the document, and what else it calls so.

        For a code, a consolidated text and a statute only the acts the document itself
        calls so count ("Codice privacy", not "d.lgs. 196/2003" alone).
        """
        if kind not in self._named:
            things, _ = self.things_of(kind)
            word = _KIND_WORDS.get(kind)
            self._named[kind] = (
                {
                    self.stands_for[thing.act.key]
                    for thing in things
                    if thing.act is not None
                    and (word is None or word.search(self.text, thing.start, thing.end))
                },
                list(dict.fromkeys(thing.name for thing in things if thing.name)),
            )
        return self._named[kind]

    def _of_the_union(self, kind: str) -> tuple[list[int], list[Act], set[str]]:
        """The acts of the Union of ``kind`` the document names: where each ends, the acts,
        and the acts they stand for."""
        if kind not in self._union:
            union = [t for t in self.things_of(kind)[0] if t.act is not None and t.act.eu]
            acts = [t.act for t in union if t.act is not None]
            self._union[kind] = (
                [t.end for t in union],
                acts,
                {self.stands_for[act.key] for act in acts},
            )
        return self._union[kind]

    def meant(
        self,
        said: _Said,
        start: int,
        line_start: int,
        eu: bool = False,
        articles: str = "none",
    ) -> tuple[str, Act | None, str]:
        """What a bare kind of act stands for in a reference that starts at ``start``.

        ("act", act, ""), ("introduced", act, "") for the code the document introduced,
        ("other", None, name) for a document the check does not know, ("own", None, "") for
        the document itself, ("none", None, name) when the document gives two things to
        choose from (``name`` is one of them, if unknown), ("stopped", None, "") when it
        gives another code to choose from besides the introduced one (see below), ("self",
        None, "") when one of the two is the document itself, or ("maybe", act, name) when
        they are ``act`` and something the check does not know.

        "Codice", with its capital, after the document introduced a code: that code, unless
        the document gives the reader another to choose from (see ``_introduce``), names a
        code by its number alone on the line, before the reference, or another code in the
        sentence of the reference, before it ("stopped": the articles joined to the
        reference, the bare ones after it on its line and the same article cited again, "il
        medesimo art. 13", share the doubt).

        The thing of that kind named last on the line; with a word that points back
        ("del medesimo regolamento"), the one named last in the document. Failing that,
        the only act of that kind the document names, unless it also uses the word for
        something else ("Codice Etico", "Regolamento aziendale"). ``eu`` says the reference
        is written as only acts of the Union are ("considerando 47 del Regolamento", "del
        Regolamento UE"): then only those count, whatever else the document calls so.

        When the document calls itself by that kind ("il presente Regolamento") and names
        no act the word could be about, the reference is its own. When it names one,
        ``articles`` decides: the document "has" an article with that number among its
        headings (its own, or nobody can tell if the act is named on the line), has "none"
        at all (its own), or the number is "unknown" to its headings, or past the last of
        them ("cannot"): nobody can tell, not even when the document names itself on the
        line.

        "Statuto" alone is the company's own in the papers of a company and the workers'
        statute in a letter about a sanction: where the document names one statute that
        the check reads, the reference may be that one's or the company's ("maybe").
        """
        if eu:
            ends, acts, celexes = self._of_the_union(said.kind)
            j = bisect_right(ends, start) - 1
            if j >= 0 and (said.back or ends[j] >= line_start):
                return ("act", acts[j], "")
            if len(celexes) == 1:
                celex = next(iter(celexes))
                return ("act", self.first.get(celex) or eu_act(celex), "")
            return ("none", None, "")
        things, ends = self.things_of(said.kind)
        j = bisect_right(ends, start) - 1
        on_line = j >= 0 and ends[j] >= line_start
        named, names = self.called(said.kind)
        # Said twice in words a note reports, in a document without articles of its own.
        reported = said.kind in self.weak_kinds and articles == "none"
        own_kind = not said.back and said.kind in self.self_kinds and not reported
        statute = said.kind == "statute"
        if own_kind and (not named or said.kind in self.own_kinds):
            return ("own", None, "")
        if not own_kind and not said.back and said.name in self.defined_other:
            return ("other", None, said.name)
        # "del Codice", with its capital, after the document introduced a code: that code.
        # Another code named on the line no longer takes it ("Gli avvisi previsti dal Codice
        # della strada bastano. [...] l'art. 13 del Codice").
        intro = (
            self.introduced(start)
            if said.kind == "code" and not said.back and not own_kind and said.name[:1].isupper()
            else None
        )
        if intro:
            # A code named by its number alone on the line, before the reference, leaves the
            # reader a choice: "Per i contratti vale il d.lgs. 206/2005: si veda l'art. 33 del
            # Codice". On another line it does not: "VISTO il d.lgs. 7 marzo 2005, n. 82;" in
            # the premises of an act that introduced the Codice privacy.
            others = self._numbered_others
            if bisect_left(others, start) > bisect_left(others, line_start):
                return ("stopped", None, "")
            # So does another code named in words, without an article of its own, in the
            # sentence of the reference, before it: "Per le infrazioni previste dal Codice
            # della strada, l'art. 142 del Codice fissa i limiti di velocità". In another
            # sentence it does not: the Garante names the highway code in sentences of their
            # own (see the known limits in docs/DOCUMENT_CHECK.md).
            k = bisect_right(self._other_codes, start) - 1
            if k >= 0 and self.in_one_sentence(self._other_codes[k], start):
                return ("stopped", None, "")
            # And another code named right before the reference, which does not cite an
            # article of its own: "dal Codice della strada, artt. 13 e 14 del Codice".
            if start in self._named_before:
                return ("stopped", None, "")
            return ("introduced", self.first.get(intro) or eu_act(intro), "")
        if (
            j >= 0
            and (said.back or on_line)
            and not (intro is not None and things[j].act is not None)
        ):
            thing = things[j]
            if thing.act is not None:
                act = self.amended(thing.act) or thing.act
                if own_kind and articles == "has":
                    # "nel rispetto del GDPR [...] con le modalità dell'art. 3 del
                    # Regolamento", in a regulation that has an article 3.
                    return ("self", None, "")
                if statute and (
                    not said.back or _KIND_RE.search(self.plain, thing.end, start) is not None
                ):
                    # "l'art. 4 dello Statuto dei lavoratori. [...] l'art. 23 dello
                    # Statuto riserva al Consiglio": the company's, or the one just named.
                    # "dello Statuto medesimo" after such a one points at it.
                    return ("maybe", act, said.name)
                return ("act", act, "")
            if not thing.own:
                return ("other", None, thing.name)
            if articles == "cannot":
                # "La violazione del presente Regolamento comporta [...] le misure di
                # sicurezza di cui all'art. 32 del Regolamento", where the document's
                # headings stop at article 5: its own, in a part not shown, or the act's.
                return ("self", None, "")
            if not reported:
                return ("own", None, "")
        if own_kind:
            return ("own" if articles in ("has", "none") else "self", None, "")
        if said.back:
            return ("none", None, "")
        if statute and len(named) == 1 and not names:
            key = next(iter(named))
            return ("maybe", self.first.get(key) or eu_act(key), said.name)
        if named and names:
            return ("none", None, names[0])
        if len(named) == 1:
            key = next(iter(named))
            return ("act", self.first.get(key) or eu_act(key), "")
        if named:
            return ("none", None, "")
        return ("other", None, said.name)

    def line_span(self, index: int) -> tuple[int, int]:
        """Where line ``index`` (0-based) starts and ends."""
        breaks = self.lines.breaks
        start = breaks[index - 1] + 1 if index else 0
        return start, breaks[index] if index < len(breaks) else self.lines.size

    def intro(self, index: int) -> int:
        """The line that opens the list that line ``index`` is an item of; -1 when none.

        The line before the items, when it ends with a colon: "In particolare puoi:".
        """
        if index not in self._intro:
            found = -1
            if _LIST_ITEM_RE.match(self.text, *self.line_span(index)):
                j = index - 1
                while j >= 0 and index - j <= 60:
                    start, end = self.line_span(j)
                    line = self.text[start:end].strip()
                    if line and not _LIST_ITEM_RE.match(self.text, start, end):
                        found = j if line.endswith(":") else -1
                        break
                    if line and j in self._intro:
                        # The item above is of the same list: no need to walk the list
                        # back again from each of its items.
                        above = self._intro[j]
                        found = above if above >= 0 and index - above <= 60 else -1
                        break
                    j -= 1
            self._intro[index] = found
        return self._intro[index]


@dataclass(frozen=True)
class _Said:
    """What the words right after a reference say of the act it belongs to."""

    what: str  # "mention", "kind", "other", "pronoun" or "unsure"
    end: int  # where those words end
    k: int = -1  # "mention": the mention of an act the check knows
    name: str = ""  # "other", "kind": the name as written ("Carta dei servizi", "Regolamento")
    kind: str = ""  # "kind": the kind of act ("regulation")
    back: bool = False  # the words point back at an act already named
    eu: bool = False  # "kind": said to be of the Union ("del Regolamento UE")


def _titled(lead: re.Match[str]) -> bool:
    """Whether "del" after an article has its capital: "Art. 4 Dei soci", a title."""
    return lead.group().lstrip(" \t,")[:1].isupper()


# A short aside between an article and its act: "art. 5 (principi) del GDPR".
_ASIDE_RE = re.compile(r"[^\S\n]*\([^()\n]{1,60}\)")
# After a kind of act of the Union, the words that say what it is about: "del Regolamento
# europeo sulla privacy", "of the EU Regulation on artificial intelligence".
_ABOUT_RE = re.compile(
    r"[^\S\n]+(?:su(?:l|llo|lla|i|gli|lle)\b|sull['’]|in[^\S\n]+(?:materia|tema)\b"
    r"|per[^\S\n]+(?:la|il|lo|i|gli|le)\b|per[^\S\n]+l['’]|relativ[oa]\b|on\b|concerning\b)",
    re.IGNORECASE,
)
# After "del Codice", the matter the article is about, not the name of another code.
_TOPIC_RE = re.compile(r"[^\S\n]+in[^\S\n]+(?:materia|tema)[^\S\n]+d", re.IGNORECASE)
# Capitals after an article that are a company's name: "ai sensi dell'art. 28 ALFA S.p.A.
# è nominata".
_COMPANY_RE = re.compile(
    r"[^\S\n]+(?:S\.?[^\S\n]?p\.?[^\S\n]?A\.?|S\.?[^\S\n]?r\.?[^\S\n]?l\.?|S\.?[^\S\n]?a\.?"
    r"[^\S\n]?s\.?|S\.?[^\S\n]?n\.?[^\S\n]?c\.?|Inc\.?|Ltd\.?|LLC|GmbH|PLC)(?![^\W_])"
)


def _in_a_bracket(text: str, start: int, end: int) -> bool:
    """Whether a bracket that opens after ``start`` is still open at ``end``."""
    between = text[start:end]
    return between.count("(") > between.count(")") or between.count("[") > between.count("]")


def _is_a_note(text: str, first: _Mention, ref: Reference, inside: _Mention) -> bool:
    """Whether ``inside`` is in brackets after an article that has ``first`` right before it, and
    is not the act of that article: "GDPR, art. 33 (NIS2, art. 23)". It is its act after a colon
    or a dash, when the brackets hold nothing else: "Reati presupposto del D.Lgs. 231/2001: art.
    640-ter (c.p.), art. 2621 (c.c.)"."""
    return _in_a_bracket(text, ref.end, inside.start) and not (
        _A_LIST_OPENS_RE.search(text, first.end, ref.start)
        and _ALONE_IN_IT_RE.match(text, inside.end)
        and not _of_before_1999(inside.act)
    )


def _said_after(doc: _Doc, ref: Reference, heading: bool, start: int | None = None) -> _Said | None:
    """What the words right after a reference say of the act it belongs to.

    - "mention": an act the check knows ("art. 13 del citato Regolamento (UE) 2016/679",
      "art. 28 del Regolamento DORA", "Article 6 of the EU AI Act", "art. 5 (principi)
      del GDPR");
    - "kind": a bare kind of act ("art. 13 del Regolamento", "art. 6 d.lgs. cit.", "art. 13
      del Regolamento europeo sulla privacy");
    - "other": an act or a document the check does not know ("art. 8 della Carta dei
      servizi", "art. 30 c.c.n.l.");
    - "pronoun": the act just named ("art. 5 dello stesso", "art. 15 della citata
      normativa");
    - "unsure": words that may name an act or not ("art. 6 della direttiva
      whistleblowing", "art. 9 ALFA potrà"): no act is deduced over them;
    - None: nothing ("l'art. 13 prevede", "l'art. 5 dei quali", "l'art. 15 della normativa
      privacy").

    ``heading`` says the reference opens its line: a capital after it may be the title of
    an article of the document ("Art. 5 Codice di condotta"), not the name of an act.
    ``start`` is where the words begin, when not right after the reference.
    """
    text = doc.text
    if start is None:
        tail = _TAIL_RE.match(text, ref.end)
        start = tail.end() if tail else ref.end
        aside = _ASIDE_RE.match(text, start)
        if aside and not doc.names_an_act(aside.start(), aside.end()):
            # "art. 5 (principi) del GDPR", "artt. 15 (accesso) e 16 (rettifica) del
            # Regolamento aziendale": past the aside, what "del" says.
            beyond = _said_after(doc, ref, heading, aside.end())
            if beyond is not None and (
                beyond.what == "mention"
                or (beyond.what in ("other", "kind") and _OF_RE.match(text, aside.end()))
            ):
                return beyond
    article = ref.provisions[0].key.startswith("art:")
    thereof = _THEREOF_RE.match(text, start)
    if thereof:
        return _Said("pronoun", thereof.end(), back=True)
    of = _OF_RE.match(text, start)
    to = None if of or article else _TO_RE.match(text, start)
    lead = of or to
    back = False
    if lead and heading and _titled(lead):
        return None  # "Art. 4 Dei soci": the title of an article, not the name of an act
    if lead and article and _AN_ARTICLE_RE.match(text, lead.end()):
        return None  # "dell'art. 13, dell'art. 14 e dell'art. 15 del GDPR": the next of a list
    if lead:
        position = lead.end()
        back = bool(_POINTS_BACK_RE.search(lead.group()))
        ours = _POSSESSIVE_LEAD_RE.match(text, position)
        if ours and doc.mention_at(ours.end()) >= 0:
            position = ours.end()  # "del nostro Codice civile"
    else:
        # No "del": only the acts the check knows, initials ("art. 30 c.c.n.l.") and a
        # kind of act with its capital ("art. 5 Codice Etico") say whose an article is.
        gap = _GAP_RE.match(text, start)
        if not gap or not article:
            return None
        position = gap.end()
    bracketed = union = False
    for _ in range(4):
        if doc.mention_at(position) >= 0:
            break
        word = _BACK_RE.match(text, position)
        if word:
            back = True
        else:
            word = _LEAD_RE.match(text, position)
        if not word:
            break
        bracketed = bracketed or word.group().startswith("(")
        union = union or bool(_UNION_LEAD_RE.match(word.group()))  # "of the EU Regulation"
        position = word.end()
    k = doc.mention_at(position)
    if k >= 0:
        return _Said("mention", doc.ends[k], k=k)
    if bracketed and not lead:
        # "art. 11 (Legge applicabile e foro competente)": between brackets only an act
        # the check knows says whose the article is; other words are its title.
        return None
    if to and not text[position : position + 1].isupper():
        return None  # "Allegato 2 ai sensi ...": no name follows
    if lead and _GENERIC_LAW_RE.match(text, position) and not any(doc.defined.at(text, position)):
        # "della normativa privacy": the law in general; "della citata normativa": the
        # one named before.
        return _Said("pronoun", position, back=True) if back else None
    alone = _IT_NUMBER_ONLY_RE.match(text, position)
    if alone:
        # "del D.Lgs. 231" where the document names two decrees with that number, "del
        # Decreto 81" where it names none in full: an act the check may well read, cited
        # by a number that does not tell which. No act is deduced over it.
        return _Said("unsure", alone.end())
    abbreviated = False
    kind = _KIND_RE.match(text, position)
    if kind is None:
        kind = _KIND_ABBR_RE.match(text, position)
        abbreviated = kind is not None
    if kind and not lead and not abbreviated and (heading or not text[position].isupper()):
        kind = None
    if kind:
        noun = re.sub(r"[\s-]+", " ", kind.group("noun").lower())
        sort = _KIND_ABBRS[noun.replace(" ", "")] if abbreviated else _KINDS[noun]
        union = union or bool(kind.group("eu"))
        # "art. 28 del Regolamento DORA": the kind, then the act itself.
        after = _GAP_RE.match(text, kind.end())
        k = doc.mention_at(after.end()) if after else -1
        if k >= 0:
            return _Said("mention", doc.ends[k], k=k)
        follows = _after_kind(text, kind.end())
        if follows == "back":
            pointed = _BACK_AFTER_RE.match(text, kind.end())
            end = pointed.end() if pointed else kind.end()
            return _Said("kind", end, name=kind.group(), kind=sort, back=True, eu=union)
        about = _ABOUT_RE.match(text, kind.end())
        if back and about:
            # "della stessa legge sull'abuso di dipendenza economica": the words say what
            # the article is about, and the law is the one named before.
            return _Said("kind", kind.end(), name=kind.group(), kind=sort, back=True, eu=union)
        if (
            follows == "specific"
            and sort in ("code", "consolidated")
            and _TOPIC_RE.match(text, kind.end())
        ):
            follows = "bare"  # "dell'art. 119 del Codice in materia di subappalto"
        if union and (follows == "bare" or about):
            # "del Regolamento UE", "del Regolamento europeo sulla privacy": an act of the
            # Union of that kind, whatever else the document calls so.
            return _Said("kind", kind.end(), name=kind.group(), kind=sort, back=back, eu=True)
        if abbreviated and not back and follows != "specific":
            return _Said("unsure", kind.end())
        if follows == "bare":
            return _Said("kind", kind.end(), name=kind.group(), kind=sort, back=back)
        if follows == "unsure":
            return _Said("unsure", kind.end())
    elif not lead:
        if not any(c.islower() for c in text[ref.start : ref.start + 4]):
            return None  # a text all in capitals: its capitals say nothing
        dotted = _DOTTED_RE.match(text, start)
        if dotted:
            if re.sub(r"\s", "", dotted.group("name").lower()) in _NOT_INITIALS:
                return None
            return _Said("other", dotted.end(), name=dotted.group().strip())
        capitals = None if heading else _CAPITALS_RE.match(text, start)
        if capitals is None:
            return None
        initials = capitals.group("name")
        if initials in _AGREEMENTS or (initials == "UK" and capitals.group("more")):
            # "art. 7 CCNL Commercio"; "Article 6 UK GDPR" is not the Union's regulation.
            return _Said("other", capitals.end(), name=capitals.group().strip())
        if initials in _NOT_CAPITALS or _ROMAN_RE.fullmatch(initials):
            return None
        if _COMPANY_RE.match(text, capitals.end("name")):
            return None
        return _Said("unsure", capitals.end("name"), name=initials)
    if lead and back:
        # "art. 18 della medesima riguarda ...": the words point back and name nothing.
        word = _LETTERS_RE.match(text, position)
        lowered = word.group().lower() if word else ""
        if not lowered or lowered in _CARRY_ON or _VERB_ENDING_RE.fullmatch(lowered):
            return _Said("pronoun", position, back=True)
    name, end = doc.name_after(position)
    if not name:
        return _Said("pronoun", position, back=True) if lead and back else None
    k = bisect_left(doc.starts, position)
    if k < len(doc.starts) and _APPOSITION_RE.fullmatch(text, position, doc.starts[k]):
        return _Said("mention", doc.ends[k], k=k)
    short = doc.shortened.get(name.lower(), -1)
    if short >= 0:
        # "del Codice delle assicurazioni", where the document named "il Codice delle
        # assicurazioni private (d.lgs. 209/2005)".
        return _Said("mention", end, k=short)
    return _Said("other", end, name=name)


def _headings(doc: _Doc, refs: list[Reference]) -> set[int]:
    """Which of ``refs`` (their positions) are headings of the document's own articles.

    A line that starts with an article followed by a title ("Art. 5 - Durata") is one,
    when the document has articles of its own: it calls itself a contract, an agreement
    or terms, a line opens its article 1 ("Art. 1 - Oggetto"), or a title begins as only
    titles do ("Art. 4 Dei soci"). Without that, "Art. 15 - Diritto di accesso" in a
    privacy notice is the GDPR's. An act written at the number wins ("Art. 33 GDPR -
    Notifica"). A title that names an act ("Art. 13 - Riservatezza e
    Codice Privacy") is a heading when its number goes on from the heading before it, or
    leads to the one after it: "Art. 15 - Diritto di accesso (GDPR)" after the document's
    article 7 is an article of the GDPR.
    """
    text = doc.text
    candidates: list[tuple[int, int, bool]] = []  # (position in refs, number, names an act)
    worded = False
    for i, ref in enumerate(refs):
        provision = ref.provisions[0]
        if len(ref.provisions) != 1 or provision.paragraphs or not provision.key.startswith("art:"):
            continue
        line_start, line_end = doc.lines.bounds(ref.start)
        if ref.start - line_start > _HEADING_INDENT:
            continue
        if not _HEADING_BEFORE_RE.fullmatch(text, line_start, ref.start):
            continue
        if not _HEADING_AFTER_RE.match(text, ref.end):
            continue
        gap = _GAP_RE.match(text, ref.end)
        if gap and doc.mention_at(gap.end()) >= 0:
            continue  # the act at the number: "Art. 33 GDPR - Notifica"
        digits = re.match(r"art:(\d+)", provision.key)
        if digits is None:
            continue
        # A title names an act when the article would take it: an act on the line, in the
        # same sentence, with no other article before it.
        k = bisect_left(doc.starts, ref.end)
        named = (
            k < len(doc.starts)
            and doc.starts[k] < min(line_end, ref.end + _AFTER_WINDOW)
            and not _crosses_sentence(text[ref.end : doc.starts[k]])
            and not (i + 1 < len(refs) and refs[i + 1].start < doc.starts[k])
        )
        candidates.append((i, int(digits.group(1)), named))
        # "Art. 4 Dei soci": only the title of an article begins "del" with a capital.
        of = _OF_RE.match(text, ref.end)
        worded = worded or bool(of and _titled(of) and not named)
    if not candidates:
        return set()
    first = any(number == 1 and not named for _, number, named in candidates)
    if not (doc.contract or first or worded):
        return set()
    # For each title, the number of the next one that names no act (found walking back
    # once: looking it up at each title made a long run of them take the square of its
    # length).
    after: list[int | None] = [None] * len(candidates)
    upcoming: int | None = None
    for position in range(len(candidates) - 1, -1, -1):
        after[position] = upcoming
        if not candidates[position][2]:
            upcoming = candidates[position][1]
    own: set[int] = set()
    previous: int | None = None
    for position, (i, number, named) in enumerate(candidates):
        if named:
            following = after[position]
            goes_on = number == (previous + 1 if previous is not None else 1)
            leads = following is not None and number == following - 1
            if not goes_on and not (leads and (previous is None or number > previous)):
                continue
        own.add(i)
        previous = number
    return own


def _approved(doc: _Doc, refs: list[Reference]) -> set[int]:
    """Which of ``refs`` (their positions) are clauses that a party approves one by one.

    "Il Cliente dichiara di approvare specificamente, ai sensi degli artt. 1341 e 1342
    c.c., le clausole di cui agli artt. 4, 6 e 9": the articles of the sentence that has
    the words of approval, when it cites article 1341 or 1342 of the civil code or when
    the articles are what is approved ("approva specificamente gli artt. 5 e 7"), and the
    items of a list that such words open. The words alone are not enough: "accetta
    espressamente il trattamento dei dati di cui all'art. 9" approves no clause.
    """
    text, plain = doc.text, doc.plain
    by_line: dict[int, list[int]] = {}
    for i, ref in enumerate(refs):
        by_line.setdefault(doc.lines.index(ref.start), []).append(i)
    opens: dict[int, bool] = {}  # line -> it opens a list of clauses approved one by one

    def opening(line: int) -> bool:
        if line not in opens:
            start, end = doc.line_span(line)
            words = list(_APPROVAL_RE.finditer(plain, start, end))
            opens[line] = bool(words) and bool(
                _CLAUSES_1341_RE.search(plain, start, end)
                or _APPROVAL_OBJECT_RE.fullmatch(text, words[-1].end(), end)
            )
        return opens[line]

    found: set[int] = set()
    for line, members in by_line.items():
        intro = doc.intro(line)
        if intro >= 0 and opening(intro):
            found.update(members)
            continue
        start, end = doc.line_span(line)
        said = list(_APPROVAL_RE.finditer(plain, start, end))
        if not said:
            continue
        # The sentences of the line, each looked at once however many words of approval
        # and articles it has.
        breaks = list(_SENTENCE_END_RE.finditer(text, start, end))
        begins = [start, *(b.end() for b in breaks)]
        finishes = [*(b.start() for b in breaks), end]
        positions = [refs[i].start for i in members]
        cites: dict[int, bool] = {}  # sentence -> it cites article 1341 or 1342
        for words in said:
            s = bisect_right(begins, words.start()) - 1
            if s not in cites:
                cites[s] = bool(_CLAUSES_1341_RE.search(plain, begins[s], finishes[s]))
                if cites[s]:
                    # The sentence as far as it speaks of the clauses approved: not past
                    # "ma resta ferma la nullità di protezione dell'art. 36".
                    turn = _TURN_RE.search(text, words.end(), finishes[s])
                    inside = slice(
                        bisect_left(positions, begins[s]),
                        bisect_left(positions, turn.start() if turn else finishes[s]),
                    )
                    # Not an article cited as a law is: "fermo restando che il foro del
                    # consumatore è inderogabile ai sensi dell'art. 66-bis".
                    found.update(
                        i
                        for i in members[inside]
                        if not _GROUND_BEFORE_RE.search(
                            text, max(begins[s], refs[i].start - 40), refs[i].start
                        )
                    )
            if cites[s]:
                continue
            # The articles as what is approved, and those joined to them.
            k = bisect_left(positions, words.end())
            previous: int | None = None
            while k < len(members) and positions[k] < finishes[s]:
                i = members[k]
                if previous is None:
                    joined = _APPROVAL_OBJECT_RE.fullmatch(text, words.end(), refs[i].start)
                else:
                    joined = _COORDINATION_RE.fullmatch(text, refs[previous].end, refs[i].start)
                if not joined:
                    break
                found.add(i)
                previous = i
                k += 1
    return found


_LONGEST_RAW = 600


def _link_acts(
    text: str,
    as_read: str,
    refs: list[Reference],
    mentions: list[_Mention],
    lines: _Lines | None = None,
) -> set[int]:
    """Give each reference its act; the positions in ``refs`` of the document's own articles.

    ``as_read`` is ``text`` with one joint for every list (see ``_one_joint``).

    Two passes. The first, from the last reference to the first, reads what is written
    at each one: the words that make it an article of the document, the act right after or
    right before it, the name of an act the check does not know, a kind of act ("del
    Regolamento"); and lets an article share what is written after the next one ("l'art.
    13 e l'art. 14 del GDPR"). The second, in the document's order, deduces what is not
    written: from the article already cited ("il medesimo art. 6"), from the act named
    earlier on the line, from the document's own headings, from the line that opens a
    list, from the only act the document names.

    ``mentions`` are in the document's order and do not overlap, so their ends are in
    order too: the acts next to a reference are found by bisection, and the act named
    earlier on its line through indexes built once (the last mention up to each point that
    is not an amending act, and the last one an amending act can stop at). The work grows
    with the references and the mentions, not with their product.
    """
    lines = lines or _Lines(text)
    doc = _Doc(text, mentions, lines, [(ref.start, ref.end) for ref in refs])
    first, amended, stands_for = doc.first, doc.amended, doc.stands_for
    # The acts that the title of another names ("che abroga la direttiva 95/46/CE") are not
    # what an article near them is of, when the article does not say so.
    in_titles, passed_over = doc.in_titles, doc.passed_over
    outside = [m for m in mentions if m not in doc.aside]
    # Acts the words before them say amend another ("as amended by Regulation (EU)
    # 2026/1744"); with the words after them ("amending") and AMENDS, all acts that amend.
    worded = {
        m for m in mentions if _AMENDING_BEFORE_RE.search(text, max(0, m.start - 120), m.start)
    }
    # The laws that convert a decree-law ("convertito dalla L. 27/2020"): the articles after
    # them are the decree-law's, as after an amending act.
    converting = {
        m for m in mentions if _CONVERTING_BEFORE_RE.search(text, max(0, m.start - 120), m.start)
    }
    worded |= converting
    amending = worded | {
        m for m in mentions if m.act.key in AMENDS or _AMENDING_AFTER_RE.match(text, m.end)
    }
    listed = _listed(
        text,
        outside,
        stands_for,
        [(thing.start, thing.end, thing.name or "il documento") for thing in doc.names],
    )
    # An article with no act near it belongs to the only act the document names:
    # one act that the check reads, and no other (with two, nothing is guessed).
    # An act that amends others stands for the act it amends.
    named = {stands_for[m.act.key] for m in outside if not m.act.not_read}
    only_act: Act | None = None
    only_by: Act | None = None  # the amending act that only_act stands in for
    if len(named) == 1:
        key = next(iter(named))
        only_act = first.get(key)
        if only_act is None:
            only_by = next(m.act for m in mentions if stands_for[m.act.key] == key)
            only_act = amended(only_by)
    # A reference written as only EU acts are ("art. 6, par. 1", "considerando 47") is not
    # an Italian act's: it goes to the only EU act the document names.
    # "Il D.Lgs. 138/2024, di recepimento della direttiva (UE) 2022/2555": the directive.
    named_eu = {key for key in named if not key.startswith("IT:")} or {
        stands_for[m.act.key] for m in doc.aside if m.act.eu and not m.act.not_read
    }
    only_eu: Act | None = None
    if len(named_eu) == 1:
        key = next(iter(named_eu))
        only_eu = first.get(key) or eu_act(key)
    starts, ends = doc.starts, doc.ends
    # Walking back from a reference, amending acts are passed over; the walk stops
    # at the first other act, unless an amending act was passed: then it stops
    # only at an act of a list or at one of the acts that one amends.
    plain = _last_before([m not in amending and m not in passed_over for m in mentions])
    stops = {
        key: _last_before(
            [m not in amending and (m in listed or m.act.key in targets) for m in mentions]
        )
        for key, targets in AMENDS.items()
    }
    last_outside = _last_before([m not in passed_over for m in mentions])
    # The last act that an article of another sentence can be of: not one of before 1999
    # ("Il GDPR vale dal 2018. Prima c'era la direttiva 95/46/CE. L'art. 33 [...]").
    recent = _last_before(
        [
            m not in amending and m not in passed_over and not _of_before_1999(m.act)
            for m in mentions
        ]
    )
    count = len(refs)
    headings = _headings(doc, refs)
    approved = _approved(doc, refs)
    own_keys = {refs[i].provisions[0].key for i in headings}
    numbers = [int(key[4:].rstrip("abcdefghijklmnopqrstuvwxyz")) for key in own_keys]
    limit = max(numbers) if numbers else 99  # the highest article a clause can be

    # What is asked of every reference more than once, worked out once: its line, where
    # the line starts, its article numbers (none when it has a recital or an annex), and
    # whether it is written as only acts of the Union are ("art. 6, par. 1", "considerando
    # 47").
    line_of = [lines.index(ref.start) for ref in refs]
    begins = [lines.bounds(ref.start)[0] for ref in refs]
    numbers_of = [_article_numbers(ref) for ref in refs]
    union_only = [
        ref.provisions[0].key.startswith("recital:")
        or bool(_PARAGRAPH_WORD_RE.search(text, ref.start, ref.end))
        for ref in refs
    ]
    has_own = len(own_keys) > 1 and not doc.notice

    def follows(first: int, second: int, forward: bool) -> int:
        """How far the articles of ``second`` are after those of ``first`` (before, if not
        ``forward``); 0 when they are not on that side."""
        one, two = numbers_of[first], numbers_of[second]
        if not one or not two:
            return 0
        return max(0, min(two) - max(one) if forward else min(one) - max(two))

    def goes_on(opening: int, item: int) -> bool:
        """Whether an item of a list cites articles from those of the line that opens it on."""
        one, two = numbers_of[opening], numbers_of[item]
        if not one or not two:
            return not one  # the line names an annex or a recital: nothing to compare
        return min(one) <= min(two) and max(two) <= max(one) + 30

    def eligible(ref: Reference) -> bool:
        """Whether ``ref`` may be one of the document's own articles: it has them, with headings."""
        return has_own and all(p.key in own_keys and not p.paragraphs for p in ref.provisions)

    # What each reference turned out to be: "act", "other" (an act the check does not
    # know), "own" (the document's, by its words), "heading" (the document's, by its
    # place), "none" (nothing can be said), or "" while still to deduce.
    state = [""] * count
    # The references a bare «Codice» leaves without act where the rule of the introduced
    # code stands back ("stopped", see ``_Doc.meant``), with the ones that share its doubt.
    stopped: set[int] = set()
    # The references written at an act that does not take the articles near it: the article
    # after "(prima: direttiva 97/7/CE, art. 6)" is not of that act either.
    at_passed: set[int] = set()
    raw_end = [ref.end for ref in refs]
    by_of: list[Act | None] = [None] * count
    converted = [False] * count  # by_of is the law that converts the decree-law
    relative = [0] * count  # "il successivo art. 5": 1; "il precedente art. 3": -1
    possessive = [False] * count  # "al suo art. 1"
    said_after = [False] * count  # "art. 5 del presente Contratto": the words come after it
    said_of: dict[int, _Said | None] = {}  # what the words after each reference say
    in_note: dict[int, int] = {}  # the act in the brackets after a reference, when not its act

    def set_raw(i: int, start: int, end: int) -> None:
        raw_end[i] = max(end, refs[i].end)
        if end - start > _LONGEST_RAW:
            # Each article of a long list is shown with the list up to its act: written in
            # full, a list of thousands would take the square of its length.
            shown = f"{text[start : start + 200]} [...] {text[end - 100 : end]}"
            refs[i].raw = _SPACES_RE.sub(" ", shown).strip()
            return
        # "Condizioni generali di vendita (art. 8": the bracket that holds the article.
        if text[end : end + 1] == ")" and text.count("(", start, end) > text.count(")", start, end):
            end += 1
            raw_end[i] = max(end, refs[i].end)
        refs[i].raw = _SPACES_RE.sub(" ", text[start:end]).strip()

    def parts_after(i: int, end: int) -> int:
        """Read the paragraph, the letters and the points written after the act of reference
        ``i``, which ends at ``end``; where they end."""
        limit_of_parts = refs[i + 1].start if i + 1 < count else len(text)
        return _with_parts_after_the_act(as_read, refs[i], end, limit_of_parts)

    def says(i: int) -> _Said | None:
        """What the words right after reference ``i`` say of its act (read once)."""
        if i not in said_of:
            opens = refs[i].start - begins[i] <= _HEADING_INDENT and bool(
                _HEADING_BEFORE_RE.fullmatch(text, begins[i], refs[i].start)
            )
            said = _said_after(doc, refs[i], opens)
            if said and said.what == "mention":
                first = right_before(i)
                if first is not None and in_a_note(i, first, mentions[said.k]):
                    in_note[i], said = said.k, None
            said_of[i] = said
        return said_of[i]

    def in_a_note(i: int, first: _Mention, inside: _Mention) -> bool:
        """``_is_a_note`` for reference ``i``. An act in the brackets after the article before is
        not right before this one: "art. 33 [NIS2], art. 19 [DORA]"."""
        if (
            i > 0
            and refs[i - 1].start >= begins[i]
            and _in_a_bracket(text, refs[i - 1].end, first.start)
            and _A_BRACKET_ENDS_RE.search(text, first.end, refs[i].start)
        ):
            return False
        return _is_a_note(text, first, refs[i], inside)

    def right_before(i: int) -> _Mention | None:
        """The act right before reference ``i``, on the same line: "GDPR, art. 13", also when
        it is the last of acts named side by side ("del Regolamento (UE) 2016/679 e del d.lgs.
        196/2003, art. 2-ter"). Not the act of the article before ("Article 1229 of the Civil
        Code, Article 3"), nor the one written after it as "(NIS2)". With "[NIS2]" or "(cfr.
        NIS2)" it is, and ``in_a_note`` says what follows."""
        start = refs[i].start
        k = bisect_right(ends, start) - 1
        while k >= 0 and ends[k] >= max(begins[i], start - _BEFORE_WINDOW):
            if _BEFORE_GAP_RE.fullmatch(text, ends[k], start):
                if i > 0 and refs[i - 1].start >= begins[i]:
                    said = says(i - 1)
                    if said and said.what == "mention" and said.k == k:
                        return None
                    if in_note.get(i - 1) == k and _A_BRACKET_ENDS_RE.search(text, ends[k], start):
                        return None
                return mentions[k]
            k -= 1
        return None

    def kind_said(i: int, said: _Said, after: bool = True) -> None:
        """Reference ``i`` is written with a bare kind of act: "art. 13 del Regolamento",
        "lo Statuto, all'art. 21" (``after`` says the kind comes after the article)."""
        ref = refs[i]
        # What the document's headings say of the numbers of the reference.
        if len(own_keys) < 2:
            articles = "none"
        elif eligible(ref):
            articles = "has"
        else:
            articles = "cannot" if numbers_of[i] and min(numbers_of[i]) > limit else "unknown"
        what, meant, name = doc.meant(
            said, ref.start, begins[i], eu=said.eu or union_only[i], articles=articles
        )
        if what in ("act", "introduced"):
            ref.act, ref.act_inferred = meant, True
            ref.inferred_by = "introduced" if what == "introduced" else "kind"
            what = "act"
        elif what == "other":
            ref.other = name
        elif what == "none":
            ref.maybe_other = name
        elif what == "self":
            # The document calls itself so, and names an act it may mean as well.
            ref.maybe_own, what = True, "none"
        elif what == "maybe":
            # "art. 7 dello Statuto": of the statute the document names, or the company's.
            ref.maybe_act, ref.maybe_other, what = meant, name, "none"
        elif what == "stopped":
            stopped.add(i)
            what = "none"
        said_after[i] = after and what == "own"
        state[i] = what

    # ── What is written at each reference ──
    for i in range(count):
        says(i)  # in this order: each one asks what the words after the one before it say
    for i in range(count - 1, -1, -1):
        ref = refs[i]
        set_raw(i, ref.start, ref.end)
        if i in headings:
            state[i] = "heading"
            continue
        line_start = begins[i]
        annex = ref.provisions[0].key.startswith("annex:")
        arabic = annex and ref.provisions[0].key[6:].isdigit()
        tail = _TAIL_RE.match(text, ref.end)
        tail_end = tail.end() if tail else ref.end
        # "art. 12 del presente Contratto", "art. 5 del Codice Etico" in the code itself,
        # also past the title of the article in brackets: "artt. 4 (Durata) e 11 (Foro)
        # del contratto".
        aside = _ASIDE_RE.match(text, ref.end)
        if aside and doc.names_an_act(aside.start(), aside.end()):
            aside = None
        phrase = _OWN_AFTER_RE.match(text, ref.end) or (
            _OWN_AFTER_RE.match(text, aside.end()) if aside else None
        )
        if phrase is None and annex:
            phrase = _OWN_ANNEX_AFTER_RE.match(text, ref.end)
        own_end = phrase.end() if phrase else -1
        if own_end < 0:
            for at in (tail_end, aside.end()) if aside else (tail_end,):
                of = _OF_RE.match(text, at) or (annex and _TO_RE.match(text, at)) or None
                if of and doc.mention_at(of.end()) < 0:
                    own_end = doc.own_name_at(of.end())
                if own_end >= 0:
                    break
        if own_end >= 0:
            set_raw(i, ref.start, own_end)
            state[i] = "own"
            said_after[i] = True
            continue
        said = says(i)
        if said and said.what == "other":
            ref.other = said.name
            set_raw(i, ref.start, said.end)
            state[i] = "other"
            continue
        if said and said.what == "kind":
            # A document without headings gives no article to look for: "del Codice" in a
            # code of ethics that names the civil code once stays the code of ethics.
            set_raw(i, ref.start, said.end)
            kind_said(i, said)
            if state[i] == "act":
                set_raw(i, ref.start, parts_after(i, said.end))
            continue
        if said and said.what == "pronoun":
            # "art. 5 dello stesso", "Article 28 thereof": what is named last before the
            # article on its line, an act or something the check does not know. With
            # nothing there, the words point at something else.
            k = bisect_right(ends, ref.start) - 1
            k = last_outside[k] if k >= 0 else k
            j = bisect_right(doc.name_ends, ref.start) - 1
            thing = doc.names[j] if j >= 0 and doc.name_ends[j] >= line_start else None
            if thing is not None and (k < 0 or ends[k] < thing.end):
                if not thing.own:
                    ref.other = thing.name
                state[i] = "own" if thing.own else "other"
            elif k >= 0 and ends[k] >= line_start:
                pointed = mentions[k].act
                ref.act, ref.act_inferred = amended(pointed) or pointed, True
                ref.inferred_by = "kind"
                state[i] = "act"
                end = parts_after(i, said.end)
                if end > said.end:
                    set_raw(i, ref.start, end)
            else:
                state[i] = "none"
            continue
        if said and said.what == "unsure":
            ref.maybe_other = said.name
            state[i] = "none"
            continue
        # "il Regolamento aziendale, il cui art. 12": the article of what stands before.
        whose = _WHOSE_RE.search(text, max(line_start, ref.start - 12), ref.start)
        if whose:
            k = bisect_right(ends, whose.start()) - 1
            if (
                k >= 0
                and ends[k] >= line_start
                and _BEFORE_GAP_RE.fullmatch(text, ends[k], whose.start())
            ):
                ref.act = mentions[k].act
                set_raw(i, mentions[k].start, ref.end)
                state[i] = "act"
                continue
            # What the document names there, as far as its name goes ("il Contratto di
            # servizio con il Comune, il cui art. 9"), or the words with a capital.
            named_thing = doc.named_before(whose.start(), line_start)
            if named_thing is not None:
                set_raw(i, named_thing.start, ref.end)
                if not named_thing.own:
                    ref.other = named_thing.name
                state[i] = "own" if named_thing.own else "other"
                continue
            name, name_start = _name_before(text, line_start, whose.start())
            if name:
                ref.other = name
                set_raw(i, name_start, ref.end)
            state[i] = "other" if name else "none"
            continue
        # The act right after the reference, in the same sentence; an article in between
        # takes it first ("gli artt. 2 e 6, nonché la deroga all'art. 1957 c.c.").
        after: _Mention | None = None
        written = False  # the act is written at the reference, not just near it
        after_end = -1  # where the words that name the act after the reference end
        if said and said.what == "mention":
            after, written, after_end = mentions[said.k], True, said.end
        elif not arabic:
            k = bisect_left(starts, ref.end)
            while k < len(mentions) and starts[k] <= ref.end + _AFTER_WINDOW:
                # With the first letter of the act: "GDPR, art. 13. AI Act, art. 50".
                if _NEW_ROW_RE.match(text, ref.end, starts[k]):
                    break
                if mentions[k] not in in_titles and not _crosses_sentence(
                    as_read[ref.end : starts[k] + 1]
                ):
                    after = mentions[k]
                    break
                k += 1
            if after and i + 1 < count and refs[i + 1].start < after.start:
                after = None
            gap = _GAP_RE.match(text, tail_end)
            written = after is not None and after.start == (gap.end() if gap else tail_end)
        before: _Mention | None = None
        if not written and not arabic:
            before = right_before(i)
            # "Regulation (EU) 2016/679, repealing Directive 95/46/EC, Article 33(1)": of the
            # regulation (see ``_named_by_titles``). "Il D.Lgs. 138/2024, di recepimento della
            # direttiva (UE) 2022/2555, art. 21, par. 2" is written as the directive's.
            if before in in_titles:
                if in_titles[before].act.eu or not union_only[i]:
                    before = None
            # "Il GDPR ha sostituito la direttiva 95/46/CE: l'art. 33 [...]", "Il codice civile ha
            # recepito la direttiva 86/653/CEE all'art. 1751": at such an act only an article
            # that a comma or a bracket ties to it (see ``_with_another``).
            elif before in passed_over and _NOT_TIED_RE.search(text, before.end, ref.start):
                before = None
        # "Article 50(2), as amended by Regulation (EU) 2026/1744": the words say that
        # act amends the one the article belongs to.
        by_mention = next((m for m in (after, before) if m in worded), None)
        by = by_mention.act if by_mention else None
        converted[i] = by_mention in converting
        if (
            before in worded
            and after is not None
            and after not in worded
            and ref.start - before.end < after.start - ref.end
        ):
            # "il D.L. n. 18/2020, conv. in l. n. 27/2020, art. 83 e la Dir. 2013/34/UE":
            # the article right after the law that converts or amends is the act's that it
            # converts or amends, not the one named further on.
            after = None
        after = None if after in worded else after
        before = None if before in worded else before
        words_before = text[max(line_start, ref.start - 40) : ref.start]
        possessive[i] = bool(_POSSESSIVE_BEFORE_RE.search(words_before))
        # "Codice privacy, art. 2-ter, e la Direttiva ...": the closer act wins. "Il GDPR
        # nel suo art. 5 e il Codice privacy": the article is of the act just named.
        if (
            after
            and before
            and (
                possessive[i]
                or ref.start - before.end < after.start - ref.end
                or in_a_note(i, before, after)
            )
        ):
            after = None
        by_of[i] = by
        if not written and not before:
            # "Condizioni generali di vendita (art. 8)": the article of what the check
            # does not know and is named right before it. Not an annex: "il Capitolato
            # tecnico (Allegato 1)" is the document's annex 1, which is that text.
            # A reference with commi or paragraphs is written as laws are: "previsto dal
            # Modello (art. 6, comma 1, lett. b)" is the decree's. An article the document
            # cannot have is not its own: "Risoluzione del Contratto (art. 1456)".
            articles = numbers_of[i]
            plain_article = not any(p.paragraphs for p in ref.provisions)
            thing = doc.named_before(ref.start, line_start) if plain_article and not annex else None
            if thing is not None and thing.own and not (articles and max(articles) <= limit):
                thing = None
            if thing is not None:
                set_raw(i, thing.start, ref.end)
                if not thing.own:
                    ref.other = thing.name
                state[i] = "own" if thing.own else "other"
                continue
            # "Lo Statuto, all'art. 21": a bare kind of act right before the article.
            kind_before = (
                _KIND_BEFORE_RE.search(text, max(line_start, ref.start - _BEFORE_WINDOW), ref.start)
                if plain_article and not annex
                else None
            )
            if kind_before and not _within(kind_before.start(), doc.spans):
                noun = kind_before.group("noun")
                sort = _KINDS[re.sub(r"[\s-]+", " ", noun.lower())]
                set_raw(i, kind_before.start(), ref.end)
                kind_said(i, _Said("kind", ref.end, name=noun, kind=sort), after=False)
                continue
            # Words that make it an article of the document, whatever act is named near
            # it: "il presente art. 6", "art. 5.3", an annex with its own number
            # ("Allegato 2"), a clause approved one by one.
            dotted = _DOTTED_NUMBER_RE.match(text, ref.end) if not annex else None
            if (
                _OWN_BEFORE_RE.search(words_before)
                or dotted
                or arabic
                or (i in approved and plain_article and articles and max(articles) <= limit)
            ):
                if dotted:
                    set_raw(i, ref.start, dotted.end())
                state[i] = "own"
                continue
            next_word = _NEXT_BEFORE_RE.search(words_before)
            if next_word and not (
                # "the following Articles 15 to 22": a list that follows, not the next article.
                next_word.group("forward")
                and next_word.group("forward").lower() == "following"
                and _PLURAL_ARTICLES_RE.match(text, ref.start)
            ):
                relative[i] = 1 if next_word.group("forward") else -1
                continue
        if (after or before) in passed_over:
            at_passed.add(i)
        if after and not written and eligible(ref) and not possessive[i]:
            # "quanto previsto all'art. 5, il Fornitore tratta i dati secondo il GDPR": the
            # act is in the sentence, not at the article, and the document has an article 5.
            ref.maybe_own = True
            state[i] = "none"
        elif after:
            ref.act = after.act
            set_raw(i, ref.start, parts_after(i, after_end if after_end >= 0 else after.end))
            state[i] = "act"
        elif before:
            ref.act = before.act
            shown = before.start
            if text.count(")", before.end, ref.start) > text.count("(", before.end, ref.start):
                # "Codice dell'amministrazione digitale (CAD), art. 20": from the name
                # the initials stand for, or from the bracket they are in.
                bracket = text.rfind("(", line_start, before.start)
                k = bisect_left(starts, before.start)
                in_full = k > 0 and bracket >= 0 and not text[ends[k - 1] : bracket].strip()
                shown = starts[k - 1] if in_full else bracket if bracket >= 0 else shown
            set_raw(i, shown, ref.end)
            state[i] = "act"
        elif (
            by is None
            and i + 1 < count
            and line_of[i + 1] == line_of[i]
            and _COORDINATION_RE.fullmatch(text, tail_end, refs[i + 1].start)
        ):
            # "l'art. 13 e l'art. 14 del GDPR": the article shares what is written after
            # the next one. Of an act the check does not know it only takes the doubt, and
            # so where the rule of the introduced code stands back ("Per le infrazioni
            # previste dal Codice della strada, l'art. 13 e l'art. 14 del Codice").
            following = refs[i + 1]
            if i + 1 in stopped:
                stopped.add(i)
                state[i] = "none"
            elif state[i + 1] not in ("act", "other", "own"):
                by_of[i], converted[i] = by_of[i + 1], converted[i + 1]
            elif state[i + 1] == "act" and following.act is not None:
                if union_only[i] and not following.act.eu:
                    continue
                ref.act, ref.act_inferred = following.act, following.act_inferred
                ref.inferred_by = following.inferred_by
                set_raw(i, ref.start, raw_end[i + 1])
                by_of[i], converted[i] = by_of[i + 1], converted[i + 1]
                state[i] = "act"
            elif state[i + 1] == "other":
                ref.maybe_other = following.other
                state[i] = "none"
            elif said_after[i + 1]:
                state[i] = "own"  # "l'art. 3 e l'art. 5 del presente Contratto"
        elif (
            by is None
            and i + 1 < count
            and state[i + 1] == "act"
            and not refs[i + 1].act_inferred
            and refs[i + 1].start <= ref.end + _AFTER_WINDOW
            and {p.key for p in ref.provisions} == {p.key for p in refs[i + 1].provisions}
            and _SAME_TWICE_GAP_RE.fullmatch(text, tail_end, refs[i + 1].start)
        ):
            # "Article 6(1)(b) and, for service improvement, Article 6(1)(f) of the GDPR":
            # the same article twice in a sentence, with its act after the second.
            ref.act, ref.act_inferred, ref.inferred_by = refs[i + 1].act, True, "same"
            state[i] = "act"

    # ── What is deduced, in the document's order ──
    worded_own = {i for i in range(count) if state[i] == "own"}
    said_on: dict[int, int] = {}  # line -> the last reference on it that says whose it is
    last_cited: dict[str, int] = {}  # provision -> the last reference that cites it
    cited: dict[str, set[str]] = {}  # provision -> what it was cited with, in so many words
    has_articles = bool(own_keys) or doc.contract  # the document has articles of its own

    def cited_with(ref: Reference) -> str:
        """What the provisions of ``ref`` were cited with before: the key of an act, "own",
        "?name" for something the check does not know, "?" for more than one, or ""."""
        seen = [cited.get(p.key, set()) for p in ref.provisions]
        if not all(seen):
            return ""
        common = set.union(*seen)
        return next(iter(common)) if len(common) == 1 else "?"

    for i, ref in enumerate(refs):
        line, line_start = line_of[i], begins[i]
        if ref.maybe_act is not None and cited_with(ref) == ref.maybe_act.key:
            # "l'art. 7 della legge 300/1970 (Statuto dei lavoratori) [...] a norma
            # dell'art. 7 dello Statuto": the article already cited with that statute.
            ref.act, ref.act_inferred, ref.inferred_by = ref.maybe_act, True, "kind"
            ref.maybe_act, ref.maybe_other = None, ""
            state[i] = "act"
        if not state[i]:
            by, conversion = by_of[i], converted[i]
            previous = said_on.get(line)  # the reference before this one on the line
            words_before = text[max(line_start, ref.start - 40) : ref.start]
            decided = False
            if (
                _SAME_BEFORE_RE.search(words_before)
                or _SAME_INSIDE_RE.search(text, ref.start, ref.end)
                or _SAME_AFTER_RE.match(text, ref.end)
            ):
                # "il medesimo art. 6", "ex art. 7 cit.": the article cited last with that
                # number.
                again = next(
                    (last_cited[p.key] for p in ref.provisions if p.key in last_cited), None
                )
                if again is not None:
                    source = refs[again]
                    if again in stopped:
                        # "dal Codice della strada si applica l'art. 13 del Codice, e il
                        # medesimo art. 13": the doubt of the article it repeats, not the act
                        # of an art. 13 cited before that one.
                        stopped.add(i)
                        state[i] = "none"
                    elif state[again] == "act":
                        ref.act, ref.act_inferred, ref.inferred_by = source.act, True, "same"
                        state[i] = "act"
                    elif state[again] == "other":
                        ref.other = source.other
                        state[i] = "other"
                    else:
                        state[i] = "own"
                    decided = True
            if not decided and relative[i]:
                # "il successivo art. 5": the article after the one just cited, on this line
                # or on the one before, and of the same act ("l'art. 13 del GDPR e il
                # successivo art. 14", "l'art. 1218 del codice civile e il precedente art.
                # 1176"). When the numbers do not go that way ("l'art. 1218 del codice
                # civile; resta salvo il successivo art. 11"), it is an article of the
                # document, if the document has articles.
                cited_last = i - 1 if i and line_of[i - 1] >= line - 1 else None
                apart = follows(cited_last, i, relative[i] > 0) if cited_last is not None else 0
                # Right after it on the same line ("l'art. 13 del GDPR e il successivo art.
                # 14", "l'art. 18 del d.lgs. 81/2008 e al successivo art. 26") nothing else
                # is meant. Further away, in the words and in the numbers, or on the line
                # before, a document that has an article with this number means that one:
                # "l'art. 24 dello statuto sociale [...] in coerenza con il precedente art.
                # 9".
                word = _NEXT_BEFORE_RE.search(text, max(line_start, ref.start - 40), ref.start)
                close = bool(
                    apart
                    and cited_last is not None
                    and line_of[cited_last] == line
                    and (
                        apart <= 5
                        or (
                            word is not None
                            and _COORDINATION_RE.fullmatch(text, raw_end[cited_last], word.start())
                        )
                    )
                )
                if not apart or (not close and eligible(ref)):
                    cited_last = None
                was = state[cited_last] if cited_last is not None else ""
                if cited_last is not None and was == "act":
                    ref.act, ref.act_inferred = refs[cited_last].act, True
                    ref.inferred_by = "line"
                    state[i] = "act"
                elif cited_last is not None and was == "other":
                    ref.maybe_other = refs[cited_last].other
                    state[i] = "none"
                elif was in ("own", "heading") or (not was and has_articles):
                    state[i] = "own"
                else:
                    # A document that shows no article of its own: the next article of
                    # the law it speaks of, or its own. Nobody can tell.
                    ref.maybe_own = not was
                    state[i] = "none"
                decided = True
            if not decided:
                earlier: _Mention | None = None
                side_by_side = False
                # The last mention that ends before the reference.
                last = bisect_right(ends, ref.start) - 1
                last = last_outside[last] if last >= 0 else last
                stop = plain[last] if last >= 0 else -1
                if by is None and last >= 0 and stop < last and ends[last] >= line_start:
                    by = mentions[last].act  # the amending act nearest the reference
                    conversion = mentions[last] in converting
                if stop >= 0 and by is not None and by.key in AMENDS:
                    m = mentions[stop]
                    if m not in listed and m.act.key not in AMENDS[by.key]:
                        stop = stops[by.key][stop]
                if (
                    stop >= 0
                    and _of_before_1999(mentions[stop].act)
                    and (
                        ref.start - ends[stop] > _SAME_SENTENCE
                        or _crosses_sentence(text[ends[stop] : ref.start + 1])
                    )
                ):
                    stop = recent[stop]
                if stop >= 0 and ends[stop] >= line_start:
                    if mentions[stop] in listed:
                        side_by_side = True
                    else:
                        earlier = mentions[stop]
                # What is named last before the reference on its line: an act, or another
                # reference that says whose it is.
                near = "" if previous is None or previous in at_passed else state[previous]
                at_article = False  # the act named last is written at the article before
                if previous is not None and stop >= 0 and ends[stop] >= line_start:
                    if refs[previous].start < ends[stop]:
                        near = ""  # the act comes after that reference
                        at_article = state[previous] == "act" and ends[stop] <= raw_end[previous]
                line_act: Act | None = None
                how = "line"
                if near == "act" and previous is not None:
                    # The act of another article: "ai sensi del GDPR, art. 22, e secondo il
                    # calendario dell'art. 113". Deduced as that one was, when it was
                    # deduced from the document, or from an act named in this very sentence
                    # ("Il GDPR chiede trasparenza: si vedano l'art. 13 e l'art. 14").
                    line_act, how = refs[previous].act, "after"
                    inherited = refs[previous].inferred_by
                    if inherited in ("only", "list") or (
                        inherited == "line"
                        and not _crosses_sentence(text[raw_end[previous] : ref.start])
                    ):
                        how = inherited
                elif not near and earlier:
                    line_act = earlier.act
                    if (
                        at_article
                        or ref.start - earlier.end > _SAME_SENTENCE
                        or _crosses_sentence(text[earlier.end : ref.start])
                    ):
                        # "non opera il divieto dell'art. 22 del GDPR, e gli obblighi seguono
                        # il calendario dell'art. 113": the act was written for that
                        # article. "Il GDPR chiede trasparenza. Il preavviso è regolato
                        # dall'art. 2118": the act was named in another sentence.
                        how = "after"
                if line_act is not None and union_only[i] and not line_act.eu:
                    line_act = None
                own_number = eligible(ref) and not possessive[i]
                before_it = cited_with(ref)
                if line_act is not None:
                    joined = refs[i + 1] if i + 1 < count and state[i + 1] == "act" else None
                    if own_number:
                        ref.maybe_own = True
                        state[i] = "none"
                    elif line_act.not_read and named:
                        # "... e art. 8 CEDU; si veda anche l'art. 45": the act of the line is
                        # one the check does not read, and the document names acts it reads.
                        ref.maybe_other = line_act.label
                        state[i] = "none"
                    elif (
                        joined is not None
                        and joined.act is not None
                        and not joined.act_inferred
                        and stands_for.get(joined.act.key) != stands_for.get(line_act.key)
                        and _LOOSELY_JOINED_RE.fullmatch(text, ref.end, joined.start)
                    ):
                        # "Il GDPR si applica. Il danno è risarcibile ex art. 2043 cc e art.
                        # 2050 c.c.": the act written at the article joined to this one may
                        # be its act too, and is not the one named before.
                        state[i] = "none"
                    elif (
                        conversion
                        and by is not None
                        and how == "line"
                        and all(p.key == "art:1" for p in ref.provisions)
                    ):
                        # "D.L. 18/2020, convertito dalla L. 27/2020, art. 1": the law has an
                        # article 1, the one that converts; the decree-law has one too.
                        ref.conversion = (line_act, by)
                        state[i] = "none"
                    else:
                        ref.act, ref.act_inferred, ref.inferred_by = line_act, True, how
                        state[i] = "act"
                elif near == "other" and previous is not None:
                    ref.maybe_other = refs[previous].other
                    state[i] = "none"
                elif near == "none" and previous is not None:
                    # "dal Codice della strada si applica l'art. 2-ter del Codice, e anche
                    # l'art. 2-sexies": the doubt of the article before (see ``stopped``),
                    # and the document's own article with that number, if it has one.
                    ref.maybe_own = own_number
                    stopped.add(i)
                    state[i] = "none"
                elif by and amended(by):
                    ref.act, ref.act_inferred, ref.inferred_by = amended(by), True, "amending"
                    state[i] = "act"
                elif side_by_side and not near:
                    ref.maybe_own = own_number
                    state[i] = "none"
                elif own_number:
                    # With the words of a law next to it ("«in modo lecito, corretto e
                    # trasparente» (art. 5)") it may well be the law's: the quote would go
                    # unchecked without a word.
                    if before_it in ("", "own") and not ref.quotes:
                        state[i] = "own"
                    else:
                        ref.maybe_own = True
                        state[i] = "none"
                elif before_it == "own":
                    ref.maybe_own = True
                    state[i] = "none"
                elif before_it.startswith("?"):
                    ref.maybe_other = before_it[1:]
                    state[i] = "none"
                else:
                    # The line that opens the list this line is an item of.
                    intro = doc.intro(line)
                    opened = said_on.get(intro) if intro >= 0 else None
                    opening: Act | None = None
                    # The acts the line that opens the list names: with two of them ("Nel
                    # rispetto dello Statuto dei lavoratori e in base al GDPR il datore
                    # può:") the items are of neither.
                    on_intro: list[_Mention] = []
                    if intro >= 0:
                        intro_start, intro_end = doc.line_span(intro)
                        on_intro = [
                            m
                            for m in mentions[
                                bisect_left(starts, intro_start) : bisect_right(ends, intro_end)
                            ]
                            if m not in passed_over
                        ]
                    acts_on_intro = len({stands_for[m.act.key] for m in on_intro})
                    if opened is not None and state[opened] == "act":
                        # "i diritti degli artt. 15 e seguenti del Regolamento ... puoi:" opens
                        # a list of those articles; "le penali ai sensi dell'art. 1218 del
                        # codice civile:" does not make "art. 3" an article of the code.
                        if acts_on_intro <= 1 and goes_on(opened, i):
                            opening = refs[opened].act
                    elif opened is None and acts_on_intro == 1:
                        if on_intro[-1] not in listed and on_intro[-1] not in amending:
                            opening = on_intro[-1].act
                    only = only_eu if union_only[i] else only_act
                    if opening is not None and union_only[i] and not opening.eu:
                        opening = None
                    if opening is not None:
                        ref.act, ref.act_inferred, ref.inferred_by = opening, True, "list"
                        state[i] = "act"
                    elif opened is not None and state[opened] == "other":
                        ref.maybe_other = refs[opened].other
                        state[i] = "none"
                    elif only and not (by and by.key == only.key):
                        ref.act, ref.act_inferred, ref.inferred_by = only, True, "only"
                        by = by or (only_by if only is only_act else None)
                        state[i] = "act"
                    else:
                        state[i] = "none"
            if ref.act_inferred:
                # The law that converts a decree-law does not amend it as an act does.
                ref.amended_by = None if conversion else by
        # What this reference tells the ones after it. An article of the document tells
        # nothing: "l'informativa è nell'Allegato 2 ed è resa ai sensi degli artt. 13 e 14".
        # One the rule of the introduced code left without act tells its doubt, to the
        # articles after it on its line and to the same article cited again.
        if state[i] in ("act", "other") or i in stopped:
            said_on[line] = i
        for provision in ref.provisions:
            if state[i] in ("act", "other", "own", "heading") or i in stopped:
                last_cited[provision.key] = i
            if (
                state[i] == "act"
                and ref.act is not None
                and ref.inferred_by in ("", "kind", "introduced")
            ):
                cited.setdefault(provision.key, set()).add(ref.act.key)
            elif state[i] == "other":
                cited.setdefault(provision.key, set()).add(f"?{ref.other}")
            elif i in worded_own:
                cited.setdefault(provision.key, set()).add("own")
    places = frozenset(starts)
    for i, ref in enumerate(refs):
        if state[i] == "act":
            next_start = refs[i + 1].start if i + 1 < count else len(text)
            act_end = raw_end[i]
            ref.unread = _parts_not_read(as_read, text, ref, begins[i], act_end, next_start, places)
    own = {i for i in range(count) if state[i] in ("own", "heading")}
    for i in own:
        refs[i].act, refs[i].act_inferred, refs[i].amended_by = None, False, None
        refs[i].inferred_by = refs[i].other = ""
    return own


# Between a quote and a reference, what puts them in two sentences: a semicolon, or a full
# stop and a capital. Not a full stop and the mark that opens the quote: "art. 2043 c.c.
# «Qualunque fatto doloso [...]»".
_NEW_SENTENCE_RE = re.compile(r";|[.!?][)\]]?\s+[A-ZÀ-Ý]")
# After a quote, the words that give the reference that follows as its source: "«...»,
# come chiede l'art. 5", "«...» (art. 1229 c.c.)", "«...», ai sensi dell'art. 13",
# '"..." as required by Article 5'.
_QUOTE_SOURCE_RE = re.compile(
    r"[^\S\n]*(?:,[^\S\n]*)?(?:\([^\S\n]*(?:(?:cfr\.|v\.|vedi|see|ex)[^\S\n]+)?"
    r"|(?:(?:così[^\S\n]+)?come[^\S\n]+[^\W\d_]+[^\S\n]+"
    r"|as[^\S\n]+(?:(?:[^\W\d_]+[^\S\n]+){1,2}(?:by|in|under)[^\S\n]+)?"
    r"|ai[^\S\n]+sensi[^\S\n]+|secondo[^\S\n]+|ex[^\S\n]+|a[^\S\n]+norma[^\S\n]+|di[^\S\n]+cui[^\S\n]+"
    r"|pursuant[^\S\n]+to[^\S\n]+|under[^\S\n]+)"
    r"(?:(?:de|a)(?:l|llo|lla|i|gli|lle)[^\S\n]+|(?:de|a)?ll['’][^\S\n]?|l['’][^\S\n]?"
    r"|the[^\S\n]+)?)",
    re.IGNORECASE,
)
# After a quote, the words that give the reference that follows as one more to see, not as
# the source: "«...» (v., altresì, artt. 113 e 114 del Codice)", "(cfr. anche art. 5)",
# '"..." (see also Article 12)'. "v." or "cfr." alone still give the source.
_SEE_ALSO_RE = re.compile(
    r"[^\S\n]*(?:,[^\S\n]*)?\([^\S\n]*(?:v\.|vedi|si[^\S\n]+veda|cfr\.|cf\.|see)[^\S\n]*,?"
    r"[^\S\n]*(?:anche|altresì|pure|also)[^\S\n]*(?:,[^\S\n]*)?"
    r"(?:l['’][^\S\n]?|gli[^\S\n]+|the[^\S\n]+)?",
    re.IGNORECASE,
)
# More than any distance in the window of a quote: a see-also after the quote comes after
# every reference before it.
_SEE_ALSO_DISTANCE = 1000
# Between a reference and the quote after it, a word that says the quote is its words:
# "l'art. 5 del GDPR dispone che i dati sono «...»".
_SAYS_RE = re.compile(
    r"\b(?:dispon(?:e|gono)|preved(?:e|ono)|stabilisc(?:e|ono)|recita(?:no)?|sancisc(?:e|ono)"
    r"|afferma(?:no)?|dic(?:e|ono)|impon(?:e|gono)|richied(?:e|ono)|chied(?:e|ono)|vuole"
    r"|aggiung(?:e|ono)|precisa(?:no)?|definisc(?:e|ono)|states?|provides?|requires?|says?"
    r"|reads?|defines?)\b",
    re.IGNORECASE,
)


# "L'art. 5 del GDPR dispone:", and the quote on the next line, or after an empty one.
_INTRODUCES_RE = re.compile(r":[^\S\n]*\n(?:[^\S\n]*\n)?[^\S\n]*(?:>[^\S\n]*)?$")
# The reference under its quote: "«...»", and on the next line "(art. 5 del GDPR)".
_SIGNS_RE = re.compile(
    r"[^\S\n]*[.,;]?[^\S\n]*\n(?:[^\S\n]*\n)?[^\S\n]*(?:>[^\S\n]*)?"
    r"(?:\(|[—–][^\S\n]*\(?|(?:fonte|source)[^\S\n]*:)[^\S\n]*"
    r"(?:(?:cfr\.|v\.|vedi|see|ex)[^\S\n]+)?(?:l['’][^\S\n]?)?",
    re.IGNORECASE,
)


# What a quote that is not of the law looks like, as the report says it. The title of a
# document is not compared with the words of the law it may resemble; the title of a part or
# of something the law speaks of too ("sezione", "registro") is.
OWN_TITLE = "sembra il titolo di un documento, e non è nel testo ufficiale"
OWN_PART = "sembra un titolo, e non è nel testo ufficiale"
OWN_WORDS = "sembrano parole del documento, e non sono nel testo ufficiale"
AUTHORITY_WORDS = "sembrano parole di un'autorità o di una sentenza, e non sono nel testo ufficiale"

# What a document has a title for, or takes words from: a procedure, a form, a clause.
_DOCUMENT_NOUN = (
    r"(?:procedur[ae]|polic(?:y|ies)|allegat[oi]|annesso|appendice|modul[oi]|modell[oi]|registr[oi]"
    r"|document[oi]|sched[ae]|piano|piani|manual[ei]|cors[oi]|cartell[ae]|file|camp[oi]|casell[ae]"
    r"|pulsant[ei]|voc[ei]|clausol[ae]|informativ[ae]|contratt[oi]|accord[oi]|progett[oi]|banner"
    r"|template|checklist|questionari[oi]|relazion[ei]|report|sezion[ei]|line[ae][^\S\n]+guida"
    r"|procedures?|annex(?:es)?|appendix|forms?|registers?|records?|documents?|guidelines?|plans?"
    r"|manuals?|handbooks?|courses?|folders?|fields?|box(?:es)?|buttons?|clauses?|notices?"
    r"|contracts?|agreements?|projects?|questionnaires?|sections?)"
)
# Those that are parts of a law too, or that a law asks for: "Allegato III, sezione «...»".
_LAW_HAS_THEM_RE = re.compile(
    r"(?:allegat|anness|appendi|annex|sezion|section|registr|register|record|contratt|contract"
    r"|accord|agreement|informativ|notice|clausol|clause|relazion|report|voc[ei])",
    re.IGNORECASE,
)
# What only a document has: a form, a box to tick.
_FORM_NOUN = (
    r"(?:modul[oi]|template|banner|casell[ae]|camp[oi]|pulsant[ei]|questionari[oi]|checklist"
    r"|e?-?mail|messaggi[o]?|forms?|fields?|box(?:es)?|buttons?|questionnaires?|messages?)"
)
# "La procedura «Registro ...»", "la policy interna, intitolata «...»", "the form titled "..."".
# After a colon only where the words say it is a title: "vale il registro: «...»" quotes.
_TITLED_RE = re.compile(
    rf"\b(?P<noun>{_DOCUMENT_NOUN})"
    r"(?:[^\S\n]+(?:intern[oaie]|aziendal[ei]|operativ[oaie]|n\.[^\S\n]*\d+))?"
    r"(?P<said>,?[^\S\n]+(?:intitolat[oaie]|denominat[oaie]|chiamat[oaie]|dal[^\S\n]+titolo|titled"
    r"|entitled|called|named|headed)[^\S\n]*:?)?[^\S\n]*$",
    re.IGNORECASE,
)
# How a sentence begins, and a title seldom does: "Il titolare ...", "In caso di ...".
_A_SENTENCE_RE = re.compile(
    r"(?:il|lo|la|i|gli|le|un|uno|una|se|qualora|quando|ove|ogni|ciascun\w*|nessun\w*|chiunque"
    r"|in[^\S\n]+caso|the|an?|if|when|where|each|any|every|whoever|in[^\S\n]+the[^\S\n]+case)\b"
    r"|(?:l|un|qualcun)['’]",
    re.IGNORECASE,
)
# A title by its own words. In Italian it begins with the name of the document ("Procedura per
# la gestione delle richieste degli interessati") and has no verb; in English every word but
# the small ones has a capital ("Incident Handling Policy for Cloud Services").
_ITALIAN_TITLE_RE = re.compile(
    r"(?:Procedur[ae]|Regolament[oi]\s+(?:intern[oi]|aziendal[ei]|d['’]uso)|Policy|Manual[ei]"
    r"|Modul[oi]|Modell[oi]|Linee\s+guida|Pian[oi]|Istruzion[ei]|Questionari[oi]|Mapp[ae]"
    r"|Elenc[oi]|Sched[ae]|Disciplinar[ei]|Protocoll[oi]|Checklist|Registr[oi]|Informativ[ae])"
    r"(?=\s+\S+\s+\S)"
)
_HAS_A_VERB_RE = re.compile(
    r"\b(?:è|sono|ha|hanno|non|dev[eo]no?|deve|può|possono|va|vanno|vien[ei]|vengono|si"
    r"|contien(?:e|ono)|preved(?:e|ono)|notific(?:a|ano)\s+(?:la|il|le|i)|tien(?:e|gono))\b",
    re.IGNORECASE,
)
_ENGLISH_DOCUMENT_RE = re.compile(
    r"\b(?:Policy|Policies|Procedures?|Plan|Schedule|Register|Notice|Form|Guidelines?|Manual"
    r"|Handbook|Checklist|Template|Questionnaire|Standard|Programme|Framework|Statement|Record)\b"
)
_ENGLISH_SMALL = frozenset("a an and at by for from in of on or per the to under with".split())


def _is_a_title(words: str) -> bool:
    """Whether a passage is the title of a document by its own words."""
    parts = words.split()
    if len(parts) < 3 or len(parts) > 14 or words[-1] in ".;:,":
        return False
    if _ITALIAN_TITLE_RE.match(words):
        return not _HAS_A_VERB_RE.search(words)
    plain = [p for p in parts if p.lower() not in _ENGLISH_SMALL and p[0].isalpha()]
    return bool(
        len(plain) >= 3
        and all(p[0].isupper() for p in plain)
        and _ENGLISH_DOCUMENT_RE.search(words)
    )


_SO_CALLED_RE = re.compile(
    r"\b(?:cosiddett[oaie]|c\.[^\S\n]?d\.|so-called)[^\S\n]*$", re.IGNORECASE
)
# After the quote, what it does with the article: "«...» attua l'art. 30", or who speaks of it.
_PUTS_INTO_PRACTICE_RE = re.compile(
    r"[^\S\n]*(?:,[^\S\n]*)?(?:(?:che|which|that)[^\S\n]+)?(?:(?:non|does[^\S\n]+not)[^\S\n]+)?"
    r"(?:attua(?:no)?|applica(?:no)?|rispett(?:a|ano)|segu(?:e|ono)|recepisc(?:e|ono)|viola(?:no)?"
    r"|contrasta(?:no)?|adempi(?:e|ono)|soddisf(?:a|ano)|rispond(?:e|ono)|serv(?:e|ono)"
    r"|(?:è|sono)[^\S\n]+(?:conform[ei]|contrari[oaie]|redatt[oaie]|basat[oaie]|null[oaie])"
    r"|implements?|appl(?:y|ies)|follows?|compl(?:y|ies)|meets?|fulfils?|satisf(?:y|ies)"
    r"|breach(?:es)?|violates?|infringes?|supports?|commentando|interpretando|riferendosi"
    r"|a[^\S\n]+commento|a[^\S\n]+proposito|commenting|interpreting|referring[^\S\n]+to)\b",
    re.IGNORECASE,
)
# "Our terms state "..."", "la nostra informativa dice: «...»".
_OUR_WORDS_RE = re.compile(
    r"\b(?:our|nostr[oaie])[^\S\n]+(?:[^\W\d_]+[^\S\n]+){1,3}(?:says?|states?|reads?|asks?|dic(?:e|ono)"
    r"|chied(?:e|ono)|riporta(?:no)?|recita(?:no)?|contien(?:e|gono)|afferma(?:no)?)"
    r"(?:[^\S\n]+(?:that|che))?[^\S\n]*:?[^\S\n]*$",
    re.IGNORECASE,
)
# Who may be quoted next to an article and is not the law.
_AUTHORITY_RE = re.compile(
    r"\b(?:(?i:garante|corte|cassazione|tribunale|consiglio[^\S\n]+di[^\S\n]+stato|commissione"
    r"|autorità|court|commission|(?:data[^\S\n]+protection|supervisory)[^\S\n]+authority"
    r"|european[^\S\n]+data[^\S\n]+protection[^\S\n]+board|comitato[^\S\n]+europeo)"
    r"|EDPB|CEPD|CGUE|CJEU|ENISA|EIOPA|ESMA|EBA|ACN|EFRAG|Consob|IVASS|AGCM)\b"
)
# It speaks when the words say so: "il Garante ha chiarito che «...»", "secondo la Cassazione
# «...»", "as clarified by the EDPB". In "notificare la violazione all'autorità «entro 48 ore»"
# it is only the one that is notified. Not "ricorda": what is recalled is the law.
_SPEAKS_RE = re.compile(
    r"\b(?:scri(?:v|tt)|chiari|precisa|afferma|ritien|ritenut|osserva|spiega|dice|dicono|detto"
    r"|sottolinea|evidenzia|conclu|raccomanda|sostien|sostenut|stabilit|deciso|said|says?|wrote"
    r"|writ(?:es|ten)|stated?|held|ruled|explain|clarif|noted|concluded|recommend|considered)",
    re.IGNORECASE,
)
_ACCORDING_TO_RE = re.compile(
    r"\b(?:secondo|per|a[^\S\n]+(?:giudizio|parere)[^\S\n]+del(?:la|l['’])?"
    r"|ad[^\S\n]+avviso[^\S\n]+del(?:la|l['’])?|according[^\S\n]+to"
    r"|in[^\S\n]+the[^\S\n]+(?:words|view)[^\S\n]+of)[^\S\n]*(?:(?:il|lo|la|the)[^\S\n]+|l['’][^\S\n]?)?$",
    re.IGNORECASE,
)
_SAID_BY_RE = re.compile(
    rf"{_SPEAKS_RE.pattern}[^\W\d_]*[^\S\n]+(?:dal(?:la|l['’])?|by)[^\S\n]*(?:the[^\S\n]+)?$",
    re.IGNORECASE,
)
# Between an article and a quote, another who says it: "in base all'art. 7 il modulo chiede",
# "ai sensi dell'art. 15 il cliente ha scritto". Not "ai sensi dell'art. 30 il registro
# contiene", "under Article 28(3) the contract states": what the law asks of them.
_ANOTHER_SAYS_RE = re.compile(
    rf"\b(?:{_FORM_NOUN}(?:[^\S\n]+[^\W\d_]+){{0,3}}?[^\S\n]+(?:chied|dic|riport"
    r"|contien|scriv|us[ai]|asks?|says?|states?|contains?|reads?|uses?)"
    r"|(?:società|titolare|fornitore|cliente|interessato|dipendente|azienda|company|controller"
    r"|supplier|customer|employee|data[^\S\n]+subject)[^\S\n]+"
    r"(?:(?:ha|hanno|aveva|have|has|had)[^\S\n]+(?:scritt|dichiarat|chiest|rispost|written|declared"
    r"|asked|replied|said|stated)|wrote|declared|asked|replied|said)"
    r"|con[^\S\n]+queste[^\S\n]+parole|in[^\S\n]+these[^\S\n]+words)",
    re.IGNORECASE,
)


def _another_says(between: str) -> bool:
    """Whether, between an article and a quote, it is not the article that says the quote."""
    other = _ANOTHER_SAYS_RE.search(between)
    # "l'art. 30 prevede che il registro contiene «...»": the article says it all the same.
    return other is not None and not _SAYS_RE.search(between, 0, other.start())


def _speaks(before: str, authority: str, after: str) -> bool:
    """Whether the words around the name of an authority say that it speaks."""
    if _ACCORDING_TO_RE.search(before):
        return len(after.strip(" ,")) <= 40
    return bool(_SPEAKS_RE.search(after) or _SAID_BY_RE.search(before))


def _not_of_the_law(
    text: str,
    q: re.Match[str],
    ref: Reference,
    *,
    source: bool,
    acts: Sequence[_Mention],
) -> str:
    """What the quote ``q`` looks like, when the document does not give it as the law's words.

    ``ref`` is the reference it was given to. ``source``: the words give the reference as the
    source of the quote ("«...» (art. 33 GDPR)"): only the title of a document, or the words of
    an authority, are not the law's then. "" when nothing says it is not the law's: a quote
    that the law does not have stays a mistake.
    """
    line = text.rfind("\n", 0, q.start()) + 1
    lead = text[max(line, q.start() - 160) : q.start()]
    words = next(g for g in q.groups() if g).strip()
    # What stands between the reference and the quote after it; None when the quote is first.
    between = text[ref.end : q.start()] if ref.end <= q.start() else None
    # "L'art. 30 richiede un registro «...»": the words are the article's.
    law_says = bool(between and _SAYS_RE.search(between)) and not _another_says(between or "")
    titled = _TITLED_RE.search(lead)
    if titled and (titled.group("said") or not law_says):
        title = words[:1].isupper() and not _A_SENTENCE_RE.match(words)
        if titled.group("said") or title:
            return OWN_PART if _LAW_HAS_THEM_RE.match(titled.group("noun")) else OWN_TITLE
        # "la clausola «il fornitore ...» viola l'art. 1229", not "l'art. 30 impone un
        # registro «...»", where the words are the article's.
        if not source and between is None:
            return OWN_WORDS
    in_brackets = re.match(r"[^\S\n]*\(", text[q.end() : q.end() + 5])
    if not law_says and not in_brackets and _is_a_title(words):
        return OWN_PART
    if _OUR_WORDS_RE.search(lead) or (_SO_CALLED_RE.search(lead) and not source):
        return OWN_WORDS
    spoken = list(_AUTHORITY_RE.finditer(lead))
    if spoken:
        said = lead[spoken[-1].end() :]
        at = q.start() - len(said)
        k = bisect_left(acts, at, key=lambda m: m.start)
        if (
            _speaks(lead[: spoken[-1].start()], spoken[-1].group(), said)
            and not _NEW_SENTENCE_RE.search(_ABBREVIATIONS.sub(" ", said))
            and not _ARTICLE_RE.search(said)
            and not (k < len(acts) and acts[k].start < q.start())
        ):
            return AUTHORITY_WORDS
    if source:
        return ""
    if between is not None:
        return OWN_WORDS if _another_says(between) else ""
    # "«...» attua l'art. 30", not "l'obbligo dell'art. 33 di notificare «...» si applica a tutti".
    practice = _PUTS_INTO_PRACTICE_RE.match(text, q.end())
    return OWN_WORDS if practice and ref.start - practice.end() <= 60 else ""


def _link_quotes(
    text: str,
    refs: list[Reference],
    lines: _Lines | None = None,
    acts: Sequence[_Mention] = (),
) -> list[tuple[int, int]]:
    """Give each quote to the nearest reference of its line; the spans of the quotes given.

    A reference counts when it ends at most 300 characters before the quote or
    starts at most 150 after it (twice as far: the reference before is
    preferred); on a tie, the first in the document. A reference in the sentence
    of the quote comes before one in another sentence ("... (art. 2220 c.c.). I
    dati sono «...», come chiede l'art. 5"), and before all comes the one the
    words give as the source of the quote: after it ("come dispone l'art. 1229
    c.c.", "(art. 5)") or before it ("l'art. 5 dispone che i dati sono «...»"). A
    quote on its own lines takes the reference of the line that introduces it with a
    colon, or the one in brackets under it. A
    reference after the quote that the words give as one more to see ("(v., altresì, art.
    114)") comes after all those before it. Only the references in those two windows are
    looked at, found by bisection. ``acts``: the acts the check recognises, in order, to
    tell the title of an act from a quote (see ``_is_a_name``).
    """
    lines = lines or _Lines(text)
    order = sorted(range(len(refs)), key=lambda i: refs[i].start)
    starts = [refs[i].start for i in order]
    by_end = sorted(range(len(refs)), key=lambda i: refs[i].end)
    ends = [refs[i].end for i in by_end]
    given: list[tuple[int, int]] = []
    for q in _quotes(text, acts):
        quote = " ".join(next(g for g in q.groups() if g).split())
        first, last_line = lines.index(q.start()), lines.index(q.end() - 1)
        opened = _INTRODUCES_RE.search(text, max(0, q.start() - 20), q.start())
        above = lines.index(opened.start()) if opened else first
        # (in another sentence, distance, position in refs)
        candidates: list[tuple[bool, int, int]] = []
        last = bisect_right(ends, q.start()) - 1
        for k in range(bisect_left(ends, q.start() - 300), last + 1):
            if lines.index(refs[by_end[k]].start) not in (first, above):
                continue
            gap = _ABBREVIATIONS.sub(" ", text[ends[k] : q.start()])
            apart = bool(_NEW_SENTENCE_RE.search(gap))
            said = k == last and not apart and _SAYS_RE.search(gap) and not _another_says(gap)
            candidates.append((apart, 0 if said else q.start() - ends[k], by_end[k]))
        for k in range(bisect_left(starts, q.end()), bisect_right(starts, q.end() + 150)):
            if lines.index(starts[k]) != last_line:
                if _SIGNS_RE.fullmatch(text, q.end(), starts[k]):
                    candidates.append((False, 0, order[k]))
                break
            if _SEE_ALSO_RE.fullmatch(text, q.end(), starts[k]):
                candidates.append((True, _SEE_ALSO_DISTANCE + starts[k] - q.end(), order[k]))
                continue
            if _QUOTE_SOURCE_RE.fullmatch(text, q.end(), starts[k]):
                candidates.append((False, 0, order[k]))
                continue
            apart = bool(
                _NEW_SENTENCE_RE.search(_ABBREVIATIONS.sub(" ", text[q.end() : starts[k]]))
            )
            candidates.append((apart, 2 * (starts[k] - q.end()), order[k]))
        best = min(candidates, default=None)
        if best is not None:
            ref = refs[best[2]]
            ref.quotes.append(quote)
            ref.leads[quote] = " ".join(text[max(0, q.start() - 160) : q.start()].split())
            own = _not_of_the_law(text, q, ref, source=best[:2] == (False, 0), acts=acts)
            if own:
                ref.own_words[quote] = own
            given.append((q.start(), q.end()))
    return given


@dataclass(frozen=True)
class LooseQuote:
    """Words between quotation marks that the check does not judge, and why."""

    text: str
    line: int  # 1-based, as ``Reference.line``
    why: str
    part: Part | None = None


# What a few words can get wrong: a number, in figures or in letters, a "non".
_TELLING_RE = re.compile(
    r"\d|\b(?:non|né|mai|senza|not|never|without"
    r"|due|tre|quattro|cinque|sei|sette|otto|nove|dieci|(?:un|do|tre|quattor|quin|se)dici"
    r"|dicia(?:ssette|nnove)|diciotto|(?:vent|trent|(?:quar|cinqu|sess|sett|ott|nov)ant)\w*"
    r"|cento\w*|mille|\w+mila|milion[ei]|miliard[oi]"
    r"|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen"
    r"|(?:twen|thir|for|fif|six|seven|eigh|nine)ty|hundred|thousand|million|billion)\b",
    re.IGNORECASE,
)


def loose_quotes(
    text: str, references: Sequence[Reference], parts: Sequence[Part] = ()
) -> list[LooseQuote]:
    """The quotes of ``text`` that none of the ``references`` takes, or that were set aside
    because they do not look like words of the law, for the report to say so.

    Left out: a name ('the "GDPR"'), words too few to say anything, unless they are next to a
    reference and have a number or a negation («48 ore»). A document without references has
    none: nothing in it is compared.
    """
    if not references:
        return []
    text = _unwrapped(text)
    lines = _Lines(text)
    compared = {quote for ref in references for quote in ref.quotes if _specific(quote)}
    aside = {quote: why for ref in references for quote, why in ref.set_aside.items()}
    cited = {ref.line - 1 for ref in references}
    names = {q.start() for q in _QUOTE_RE.finditer(text) if q.lastgroup != "short"}
    names -= {q.start() for q in _quotes(text, _act_mentions(text))}
    found: list[LooseQuote] = []
    for q in _ANY_QUOTE_RE.finditer(text):
        quote = " ".join((next((g for g in q.groups() if g), "")).split())
        line = lines.index(q.start())
        near = line in cited or lines.index(q.end() - 1) in cited
        if quote in compared or q.start() in names:
            continue
        if quote in aside:
            why = aside[quote]
        elif not _specific(quote):
            if not near or not _TELLING_RE.search(quote):
                continue
            why = "troppo breve"
        elif len(quote) > MAX_QUOTE_CHARS:
            why = f"più di {MAX_QUOTE_CHARS} caratteri"
        elif near:
            why = "lontana dal riferimento"
        else:
            why = "nessun riferimento accanto"
        found.append(LooseQuote(quote, line + 1, why, part_at(parts, line + 1)))
    return found


def _within(position: int, spans: Sequence[tuple[int, int]]) -> bool:
    """True when ``position`` is inside one of ``spans`` (in order, not overlapping)."""
    i = bisect_right(spans, (position, math.inf)) - 1
    return i >= 0 and position < spans[i][1]


def quote_spans(text: str, acts: Sequence[_Mention] = ()) -> list[tuple[int, int]]:
    """Where the quotes of ``text`` are («...», “...”, "..."), quotation marks included.

    ``acts``: the acts the check recognises, in order (see ``_is_a_name``).
    """
    return [(q.start(), q.end()) for q in _quotes(text, acts)]


def _same_act(a: Act, b: Act) -> bool:
    """Whether two keys are one act: "IT:cc" is also royal decree 262/1942."""
    if a.key == b.key:
        return True
    for code, act in ((a, b), (b, a)):
        if code.key in _IT_FIXED and act.key.count(":") == 3:
            _, kind, year, number = act.key.split(":")
            urn = _IT_FIXED[code.key][1]
            if re.search(
                rf":{re.escape(_IT_URN_TYPES.get(kind, kind))}:{year}-[\d-]*;{number}\b", urn
            ):
                return True
    return False


# "AI Act (Regulation (EU) 2024/1689)", "NIS2 Directive (Directive (EU) 2022/2555)".
_ITS_NUMBER_RE = re.compile(
    r"(?:\s+(?:directive|regulation|direttiva|regolamento))?\s*\(\s*", re.IGNORECASE
)
# "AI Act, regolamento (UE) 2024/1698, ...": read so only when the number is the act's own with
# a slip (see _is_a_slip_of), or it is the next act of a list ("GDPR, regolamento DORA").
_NUMBER_AFTER_COMMA_RE = re.compile(
    r"(?:\s+(?:directive|regulation|direttiva|regolamento))?,\s*(?:(?:il|la|the|ossia|cioè)\s+)?",
    re.IGNORECASE,
)
# The number right after the name, with no sign between them: "NIS2 (UE) 2022/2554", "GDPR
# 2018/1725", "NIS2 Directive (EU) 2022/2554".
_NUMBER_BESIDE_RE = re.compile(
    r"(?:[ \xa0]{1,3}(?:directive|regulation|direttiva|regolamento))?[ \xa0]{1,3}"
    r"(?P<number>(?:(?:\((?:UE|EU|CE|EC)\)|(?:UE|EU|CE|EC)\b)[ \xa0]{0,3})?"
    r"(?:(?:n[.°]|no\.?)[ \xa0]{0,3})?(?P<a>\d{1,4})/(?P<b>\d{1,4})(?![\d/]))",
    re.IGNORECASE,
)
# What may stand between the number and the end of the bracket: who adopted the act, its date.
_NUMBER_ENDS_RE = re.compile(
    r"(?:,?\s+(?:del\s+Parlamento\s+europeo\s+e\s+del\s+Consiglio"
    r"|of\s+the\s+European\s+Parliament\s+and\s+of\s+the\s+Council))?"
    r"(?:,?\s+(?:del|of)\s+\d{1,2}[°.]?[\s./]?[a-z\d]{1,10}[\s./]?\d{4})?\s*[),;.]",
    re.IGNORECASE,
)


def _is_a_slip_of(own: str, written: str) -> bool:
    """Whether a number is the act's own with two digits swapped, or with another year."""
    a = re.fullmatch(r"3(\d{4})([A-Z])(\d{4})", own)
    b = re.fullmatch(r"3(\d{4})([A-Z])(\d{4})", written)
    if a is None or b is None or a.group(2) != b.group(2) or own == written:
        return False
    same_year, same_number = a.group(1) == b.group(1), a.group(3) == b.group(3)
    return same_number or (same_year and sorted(a.group(3)) == sorted(b.group(3)))


def _number_beside(text: str, named: _Mention) -> str | None:
    """The number written right after the name in use of an act, when it is not the act's own.

    Not two years in a row: "corso GDPR 2025/2026".
    """
    own = re.fullmatch(r"3(\d{4})[A-Z]0*(\d+)", named.act.key)
    beside = _NUMBER_BESIDE_RE.match(text, named.end)
    if own is None or beside is None or named.act.key not in _NAMES_OF_ONE_ACT:
        return None
    a, b = int(beside.group("a")), int(beside.group("b"))
    year, number = int(own.group(1)), int(own.group(2))
    if {a, b} == {year, number} or b == a + 1 or max(a, b) < 1000:
        return None
    return " ".join(beside.group("number").split())


def _note_two_acts(
    text: str, refs: list[Reference], mentions: list[_Mention], lines: _Lines
) -> None:
    """Mark the references to an act named, and followed by the number of another."""
    # By line and act, the last one written on the line: one pass over the mentions, one over
    # the references, also when all of them are on one line.
    noted: dict[tuple[int, str], tuple[str, str]] = {}
    for named in mentions:
        if "/" not in text[named.start : named.end] and (beside := _number_beside(text, named)):
            name = " ".join(text[named.start : named.end].split())
            noted[lines.index(named.start), named.act.key] = (name, beside)
    for named, numbered in zip(mentions, mentions[1:], strict=False):
        name, number = text[named.start : named.end], text[numbered.start : numbered.end]
        if (
            "/" in name
            or "/" not in number
            or named.act.eu != numbered.act.eu
            or not _NUMBER_ENDS_RE.match(text, numbered.end)
            or _same_act(named.act, numbered.act)
        ):
            continue
        in_brackets = _ITS_NUMBER_RE.fullmatch(text, named.end, numbered.start)
        after_comma = _NUMBER_AFTER_COMMA_RE.fullmatch(text, named.end, numbered.start)
        if not in_brackets and not (after_comma and _is_a_slip_of(named.act.key, numbered.act.key)):
            continue
        said = (" ".join(name.split()), " ".join(number.split()))
        noted[lines.index(named.start), named.act.key] = said
    if not noted:
        return
    for ref in refs:
        if ref.act and (both := noted.get((lines.index(ref.start), ref.act.key))):
            ref.two_acts = both


def split_references(text: str) -> tuple[list[Reference], list[Reference]]:
    """The references to a provision in ``text``, and those to the document's own articles.

    What stands inside a quoted passage of law is the law's own wording: an
    article it refers to ("a norma dell'articolo 55") is not a reference of the
    document, and an act it names is not the act of the references around it.
    A quote that no reference outside it claims is read as the document's text.
    The articles of the document itself ("art. 12 del presente Contratto",
    "Art. 5 - Durata" in a contract) come second, without act: they are not
    checked.
    """
    written, text = _Lines(text), _unwrapped(text)
    mentions = _act_mentions(text)
    lines = _Lines(text)
    named = [(m.start, m.end) for m in mentions]
    as_read = _one_joint(text, named)
    refs = [r for r in _references(as_read, named) if not _within(r.start, named)]
    # The title of an act right after it is no quote: 'd.lgs. ... n. 285, "Nuovo codice
    # della strada"'.
    quotes = quote_spans(text, mentions)
    outside = [r for r in refs if not _within(r.start, quotes)]
    given = _link_quotes(text, outside, lines, mentions)
    refs = [r for r in refs if not _within(r.start, given)]
    around = [m for m in mentions if not _within(m.start, given)]
    own = _link_acts(text, as_read, refs, around, lines)
    _note_two_acts(text, refs, mentions, lines)
    for ref in refs:
        ref.line = written.index(ref.start) + 1
        ref.context = _context(text, ref.start, ref.end, lines=lines)
    return (
        [r for i, r in enumerate(refs) if i not in own],
        [r for i, r in enumerate(refs) if i in own],
    )


# A line of a document broken at a fixed width (a mail, a .md file) goes on with the next one:
# it is long, it does not end a sentence, and what follows is no item of a list or table.
_WRAP_WIDTH = (45, 140)
_LINE_ENDS_RE = re.compile(r"[.:;!?]\s*$")
_ENDS_WITH_ABBREVIATION_RE = re.compile(
    r"\b(?:artt?|parr?|lett|nn?|co|cfr|reg|dir|d\.lgs|lgs|d\.l|d\.p\.r|l|v)\.\s*$", re.IGNORECASE
)
_LISTED_LINE_RE = re.compile(r"\s*(?:[-*•–—#|+]|\(?(?:\d{1,3}|[a-z]{1,2}|[ivx]{1,5})[.)](?:\s|$))")


# A line that ends with an article: "NIS2, art. 21", "GDPR, base giuridica art. 49".
_ENDS_WITH_ARTICLE_RE = re.compile(
    rf"\b(?:artt?\.|art\b|arts\b\.?|articol[oi]|articles?)\s*{_ITEM}\s*$", re.IGNORECASE
)
# The first words of a line that completes the citation above it: "(1) del GDPR", "e 33".
_COMPLETES_RE = re.compile(
    r"[\s>]*(?:[(,;)]|\d|(?:e|ed|o|and|or|of|al?|to|nonché|de[li]|dell[aoe]|degli|dell['’]"
    r"|comm[ai]|co|parr?|paragraf[oi]|paragraphs?|lett|letter[ae]?|punto|point|bis|ter|quater)\b)",
    re.IGNORECASE,
)


def _is_a_whole_row(line: str, following: str) -> bool:
    """Whether ``line`` is a row of a list with its act and its article, and the next is another.

    "... secondo il GDPR, base giuridica art. 49" and, under it, "misure di sicurezza ...
    direttiva NIS2, art. 21": joined, article 49 would be read as the next row's act's.
    """
    m = _ENDS_WITH_ARTICLE_RE.search(line)
    if m is None or _COMPLETES_RE.match(following):
        return False
    acts = _act_mentions(line[: m.start()])
    if not acts:
        return False
    if re.fullmatch(r"[\s,;:(–-]*", line[acts[-1].end : m.start()]):
        return True  # "NIS2, art. 21"
    first = following.lstrip(" >")
    return not any(a.start == 0 for a in _act_mentions(first))


def _unwrapped(text: str) -> str:
    """``text`` with a space where a line breaks in the middle of a sentence: same length.

    Only where the first word of the next line had no room left: every line that goes on is
    as long as the longest of them allows, and none is longer than ``_WRAP_WIDTH``. In
    Word, and in a text without breaks, a paragraph is one line, and nothing changes.
    Quotes written with two signs, "<<...>>", are given their marks first.
    """
    text = text.replace("<<", " «").replace(">>", "» ")
    low, high = _WRAP_WIDTH
    lines = text.split("\n")
    prose = [x for x in lines if " " in x.strip() and not x.lstrip().startswith("|")]
    if len(lines) < 2 or max(map(len, prose), default=0) > high:
        return text
    may_go_on = [
        len(a.rstrip()) >= low
        and bool(b.strip())
        and (not _LINE_ENDS_RE.search(a) or bool(_ENDS_WITH_ABBREVIATION_RE.search(a)))
        and not _LISTED_LINE_RE.match(b)
        and not _is_a_whole_row(a, b)
        for a, b in zip(lines, lines[1:], strict=False)
    ]
    ends = [len(a.rstrip()) for a, go in zip(lines, may_go_on, strict=False) if go]
    width = max(ends, default=0)
    goes_on = [
        go and len(a.rstrip()) + 1 + len(b.lstrip(" >").split(" ", 1)[0]) > width
        for go, a, b in zip(may_go_on, lines, lines[1:], strict=False)
    ]
    small = sum(
        1 for go, b in zip(goes_on, lines[1:], strict=False) if go and b.lstrip(" >")[:1].islower()
    )
    if not small or 2 * small < sum(goes_on):
        return text
    joined = [lines[0]]
    for go, b in zip(goes_on, lines[1:], strict=True):
        quoted = re.match(r"\s*>", b) if go else None  # "> " of a quoted block
        joined.append(" " if go else "\n")
        joined.append(" " * quoted.end() + b[quoted.end() :] if quoted else b)
    return "".join(joined)


def body_text(text: str, parts: Sequence[Part]) -> str:
    """The body of a document whose ``text`` holds ``parts`` after it."""
    if not parts:
        return text
    return "\n".join(text.split("\n")[: parts[0].first_line - 2])


def part_at(parts: Sequence[Part], line: int) -> Part | None:
    """The part that holds ``line`` of the text; None for a line of the body."""
    i = bisect_right(parts, line, key=lambda part: part.first_line) - 1
    return parts[i] if i >= 0 and line <= parts[i].last_line else None


def part_references(
    text: str, parts: Sequence[Part], body_references: Sequence[Reference] | None = None
) -> tuple[list[Reference], list[Reference]]:
    """The references in the ``parts`` of a document, and those to its own articles there.

    ``text`` holds the body, then the parts. They are read with the whole document, as
    ``split_references`` reads it, but in the order of a reader: each note and text box
    where the body calls it, so that "art. 13 del medesimo regolamento" in a note called
    right after "Regolamento (UE) 2016/679" is that regulation, even when the line names
    another one after the mark; headers and footers at the end. A mark inside a citation
    of the body ("l'art. 6¹ del GDPR") is read at its end, act included: the note is about
    the whole citation. ``body_references`` are those of the body, when already found.
    Positions and lines are those of ``text``; each reference knows its part.
    """
    if not parts:
        return [], []
    lines = text.split("\n")
    starts = [0, *(m.end() for m in re.finditer("\n", text))]
    body_lines = parts[0].first_line - 2
    called: dict[int, list[Part]] = {}
    for part in parts:
        if 0 < part.anchor <= body_lines:
            called.setdefault(part.anchor, []).append(part)
    if body_references is None:
        body_references = split_references(body_text(text, parts))[0] if called else []
    # Where each citation of a line that calls a part begins and ends, in that line.
    citations: dict[int, list[tuple[int, int]]] = {}
    for ref in body_references:
        if ref.line in called:
            begin, end = ref.start - starts[ref.line - 1], ref.end - starts[ref.line - 1]
            if ref.raw and text.startswith(ref.raw, ref.start):
                end = max(end, begin + len(ref.raw))
            citations.setdefault(ref.line, []).append((begin, end))

    def mark_at(n: int, part: Part) -> int:
        """Where line ``n`` calls ``part``: the end of the citation the mark stands in."""
        line = lines[n - 1]
        if part.column is None:
            return len(line)
        at = min(part.column, len(line))
        for begin, end in citations.get(n, ()):
            if begin < at < end:
                at = min(end, len(line))
        return at

    # The lines read, and the line of ``text`` each one is: 0 for the empty lines around
    # a part. A line of the body is cut where it calls a part.
    read_lines: list[str] = []
    order: list[int] = []

    def read_part(part: Part) -> None:
        read_lines.append("")
        order.append(0)
        for n in range(part.first_line, part.last_line + 1):
            read_lines.append(lines[n - 1])
            order.append(n)

    for n in range(1, body_lines + 1):
        line, cut = lines[n - 1], 0
        marks = sorted(((mark_at(n, part), part) for part in called.get(n, [])), key=lambda m: m[0])
        for at, part in marks:
            read_lines.append(line[cut:at])
            order.append(n)
            cut = at
            read_part(part)
            read_lines.append("")
            order.append(0)
        read_lines.append(line[cut:])
        order.append(n)
    for part in parts:
        if not 0 < part.anchor <= body_lines:
            read_part(part)
    read = "\n".join(read_lines)
    starts_read = [0, *(m.end() for m in re.finditer("\n", read))]
    found: tuple[list[Reference], list[Reference]] = ([], [])
    for refs, kept in zip(split_references(read), found, strict=True):
        for ref in refs:
            n = order[ref.line - 1]
            where = part_at(parts, n)
            if where is None:
                continue  # the body's: found by reading the body alone
            start = starts[n - 1] + ref.start - starts_read[ref.line - 1]
            ref.start, ref.end = start, start + ref.end - ref.start
            ref.line, ref.part = n, where
            kept.append(ref)
    for kept in found:
        kept.sort(key=lambda ref: ref.start)
    return found


def extract_references(text: str) -> list[Reference]:
    """Every reference to a provision of an act in ``text``, with its act and quotes.

    The document's own articles are left out: see ``split_references``.
    """
    return split_references(text)[0]


def own_articles(text: str) -> list[Reference]:
    """The references to the document's own articles ("art. 12 del presente Contratto")."""
    return split_references(text)[1]


def mentioned_acts(text: str) -> list[Act]:
    """The acts a document names, in order of first mention."""
    seen: dict[str, Act] = {}
    for m in _act_mentions(text):
        seen.setdefault(m.act.key, m.act)
    return list(seen.values())


# ─── Documents ───────────────────────────────────────────────────────

_IT_WORDS = frozenset(
    "il lo la gli le di del della dei delle che per con non sono è ai sensi articolo dati".split()
)
_EN_WORDS = frozenset("the of and to in is are that for with by article data shall".split())


def detect_language(text: str) -> str:
    """Return "IT" or "EN", by counting common words (Italian when in doubt).

    The words of the quotes count only when the rest has none: an English
    policy that quotes the law in Italian is in English.
    """
    italian = english = 0
    for part in (_without_quotes(text), text):
        words = re.findall(r"[a-zàèéìòù]+", part.lower())
        italian = sum(w in _IT_WORDS for w in words)
        english = sum(w in _EN_WORDS for w in words)
        if italian or english:
            break
    return "EN" if english > italian else "IT"


# Short words that only one of the two languages has ("non", "per", "in", "a"
# and "no" are in both): a quote of a line or two has enough of them.
_IT_QUOTE_WORDS = frozenset(
    "il lo la i gli le un uno una di del dello della dei degli delle da dal dallo dalla dai dagli "
    "dalle nel nello nella nei negli nelle sul sullo sulla sui sugli sulle l dell nell dall sull "
    "con tra fra che chi cui è e ed o od ma se ai al allo alla alle agli ad ove qualora sono deve "
    "devono può possono essere suo sua suoi sue loro questo questa questi queste tale tali ogni "
    "nonché ovvero oppure entro senza".split()
)
_EN_QUOTE_WORDS = frozenset(
    "the an of and or to on at by for with from that which who whom whose this these those is are "
    "be been being was were has have had shall may must should would not any each such where when "
    "if as its their it than into under within without upon whether".split()
)


def quote_language(quote: str) -> str | None:
    """ "IT" or "EN" by the short words only one of the two has; None when they do not tell."""
    words = re.findall(r"[^\W\d_]+", quote.lower())
    italian = sum(w in _IT_QUOTE_WORDS for w in words)
    english = sum(w in _EN_QUOTE_WORDS for w in words)
    if italian == english:
        return None
    return "IT" if italian > english else "EN"


class UnsupportedFormatError(ValueError):
    """A file of a kind the check does not read, told by its extension."""


class DocumentTextError(ValueError):
    """A file of a kind the check reads, whose text it cannot reach. The message says why,
    after "non riesco a leggere <file>: "."""


@dataclass
class DocumentText:
    """The text of a document as the check reads it, and what it did not read.

    The body comes first; the parts outside it (``parts``, in order) follow, each after
    an empty line. ``unread`` says in a few words what the check did not read ("2
    immagini", "1 commento"), for the report to say it.
    """

    text: str
    parts: list[Part] = field(default_factory=list)
    unread: list[str] = field(default_factory=list)

    @property
    def body(self) -> str:
        return body_text(self.text, self.parts)


PASSWORD_PROTECTED = "è protetto da password. Per controllarlo serve una copia senza protezione"
# A text whose encoding the check does not know: the characters it cannot read are
# replaced, and the report says so.
LOSSY = "alcuni caratteri, scritti in una codifica che non riconosco"
TEXT_SUFFIXES = (".txt", ".md", ".text")
HTML_SUFFIXES = (".html", ".htm")
READ_SUFFIXES = (*TEXT_SUFFIXES, *HTML_SUFFIXES, ".docx", ".pdf")


def decode_text(data: bytes) -> tuple[str, bool]:
    """The text of a plain text file, and whether some characters could not be read.

    UTF-8 or UTF-16 with their byte order mark, UTF-8 without, otherwise Windows-1252:
    the notes older Windows programs save, whose accented letters would be lost. A UTF-8
    text with a few bytes that are not UTF-8 (a word pasted from an older program) stays
    UTF-8 when it has at least as many letters of UTF-8 as bytes it loses: read as
    Windows-1252, every accented letter of it would be wrong ("Ã¨"). A Windows-1252 text
    has almost none: its accented letters are not UTF-8.
    """
    if data.startswith(codecs.BOM_UTF8):
        data, encoding = data[len(codecs.BOM_UTF8) :], "utf-8"
    elif data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        encoding = "utf-16"
    else:
        try:
            return data.decode("utf-8"), False
        except UnicodeDecodeError:
            encoding = "cp1252"
        as_utf8 = data.decode("utf-8", errors="replace")
        lost = as_utf8.count("\ufffd")
        if sum(1 for char in as_utf8 if ord(char) > 127) - lost >= lost:
            return as_utf8, True
    try:
        return data.decode(encoding), False
    except UnicodeDecodeError:
        return data.decode(encoding, errors="replace"), True


def clean_text(text: str) -> str:
    """Text the check reads line by line and a database stores: one kind of line break,
    no NUL characters, no halves of a character (a badly decoded PDF)."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    return text.encode("utf-8", "ignore").decode("utf-8")


def html_text(markup: str) -> str:
    """The text of an HTML page, without its scripts and styles."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(markup, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    return re.sub(r"\n{3,}", "\n\n", soup.get_text("\n"))


def blank_pages(pages: Sequence[str]) -> list[str]:
    """What the report says of the pages of a PDF without text, when some have text."""
    blank = sum(1 for page in pages if not page.strip())
    if not blank or blank == len(pages):
        return []
    if blank == 1:
        return ["1 pagina senza testo, forse un'immagine"]
    return [f"{blank} pagine senza testo, forse immagini"]


# A line of a PDF that ends with the abbreviation of what the next one opens with.
_ABBREVIATION_THEN_NUMBER_RE = re.compile(
    r"(\b(?:artt?|arts|parr?|paras?|lett|nn?|dir|reg|d\.\s?lgs|d\.\s?l|d\.p\.r)\.)\n"
    r"(?=[(\d]|[a-z]{1,2}\)|(?:UE|EU|CE|EC|CEE)\b)",
    re.IGNORECASE,
)


def pdf_lines(pages: Sequence[str]) -> str:
    """The text of the pages of a PDF, its lines broken mid-sentence joined again."""
    raw = "\n".join(pages).replace("\r\n", "\n").replace("\r", "\n")
    raw = re.sub(r"(\w)-\n(\w)", r"\1\2", raw)  # a word broken with a hyphen
    raw = re.sub(r"(?<![.:;])\n(?!\n)", " ", raw)  # a line that wraps
    # "Dir. (UE) 2024/1760, art." and the number on the next line.
    return _ABBREVIATION_THEN_NUMBER_RE.sub(r"\1 ", raw)


def _pdf_document(data: bytes) -> DocumentText:
    import io

    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        # A PDF with permissions only (no printing, no copying) opens with no password.
        try:
            opened = bool(reader.decrypt(""))
        except Exception:  # noqa: BLE001 - e.g. a cipher this install cannot open
            opened = False
        if not opened:
            raise DocumentTextError(PASSWORD_PROTECTED)
    pages = [page.extract_text() or "" for page in reader.pages]
    return DocumentText(pdf_lines(pages), unread=blank_pages(pages))


# A .docx read from the disk may hold many pictures; the API has a lower limit of its own.
MAX_UNPACKED = 200 * 1024 * 1024


def load_document(path: Path) -> DocumentText:
    """The text of a .txt, .md, .html, .docx or .pdf document, with what it did not read.

    ``UnsupportedFormatError`` for another extension; ``DocumentTextError`` for a PDF
    protected by a password; whatever the parser raises, when the file is not what its
    extension says.
    """
    suffix = path.suffix.lower()
    if suffix not in READ_SUFFIXES:
        raise UnsupportedFormatError(f"Formato non supportato: {suffix or 'senza estensione'}")
    if suffix == ".docx":
        from src.document_check.docx_text import read_docx, unpacks_to_too_much

        if unpacks_to_too_much(str(path), MAX_UNPACKED):
            raise DocumentTextError("è un archivio che si espande troppo per essere un documento")
        return read_docx(str(path))
    data = path.read_bytes()
    if suffix == ".pdf":
        return _pdf_document(data)
    text, lossy = decode_text(data)
    if suffix in HTML_SUFFIXES:
        text = html_text(text)
    return DocumentText(clean_text(text), unread=[LOSSY] if lossy else [])


def load_text(path: Path) -> str:
    """Plain text of a .txt, .md, .html, .docx or .pdf document: see ``load_document``."""
    return load_document(path).text
