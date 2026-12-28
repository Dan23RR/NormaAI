"""A name that a document defines after the title of an act is the name of that act.

"Il D.Lgs. 8 giugno 2001, n. 231, recante ..., a norma dell'articolo 11 della legge 29
settembre 2000, n. 300 (di seguito «Decreto»)" is how contracts and compliance manuals
introduce an act. Until 28 December 2026 the name went to the last act that the title names:
"art. 6 del Decreto" was looked for in law 300/2000, "art. 21 della Direttiva", after the
title of NIS 2, in the directive that NIS 2 repeals; there the article exists, and the
reference was "Riferimento valido". After the titles of the AI Act, DORA and the CSRD the
name was no act's.

The titles are the official ones, read on 28 December 2026 on CELLAR and on Normattiva.
"""

from __future__ import annotations

import pytest

from src.document_check.extract import extract_references

EP_IT = "del Parlamento europeo e del Consiglio, del"
EP_EN = "of the European Parliament and of the Council of"
GDPR = (
    f"Regolamento (UE) 2016/679 {EP_IT} 27 aprile 2016, relativo alla protezione delle persone "
    "fisiche con riguardo al trattamento dei dati personali, nonché alla libera circolazione di "
    "tali dati e che abroga la direttiva 95/46/CE (regolamento generale sulla protezione dei dati)"
)
AI_ACT = (
    f"Regolamento (UE) 2024/1689 {EP_IT} 13 giugno 2024, che stabilisce regole armonizzate "
    "sull'intelligenza artificiale e modifica i regolamenti (CE) n. 300/2008, (UE) n. 167/2013, "
    "(UE) n. 168/2013, (UE) 2018/858, (UE) 2018/1139 e (UE) 2019/2144 e le direttive 2014/90/UE, "
    "(UE) 2016/797 e (UE) 2020/1828 (regolamento sull'intelligenza artificiale)"
)
AI_ACT_EN = (
    f"Regulation (EU) 2024/1689 {EP_EN} 13 June 2024 laying down harmonised rules on artificial "
    "intelligence and amending Regulations (EC) No 300/2008, (EU) No 167/2013, (EU) No 168/2013, "
    "(EU) 2018/858, (EU) 2018/1139 and (EU) 2019/2144 and Directives 2014/90/EU, (EU) 2016/797 "
    "and (EU) 2020/1828 (Artificial Intelligence Act)"
)
NIS2 = (
    f"Direttiva (UE) 2022/2555 {EP_IT} 14 dicembre 2022, relativa a misure per un livello comune "
    "elevato di cibersicurezza nell'Unione, recante modifica del regolamento (UE) n. 910/2014 e "
    "della direttiva (UE) 2018/1972 e che abroga la direttiva (UE) 2016/1148"
)
NIS2_EN = (
    f"Directive (EU) 2022/2555 {EP_EN} 14 December 2022 on measures for a high common level of "
    "cybersecurity across the Union, amending Regulation (EU) No 910/2014 and Directive (EU) "
    "2018/1972, and repealing Directive (EU) 2016/1148 (NIS 2 Directive)"
)
CSRD = (
    f"Direttiva (UE) 2022/2464 {EP_IT} 14 dicembre 2022, che modifica il regolamento (UE) n. "
    "537/2014, la direttiva 2004/109/CE, la direttiva 2006/43/CE e la direttiva 2013/34/UE per "
    "quanto riguarda la rendicontazione societaria di sostenibilità"
)
CSRD_EN = (
    f"Directive (EU) 2022/2464 {EP_EN} 14 December 2022 amending Regulation (EU) No 537/2014, "
    "Directive 2004/109/EC, Directive 2006/43/EC and Directive 2013/34/EU, as regards corporate "
    "sustainability reporting"
)
DORA = (
    f"Regolamento (UE) 2022/2554 {EP_IT} 14 dicembre 2022, relativo alla resilienza operativa "
    "digitale per il settore finanziario e che modifica i regolamenti (CE) n. 1060/2009, (UE) n. "
    "648/2012, (UE) n. 600/2014, (UE) n. 909/2014 e (UE) 2016/1011"
)
EIDAS = (
    f"Regolamento (UE) n. 910/2014 {EP_IT} 23 luglio 2014, in materia di identificazione "
    "elettronica e servizi fiduciari per le transazioni elettroniche nel mercato interno e che "
    "abroga la direttiva 1999/93/CE"
)
DSA = (
    f"Regolamento (UE) 2022/2065 {EP_IT} 19 ottobre 2022, relativo a un mercato unico dei servizi "
    "digitali e che modifica la direttiva 2000/31/CE (regolamento sui servizi digitali)"
)


