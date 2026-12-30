"""A name that a document defines after the title of an act is the name of that act.

"Il D.Lgs. 8 giugno 2001, n. 231, recante ..., a norma dell'articolo 11 della legge 29
settembre 2000, n. 300 (di seguito «Decreto»)" is how contracts and compliance manuals
introduce an act. Until 28 December 2026 the name went to the last act that the title names:
"art. 6 del Decreto" was looked for in law 300/2000, "art. 21 della Direttiva", after the
title of NIS 2, in the directive that NIS 2 repeals; there the article exists, and the
reference was "Riferimento valido". After the titles of the AI Act, DORA and the CSRD the
name was no act's.

The titles are the official ones, read on 28 December 2026 on CELLAR and on Normattiva.

An article without its act, in a document that quotes such a title, is of the act with the
title too: a privacy notice under "Regolamento (UE) 2016/679 [...] che abroga la direttiva
95/46/CE" speaks of the regulation (since 29 December 2026).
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
# These were read on 29 December 2026 on CELLAR.
MARKET_ABUSE_EN = (
    f"Regulation (EU) No 596/2014 {EP_EN} 16 April 2014 on market abuse (market abuse regulation) "
    "and repealing Directive 2003/6/EC of the European Parliament and of the Council and "
    "Commission Directives 2003/124/EC, 2003/125/EC and 2004/72/EC"
)
CUSTOMS_CODE_EN = (
    f"Regulation (EU) 2026/2108 {EP_EN} 16 September 2026 establishing the Union Customs Code and "
    "the European Union Customs Authority, and repealing Regulation (EU) No 952/2013"
)
SHIP_SAFETY_EN = (
    f"Regulation (EC) No 336/2006 {EP_EN} 15 February 2006 on the implementation of the "
    "International Safety Management Code within the Community and repealing Council Regulation "
    "(EC) No 3051/95"
)
RESERVATIONS = (
    f"Regolamento (CE) n. 80/2009 {EP_IT} 14 gennaio 2009, relativo a un codice di comportamento "
    "in materia di sistemi telematici di prenotazione e che abroga il regolamento (CEE) n. "
    "2299/89 del Consiglio"
)
DRIVERS = (
    f"Direttiva 2003/59/CE {EP_IT} 15 luglio 2003, sulla qualificazione iniziale e formazione "
    "periodica dei conducenti di taluni veicoli stradali adibiti al trasporto di merci o "
    "passeggeri, che modifica il regolamento (CEE) 3820/85 del Consiglio e la direttiva 91/439/CEE "
    "del Consiglio e che abroga la direttiva 76/914/CEE del Consiglio"
)
DRIVERS_EN = (
    f"Directive 2003/59/EC {EP_EN} 15 July 2003 on the initial qualification and periodic training "
    "of drivers of certain road vehicles for the carriage of goods or passengers, amending Council "
    "Regulation (EEC) No 3820/85 and Council Directive 91/439/EEC and repealing Council Directive "
    "76/914/EEC"
)
MIRRORS = (
    f"Direttiva 2003/97/CE {EP_IT} 10 novembre 2003, concernente il ravvicinamento delle "
    "legislazioni degli Stati membri relative all'omologazione dei dispositivi per la visione "
    "indiretta e dei veicoli muniti di tali dispositivi, che modifica la direttiva 70/156/CEE e "
    "abroga la direttiva 71/127/CEE"
)
ENERGY_USE = (
    f"Direttiva 2006/32/CE {EP_IT} 5 aprile 2006 , concernente l'efficienza degli usi finali "
    "dell'energia e i servizi energetici e recante abrogazione della direttiva 93/76/CEE del "
    "Consiglio"
)
BUSINESS_REGISTERS = (
    f"Regolamento (CE) n. 177/2008 {EP_IT} 20 febbraio 2008 , che istituisce un quadro comune per i "
    "registri di imprese utilizzati a fini statistici e abroga il regolamento (CEE) n. 2186/93 del "
    "Consiglio"
)
SEVESO = (
    f"Direttiva 2012/18/UE {EP_IT} 4 luglio 2012 , sul controllo del pericolo di incidenti "
    "rilevanti connessi con sostanze pericolose, recante modifica e successiva abrogazione della "
    "direttiva 96/82/CE del Consiglio"
)
ENERGY_PROJECTS = (
    f"Regolamento (UE) n. 256/2014 {EP_IT} 26 febbraio 2014 , sulla comunicazione alla Commissione "
    "di progetti di investimento nelle infrastrutture per l’energia nell’Unione europea che "
    "sostituisce il regolamento (UE, Euratom) n. 617/2010 del Consiglio e abroga il regolamento "
    "(CE) n. 736/96 del Consiglio"
)
ENGINES = (
    f"Regolamento (UE) 2016/1628 {EP_IT} 14 settembre 2016, relativo alle prescrizioni in materia "
    "di limiti di emissione di inquinanti gassosi e particolato inquinante e di omologazione per i "
    "motori a combustione interna destinati alle macchine mobili non stradali, e che modifica i "
    "regolamenti (UE) n. 1024/2012 e (UE) n. 167/2013 e modifica e abroga la direttiva 97/68/CE"
)
RESERVATIONS_EN = (
    f"Regulation (EC) No 80/2009 {EP_EN} 14 January 2009 on a Code of Conduct for computerised "
    "reservation systems and repealing Council Regulation (EEC) No 2299/89"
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


GDPR_SHORT = "Regolamento (UE) 2016/679, che abroga la direttiva 95/46/CE"
GDPR_EN = "Regulation (EU) 2016/679, repealing Directive 95/46/EC"
GDPR_EN_ON_TWO_LINES = GDPR_EN.replace("repealing ", "repealing\n")
NIS2_DECREE = "D.Lgs. 138/2024, di recepimento della direttiva (UE) 2022/2555"


@pytest.mark.parametrize(
    ("text", "act"),
    [
        (f"{GDPR_SHORT}, all'art. 33", "32016R0679"),
        (f"{GDPR_EN}, Article 33(1)", "32016R0679"),
        (f"{GDPR_EN}, Article 33 thereof", "32016R0679"),
        ("Regulation (EU) 2016/679 (repealing Directive 95/46/EC), Article 33", "32016R0679"),
        ("The GDPR, which repealed Directive 95/46/EC, Article 33", "32016R0679"),
        ("Il GDPR, che ha abrogato la direttiva 95/46/CE, art. 33", "32016R0679"),
        ("Il GDPR prevede all'art. 94, che abroga la direttiva 95/46/CE, la data", "32016R0679"),
        (f"Visto il {GDPR.partition(' (regolamento')[0]}, in particolare l'art. 9", "32016R0679"),
        (f"Il {EIDAS}, art. 25, par. 2", "32014R0910"),
        (f"La {NIS2}, art. 21", "32022L2555"),
        (f"{NIS2_EN.partition(' (NIS')[0]}, Article 21(2)", "32022L2555"),
        ("L. 52/1996, recante attuazione della direttiva 93/13/CEE, art. 25", "IT:legge:1996:52"),
        (f"{NIS2_DECREE}, art. 25", "IT:dlgs:2024:138"),
        (f"{NIS2_DECREE} (NIS2), art. 25", "IT:dlgs:2024:138"),
        ("D.Lgs. 138/2024 (recepimento della direttiva NIS2), art. 25", "IT:dlgs:2024:138"),
        ("D.Lgs. 138/2024 (attuazione della NIS2), art. 25, comma 1", "IT:dlgs:2024:138"),
        ("D.Lgs. 125/2024, che attua la direttiva (UE) 2022/2464, art. 3", "IT:dlgs:2024:125"),
        (
            f"Il {GDPR_SHORT}, e il D.Lgs. 196/2003 valgono: si veda l'art. 2-ter",
            "IT:dlgs:2003:196",
        ),
        (f"{MARKET_ABUSE_EN}, Article 7", "32014R0596"),
        (f"{CUSTOMS_CODE_EN}, Article 5", "32026R2108"),
        (f"{SHIP_SAFETY_EN}, Article 3", "32006R0336"),
        ("Regulation (EU) 2023/1230, replacing Directive 2006/42/EC, Article 10", "32023R1230"),
        (
            "Regulation (EU) 2023/1230 laying down a machinery code and repealing Directive "
            "2006/42/EC, Article 10",
            "32023R1230",
        ),
        # Other words that say it.
        ("Il GDPR, che sostituisce la direttiva 95/46/CE, art. 33", "32016R0679"),
        ("The GDPR, which repeals Directive 95/46/EC, Article 33", "32016R0679"),
        ("The GDPR, which has replaced Directive 95/46/EC, Article 33", "32016R0679"),
        ("Il GDPR, che disciplina i dati e abroga la direttiva 95/46/CE, art. 33", "32016R0679"),
        (
            "Regulation (EU) 2016/679 (GDPR), which protects data and repeals Directive 95/46/EC, "
            "Article 33",
            "32016R0679",
        ),
        ("D.Lgs. 206/2005, in attuazione della direttiva 93/13/CEE, art. 33", "IT:dlgs:2005:206"),
        ("D.Lgs. 17/2010, attuazione della direttiva 2006/42/CE, art. 3", "IT:dlgs:2010:17"),
        ("D.Lgs. 138/2024 attuativo della direttiva (UE) 2022/2555, art. 25", "IT:dlgs:2024:138"),
        ("D.Lgs. 138/2024 (decreto NIS), che recepisce la NIS2, art. 25", "IT:dlgs:2024:138"),
        ("D.Lgs. 138/2024, che ha recepito la NIS2, art. 25", "IT:dlgs:2024:138"),
        ("D.Lgs. 138/2024, transposing Directive (EU) 2022/2555, Article 25", "IT:dlgs:2024:138"),
        ("D.Lgs. 101/2018, implementing the GDPR, Article 22", "IT:dlgs:2018:101"),
        (
            "D.Lgs. 138/2024, which transposes Directive (EU) 2022/2555, Article 25",
            "IT:dlgs:2024:138",
        ),
        (f"{NIS2_DECREE}, che abroga la direttiva (UE) 2016/1148, art. 25", "IT:dlgs:2024:138"),
        (
            "Codice dei contratti (D.Lgs. 36/2023), attuativo della direttiva 2014/24/UE, art. 94",
            "IT:dlgs:2023:36",
        ),
        (
            f"La direttiva (UE) 2022/2555 {EP_IT} 14 dicembre 2022, recante modifica del regolamento "
            "(UE) n. 910/2014 e della direttiva (UE) 2018/1972, che istituisce il codice delle "
            "comunicazioni elettroniche, e abroga la direttiva (UE) 2016/1148, art. 21",
            "32022L2555",
        ),
        (f"{DRIVERS}, art. 1", "32003L0059"),
        (
            "Regolamento (UE) 2023/1230, relativo alle macchine e che abroga e sostituisce la "
            "direttiva 2006/42/CE, art. 10",
            "32023R1230",
        ),
        (
            "Regulation (EU) 2023/1230 is the new Machinery Regulation replacing Directive "
            "2006/42/EC, Article 10",
            "32023R1230",
        ),
        (
            "Regulation (EU) 2024/2690 is the regulation that implements Directive (EU) 2022/2555, "
            "Article 21",
            "32022L2555",
        ),
        (
            "Si applicano il GDPR, la direttiva che sostituisce la direttiva 2002/58/CE, art. 5",
            "32002L0058",
        ),
        (
            "The GDPR is separate from any future measure repealing Directive 2002/58/EC, Article "
            "5(3)",
            "32002L0058",
        ),
        ("D.Lgs. 138/2024, norma di recepimento della direttiva NIS2, art. 25", "IT:dlgs:2024:138"),
        (
            "D.Lgs. 138/2024, che recepisce la direttiva NIS2 e abroga il D.Lgs. 65/2018, art. 25",
            "IT:dlgs:2024:138",
        ),
        (f"{DRIVERS_EN}, Article 1", "32003L0059"),
        (f"{MIRRORS}, art. 1", "32003L0097"),
        (f"{ENERGY_USE}, art. 1", "32006L0032"),
        (f"{BUSINESS_REGISTERS}, art. 1", "32008R0177"),
        (f"{SEVESO}, art. 1", "32012L0018"),
        (f"{ENERGY_PROJECTS}, art. 1", "32014R0256"),
        (f"{ENGINES}, art. 1", "32016R1628"),
        # More words that say what a decree puts into effect.
        (
            "D.Lgs. 138/2024, recante norme di attuazione della direttiva (UE) 2022/2555, art. 25",
            "IT:dlgs:2024:138",
        ),
        (
            "D.Lgs. 138/2024, pubblicato in G.U. n. 230, recante attuazione della direttiva (UE) "
            "2022/2555, art. 25",
            "IT:dlgs:2024:138",
        ),
        ("Il D.Lgs. 138/2024, emanato in attuazione della NIS2, all'art. 25", "IT:dlgs:2024:138"),
        (
            "Il codice civile, come modificato in attuazione della direttiva 86/653/CEE, art. 1751",
            "IT:cc",
        ),
        ("D.Lgs. 24/2023 - Attuazione della direttiva (UE) 2019/1937, art. 5", "IT:dlgs:2023:24"),
        ("D.Lgs. 138/2024, decreto di recepimento della NIS2, art. 25", "IT:dlgs:2024:138"),
        ("Il D.Lgs. 138/2024 è il decreto che recepisce la NIS2, art. 25", "IT:dlgs:2024:138"),
        (
            "Il D.Lgs. 138/2024, la legge italiana sulla cibersicurezza, che recepisce la NIS2, "
            "art. 25",
            "IT:dlgs:2024:138",
        ),
        (
            "Il D.Lgs. 24/2023, che disciplina le segnalazioni e attua la direttiva (UE) 2019/1937, "
            "all'art. 5",
            "IT:dlgs:2023:24",
        ),
        # The act called by its kind.
        ("Il GDPR, il regolamento che ha sostituito la direttiva 95/46/CE, art. 33", "32016R0679"),
        (
            "Il GDPR è il nuovo regolamento europeo che ha sostituito la direttiva 95/46/CE, art. 33",
            "32016R0679",
        ),
        (
            "The GDPR is the EU regulation that replaced Directive 95/46/EC, Article 33",
            "32016R0679",
        ),
        (
            "Il GDPR, il regolamento europeo sulla protezione dei dati che ha sostituito la "
            "direttiva 95/46/CE, art. 33",
            "32016R0679",
        ),
        (
            "Il GDPR, in vigore dal 2018, che ha sostituito la direttiva 95/46/CE, art. 33",
            "32016R0679",
        ),
        (
            "Il D.Lgs. 36/2023 è la legge che ha sostituito il D.Lgs. 50/2016, art. 94",
            "IT:dlgs:2023:36",
        ),
        (
            "Regulation (EU) 2023/1230, the Machinery Regulation, which replaces Directive "
            "2006/42/EC, Article 10",
            "32023R1230",
        ),
        (
            "Il GDPR, la legge europea che ha sostituito la direttiva 95/46/CE, art. 33",
            "32016R0679",
        ),
        # Another law, that puts the directive into effect or repeals it: of the directive.
        ("La società applica il D.Lgs. 138/2024 in attuazione della NIS2, art. 21", "32022L2555"),
        (
            "Si applica il D.Lgs. 138/2024 e la legge di attuazione della NIS2, art. 21",
            "32022L2555",
        ),
        ("Vale il D.Lgs. 138/2024 con la legge che recepisce la NIS2, art. 21", "32022L2555"),
        (
            "Oltre al D.Lgs. 138/2024, la legge italiana, che recepisce la direttiva (UE) 2016/680, "
            "art. 10",
            "32016L0680",
        ),
        (
            "Il regolamento di esecuzione (UE) 2024/2690, che fissa i requisiti e attua la "
            "direttiva (UE) 2022/2555, art. 21, par. 5",
            "32022L2555",
        ),
        (
            "Under the GDPR, the ePrivacy Regulation replacing Directive 2002/58/EC, Article 5(3)",
            "32002L0058",
        ),
        (
            "Il GDPR è diverso dal regolamento che sostituisce la direttiva 2002/58/CE, art. 5",
            "32002L0058",
        ),
        (
            "Il GDPR non parla dell'atto che sostituisce la direttiva 2002/58/CE, art. 5",
            "32002L0058",
        ),
        (
            "Oltre al GDPR si applica la legge che attua la direttiva 2002/58/CE, art. 5, par. 3",
            "32002L0058",
        ),
        (
            "In addition to the GDPR, the national laws transposing Directive 2002/58/EC, Article 5(3)",
            "32002L0058",
        ),
        ("Il GDPR e il decreto che attua la direttiva (UE) 2016/680, art. 10", "32016L0680"),
        ("- GDPR\n- decreto che recepisce la direttiva (UE) 2019/1937, art. 8", "32019L1937"),
        ("Oltre al GDPR, la legge che abroga la direttiva 95/46/CE, art. 7", "31995L0046"),
        (
            "Oltre al GDPR, la legge italiana, che abroga la direttiva 95/46/CE, art. 7",
            "31995L0046",
        ),
        (
            "Oltre al GDPR il decreto in vigore, che abroga la direttiva 95/46/CE, art. 7",
            "31995L0046",
        ),
        (
            "Oltre al GDPR, il decreto sulla protezione dei dati nelle scuole, che abroga la "
            "direttiva 95/46/CE, art. 7",
            "31995L0046",
        ),
        (
            "Oltre al GDPR, la nuova legge sulla protezione dei dati nelle scuole, che abroga la "
            "direttiva 95/46/CE, art. 7",
            "31995L0046",
        ),
        ("GDPR e legge nazionale che abroga la direttiva 95/46/CE, art. 7", "31995L0046"),
        ("Visti il GDPR, la legge che abroga la direttiva 95/46/CE, art. 7", "31995L0046"),
        (
            "Visti il GDPR, il decreto legislativo che abroga la direttiva 95/46/CE, art. 7",
            "31995L0046",
        ),
        ("Il GDPR e il regolamento che sostituisce la direttiva 2002/58/CE, art. 5", "32002L0058"),
        (
            "Accanto al GDPR, il regolamento che sostituisce la direttiva 2002/58/CE, art. 5",
            "32002L0058",
        ),
        (
            "Insieme al GDPR, il regolamento che sostituisce la direttiva 2002/58/CE, art. 5",
            "32002L0058",
        ),
        (
            "Besides the GDPR, the regulation replacing Directive 2002/58/EC, Article 5",
            "32002L0058",
        ),
        (
            "Alongside the GDPR, the regulation replacing Directive 2002/58/EC, Article 5",
            "32002L0058",
        ),
        (
            "In addition to the GDPR, the regulation replacing Directive 2002/58/EC, Article 5",
            "32002L0058",
        ),
        (
            "Together with the GDPR, the regulation replacing Directive 2002/58/EC, Article 5",
            "32002L0058",
        ),
        # Another sentence, or another paragraph.
        (
            "Si applica il GDPR. La norma che abroga la direttiva 95/46/CE, art. 7, è chiara",
            "31995L0046",
        ),
        ("Fonti: GDPR\n\nAtto che abroga la direttiva 95/46/CE, art. 7", "31995L0046"),
        # The name of a law in the title itself.
        (f"{RESERVATIONS}, art. 11", "32009R0080"),
        (
            "Il regolamento (CE) n. 80/2009, relativo a un codice di comportamento e che abroga il "
            "regolamento (CEE) n. 2299/89, art. 11",
            "32009R0080",
        ),
        (f"{RESERVATIONS_EN}, Article 11", "32009R0080"),
        ("Si applica il GDPR. Che abroghi la direttiva 95/46/CE, art. 7, è certo", "31995L0046"),
        (
            "Oltre al GDPR, il decreto che tutela i dati e abroga la direttiva 95/46/CE, art. 7",
            "31995L0046",
        ),
        (
            "Oltre al GDPR, il regolamento ePrivacy che sostituisce la direttiva 2002/58/CE, art. 5, "
            "par. 3",
            "32002L0058",
        ),
        (
            "Oltre al GDPR, il regolamento europeo sulle comunicazioni che sostituisce la direttiva "
            "2002/58/CE, art. 5, par. 3",
            "32002L0058",
        ),
        (
            "Alongside the GDPR, the ePrivacy Regulation replacing Directive 2002/58/EC, Article 5(3)",
            "32002L0058",
        ),
        (
            "Oltre al GDPR, la proposta di regolamento sulla vita privata e che abroga la direttiva "
            "2002/58/CE, art. 5, par. 3",
            "32002L0058",
        ),
        # An act of the Union that puts another into effect quotes its articles.
        (
            "Il regolamento di esecuzione (UE) 2024/2690, che attua la direttiva (UE) 2022/2555, "
            "art. 21, par. 5",
            "32022L2555",
        ),
        (
            "Implementing Regulation (EU) 2024/2690, implementing the NIS2 Directive, Article 21(5)",
            "32022L2555",
        ),
        # Not the title of the decree: what it says.
        (
            "Il D.Lgs. 138/2024 fissa le modalità di attuazione della direttiva (UE) 2022/2555, "
            "art. 21",
            "32022L2555",
        ),
        # An act at the end of a list that repeals another one by itself: not of the first act.
        (f"Visti il {DSA}, e il {GDPR_SHORT}: art. 33", None),
        (
            f"Visti il {DSA}, e il {GDPR_SHORT}: l'art. 33 del regolamento (UE) 2016/679",
            "32016R0679",
        ),
        (
            f"Visti il {DSA.partition(' (regolamento')[0]}, e il regolamento (UE) 2016/679, che "
            "disciplina i dati e abroga la direttiva 95/46/CE, in particolare l'art. 33",
            None,
        ),
        (
            f"Visti il regolamento (UE) 2022/2065 {EP_IT} 19 ottobre 2022, e il regolamento (UE) "
            "2016/679, che disciplina i dati e abroga la direttiva 95/46/CE, in particolare l'art. 33",
            "32016R0679",
        ),
        # Seen first, then another act that applies.
        ("Visto il D.Lgs. 196/2003, si applica il GDPR, in particolare l'art. 9", "32016R0679"),
        # The article says that it is the other act's, or is written as only acts of the Union are.
        (f"Il {GDPR_SHORT}, il cui art. 7 era simile", "31995L0046"),
        (f"Il {GDPR_SHORT}: l'art. 7 della direttiva 95/46/CE era simile", "31995L0046"),
        (f"{NIS2_DECREE}, art. 21, par. 2", "32022L2555"),
        (f"Vale il GDPR.\n\n{NIS2_DECREE}, art. 21, par. 2", "32022L2555"),
        # Not a title: a verb of the sentence, two sentences, two paragraphs, words too far.
        ("Il D.Lgs. 36/2023 abroga il D.Lgs. 50/2016, art. 80", "IT:dlgs:2016:50"),
        ("Si applica il GDPR. La legge che abroga la direttiva 95/46/CE, art. 7", "31995L0046"),
        ("Regole del GDPR\n\nLegge che abroga la direttiva 95/46/CE, art. 7", "31995L0046"),
        (f"Il GDPR {'e così via ' * 90}che abroga la direttiva 95/46/CE, art. 7", "31995L0046"),
        ("In attuazione della direttiva (UE) 2022/2555, art. 21, c'è un piano", "32022L2555"),
    ],
)
def test_an_article_after_a_title(text, act):
    ref = extract_references(f"{text}.")[-1]
    assert (ref.act.key if ref.act else None) == act
    # An act that repeals another, or puts it into national law, does not amend it.
    assert ref.amended_by is None


@pytest.mark.parametrize(
    "words",
    [
        *("è", "e'", "è diventato", "è stato", "è ora", "costituisce", "rappresenta"),
        *(", cioè", ", ossia", ", vale a dire", ", noto come", "is", "was", "became"),
        *(", known as", ", namely"),
    ],
)
def test_the_act_called_a_law(words):
    """NIS2 is no "legge" for the check, but these words say that it is the one meant."""
    ref = extract_references(
        f"NIS2{'' if words[0] == ',' else ' '}{words} the law that replaced Directive (EU) "
        "2016/1148. Article 23 sets the deadlines."
    )[-1]
    assert ref.act.key == "32022L2555"


@pytest.mark.parametrize(
    "title",
    [
        *("Regolamento recante attuazione della", "regolamento di attuazione della"),
        *("Regolamento recante norme di attuazione della", "regolamento per l'attuazione della"),
        *("Regolamento concernente l'attuazione della", "regolamento attuativo della"),
        *("il regolamento che attua la", "norme di attuazione della", "testo unico che attua la"),
        *("Disposizioni per l'attuazione della", "modalità di attuazione della"),
        "misure per il recepimento della",
    ],
)
@pytest.mark.parametrize(("opens", "closes"), [(", ", ""), (" (", ")")])
def test_an_article_after_the_title_of_a_decree(title, opens, closes):
    """The one of D.P.R. 357/1997 is "Regolamento recante attuazione della direttiva 92/43/CEE"."""
    text = f"D.P.R. 357/1997{opens}{title} direttiva 92/43/CEE{closes}, art. 5."
    assert extract_references(text)[-1].act.key == "IT:dpr:1997:357"


@pytest.mark.parametrize(
    "law",
    [
        *("la normativa", "una disciplina", "il provvedimento", "la norma", "un atto", "un testo"),
        *("lo strumento", "la regolamentazione", "una misura", "il quadro", "la riforma"),
        *("the national laws", "the new rules", "the Act", "the statute", "the text"),
        *("the legislation", "the framework", "a new instrument", "the measure", "the reform"),
    ],
)
def test_another_law_whatever_it_is_called(law):
    english = law.split()[0] in ("the", "a")
    says = (
        "replacing Directive 2002/58/EC" if english else "che sostituisce la direttiva 2002/58/CE"
    )
    ref = extract_references(f"GDPR + {law} {says}, art. 5.")[-1]
    assert ref.act.key == "32002L0058"


@pytest.mark.parametrize(
    "ended",
    [
        *("che abroga la", "che ha abrogato la", "che sostituisce la", "che ha sostituito la"),
        *("che ha formalmente abrogato la", "that repealed"),
        *("which repeals", "which has repealed", "that replaces", "which replaced the old"),
        *("which supersedes", "that superseded", "which has formally replaced"),
        *("which repealed and replaced", "che abroga e sostituisce la"),
    ],
)
@pytest.mark.parametrize("also", ["", "si applica dal 2024 e ", "has applied since 2024 and "])
def test_every_verb_of_an_act_that_ended_another(ended, also):
    that, verb = ended.split(" ", 1)
    ref = extract_references(f"NIS2, {that} {also}{verb} direttiva (UE) 2016/1148, art. 23.")[-1]
    assert ref.act.key == "32022L2555"


@pytest.mark.parametrize(
    "ending",
    [
        *(
            "abrogando la",
            "sostituendo la",
            "recante abrogazione della",
            "repealing",
            "superseding",
        ),
        *("replacing the old Council", "replacing the former 2016 EU NIS"),
    ],
)
def test_every_word_of_a_title_that_ends_an_act(ending):
    ref = extract_references(f"NIS2, {ending} direttiva (UE) 2016/1148, art. 23.")[-1]
    assert ref.act.key == "32022L2555"


@pytest.mark.parametrize(
    "says",
    [
        *("without repealing", "but not replacing", "pur non abrogando la"),
        *("replacing parts of", "abrogando alcune norme della"),
    ],
)
def test_an_article_after_an_act_that_was_not_ended(says):
    ref = extract_references(f"The GDPR applies {says} direttiva 2002/58/CE, art. 5(3).")[-1]
    assert ref.act.key == "32002L0058"


@pytest.mark.parametrize(
    "says",
    [
        *("ha abrogato la", "ha sostituito la precedente", "ha preso il posto della", "supera la"),
        *(", a differenza della", ", rispetto alla", ", successore della", ", che segue la"),
        *("replaced", "replaced the 1995 Data Protection", "goes further than", ", unlike"),
        "applies since 2018, in place of the old EU Data Protection",
        "ha sostituito la vecchia\n",
    ],
)
@pytest.mark.parametrize(
    "then",
    [
        *(" e all'art. 33 parla di notifica", ", all'art. 33 parla di notifica", " all'art. 33"),
        *(": l'art. 33 parla di notifica", ": Article 33 is on breaches", ", in Article 33"),
        *(". L'art. 33 parla di notifica", ".\n\nNotifica (art. 33)", " (vedi art. 33)"),
        *(
            "; l'art. 33 parla di notifica",
            ", modificata nel 2003, e parla di notifica all'art. 33",
        ),
    ],
)
def test_an_article_near_an_old_act_named_after_another_one(says, then):
    """Directive 95/46/EC is named to say something of the GDPR: the article is of the GDPR."""
    space = "" if says[0] == "," else " "
    ref = extract_references(f"Il GDPR{space}{says} direttiva 95/46/CE{then}.")[-1]
    assert ref.act.key == "32016R0679"


@pytest.mark.parametrize(
    ("text", "act"),
    [
        # Written at the old act.
        ("Il GDPR ha sostituito la direttiva 95/46/CE, art. 7", "31995L0046"),
        ("Il GDPR riprende la direttiva 95/46/CE (art. 7)", "31995L0046"),
        ("Il GDPR riprende l'art. 7 della direttiva 95/46/CE", "31995L0046"),
        # The only act named, or the only one in its sentence.
        ("La direttiva 93/13/CEE vale per i consumatori. L'art. 3 dice quali", "31993L0013"),
        ("Vale il GDPR. La direttiva 93/13/CEE dice all'art. 3 quali clausole", "31993L0013"),
        ("Il GDPR vale ancora; la direttiva 93/13/CEE dice all'art. 3 quali", "31993L0013"),
        ("Fonte: GDPR\n\nLa direttiva 93/13/CEE dice all'art. 3 quali clausole", "31993L0013"),
        (
            f"Il GDPR {'tutela le persone e ' * 46} cita la direttiva 93/13/CEE all'art. 3",
            "31993L0013",
        ),
        # Far from both, in one sentence.
        (
            f"Il GDPR {'tutela le persone e ' * 40} segue la direttiva 95/46/CE; all'art. 33",
            "32016R0679",
        ),
        (
            f"Il GDPR segue la direttiva 95/46/CE {'e tutela le persone ' * 20}, dice l'art. 33",
            "32016R0679",
        ),
        # Another sentence of the same line, or of another paragraph.
        ("Il GDPR vale dal 2018. Prima c'era la direttiva 95/46/CE. L'art. 33 parla", "32016R0679"),
        ("Vale il GDPR.\n\nViene dopo la direttiva 95/46/CE. L'art. 33 parla", None),
        # Two old acts after the other one.
        (
            "Il GDPR, a differenza delle direttive 95/46/CE e 97/66/CE, all'art. 33 parla",
            "32016R0679",
        ),
        (
            "Il GDPR ha sostituito la direttiva 95/46/CE, modificata dal regolamento (CE) n. "
            "1882/2003: l'art. 33 parla di notifica",
            "32016R0679",
        ),
        ("Il GDPR ha sostituito la direttiva 95/46/CE: l'art. 33 dello stesso", "32016R0679"),
        # The old act comes first.
        (
            "Rispetto alla direttiva 95/46/CE, il GDPR introduce all'art. 35 la valutazione",
            "32016R0679",
        ),
        (
            "Unlike Directive 95/46/EC, Regulation (EU) 2016/679 is direct (Article 35)",
            "32016R0679",
        ),
        (
            "In attuazione della direttiva 93/13/CEE il D.Lgs. 206/2005 dice all'art. 33",
            "IT:dlgs:2005:206",
        ),
        ("La direttiva 95/46/CE è stata sostituita dal GDPR.\n\nL'art. 33 parla", "32016R0679"),
        ("La direttiva 95/46/CE era del 1995. Ora vale il GDPR.\n\nL'art. 33 parla", None),
        (
            "La direttiva 93/13/CEE dice all'art. 3 quali clausole sono abusive secondo il diritto "
            "dell'Unione, che chiede agli Stati di vietarle, e l'Italia la recepisce con il D.Lgs. "
            "206/2005",
            "31993L0013",
        ),
        (
            "In attuazione della direttiva 89/391/CEE vale il D.Lgs. 81/2008.\n\nL'art. 6, par. 3, "
            "lett. a), parla dei rischi",
            "31989L0391",
        ),
        (
            "D.P.R. 357/1997 - Regolamento recante attuazione della direttiva 92/43/CEE, art. 5",
            "IT:dpr:1997:357",
        ),
        # In brackets, with the article outside them: of the act before the brackets.
        ("Vale il D.Lgs. 206/2005 (che attua la direttiva 93/13/CEE), art. 33", "IT:dlgs:2005:206"),
        ("Vale il D.Lgs. 206/2005 (direttiva 93/13/CEE), art. 33", "IT:dlgs:2005:206"),
        ("Vale il D.Lgs. 206/2005 [e la direttiva 93/13/CEE], art. 33", "IT:dlgs:2005:206"),
        ("Vale il D.Lgs. 206/2005 (direttiva 93/13/CEE). L'art. 33 dice quali", "IT:dlgs:2005:206"),
        ("Vale il D.Lgs. 206/2005 (direttiva 93/13/CEE, art. 3)", "31993L0013"),
        # Too far from it: a PDF gives the cells of a table one after the other.
        (
            f"Vale il GDPR. Clausole: direttiva 93/13/CEE {'contratti con i consumatori ' * 8} art. 5",
            "32016R0679",
        ),
        # After an article written at the old act.
        (
            "D.Lgs. 206/2005, art. 52 (prima: direttiva 97/7/CE, art. 6), salvo l'art. 59",
            "IT:dlgs:2005:206",
        ),
        ("Il GDPR riprende l'art. 7 della direttiva 95/46/CE. L'art. 6 elenca", "32016R0679"),
        # The old act is alone in its sentence, and the article is in the next one.
        (
            "GDPR applies now. Before it there was Directive 95/46/EC. Article 33 is new",
            "32016R0679",
        ),
        (
            "Il D.Lgs. 196/2003, come modificato dal D.Lgs. 101/2018, vale ancora. Prima c'era la "
            "direttiva 95/46/CE. L'art. 2-ter riguarda i compiti di interesse pubblico",
            "IT:dlgs:2003:196",
        ),
        (
            "Il D.Lgs. 138/2024, di recepimento della direttiva NIS2, vale dal 2024. Prima c'era la "
            "direttiva 95/46/CE. L'art. 25 fissa i termini",
            "IT:dlgs:2024:138",
        ),
        # Side by side: nothing says which one.
        ("Valgono la direttiva 93/13/CEE e il GDPR. L'art. 3 dice quali clausole", None),
        ("Valgono la direttiva 93/13/CEE, il GDPR e il codice civile. L'art. 3 dice", None),
        ("Valgono il GDPR e la direttiva 93/13/CEE. L'art. 3 dice quali clausole", None),
        ("Valgono il GDPR, la direttiva 93/13/CEE e la direttiva 97/7/CE: l'art. 3 dice", None),
        # An act that amends, or that a title names, is not the other one.
        (
            "Il D.Lgs. 196/2003, come modificato dal D.Lgs. 101/2018, viene dalla direttiva "
            "95/46/CE. L'art. 2-ter riguarda i compiti di interesse pubblico",
            "IT:dlgs:2003:196",
        ),
        (
            "Il D.Lgs. 138/2024, di recepimento della direttiva NIS2, non cita la direttiva "
            "95/46/CE. L'art. 25 fissa i termini",
            "IT:dlgs:2024:138",
        ),
        # Written as only acts of the Union are, after a law of a State.
        ("Il D.Lgs. 206/2005 segue la direttiva 93/13/CEE: l'art. 3, par. 1, dice", "31993L0013"),
        # Acts that are not of the Union, or of 1999 and later: of the one named last.
        ("Al GDPR si affianca la direttiva 2002/58/CE. L'art. 5 è sui cookie", "32002L0058"),
        ("Al GDPR si affianca il D.Lgs. 385/1993. L'art. 117 è sui contratti", "IT:dlgs:1993:385"),
        (
            "Il D.Lgs. 36/2023 ha abrogato il D.Lgs. 50/2016. Per le gare già bandite resta l'art. 80",
            "IT:dlgs:2016:50",
        ),
        (
            "Il D.Lgs. 14/2019 ha sostituito il R.D. 267/1942. L'art. 67 disciplinava la revocatoria",
            "IT:rd:1942:267",
        ),
        ("Nothing in NIS2 replaces the GDPR. Article 33 still requires a notice", "32016R0679"),
        (
            "Regulation (EU) 2019/1020 partially replaced Regulation (EC) No 765/2008. Article 30 is "
            "on the CE marking",
            "32008R0765",
        ),
        ("L'art. 94 del D.Lgs. 36/2023 sostituisce il D.Lgs. 50/2016, art. 80", "IT:dlgs:2016:50"),
    ],
)
def test_an_article_near_two_acts_that_no_title_ties(text, act):
    ref = extract_references(f"{text}.")[-1]
    assert (ref.act.key if ref.act else None) == act


def test_an_article_after_a_title_and_an_act_that_amends():
    text = f"{NIS2_DECREE}, come modificato dal D.Lgs. 1/2025, e in particolare l'art. 25."
    ref = extract_references(text)[-1]
    assert (ref.act.key, ref.amended_by.key) == ("IT:dlgs:2024:138", "IT:dlgs:2025:1")


def test_an_article_after_a_title_that_only_amends():
    """It is of the act amended, as before."""
    text = "La direttiva (UE) 2022/2464, che modifica la direttiva 2013/34/UE, art. 19 bis."
    ref = extract_references(text)[-1]
    assert ref.act.key == "32013L0034"


@pytest.mark.parametrize(
    ("opening", "then", "act"),
    [
        (f"Informativa resa ai sensi del {GDPR}.", "si applica l'art. 33", "32016R0679"),
        (f"Informativa resa ai sensi del {GDPR_SHORT}.", "si applica l'art. 33", "32016R0679"),
        (f"Privacy notice. {GDPR_EN}.", "Article 33 applies", "32016R0679"),
        (f"Privacy notice. {GDPR_EN_ON_TWO_LINES}.", "Article 33", "32016R0679"),
        (f"Procedura ai sensi della {NIS2}.", "si applica l'art. 21", "32022L2555"),
        (f"{NIS2_DECREE}.", "si applica l'art. 25", "IT:dlgs:2024:138"),
        (f"{NIS2_DECREE}.", "si applica l'art. 21, par. 2", "32022L2555"),
        (f"{NIS2_DECREE}.", "si applica l'art. 21 della direttiva", "32022L2555"),
        (
            "Direttiva 2011/83/UE, che abroga la direttiva 97/7/CE.",
            "l'art. 9 della direttiva",
            "32011L0083",
        ),
        (
            "Direttiva 2011/83/UE, che abroga la direttiva 97/7/CE.",
            "l'art. 9, par. 1, della direttiva",
            "32011L0083",
        ),
        (
            "Direttiva 2011/83/UE, che modifica il regolamento (CE) n. 2006/2004 e che abroga la direttiva 97/7/CE.",
            "l'art. 9 della direttiva",
            "32011L0083",
        ),
        # The line that opens a list, in a document that names one more act.
        (
            f"Vale il D.Lgs. 196/2003.\n\nIl {GDPR_SHORT}, chiede di:",
            "- notificare (art. 33)",
            "32016R0679",
        ),
        (
            "Vale il D.Lgs. 196/2003.\n\nIl GDPR ha sostituito la direttiva 95/46/CE e chiede di:",
            "- notificare (art. 33)",
            "32016R0679",
        ),
        # Two acts that apply: the check does not choose.
        ("Valgono il GDPR e il D.Lgs. 196/2003.", "si applica l'art. 33", None),
    ],
)
def test_an_article_later_in_a_document_that_quotes_a_title(opening, then, act):
    gap = "\n" if opening.endswith(":") else "\n\n"
    ref = extract_references(f"{opening}{gap}{then}.")[-1]
    assert (ref.act.key if ref.act else None) == act