@pytest.mark.parametrize(
    ("title", "name", "act"),
    [
        (GDPR, "Regolamento", "32016R0679"),
        (AI_ACT, "Regolamento", "32024R1689"),
        (AI_ACT_EN, "Regulation", "32024R1689"),
        (NIS2, "Direttiva", "32022L2555"),
        (f"{NIS2} (direttiva NIS 2)", "Direttiva", "32022L2555"),
        (NIS2_EN, "Directive", "32022L2555"),
        (CSRD, "Direttiva", "32022L2464"),
        (CSRD_EN, "Directive", "32022L2464"),
        (DORA, "Regolamento", "32022R2554"),
        (EIDAS, "Regolamento", "32014R0910"),
        (EIDAS, "eIDAS", "32014R0910"),
        (DSA, "Regolamento", "32022R2065"),
        (DSA, "DSA", "32022R2065"),
    ],
)
def test_a_name_after_the_title_of_an_act_of_the_union(title, name, act):
    english = " of the " in title
    text = (
        f'The {title} (the "{name}") applies.\nSee Article 5 of the {name}.'
        if english
        else f"Si applica il {title} (di seguito «{name}»).\nSi veda l'art. 5 del {name}."
    )
    last = extract_references(text)[-1]
    assert (last.act.key if last.act else None) == act


@pytest.mark.parametrize(
    ("title", "name", "act"),
    [
        (
            "D.Lgs. 8 giugno 2001, n. 231, recante la «Disciplina della responsabilità "
            "amministrativa delle persone giuridiche, delle società e delle associazioni anche "
            "prive di personalità giuridica, a norma dell'articolo 11 della legge 29 settembre "
            "2000, n. 300»",
            "Decreto",
            "IT:dlgs:2001:231",
        ),
        (
            "Decreto legislativo 4 settembre 2024, n. 138, di recepimento della direttiva (UE) "
            "2022/2555, relativa a misure per un livello comune elevato di cibersicurezza "
            "nell'Unione, recante modifica del regolamento (UE) n. 910/2014 e della direttiva (UE) "
            "2018/1972 e che abroga la direttiva (UE) 2016/1148",
            "Decreto NIS",
            "IT:dlgs:2024:138",
        ),
        (
            "Decreto legislativo 10 agosto 2018, n. 101, recante disposizioni per l'adeguamento "
            f"della normativa nazionale alle disposizioni del regolamento {GDPR[12:]}",
            "Decreto",
            "IT:dlgs:2018:101",
        ),
        (
            "D.Lgs. 9 aprile 2008, n. 81, di attuazione dell'articolo 1 della legge 3 agosto "
            "2007, n. 123, in materia di tutela della salute e della sicurezza nei luoghi di "
            "lavoro",
            "Testo unico",
            "IT:dlgs:2008:81",
        ),
        (
            "D.Lgs. 6 settembre 2024, n. 125, di attuazione della direttiva 2022/2464/UE del "
            "Parlamento europeo e del Consiglio del 14 dicembre 2022, recante modifica del "
            "regolamento 537/2014/UE, della direttiva 2004/109/CE, della direttiva 2006/43/CE e "
            "della direttiva 2013/34/UE per quanto riguarda la rendicontazione societaria di "
            "sostenibilità",
            "Decreto",
            "IT:dlgs:2024:125",
        ),
    ],
)
def test_a_name_after_the_title_of_an_italian_act(title, name, act):
    text = f"Si applica il {title} (di seguito «{name}»).\nSi veda l'art. 3 del {name}."
    last = extract_references(text)[-1]
    assert (last.act.key if last.act else None) == act


@pytest.mark.parametrize(
    ("text", "act"),
    [
        # The name says that it is the directive's, or the code's.
        (
            f"Il Regolamento (UE) 2022/2065 {EP_IT} 19 ottobre 2022, relativo a un mercato unico "
            "dei servizi digitali e che modifica la direttiva 2000/31/CE (di seguito «Direttiva») "
            "si applica: art. 5 della Direttiva.",
            "32000L0031",
        ),
        (
            "Il D.Lgs. 4 settembre 2024, n. 138, che recepisce la direttiva (UE) 2022/2555 (di "
            "seguito «Direttiva»), si applica: art. 21 della Direttiva.",
            "32022L2555",
        ),
        (
            "Il D.Lgs. 10 agosto 2018, n. 101, che modifica il D.Lgs. 30 giugno 2003, n. 196 (di "
            "seguito «Codice privacy»), si applica: art. 2-ter del Codice privacy.",
            "IT:dlgs:2003:196",
        ),
        # Not a title: the second act is another one that applies, or the subject is another.
        (
            f"Il Regolamento (UE) 2016/679 {EP_IT} 27 aprile 2016, e il Regolamento (UE) 2024/1689 (di seguito "
            "«Regolamento IA») si applicano: art. 5 del Regolamento IA.",
            "32024R1689",
        ),
        (
            "Il D.Lgs. 36/2023 abroga il D.Lgs. 50/2016 (di seguito «Vecchio Codice»): art. 80 "
            "del Vecchio Codice.",
            "IT:dlgs:2016:50",
        ),
        (
            "Il «Regolamento di attuazione del D.Lgs. 196/2003» (di seguito «Regolamento») si "
            "applica con il GDPR: art. 5 del Regolamento.",
            None,
        ),
        (
            "Il GDPR abroga la direttiva 95/46/CE (di seguito «Direttiva»): art. 5 della Direttiva.",
            "31995L0046",
        ),
    ],
)
def test_the_name_of_an_act_named_in_a_title_or_after_another(text, act):
    last = extract_references(text)[-1]
    assert (last.act.key if last.act else None) == act
