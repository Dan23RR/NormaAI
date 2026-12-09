"""scripts/verify_site_sources.py: the offline parts.

No network: the texts are small fixtures shaped like what Normattiva, CELLAR
and a PDF give. The checks that matter are the refusals: a changed number, the
right words in the wrong article or paragraph, words that are only in an
editorial note, an article in force from another date.
"""

import importlib.util
import json
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "verify_site_sources.py"
REGISTRY = (
    Path(__file__).resolve().parents[1]
    / "frontend"
    / "src"
    / "lib"
    / "verification"
    / "sources.json"
)


@pytest.fixture(scope="module")
def vss():
    spec = importlib.util.spec_from_file_location("verify_site_sources", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolves the annotations of a module through sys.modules.
    import sys

    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ARTICLE_HTML = """
<div class="bodyTesto">
  <h2 class="article-num-akn" id="art_25">Art. 25</h2>
  <div class="article-heading-akn">Obblighi in materia di notifica di incidente</div>
  <div class="art-commi-div-akn">
    <div class="art-comma-div-akn">
      <span class="comma-num-akn">1. </span><span class="art_text_in_comma">I soggetti notificano
      al CSIRT Italia ogni incidente, ai sensi dell'<a href="http://example.invalid/x">articolo 30</a>.
      <br></span>
    </div>
    <div class="art-comma-div-akn">
      <span class="comma-num-akn">2. </span><span class="art_text_in_comma">I soggetti trasmettono,
      comunque entro 24 ore da quando sono venuti a conoscenza dell'incidente, una pre-notifica.<br></span>
    </div>
    <div class="art-comma-div-akn">
      <span class="comma-num-akn">2-bis. </span><span class="art_text_in_comma">
        <div class="ins-akn" eId="ins_1">((La relazione finale e' trasmessa entro un mese.))</div>
      </span>
    </div>
  </div>
  <div class="note-akn">Note all'art. 25: <br> - Si riporta il testo: «entro 72 ore dalla
    conoscenza dell'incidente il soggetto invia una notifica completa».</div>
  <div class="art_aggiornamento-akn"><div class="art_aggiornamento_title-akn">AGGIORNAMENTO (1)</div>
    Il D.L. ha disposto che il termine e' di novanta giorni.</div>
</div>
"""

# Art. 1-bis of D.Lgs. 152/1997 as the Normattiva API serves it (text in force on
# 7 December 2026): comma 1, and comma 2 up to its list, whose letters a) to f)
# are left out, as are the title of the article and the links. The wording an
# amending act inserted at the start of comma 1 is a block of its own, so the
# number "1." stands alone on its line.
ART_1BIS_INSERTED_1 = (
    "Il datore di lavoro o il committente pubblico e privato e le piattaforme digitali come "
    "definite dall'articolo 3, comma 1, lettera a), del decreto legislativo di attuazione "
    "dell'articolo 11 della legge 13 giugno 2025, n. 91, sono tenuti"
)
ART_1BIS_COMMA_1 = (
    "a informare il lavoratore dell'utilizzo di sistemi decisionali o di monitoraggio "
    "integralmente automatizzati deputati a fornire indicazioni rilevanti ai fini della "
    "assunzione o del conferimento dell'incarico, della gestione o della cessazione del rapporto "
    "di lavoro, dell'assegnazione di compiti o mansioni nonch&egrave; indicazioni incidenti sulla "
    "sorveglianza, la valutazione, le prestazioni e l'adempimento delle obbligazioni contrattuali "
    "dei lavoratori. Resta fermo quanto disposto dall'articolo 4 della legge 20 maggio 1970, n. 300"
)
ART_1BIS_INSERTED_2 = (
    ", e l'adempimento degli obblighi informativi previsti dall'articolo 8 del decreto "
    "legislativo di attuazione dell'articolo 11 della legge 13 giugno 2025, n. 91, per le "
    "piattaforme digitali"
)
ART_1BIS_COMMA_2 = (
    "Ai fini dell'adempimento degli obblighi di cui al comma 1, il datore di lavoro o il "
    "committente &egrave; tenuto a fornire al lavoratore, unitamente alle informazioni di cui "
    "all' articolo 1, prima dell'inizio dell'attivit&agrave; lavorativa, le seguenti ulteriori "
    "informazioni:"
)
ART_1BIS_HTML = f"""
<div class="bodyTesto">
  <h2 class="article-num-akn" id="art_1-bis">Art. 1-bis</h2>
  <div class="art-commi-div-akn">
    <div class="art-comma-div-akn">
      <span class="comma-num-akn">1. </span><span class="art_text_in_comma">
        <div class="ins-akn" eId="ins_1">(({ART_1BIS_INSERTED_1}))</div>
        {ART_1BIS_COMMA_1}
        <div class="ins-akn" eId="ins_2">(({ART_1BIS_INSERTED_2}))</div>
        . <br>
      </span>
    </div>
    <div class="art-comma-div-akn"><div><div class="pointedList-first-akn">
      <span class="comma-num-akn">2. </span>{ART_1BIS_COMMA_2} <br>
    </div></div></div>
  </div>
</div>
"""

# Art. 17 of D.Lgs. 125/2024 on Normattiva (text in force on 7 December 2026):
# commi 3 and 3-bis only, without the title of the article, its other commi and
# the link. Comma 3-bis, all inserted wording, has its number alone on its line too.
ART_17_COMMA_3 = (
    "Il decreto legislativo 30 dicembre 2016, n. 254, &egrave; abrogato a decorrere dalla data "
    "di entrata in vigore del presente decreto."
)
ART_17_COMMA_3_BIS = (
    "In deroga ai commi precedenti, per gli esercizi finanziari aventi inizio tra il 1&deg; "
    "gennaio 2026 e il 31 dicembre 2027, il presente decreto non si applica in ogni caso alle "
    "imprese che, su base individuale o, ove applicabile, su base consolidata, presentano ricavi "
    "netti delle vendite e delle prestazioni non superiori a euro 450.000.000 ovvero un numero "
    "medio di dipendenti occupati durante l'esercizio non superiore a 1.000. Resta fermo quanto "
    "previsto dall'articolo 5 del presente decreto per le imprese di paesi terzi."
)
ART_17_HTML = f"""
<div class="bodyTesto">
  <h2 class="article-num-akn" id="art_17">Art. 17</h2>
  <div class="art-commi-div-akn">
    <div class="art-comma-div-akn">
      <span class="comma-num-akn">3. </span><span class="art_text_in_comma">{ART_17_COMMA_3} <br>
      </span>
    </div>
    <div class="art-comma-div-akn">
      <span class="comma-num-akn">3-bis. </span><span class="art_text_in_comma">
        <div class="ins-akn" eId="ins_1">(({ART_17_COMMA_3_BIS}))</div>
      </span>
    </div>
  </div>
</div>
"""

# Annex III of the AI Act as CELLAR gives it (Italian, consolidated text of
# 27 July 2026, points 3 to 5, the subpoints of 3 and 5 left out): each point
# opens a line with its number.
ANNEX_III_IT = "\n".join(
    [
        "Annex III - Sistemi di IA ad alto rischio di cui all'articolo 6, paragrafo 2",
        "3. Istruzione e formazione professionale:",
        "4. Occupazione, gestione dei lavoratori e accesso al lavoro autonomo:",
        "a) i sistemi di IA destinati a essere utilizzati per l'assunzione o la selezione di "
        "persone fisiche, in particolare per pubblicare annunci di lavoro mirati, analizzare o "
        "filtrare le candidature e valutare i candidati;",
        "b) i sistemi di IA destinati a essere utilizzati per adottare decisioni riguardanti le "
        "condizioni dei rapporti di lavoro, la promozione o cessazione dei rapporti contrattuali "
        "di lavoro, per assegnare compiti sulla base del comportamento individuale o dei tratti e "
        "delle caratteristiche personali o per monitorare e valutare le prestazioni e il "
        "comportamento delle persone nell'ambito di tali rapporti di lavoro.",
        "5. Accesso a servizi privati essenziali e a prestazioni e servizi pubblici essenziali e "
        "fruizione degli stessi:",
    ]
)

# Art. 87 of the AI Act (same text): one paragraph, without a number.
ART_87_IT = (
    "Articolo 87\n"
    "Segnalazione delle violazioni e protezione delle persone segnalanti\n"
    "La direttiva (UE) 2019/1937 si applica alla segnalazione di violazioni del presente "
    "regolamento e alla protezione delle persone che segnalano tali violazioni."
)

# Art. 33 of REACH (Regulation (EC) No 1907/2006) as CELLAR gives it (Italian,
# consolidated text of 22 June 2026), paragraphs 1 and 2: each paragraph whole on
# its line, below a title that ends with "articoli", the products REACH is about.
REACH_33_IT = "\n".join(
    [
        "Articolo 33",
        "Obbligo di comunicare informazioni sulle sostanze presenti negli articoli",
        "1. Il fornitore di un articolo contenente una sostanza che risponde ai criteri di cui "
        "all'articolo 57 ed è stata identificata a norma dell'articolo 59, paragrafo 1, in "
        "concentrazioni superiori allo 0,1 % in peso/peso fornisce al destinatario dell'articolo "
        "informazioni, in possesso del fornitore, sufficienti a consentire la sicurezza d'uso "
        "dell'articolo e comprendenti, quanto meno, il nome della sostanza.",
        "2. Su richiesta di un consumatore, il fornitore di un articolo contenente una sostanza "
        "che risponde ai criteri di cui all'articolo 57 ed è stata identificata a norma "
        "dell'articolo 59, paragrafo 1, in concentrazioni superiori allo 0,1 % in peso/peso "
        "fornisce al consumatore informazioni, in possesso del fornitore, sufficienti a "
        "consentire la sicurezza d'uso dell'articolo e comprendenti, quanto meno, il nome della "
        "sostanza.",
    ]
)

# Art. 41 of the Accounting Directive (Directive 2013/34/EU) as CELLAR gives it
# (Italian, consolidated text of 18 March 2026), its first two definitions: one
# paragraph, without a number, that opens a numbered list with ":". The reader
# drops the space the XHTML has before the colon after each defined term.
ART_41_2013_34_IT = "\n".join(
    [
        "Articolo 41",
        "Definizioni relative alle relazioni sui pagamenti a favore dei governi",
        "Ai fini del presente capo si intende per:",
        "1. «impresa attiva nell'industria estrattiva»: impresa la cui attività comporta la "
        "ricerca, la prospezione, la scoperta, la coltivazione e l'estrazione da giacimenti di "
        "minerali, petrolio, gas naturale o altri materiali nell'ambito delle attività "
        "economiche di cui alla sezione B - divisioni 05-08, dell'allegato I del regolamento "
        "(CE) n. 1893/2006 del Parlamento europeo e del Consiglio, del 20 dicembre 2006, che "
        "definisce la classificazione statistica delle attività economiche NACE Revisione 2 (33);",
        "2. «impresa che utilizza aree forestali primarie»: impresa che svolge attività di cui "
        "alla sezione A - divisione 02, gruppo 02.2, dell'allegato I del regolamento (CE) n. "
        "1893/2006, in foreste primarie;",
    ]
)

# Annex V of the AI Act (same text as Annex III above), its opening and points 1
# and 2: an annex opens its numbered points with ":".
ANNEX_V_IT = "\n".join(
    [
        "Annex V - Dichiarazione di conformità UE",
        "La dichiarazione di conformità UE di cui all'articolo 47 deve contenere tutte le "
        "informazioni seguenti:",
        "1. il nome e il tipo del sistema di IA e qualsiasi ulteriore riferimento inequivocabile "
        "che ne consenta l'identificazione e la tracciabilità;",
        "2. il nome e l'indirizzo del fornitore o, ove applicabile, del suo rappresentante "
        "autorizzato;",
    ]
)

# Art. 3 of Regulation (EU) 2026/1744 as CELLAR gives it (English, the act as
# adopted), points (1) and (2) left out: an article that amends Regulation (EU)
# 2023/1230 and quotes paragraphs 2 and 3 of the new Art. 47 of that act. The
# quoted "2." opens with a quotation mark; "3." opens its line.
ART_3_2026_1744_EN = "\n".join(
    [
        "Article 3",
        "Amendments to Regulation (EU) 2023/1230",
        "Regulation (EU) 2023/1230 is amended as follows:",
        "(3) Article 47 is amended as follows:",
        "(a) paragraphs 2 and 3 are replaced by the following:",
        "‘2. The power to adopt delegated acts referred to in Article 6(2) and (11) and "
        "Article 7(2), shall be conferred on the Commission for a period of five years from "
        "19 July 2023. The power to adopt delegated acts referred to in Article 8, third "
        "paragraph, shall be conferred on the Commission for a period of five years from 27 "
        "July 2026. The Commission shall draw up a report in respect of the delegation of "
        "power not later than nine months before the end of the five-year period. The "
        "delegation of power shall be tacitly extended for periods of an identical duration, "
        "unless the European Parliament or the Council opposes such extension no later than "
        "three months before the end of each period.",
        "3. The delegation of power referred to in Article 6(2) and (11), Article 7(2) and "
        "Article 8, third paragraph, may be revoked at any time by the European Parliament "
        "or by the Council. A decision to revoke shall put an end to the delegation of the "
        "power specified in that decision. It shall take effect the day following the "
        "publication of the decision in the Official Journal of the European Union or at a "
        "later date specified therein. It shall not affect the validity of any delegated "
        "acts already in force.’",
    ]
)

# Art. 1 of D.Lgs. 208/2026 as the Normattiva reader gives it (text in force on
# 7 December 2026), from the end of the preamble of the decree, which stands
# above the heading of its Art. 1, to comma 1.
ART_1_208_2026 = "\n".join(
    [
        "Emana",
        "il seguente decreto legislativo:",
        "Art. 1",
        "Oggetto e finalità",
        "1. Il presente decreto attua la direttiva (UE) 2024/2831 del Parlamento europeo e "
        "del Consiglio, del 23 ottobre 2024, e introduce misure volte a migliorare le "
        "condizioni di lavoro e la protezione dei dati personali delle persone fisiche che "
        "svolgono un lavoro mediante piattaforme digitali, garantendo la corretta "
        "determinazione della loro situazione contrattuale, promuovendo la trasparenza, "
        "l'equità, la supervisione umana, la sicurezza e la responsabilità nella gestione "
        "algoritmica del lavoro mediante piattaforme digitali, anche in situazioni "
        "transfrontaliere, favorendo nel contempo una crescita equa e sostenibile delle "
        "piattaforme digitali, nel rispetto degli obiettivi di tutela delle persone che "
        "svolgono un lavoro mediante piattaforme digitali.",
    ]
)

# Annex VI of D.Lgs. 81/2008 as the Normattiva reader gives it (text in force on
# 7 December 2026), points 7 to 10, the subpoints of 8 left out: point 8 opens
# with "8.", the others without the full stop.
ANNEX_VI_81_2008 = "\n".join(
    [
        "7 Materie e prodotti infiammabili o esplodenti",
        "7.1. Per la lubrificazione delle macchine o parti di macchine o apparecchi in "
        "contatto con materie esplodenti o infiammabili, devono essere usati lubrificanti di "
        "natura tale che non diano luogo a reazioni pericolose in rapporto alla costituzione "
        "ed alle caratteristiche delle materie stesse.",
        "8. Impianti ed operazioni di saldatura o taglio ossiacetilenica, ossidrica, "
        "elettrica e simili",
        "9 Macchine utensili per legno e materiali affini",
        "La lavorazione di pezzi di piccole dimensioni alle macchine da legno, ancorchè "
        "queste siano provviste dei prescritti mezzi di protezione, deve essere effettuata "
        "facendo uso di idonee attrezzature quali portapezzi, spingitoi e simili.",
        "10 Macchine per filare e simili",
        "Il lavoratore che ha la responsabilità del funzionamento del filatoio automatico "
        "intermittente, prima di mettere in moto la macchina, deve assicurarsi che nessuna "
        "persona si trovi tra il carro mobile e il banco fisso dei cilindri alimentatori.",
    ]
)

# Art. 38 of the GDPR (Regulation (EU) 2016/679) as CELLAR gives the act as
# adopted (Italian), paragraphs 3 to 5: paragraph 4 opens without the full stop,
# which the consolidated text adds.
ART_38_2016_679_IT = "\n".join(
    [
        "Articolo 38",
        "Posizione del responsabile della protezione dei dati",
        "3. Il titolare del trattamento e il responsabile del trattamento si assicurano che "
        "il responsabile della protezione dei dati non riceva alcuna istruzione per quanto "
        "riguarda l'esecuzione di tali compiti. Il responsabile della protezione dei dati "
        "non è rimosso o penalizzato dal titolare del trattamento o dal responsabile del "
        "trattamento per l'adempimento dei propri compiti. Il responsabile della protezione "
        "dei dati riferisce direttamente al vertice gerarchico del titolare del trattamento "
        "o del responsabile del trattamento.",
        "4 Gli interessati possono contattare il responsabile della protezione dei dati per "
        "tutte le questioni relative al trattamento dei loro dati personali e all'esercizio "
        "dei loro diritti derivanti dal presente regolamento.",
        "5. Il responsabile della protezione dei dati è tenuto al segreto o alla "
        "riservatezza in merito all'adempimento dei propri compiti, in conformità del "
        "diritto dell'Unione o degli Stati membri.",
    ]
)

# Art. 6 of the AI Act as CELLAR gives it (Italian, consolidated text of 27 July
# 2026), paragraph 1 with its points and paragraph 1 quater left out: the number
# of an inserted paragraph, "1 bis.", stands alone on its line.
ART_6_IT = "\n".join(
    [
        "Articolo 6",
        "Regole di classificazione per i sistemi di IA ad alto rischio",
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
        "2. Oltre ai sistemi di IA ad alto rischio di cui al paragrafo 1, sono considerati "
        "ad alto rischio anche i sistemi di IA di cui all'allegato III.",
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
        "j), alla presentazione e all’informativa.",
        "5. Oltre agli importi rilevati in conformità del paragrafo 1, lettera c), punto ii), "
        "gli Stati membri possono autorizzare o prescrivere che si tenga conto di tutte le "
        "passività prevedibili e delle potenziali perdite che hanno origine nel corso "
        "dell'esercizio in questione o nel corso di un esercizio precedente, anche se tali "
        "passività o perdite sono note solo tra la data di chiusura del bilancio e la data di "
        "formazione del bilancio stesso.",
    ]
)

# What the reader takes for Art. 29 quinquies of Directive (EU) 2022/2464, as
# CELLAR gives it (Italian, consolidated text of 18 March 2026). Art. 1 of the
# directive amends Directive 2013/34/EU and quotes the articles it inserts, and
# the reader cuts at their headings: here the heading, the title and paragraph 1
# of the quoted Art. 29 quinquies, then, under point 13), the first two of the
# paragraphs it adds to Art. 34 of Directive 2013/34/EU. Only the first of them,
# "«4.", has the quotation mark.
CSRD_29_QUINQUIES_IT = "\n".join(
    [
        "Articolo 29 quinquies",
        "Formato elettronico unico di comunicazione",
        "1. Le imprese soggette agli obblighi di cui all'articolo 19 bis della presente "
        "direttiva redigono la relazione sulla gestione nel formato elettronico di "
        "comunicazione specificato all'articolo 3 del regolamento delegato (UE) 2019/815 "
        "(*20)della Commissione e marcano la loro rendicontazione di sostenibilità, comprese "
        "le informazioni di cui all'articolo 8 del regolamento (UE) 2020/852, conformemente "
        "al formato elettronico di comunicazione specificato nel detto regolamento delegato.",
        "13)",
        "l'articolo 34 è così modificato:",
        "c) sono aggiunti i paragrafi seguenti:",
        "«4.",
        "Gli Stati membri possono consentire che un prestatore indipendente di servizi di "
        "attestazione della conformità stabilito nel loro territorio rilasci l'attestazione "
        "di cui al paragrafo 1, secondo comma, lettera a bis), a condizione che tale "
        "prestatore indipendente di servizi di attestazione sia soggetto a obblighi "
        "equivalenti a quelli previsti dalla direttiva 2006/43/CE del Parlamento europeo e "
        "del Consiglio (*22) per quanto riguarda l'attestazione della conformità della "
        "rendicontazione di sostenibilità quale definita all'articolo 2, punto 22), di tale "
        "direttiva, in particolare agli obblighi in materia di:",
        "5. A decorrere dal 6 gennaio 2027, uno Stato membro che ha esercitato l'opzione "
        "prevista al paragrafo 4 (“Stato membro ospitante”) autorizza il prestatore "
        "indipendente di servizi di attestazione della conformità stabilito in uno Stato "
        "membro diverso dallo Stato membro ospitante (“Stato membro di origine”) a svolgere "
        "il lavoro finalizzato al rilascio di un'attestazione della conformità.",
    ]
)

# Art. 43 of D.Lgs. 138/2024 on Normattiva (text in force on 7 December 2026):
# comma 2 without its points a) and d); points b) and c) quote commi 8 and 8-bis
# of the act the comma amends. Comma 1 left out.
ART_43_138_2024 = "\n".join(
    [
        "Art. 43",
        "Modifiche normative",
        "2. Per assicurare la coerenza con gli obblighi di cui al capo IV e con le "
        "disposizioni di cui al capo V del presente decreto, all'articolo 1 del decreto-legge "
        "21 settembre 2019, n. 105, convertito, con modificazioni, dalla legge del 18 "
        "novembre 2019, n. 133, sono apportate le seguenti modificazioni:",
        "b) il comma 8 è sostituito dal seguente:",
        "«8. La notifica d'incidente ai sensi del comma 3, lettera a), effettuata dai "
        "soggetti inclusi nel perimetro di sicurezza nazionale cibernetica che rientrano "
        "nell'ambito di applicazione del decreto legislativo di recepimento della direttiva "
        "(UE) 2022/2555 assolve agli obblighi in materia di notifica di incidente di cui "
        "all'articolo 25 del decreto legislativo medesimo.»;",
        "c) dopo il comma 8, è inserito il seguente:",
        "«8-bis. Ai soggetti inclusi nel perimetro di sicurezza nazionale cibernetica che non "
        "sono individuati come soggetti essenziali o importanti ai sensi degli articoli 3 e 6 "
        "del decreto legislativo di recepimento della direttiva (UE) 2022/2555, si applicano "
        "gli obblighi di cui al capo IV e le attività ispettive e sanzionatorie di cui al "
        "capo V previste per i soggetti essenziali ai sensi del medesimo decreto legislativo, "
        "limitatamente ai sistemi informativi e di rete diversi da quelli inseriti "
        "nell'elenco delle reti, dei sistemi informativi e dei servizi informatici di cui "
        "all'articolo 1, comma 2, lettera b), del presente decreto. L'Agenzia per la "
        "cybersicurezza nazionale, sentito il tavolo interministeriale per l'attuazione del "
        "perimetro di sicurezza nazionale cibernetica, stabilisce con propria determina "
        "termini, modalità, specifiche e tempi graduali di implementazione degli obblighi di "
        "cui al presente comma.»;",
    ]
)

# Annex I of D.Lgs. 81/2008 on Normattiva (text in force on 7 December 2026), up
# to its third row: the rows of its table open with their number, without the
# full stop.
ANNEX_I_81_2008 = "\n".join(
    [
        "ALLEGATO I",
        "(articolo 14, comma 1)",
        "Fattispecie di violazione ai fini dell'adozione dei provvedimenti di cui all'articolo 14",
        "FATTISPECIE IMPORTO SOMMA AGGIUNTIVA",
        "1 Mancata elaborazione del documento di valutazione dei rischi Euro 2.500",
        "2 Mancata elaborazione del Piano di Emergenza ed evacuazione Euro 2.500",
        "3 Mancata formazione ed addestramento Euro 300 per ciascun lavoratore interessato",
    ]
)

# Annex XI of D.Lgs. 81/2008 on Normattiva (text in force on 7 December 2026), up
# to point 2: "28" alone on its line comes from "((28))" in the official page, a
# mark of the Normattiva text, not a point.
ANNEX_XI_81_2008 = "\n".join(
    [
        "ALLEGATO XI",
        "ELENCO DEI LAVORI COMPORTANTI RISCHI PARTICOLARI PER LA SICUREZZA E LA SALUTE DEI "
        "LAVORATORI",
        "1. Lavori che espongono i lavoratori a rischi di seppellimento o di sprofondamento a "
        "profondità superiore a m 1,5 o di caduta dall'alto da altezza superiore a m 2, se "
        "particolarmente aggravati dalla natura dell'attività o dei procedimenti attuati "
        "oppure dalle condizioni ambientali del posto di lavoro o dell'opera.",
        "1-bis. Lavori che espongono i lavoratori al rischio di esplosione derivante "
        "dall'innesco accidentale di un ordigno bellico inesploso rinvenuto durante le "
        "attività di scavo. (14)",
        "28",
        "2. Lavori che espongono i lavoratori a sostanze chimiche o biologiche che presentano "
        "rischi particolari per la sicurezza e la salute dei lavoratori oppure comportano "
        "un'esigenza legale di sorveglianza sanitaria.",
    ]
)

# Art. 7 of Law 68/1999 on Normattiva (text in force on 7 December 2026), up to
# comma 2: its inserted commi 1-bis and 1-ter open with their number and no full
# stop.
ART_7_68_1999 = "\n".join(
    [
        "Art. 7",
        "(Modalità delle assunzioni obbligatorie)",
        "1. Ai fini dell'adempimento dell'obbligo previsto dall'articolo 3, i datori di "
        "lavoro privati e gli enti pubblici economici assumono i lavoratori mediante "
        "richiesta nominativa di avviamento agli uffici competenti o mediante la stipula "
        "delle convenzioni di cui all'articolo 11. La richiesta nominativa può essere "
        "preceduta dalla richiesta agli uffici competenti di effettuare la preselezione "
        "delle persone con disabilità iscritte nell'elenco di cui all'articolo 8 che "
        "aderiscono alla specifica occasione di lavoro, sulla base delle qualifiche e "
        "secondo le modalità concordate dagli uffici con il datore di lavoro.",
        "1-bis Nel caso di mancata assunzione secondo le modalità di cui al comma 1 entro il "
        "termine di cui all'articolo 9, comma 1, gli uffici competenti avviano i lavoratori "
        "secondo l'ordine di graduatoria per la qualifica richiesta o altra specificamente "
        "concordata con il datore di lavoro sulla base delle qualifiche disponibili. Gli "
        "uffici possono procedere anche previa chiamata con avviso pubblico e con "
        "graduatoria limitata a coloro che aderiscono alla specifica occasione di lavoro.",
        "1-ter Il Ministero del lavoro e delle politiche sociali effettua uno specifico "
        "monitoraggio degli effetti delle previsioni di cui al comma 1 in termini di "
        "occupazione delle persone con disabilità e miglioramento dell'incontro tra domanda "
        "e offerta di lavoro. Da tale monitoraggio non derivano nuovi o maggiori oneri a "
        "carico della finanza pubblica.",
        "2. I datori di lavoro pubblici effettuano le assunzioni in conformità a quanto "
        "previsto dall'articolo 36, comma 2, del decreto legislativo 3 febbraio 1993, n. 29, "
        "come modificato dall'articolo 22, comma 1, del decreto legislativo 31 marzo 1998, "
        "n. 80, salva l'applicazione delle disposizioni di cui all'articolo 11 della "
        "presente legge. Per le assunzioni di cui all'articolo 36, comma 1, lettera a), del "
        "predetto decreto legislativo n. 29 del 1993, e successive modificazioni, i "
        "lavoratori disabili iscritti nell'elenco di cui all'articolo 8, comma 2, della "
        "presente legge hanno diritto alla riserva dei posti nei limiti della complessiva "
        "quota d'obbligo e fino al cinquanta per cento dei posti messi a concorso.",
    ]
)

ANNEX_LINES = [
    "ALLEGATO II",
    "Altri settori critici",
    "=====================================================================",
    "|    Settore     |   Sottosettore    |  Tipologia di soggetto  |",
    "+================+===================+=========================+",
    "|1. Servizi      |                   |Fornitori di servizi     |",
    "|postali e di    |                   |postali                  |",
    "|corriere        |                   |                         |",
    "+----------------+-------------------+-------------------------+",
    "|5. Fabbricazione|a) Fabbricazione di|Soggetti che fabbricano  |",
    "|                |dispositivi medici |dispositivi medici       |",
    "|                +-------------------+-------------------------+",
    "|                |b) Fabbricazione di|Imprese della divisione  |",
    "|                |computer           |26                       |",
    "+----------------+-------------------+-------------------------+",
]

# Annexes III and IV of D.Lgs. 138/2024 on Normattiva (text in force on 7 December
# 2026), line by line as the API serves them, typeset in 80 columns; the title of
# the decree above them is left out. Point 1 of Annex III holds lists numbered on
# their own; point 4 of Annex IV wraps, and its last line opens with "175.".
ANNEX_III_138 = [
    "                            ALLEGATO III ",
    "     Amministrazioni centrali, regionali, locali e di altro tipo ",
    " ",
    "1. Ai fini dell'articolo 3,  comma  6,  sono  individuatele  seguenti",
    "categorie: ",
    " ",
    "   a) amministrazioni centrali: ",
    "1) gli Organi costituzionali e di rilievo costituzionale; ",
    "2) la Presidenza del Consiglio dei ministri e i Ministeri; ",
    "3) le Agenzie fiscali; ",
    "4) le Autorit&agrave; amministrative indipendenti; ",
    " ",
    "   b) amministrazioni regionali: ",
    "1. le Regioni e le Province autonome. ",
    " ",
    "   c) amministrazioni locali ",
    "1. le Citt&agrave; metropolitane; ",
    "2. i Comuni con popolazione superiore a 100.000 abitanti; ",
    "3. i Comuni capoluoghi di regione; ",
    "4. le Aziende sanitarie locali. ",
    " ",
    "   d) altri soggetti pubblici: ",
    "1. gli Enti di regolazione dell'attivit&agrave; economica; ",
    "2. gli Enti produttori di servizi economici; ",
    "3. gli Enti a struttura associativa; ",
    "4. gli  Enti  produttori  di  servizi  assistenziali,  ricreativi   e",
    "   culturali; ",
    "5. gli Enti e le Istituzioni di ricerca; ",
    "6. gli Istituti zooprofilattici sperimentali. ",
]
ANNEX_IV_138 = [
    "                             ALLEGATO IV ",
    "                   Ulteriori tipologie di soggetti ",
    " ",
    "1. Soggetti che forniscono servizi di trasporto pubblico locale. ",
    "2. Istituti di istruzione che svolgono attivit&agrave; di ricerca. ",
    "3. Soggetti che svolgono attivit&agrave; di interesse culturale. ",
    "4. Societ&agrave; in house, societ&agrave; partecipate  e  societ&agrave;  a  controllo",
    "   pubblico, come definite nel decreto legislativo 19 agosto 2016, n.",
    "   175. ",
]

# The rule of a table drawn as in the annexes on Normattiva. The tables built with
# it hold placeholder words, not law: what they test is where a table stands and
# which of its cells holds a number.
RULE = "+----------------------+------------------------------+"


def _keep80(lines):
    """Typeset text as the Normattiva API serves an annex: one span per line."""
    spans = "".join(f'<span class="keep80">{line}</span><br>' for line in lines)
    return f'<div class="bodyTesto">{spans}</div>'


def test_normattiva_text_keeps_the_provision_and_drops_notes(vss):
    text = vss.normattiva_text(ARTICLE_HTML)
    lines = text.split("\n")
    assert "Art. 25" in lines
    # Inline links leave no stray space before the punctuation.
    assert "ai sensi dell'articolo 30." in text
    # Each paragraph starts its own line with its number, so its number can be read back.
    assert any(line.startswith("1. I soggetti notificano") for line in lines)
    assert any(line.startswith("2. I soggetti trasmettono") for line in lines)
    # Marks of amended wording are removed, the wording stays.
    assert "((" not in text and "))" not in text
    assert "La relazione finale e' trasmessa entro un mese." in text
    # Editorial notes and amendment notes are not the provision.
    assert "72 ore" not in text
    assert "novanta giorni" not in text


def test_html_lines_closes_a_skipped_element_at_its_own_end_tag(vss):
    lines = vss.html_lines(
        '<div><div class="note-akn"><p>nota <span>interna</div><p>dopo la nota</p></div>',
        ("note-akn",),
    )
    assert lines == ["dopo la nota"]


def test_table_columns_reads_each_column_top_to_bottom(vss):
    plain, columns = vss.table_columns(ANNEX_LINES)
    assert plain == ["ALLEGATO II", "Altri settori critici"]
    assert columns[0] == "Settore 1. Servizi postali e di corriere 5. Fabbricazione"
    assert columns[1] == (
        "Sottosettore a) Fabbricazione di dispositivi medici b) Fabbricazione di computer"
    )


def test_table_records_keep_a_numbered_sector_with_the_rows_it_spans(vss):
    # Read by column, "5. Fabbricazione" and its subsectors are in two different lines.
    assert vss.table_records(ANNEX_LINES) == [
        "1. Servizi postali e di corriere Fornitori di servizi postali",
        "5. Fabbricazione "
        "a) Fabbricazione di dispositivi medici b) Fabbricazione di computer "
        "Soggetti che fabbricano dispositivi medici Imprese della divisione 26",
    ]


def test_table_records_go_on_through_a_number_wrapped_in_a_cell(vss):
    lines = [
        RULE,
        "|4. Quarta riga, che   |Testo della quarta riga       |",
        "|rinvia al punto       |                              |",
        "|5. della stessa       |                              |",
        RULE,
        "|5. Quinta riga        |Testo della quinta riga       |",
        RULE,
    ]
    assert vss.table_records(lines) == [
        "4. Quarta riga, che rinvia al punto 5. della stessa Testo della quarta riga",
        "5. Quinta riga Testo della quinta riga",
    ]
    # A rule, or a line out of the table, ends the cell above it.
    for apart in (RULE, "Testo fuori dalla tabella"):
        assert vss.table_records([*lines[1:3], apart, lines[3]]) == [
            "4. Quarta riga, che rinvia al punto Testo della quarta riga",
            "5. della stessa",
        ], apart


def test_split_articles_cuts_at_article_headings(vss):
    text = "Determinazione\nIL DIRETTORE\nArticolo 1\n(Termini)\n1. Primo.\nArticolo 2\n1. Secondo."
    assert vss.split_articles(text) == [
        ("", "Determinazione\nIL DIRETTORE"),
        ("Art. 1", "Articolo 1\n(Termini)\n1. Primo."),
        ("Art. 2", "Articolo 2\n1. Secondo."),
    ]


def test_numbered_parts_reads_numbers_alone_on_their_line_and_inserted_numbers(vss):
    text = (
        "Articolo 8\nTitolo\n1. Primo.\n2. Secondo:\na) lettera;\n2 bis.\nInserito.\n"
        "3-ter.\nAltro.\n4a. Nuovo.\n1.1. Sottopunto.\n1.000 euro."
    )
    assert vss.numbered_parts(text) == [
        ("1", "1. Primo."),
        ("2", "2. Secondo:\na) lettera;"),
        ("2 bis", "2 bis.\nInserito."),
        ("3-ter", "3-ter.\nAltro."),
        # "1.1." opens a subpoint and "1.000" is an amount: neither starts a part.
        ("4a", "4a. Nuovo.\n1.1. Sottopunto.\n1.000 euro."),
    ]
    assert {vss.part_key(n) for n in ("2 bis", "2-bis", "2bis", "2 BIS")} == {"2bis"}


def test_numbered_parts_goes_on_through_a_wrapped_number(vss):
    text = "\n".join(
        [
            "ALLEGATO",
            "1. Primo punto, che rinvia al comma",
            "3. dello stesso testo e ai commi 4 e",
            "5. del medesimo.",
            "2. Secondo punto, che finisce con la parola punto.",
            "3. Terzo punto.",
        ]
    )
    # Where a line can end inside a sentence, a number after "comma" or after
    # "4 e" goes on with the line above; after a heading that is only a word, or
    # after a full stop, it opens a point.
    assert [number for number, _ in vss.numbered_parts(text, wrapped=True)] == ["1", "2", "3"]
    # Where each line is a whole paragraph (CELLAR), every number opens one.
    assert [number for number, _ in vss.numbered_parts(text)] == ["1", "3", "5", "2", "3"]


def test_opening_reads_what_a_line_asks_for_at_its_end(vss):
    asking = (
        "decreto 2016, n.",
        "dell'art.",
        "del par.",
        "al comma",
        "al punto",
        "dell'allegato",
        "il numero",
        "Article",
        "paragraph",
        "point",
        "Annex",
        "commi 1 e",
        "punti 2 o",
        "points 3 and",
        "paragraphs 4 or",
        "from 5 to",
        "dal 6 a",
    )
    for end in asking:
        assert vss.opening("7. Testo.", f"Testo che finisce con {end}") is None, end
    # A plural word asks for a list; "presente" and "this" name the word; "O" in
    # a formula is no conjunction; a heading of one word, a full stop, no line.
    for above in (
        "Testo che finisce con negli articoli",
        "Testo che finisce con dei commi",
        "Testo che finisce con del presente allegato",
        "Testo che finisce con of this Annex",
        "Testo che finisce con C 12 H 5 Br 5 O",
        "ALLEGATO",
        "Testo che finisce con il punto.",
        None,
    ):
        assert vss.opening("7. Testo.", above) == "7", above


def _entry(vss, **fields):
    base = {
        "id": "x-1",
        "kind": "normattiva",
        "act": "urn:nir:stato:decreto.legislativo:2024-09-04;138",
        "article": "Art. 25",
        "paragraph": "2",
        "lang": "IT",
        "excerpt": "comunque entro 24 ore da quando sono venuti a conoscenza dell'incidente, una pre-notifica",
    }
    return vss.Entry(**{**base, **fields})


def test_normattiva_urn_asks_for_the_text_in_force_on_a_date(vss):
    on = "2026-11-11"
    assert vss.normattiva_urn(_entry(vss), on) == (
        "urn:nir:stato:decreto.legislativo:2024-09-04;138~art25!vig=2026-11-11"
    )
    bis = _entry(vss, act="urn:nir:stato:decreto.legislativo:1997-05-26;152", article="Art. 1-bis")
    assert vss.normattiva_urn(bis, on).endswith(";152~art1bis!vig=2026-11-11")
    annex = _entry(vss, article="Allegato II", annex=2, paragraph="")
    assert vss.normattiva_urn(annex, on).endswith(";138:2~art1!vig=2026-11-11")


def _reading(vss, **fields):
    base = {
        "version": "vigente al 2026-11-11",
        "version_label": "testo vigente al 2026-11-11 (Normattiva)",
        "articles": [("Art. 25", vss.normattiva_text(ARTICLE_HTML))],
        "in_force_from": "2024-10-16",
        "wrapped": True,  # as read_normattiva gives it
    }
    return vss.Reading(**{**base, **fields})


def test_check_reading_verifies_a_literal_excerpt_in_its_paragraph(vss):
    outcome = vss.check_reading(_entry(vss), _reading(vss))
    assert outcome["status"] == "verified"
    assert outcome["official_quote"].startswith("comunque entro 24 ore")
    assert outcome["in_force_from"] == "2024-10-16"


def test_check_reading_refuses_a_changed_number(vss):
    entry = _entry(vss, excerpt=_entry(vss).excerpt.replace("24 ore", "48 ore"))
    outcome = vss.check_reading(entry, _reading(vss))
    assert outcome["status"] == "failed"
    assert outcome["official_quote"] is None


def test_check_reading_refuses_the_wrong_paragraph_and_the_wrong_article(vss):
    wrong_paragraph = vss.check_reading(_entry(vss, paragraph="1"), _reading(vss))
    assert wrong_paragraph["status"] == "failed"
    assert "paragrafo 2" in wrong_paragraph["detail"]

    two_articles = _reading(
        vss,
        articles=[
            ("Art. 24", "Art. 24\n1. I soggetti adottano misure adeguate e proporzionate."),
            ("Art. 25", vss.normattiva_text(ARTICLE_HTML)),
        ],
    )
    wrong_article = vss.check_reading(_entry(vss, article="Art. 24"), two_articles)
    assert wrong_article["status"] == "failed"
    assert "Art. 25" in wrong_article["detail"]


def test_check_reading_does_not_find_words_that_are_only_in_a_note(vss):
    entry = _entry(
        vss,
        paragraph="",
        excerpt="entro 72 ore dalla conoscenza dell'incidente il soggetto invia una notifica completa",
    )
    assert vss.check_reading(entry, _reading(vss))["status"] == "failed"


def test_check_reading_checks_the_date_the_article_is_in_force_from(vss):
    entry = _entry(vss, in_force_from="2026-10-23")
    assert vss.check_reading(entry, _reading(vss))["status"] == "failed"
    assert vss.check_reading(entry, _reading(vss, in_force_from="2026-10-23"))["status"] == (
        "verified"
    )
    ended = _reading(vss, in_force_from="2026-10-23", in_force_to="2027-01-01")
    assert vss.check_reading(entry, ended)["status"] == "failed"


def test_check_reading_reads_a_comma_whose_number_stands_alone(vss):
    text = vss.normattiva_text(ART_1BIS_HTML)
    assert "1." in text.split("\n")  # as Normattiva gives it: the number on a line of its own
    reading = _reading(vss, articles=[("Art. 1-bis", text)])

    def entry(paragraph):
        return _entry(
            vss,
            act="urn:nir:stato:decreto.legislativo:1997-05-26;152",
            article="Art. 1-bis",
            paragraph=paragraph,
            excerpt="Resta fermo quanto disposto dall'articolo 4 della legge 20 maggio 1970, n. 300",
        )

    assert vss.check_reading(entry("1"), reading)["status"] == "verified"
    wrong = vss.check_reading(entry("2"), reading)
    assert wrong["status"] == "failed"
    assert wrong["detail"] == "il passaggio è al paragrafo 1, non al 2"


def test_check_reading_tells_an_inserted_comma_from_the_one_before_it(vss):
    reading = _reading(vss, articles=[("Art. 17", vss.normattiva_text(ART_17_HTML))])

    def entry(paragraph, excerpt):
        return _entry(
            vss,
            act="urn:nir:stato:decreto.legislativo:2024-09-06;125",
            article="Art. 17",
            paragraph=paragraph,
            excerpt=excerpt,
        )

    exempt = "il presente decreto non si applica in ogni caso alle imprese che"
    repeal = "il decreto legislativo 30 dicembre 2016, n. 254"
    assert vss.check_reading(entry("3-bis", exempt), reading)["status"] == "verified"
    assert vss.check_reading(entry("3 bis", exempt), reading)["status"] == "verified"
    assert vss.check_reading(entry("3", repeal), reading)["status"] == "verified"
    # Comma 3-bis is not comma 3, nor the other way round.
    in_3bis = vss.check_reading(entry("3", exempt), reading)
    assert in_3bis["status"] == "failed"
    assert in_3bis["detail"] == "il passaggio è al paragrafo 3-bis, non al 3"
    assert vss.check_reading(entry("3-bis", repeal), reading)["status"] == "failed"


def test_check_reading_reads_the_inserted_paragraphs_of_the_ai_act(vss):
    # "1 bis." and "1 ter." open paragraphs: a number, a space and a word in lower
    # case is how an inserted one is written, not a number without its full stop.
    reading = vss.Reading(
        version="02024R1689-20260727",
        version_label="testo consolidato al 27/07/2026",
        articles=[("Art. 6", ART_6_IT)],
        consolidated_as_of="2026-07-27",
    )

    def entry(paragraph):
        return _entry(
            vss,
            kind="eurlex",
            act="32024R1689",
            article="Art. 6",
            paragraph=paragraph,
            excerpt="i sistemi di IA il cui guasto o malfunzionamento metterebbe a rischio la salute",
        )

    assert vss.check_reading(entry("1 ter"), reading)["status"] == "verified"
    in_1_ter = vss.check_reading(entry("1 bis"), reading)
    assert in_1_ter["status"] == "failed"
    assert in_1_ter["detail"] == "il passaggio è al paragrafo 1 ter, non al 1 bis"


def test_check_reading_reads_the_point_of_an_annex(vss):
    reading = vss.Reading(
        version="02024R1689-20260727",
        version_label="testo consolidato al 27/07/2026",
        articles=[("Annex III", ANNEX_III_IT)],
        consolidated_as_of="2026-07-27",
    )

    def entry(paragraph):
        return _entry(
            vss,
            kind="eurlex",
            act="32024R1689",
            article="Annex III",
            paragraph=paragraph,
            excerpt=(
                "b) i sistemi di IA destinati a essere utilizzati per adottare decisioni "
                "riguardanti le condizioni dei rapporti di lavoro [...] o per monitorare e "
                "valutare le prestazioni e il comportamento delle persone nell'ambito di tali "
                "rapporti di lavoro"
            ),
        )

    assert vss.check_reading(entry("4"), reading)["status"] == "verified"
    for wrong_point in ("3", "5"):
        outcome = vss.check_reading(entry(wrong_point), reading)
        assert outcome["status"] == "failed"
        assert outcome["detail"] == f"il passaggio è al punto 4, non al {wrong_point}"


def _sector(vss, paragraph):
    return _entry(
        vss,
        article="Allegato II",
        annex=2,
        paragraph=paragraph,
        excerpt="a) Fabbricazione di dispositivi medici b) Fabbricazione di computer",
    )


def test_check_reading_reads_the_sector_of_a_table_row(vss):
    # Also with no header row, when the first column read top to bottom opens
    # with "1. Servizi": a column runs across the rows, it is the text of no point.
    header = next(i for i, line in enumerate(ANNEX_LINES) if "Sottosettore" in line)
    layouts = {
        "header row": ANNEX_LINES,
        "no header row": ANNEX_LINES[:header] + ANNEX_LINES[header + 1 :],
    }
    for layout, lines in layouts.items():
        reading = _reading(vss, articles=[("Allegato II", vss.normattiva_text(_keep80(lines)))])
        assert vss.check_reading(_sector(vss, "5"), reading)["status"] == "verified", layout
        wrong = vss.check_reading(_sector(vss, "1"), reading)
        assert wrong["status"] == "failed", layout
        assert wrong["detail"] == "il passaggio è al punto 5, non al 1", layout


def test_check_reading_reads_the_number_of_a_row_only_in_its_first_cell(vss):
    lines = [
        "ALLEGATO II",
        RULE,
        "|5. Quinta riga        |1. Testo della quinta riga    |",
        RULE,
        "|5-bis. Riga inserita  |Testo della riga inserita     |",
        RULE,
        "|((6. Sesta riga       |Testo della sesta riga))      |",
        RULE,
    ]
    reading = _reading(vss, articles=[("Allegato II", vss.normattiva_text(_keep80(lines)))])
    outcomes = {
        ("5", "Testo della quinta riga"): None,
        ("1", "Testo della quinta riga"): "il passaggio è al punto 5, non al 1",
        ("5-bis", "Testo della riga inserita"): None,
        ("5", "Testo della riga inserita"): "il passaggio è al punto 5-bis, non al 5",
        ("6", "Testo della sesta riga"): None,
        ("5-bis", "Testo della sesta riga"): "il passaggio è al punto 6, non al 5-bis",
    }
    for (paragraph, excerpt), detail in outcomes.items():
        entry = _entry(vss, article="Allegato II", annex=2, paragraph=paragraph, excerpt=excerpt)
        outcome = vss.check_reading(entry, reading)
        assert outcome["status"] == ("failed" if detail else "verified"), (paragraph, excerpt)
        assert outcome["detail"] == detail, (paragraph, excerpt)


def test_check_reading_keeps_the_text_around_the_rows_of_a_table_out_of_its_points(vss):
    # Only the rows of the tables are numbered: the text between two tables, or
    # below the last one, belongs to no point, not to the row above it.
    lines = [
        "ALLEGATO II",
        RULE,
        "|1. Prima riga         |Testo della prima riga        |",
        RULE,
        "Testo tra le due tabelle, fuori dai punti.",
        RULE,
        "|2. Seconda riga       |Testo della seconda riga      |",
        RULE,
        "Nota sotto l'ultima tabella, fuori dai punti.",
    ]
    text = vss.normattiva_text(_keep80(lines))
    assert vss.numbered_parts(text, wrapped=True) == [
        ("1", "1. Prima riga Testo della prima riga"),
        ("2", "2. Seconda riga Testo della seconda riga"),
    ]
    reading = _reading(vss, articles=[("Allegato II", text)])
    outside = (
        "il passaggio non sta per intero in nessun punto numerato del testo ufficiale: "
        "ne attraversa più d'uno o sta fuori da quelli numerati"
    )
    outcomes = {
        ("1", "Testo della prima riga"): None,
        ("2", "Testo della seconda riga"): None,
        ("1", "Testo tra le due tabelle, fuori dai punti"): outside,
        ("2", "Nota sotto l'ultima tabella, fuori dai punti"): outside,
        # Without a number, the excerpt is checked in the whole annex.
        ("", "Testo tra le due tabelle, fuori dai punti"): None,
    }
    for (paragraph, excerpt), detail in outcomes.items():
        entry = _entry(vss, article="Allegato II", annex=2, paragraph=paragraph, excerpt=excerpt)
        outcome = vss.check_reading(entry, reading)
        assert outcome["status"] == ("failed" if detail else "verified"), (paragraph, excerpt)
        assert outcome["detail"] == detail, (paragraph, excerpt)


def test_check_reading_reads_a_table_in_the_paragraph_or_point_it_stands_in(vss):
    # When the running text numbers its paragraphs or points, a table belongs to
    # the one it stands in, whether its rows are numbered or not.
    article = [
        "Art. 25",
        "1. Primo comma.",
        "2. Secondo comma, con la tabella:",
        RULE,
        "|1. Prima riga         |Testo della prima riga        |",
        RULE,
        "|2. Seconda riga       |Testo della seconda riga      |",
        RULE,
        "3. Terzo comma.",
    ]
    reading = _reading(vss, articles=[("Art. 25", vss.normattiva_text(_keep80(article)))])

    def comma(paragraph):
        return _entry(vss, paragraph=paragraph, excerpt="Testo della prima riga")

    assert vss.check_reading(comma("2"), reading)["status"] == "verified"
    in_comma_2 = vss.check_reading(comma("1"), reading)
    assert in_comma_2["status"] == "failed"
    assert in_comma_2["detail"] == "il passaggio è al paragrafo 2, non al 1"

    annex = [
        "ALLEGATO IV",
        "1. Primo punto, con la tabella:",
        RULE,
        "|Colonna A             |Colonna B                     |",
        RULE,
        "|Prima voce            |Testo della prima voce        |",
        RULE,
        "2. Secondo punto.",
    ]
    reading = _reading(vss, articles=[("Allegato IV", vss.normattiva_text(_keep80(annex)))])

    def point(paragraph):
        return _entry(
            vss,
            article="Allegato IV",
            annex=4,
            paragraph=paragraph,
            excerpt="Testo della prima voce",
        )

    assert vss.check_reading(point("1"), reading)["status"] == "verified"
    in_point_1 = vss.check_reading(point("2"), reading)
    assert in_point_1["status"] == "failed"
    assert in_point_1["detail"] == "il passaggio è al punto 1, non al 2"

    # The sectors of the NIS2 table, after a numbered point of the running text.
    after_point = [*ANNEX_LINES[:2], "1. Primo punto.", *ANNEX_LINES[2:]]
    reading = _reading(vss, articles=[("Allegato II", vss.normattiva_text(_keep80(after_point)))])
    assert vss.check_reading(_sector(vss, "1"), reading)["status"] == "verified"
    in_point_1 = vss.check_reading(_sector(vss, "5"), reading)
    assert in_point_1["status"] == "failed"
    assert in_point_1["detail"] == "il passaggio è al punto 1, non al 5"


def test_check_reading_goes_on_through_a_number_wrapped_to_the_next_line(vss):
    # "175." on the last line of point 4 is the number of the decree it cites.
    text = vss.normattiva_text(_keep80(ANNEX_IV_138))
    assert [number for number, _ in vss.numbered_parts(text, wrapped=True)] == ["1", "2", "3", "4"]
    reading = _reading(vss, articles=[("Allegato IV", text)])
    in_house = (
        "Società in house, società partecipate e società a controllo pubblico, come definite "
        "nel decreto legislativo 19 agosto 2016, n. 175"
    )
    across = "di interesse culturale. 4. Società in house"
    outcomes = {
        ("4", in_house): None,
        ("3", in_house): "il passaggio è al punto 4, non al 3",
        ("4", across): (
            "il passaggio non sta per intero in nessun punto numerato del testo ufficiale: "
            "ne attraversa più d'uno o sta fuori da quelli numerati"
        ),
        ("5", across): "nel testo ufficiale letto l'allegato non ha un punto 5",
    }
    for (paragraph, excerpt), detail in outcomes.items():
        entry = _entry(vss, article="Allegato IV", annex=4, paragraph=paragraph, excerpt=excerpt)
        outcome = vss.check_reading(entry, reading)
        assert outcome["status"] == ("failed" if detail else "verified"), (paragraph, excerpt)
        assert outcome["detail"] == detail, (paragraph, excerpt)


def test_check_reading_reads_a_row_below_a_rule_as_a_row_of_its_own(vss):
    # The rule ends the cell above it, whose last line asks for a number: the
    # number of the row below opens a point of its own.
    lines = [
        "ALLEGATO II",
        RULE,
        "|1. Prima riga, che   |Testo della prima riga        |",
        "|rinvia al n.         |                              |",
        RULE,
        "|2. Seconda riga      |Testo della seconda riga      |",
        RULE,
    ]
    text = vss.normattiva_text(_keep80(lines))
    assert [number for number, _ in vss.numbered_parts(text, wrapped=True)] == ["1", "2"]
    reading = _reading(vss, articles=[("Allegato II", text)])

    def row(paragraph):
        return _entry(
            vss,
            article="Allegato II",
            annex=2,
            paragraph=paragraph,
            excerpt="Testo della seconda riga",
        )

    assert vss.check_reading(row("2"), reading)["status"] == "verified"
    in_row_2 = vss.check_reading(row("1"), reading)
    assert in_row_2["status"] == "failed"
    assert in_row_2["detail"] == "il passaggio è al punto 2, non al 1"


def test_normattiva_text_keeps_a_table_apart_from_the_lines_around_it(vss):
    # Which numbers open a point when a line next to a table asks for one.
    asks = "Riga che rinvia al numero"
    layouts = {
        # "175." goes on from the line above: the rows of the table are the points.
        "a wrapped number, then a table": (
            [*ANNEX_LINES[:2], asks, "175.", *ANNEX_LINES[2:]],
            ["1", "5"],
        ),
        # A row of a table does not go on from the line above the table...
        "a table below a line that asks": ([*ANNEX_LINES[:2], asks, *ANNEX_LINES[2:]], ["1", "5"]),
        # ... nor does the line below a table go on from its last cell.
        "a line below a table that asks": (
            [
                "Art. 25",
                "1. Primo comma, con la tabella:",
                RULE,
                "|Voce                  |Testo che rinvia al punto     |",
                RULE,
                "2. Secondo comma.",
            ],
            ["1", "2"],
        ),
        # The point below the table opens, so the running text numbers its points
        # and the table stays with the line above it.
        "a point below a table below a line that asks": (
            [
                "ALLEGATO IV",
                asks,
                RULE,
                "|1. Prima riga         |Testo della prima riga        |",
                RULE,
                "2. Punto dopo la tabella.",
            ],
            ["2"],
        ),
    }
    for layout, (lines, numbers) in layouts.items():
        text = vss.normattiva_text(_keep80(lines))
        assert [n for n, _ in vss.numbered_parts(text, wrapped=True)] == numbers, layout


def test_check_reading_reads_the_paragraphs_of_a_text_from_cellar_as_they_are(vss):
    # CELLAR gives each paragraph whole on its line: "1." opens paragraph 1 below
    # the title of Art. 33 of REACH.
    reading = vss.Reading(
        version="02006R1907-20260622",
        version_label="testo consolidato al 22/06/2026",
        articles=[("Art. 33", REACH_33_IT)],
        consolidated_as_of="2026-06-22",
    )

    def entry(paragraph):
        return _entry(
            vss,
            kind="eurlex",
            act="32006R1907",
            article="Art. 33",
            paragraph=paragraph,
            excerpt="fornisce al destinatario dell'articolo informazioni, in possesso del fornitore",
        )

    assert vss.check_reading(entry("1"), reading)["status"] == "verified"
    in_paragraph_1 = vss.check_reading(entry("2"), reading)
    assert in_paragraph_1["status"] == "failed"
    assert in_paragraph_1["detail"] == "il passaggio è al paragrafo 1, non al 2"

    # So no line of such a text goes on from the one above, even one that ends
    # asking for a number (placeholder words: no text read from CELLAR for the
    # registry has such a line).
    placeholder = "\n".join(
        [
            "Articolo 1",
            "Riga che rinvia al numero",
            "1. Testo del primo paragrafo, che il suo numero apre.",
            "2. Testo del secondo paragrafo, che il suo numero apre.",
        ]
    )
    reading = vss.Reading(
        version="32026R0001",
        version_label="testo originale",
        articles=[("Art. 1", placeholder)],
    )
    first = _entry(
        vss,
        kind="eurlex",
        act="32026R0001",
        article="Art. 1",
        paragraph="1",
        excerpt="Testo del primo paragrafo, che il suo numero apre",
    )
    assert vss.check_reading(first, reading)["status"] == "verified"


def _not_checked(reason, unit, paragraph):
    """The detail of an entry whose number cannot be checked in the text read, for ``reason``."""
    return (
        f"nel testo ufficiale letto {reason}; il {unit} {paragraph} non è controllato: "
        "controlla il numero a mano sul testo ufficiale, o toglilo dalla voce"
    )


def _after_a_colon(paragraph):
    """The detail of an entry on an article whose numbered lines come below a ":"."""
    return _not_checked(
        "l'articolo ha una riga che finisce con «:» prima dei paragrafi numerati, che "
        "possono essere le voci di un elenco o i paragrafi di un altro atto, che "
        "l'articolo modifica",
        "paragrafo",
        paragraph,
    )


def test_check_reading_does_not_read_a_list_as_the_paragraphs_of_an_article(vss):
    # Art. 41 numbers no paragraph: "1." and "2." are the items of the list that
    # its sentence opens with ":".
    reading = vss.Reading(
        version="02013L0034-20260318",
        version_label="testo consolidato al 18/03/2026",
        articles=[("Art. 41", ART_41_2013_34_IT)],
        consolidated_as_of="2026-03-18",
    )

    def entry(paragraph):
        return _entry(
            vss,
            kind="eurlex",
            act="32013L0034",
            article="Art. 41",
            paragraph=paragraph,
            excerpt="impresa che svolge attività di cui alla sezione A - divisione 02",
        )

    for paragraph in ("2", "1"):
        outcome = vss.check_reading(entry(paragraph), reading)
        assert outcome["status"] == "failed", paragraph
        assert outcome["detail"] == _after_a_colon(paragraph)
    # Without a number, the excerpt is checked in the whole article.
    assert vss.check_reading(entry(""), reading)["status"] == "verified"

    # In a text whose lines can end inside a sentence, the first numbered line is
    # the one numbered_parts reads: "1.", as "2." goes on from the line above it
    # (placeholder words, not law).
    placeholder = "\n".join(
        [
            "Art. 3",
            "Rubrica di prova",
            "Testo di prova che rinvia all'articolo",
            "2. e poi apre un elenco:",
            "1. Prima voce di prova dell'elenco.",
            "2. Seconda voce di prova dell'elenco.",
        ]
    )
    first = _entry(vss, article="Art. 3", paragraph="1", excerpt="Prima voce di prova dell'elenco")
    outcome = vss.check_reading(first, _reading(vss, articles=[("Art. 3", placeholder)]))
    assert outcome["status"] == "failed"
    assert outcome["detail"] == _after_a_colon("1")

    # An annex opens its points so: below a line that ends with ":", "1." and
    # "2." are points 1 and 2 of Annex V of the AI Act.
    reading = vss.Reading(
        version="02024R1689-20260727",
        version_label="testo consolidato al 27/07/2026",
        articles=[("Annex V", ANNEX_V_IT)],
        consolidated_as_of="2026-07-27",
    )

    def point(paragraph):
        return _entry(
            vss,
            kind="eurlex",
            act="32024R1689",
            article="Annex V",
            paragraph=paragraph,
            excerpt="il nome e l'indirizzo del fornitore o, ove applicabile",
        )

    assert vss.check_reading(point("2"), reading)["status"] == "verified"
    in_point_2 = vss.check_reading(point("1"), reading)
    assert in_point_2["status"] == "failed"
    assert in_point_2["detail"] == "il passaggio è al punto 2, non al 1"


def test_check_reading_does_not_read_the_paragraphs_an_article_amends_as_its_own(vss):
    # "3." is paragraph 3 of the new Art. 47 of Regulation (EU) 2023/1230, which
    # Art. 3 of Regulation (EU) 2026/1744 quotes: Art. 3 has no paragraph 3.
    reading = vss.Reading(
        version="32026R1744",
        version_label="testo originale",
        articles=[("Art. 3", ART_3_2026_1744_EN)],
    )

    def entry(paragraph, excerpt):
        return _entry(
            vss,
            kind="eurlex",
            act="32026R1744",
            article="Art. 3",
            paragraph=paragraph,
            lang="EN",
            excerpt=excerpt,
        )

    revoked = "may be revoked at any time by the European Parliament or by the Council"
    for paragraph, excerpt in (
        ("3", revoked),
        ("2", "shall be conferred on the Commission for a period of five years from 27 July 2026"),
    ):
        outcome = vss.check_reading(entry(paragraph, excerpt), reading)
        assert outcome["status"] == "failed", paragraph
        assert outcome["detail"] == _after_a_colon(paragraph)
    assert vss.check_reading(entry("", revoked), reading)["status"] == "verified"

    # On Normattiva the preamble of a decree, which ends with ":", stands above
    # the heading of its Art. 1: the commi below the heading are read as they are.
    reading = _reading(
        vss,
        version="vigente al 2026-12-07",
        version_label="testo vigente al 2026-12-07 (Normattiva)",
        articles=[("Art. 1", ART_1_208_2026)],
        in_force_from=None,
    )
    comma_1 = _entry(
        vss,
        act="urn:nir:stato:decreto.legislativo:2026-11-02;208",
        article="Art. 1",
        paragraph="1",
        excerpt="introduce misure volte a migliorare le condizioni di lavoro e la protezione",
    )
    assert vss.check_reading(comma_1, reading)["status"] == "verified"


def test_colon_line_reads_a_heading_and_turns_down_a_long_line_that_is_not_one(vss):
    # A line that ends with ":" above the heading of an article does not count. The
    # headings are in the forms of the texts read, and with two letters after the
    # number, as before; the other lines are placeholders, not law.
    for heading in (
        "Art. 1",
        "Articolo 29 quater bis",
        "Article 4a",
        "Art. 2-sexies",
        "Articolo 48 nonies",
        "Article 4aa",
    ):
        text = "\n".join(["Preambolo di prova:", heading, "1. Testo di prova."])
        assert vss.colon_line(text) == "", heading
    # The letters after the number, and each Latin adverb, end their word, so that a
    # line splits in one way only: a word of two adverbs, of three letters, or of
    # letters and an adverb is not read as a heading.
    for line in ("Articolo 29 quaterbis", "Article 4aaa", "Art. 1abis"):
        text = "\n".join(["Preambolo di prova:", line, "1. Testo di prova."])
        assert vss.colon_line(text) == "Preambolo di prova:", line
    # The texts read are not ours: a line that only looks like a heading is turned
    # down in a time that grows with its length alone. Split in two ways at each
    # "teraaaies" ("ter" + "aaaies"), the first line took seconds.
    for line in (
        "Art. 1" + "teraaaies" * 15 + "!",
        "Art." + " " * 30000 + "1" + " " * 30000 + "x",
    ):
        text = "\n".join(["Preambolo di prova:", line, "1. Testo di prova."])
        start = time.perf_counter()
        assert vss.colon_line(text) == "Preambolo di prova:", line[:20]
        assert time.perf_counter() - start < 0.5, line[:20]


def test_check_reading_does_not_check_a_number_where_one_opens_without_the_full_stop(vss):
    # Points 9 and 10 of Annex VI open without the full stop, as 7 does: read as
    # they are, they would go on in point 8, the one that has it.
    reading = _reading(
        vss,
        version="vigente al 2026-12-07",
        version_label="testo vigente al 2026-12-07 (Normattiva)",
        articles=[("Allegato VI", ANNEX_VI_81_2008)],
        in_force_from=None,
    )

    def point(paragraph, excerpt):
        return _entry(
            vss,
            act="urn:nir:stato:decreto.legislativo:2008-04-09;81",
            article="Allegato VI",
            annex=6,
            paragraph=paragraph,
            excerpt=excerpt,
        )

    in_point_9 = "La lavorazione di pezzi di piccole dimensioni alle macchine da legno"
    for paragraph, excerpt in (
        ("8", in_point_9),
        ("10", "Il lavoratore che ha la responsabilità del funzionamento del filatoio"),
    ):
        outcome = vss.check_reading(point(paragraph, excerpt), reading)
        assert outcome["status"] == "failed", paragraph
        assert outcome["detail"] == _not_checked(
            "l'allegato ha una riga che comincia col numero 7 senza il punto fermo, che "
            "potrebbe aprire un punto",
            "punto",
            paragraph,
        )
    # With no point stated, the excerpt is looked for in the whole annex.
    assert vss.check_reading(point("", in_point_9), reading)["status"] == "verified"

    # So too in an article: paragraph 4 of Art. 38 of the GDPR, as adopted.
    reading = vss.Reading(
        version="32016R0679",
        version_label="testo originale",
        articles=[("Art. 38", ART_38_2016_679_IT)],
    )
    in_paragraph_4 = _entry(
        vss,
        kind="eurlex",
        act="32016R0679",
        article="Art. 38",
        paragraph="3",
        excerpt="Gli interessati possono contattare il responsabile della protezione dei dati",
    )
    outcome = vss.check_reading(in_paragraph_4, reading)
    assert outcome["status"] == "failed"
    assert outcome["detail"] == _not_checked(
        "l'articolo ha una riga che comincia col numero 4 senza il punto fermo, che "
        "potrebbe aprire un paragrafo",
        "paragrafo",
        "3",
    )

    # Where no point has the full stop, the detail names the first line that opens
    # one without it: the rows of the table of Annex I of D.Lgs. 81/2008.
    reading = _reading(
        vss,
        version="vigente al 2026-12-07",
        version_label="testo vigente al 2026-12-07 (Normattiva)",
        articles=[("Allegato I", ANNEX_I_81_2008)],
        in_force_from=None,
    )
    row_3 = _entry(
        vss,
        act="urn:nir:stato:decreto.legislativo:2008-04-09;81",
        article="Allegato I",
        annex=1,
        paragraph="3",
        excerpt="Mancata formazione ed addestramento Euro 300 per ciascun lavoratore interessato",
    )
    outcome = vss.check_reading(row_3, reading)
    assert outcome["status"] == "failed"
    assert outcome["detail"] == _not_checked(
        "l'allegato ha una riga che comincia col numero 1 senza il punto fermo, che "
        "potrebbe aprire un punto",
        "punto",
        "3",
    )


def test_check_reading_does_not_check_a_number_where_one_stands_alone_without_the_full_stop(vss):
    # Paragraph 4 of Art. 6 opens with "4" alone on its line: read as it is, it
    # would go on in paragraph 3.
    reading = vss.Reading(
        version="02013L0034-20260318",
        version_label="testo consolidato al 18/03/2026",
        articles=[("Art. 6", ART_6_2013_34_IT)],
        consolidated_as_of="2026-03-18",
    )

    def entry(paragraph):
        return _entry(
            vss,
            kind="eurlex",
            act="32013L0034",
            article="Art. 6",
            paragraph=paragraph,
            excerpt="Gli Stati membri possono limitare l'ambito di applicazione del paragrafo 1",
        )

    for paragraph in ("3", "4"):
        outcome = vss.check_reading(entry(paragraph), reading)
        assert outcome["status"] == "failed", paragraph
        assert outcome["detail"] == _not_checked(
            "l'articolo ha una riga che comincia col numero 4 senza il punto fermo, che "
            "potrebbe aprire un paragrafo",
            "paragrafo",
            paragraph,
        )
    # With no paragraph stated, the excerpt is looked for in the whole article.
    assert vss.check_reading(entry(""), reading)["status"] == "verified"

    # A number alone on its line with a numbered line below it is not a point
    # numbered so: "28" in Annex XI of D.Lgs. 81/2008 leaves the points as they are.
    reading = _reading(
        vss,
        version="vigente al 2026-12-07",
        version_label="testo vigente al 2026-12-07 (Normattiva)",
        articles=[("Allegato XI", ANNEX_XI_81_2008)],
        in_force_from=None,
    )

    def point(paragraph):
        return _entry(
            vss,
            act="urn:nir:stato:decreto.legislativo:2008-04-09;81",
            article="Allegato XI",
            annex=11,
            paragraph=paragraph,
            excerpt="Lavori che espongono i lavoratori a sostanze chimiche o biologiche",
        )

    assert vss.check_reading(point("2"), reading)["status"] == "verified"
    in_point_2 = vss.check_reading(point("1-bis"), reading)
    assert in_point_2["status"] == "failed"
    assert in_point_2["detail"] == "il passaggio è al punto 2, non al 1-bis"


def test_check_reading_does_not_check_a_number_where_an_inserted_one_has_no_full_stop(vss):
    # Commi 1-bis and 1-ter of Art. 7 open with their number and no full stop: read
    # as they are, they would go on in comma 1.
    reading = _reading(
        vss,
        version="vigente al 2026-12-07",
        version_label="testo vigente al 2026-12-07 (Normattiva)",
        articles=[("Art. 7", ART_7_68_1999)],
        in_force_from=None,
    )

    def comma(paragraph):
        return _entry(
            vss,
            act="urn:nir:stato:legge:1999-03-12;68",
            article="Art. 7",
            paragraph=paragraph,
            excerpt=(
                "Il Ministero del lavoro e delle politiche sociali effettua uno specifico "
                "monitoraggio degli effetti delle previsioni di cui al comma 1"
            ),
        )

    for paragraph in ("1", "1-ter"):
        outcome = vss.check_reading(comma(paragraph), reading)
        assert outcome["status"] == "failed", paragraph
        assert outcome["detail"] == _not_checked(
            "l'articolo ha una riga che comincia col numero 1-bis senza il punto fermo, che "
            "potrebbe aprire un paragrafo",
            "paragrafo",
            paragraph,
        )
    # With no paragraph stated, the excerpt is looked for in the whole article.
    assert vss.check_reading(comma(""), reading)["status"] == "verified"


def test_check_reading_does_not_check_a_number_by_an_undotted_one_in_any_form(vss):
    # Placeholder words, not law. An inserted comma whose number has no full stop
    # would go on in comma 1, however the text writes it: the adverb after a
    # hyphen, a space or nothing, a letter, "((" before the number, "((" or a
    # quotation mark before the first word, the number alone on its line.
    entry = _entry(
        vss, article="Art. 2", paragraph="1", excerpt="Testo di prova del comma inserito"
    )
    for lines, number in (
        (["1-bis Testo di prova del comma inserito."], "1-bis"),
        (["1 bis Testo di prova del comma inserito."], "1 bis"),
        (["1bis Testo di prova del comma inserito."], "1bis"),
        (["1-quinquies Testo di prova del comma inserito."], "1-quinquies"),
        (["1a Testo di prova del comma inserito."], "1a"),
        (["((1-bis Testo di prova del comma inserito."], "1-bis"),
        (["1-bis ((Testo di prova del comma inserito."], "1-bis"),
        (["1-bis «Testo di prova del comma inserito."], "1-bis"),
        (["1-ter", "Testo di prova del comma inserito."], "1-ter"),
        (["1-ter", "((Testo di prova del comma inserito."], "1-ter"),
        (["1-ter", "« Testo di prova del comma inserito."], "1-ter"),
    ):
        placeholder = "\n".join(
            ["Art. 2", "Rubrica di prova", "1. Testo di prova del comma uno.", *lines]
        )
        outcome = vss.check_reading(entry, _reading(vss, articles=[("Art. 2", placeholder)]))
        assert outcome["status"] == "failed", lines
        assert outcome["detail"] == _not_checked(
            f"l'articolo ha una riga che comincia col numero {number} senza il punto fermo, "
            "che potrebbe aprire un paragrafo",
            "paragrafo",
            "1",
        ), lines
    # A number with a word in lower case after it goes on with the sentence, as in
    # "3 mesi": comma 1 is read as it is.
    for line in ("3 mesi di prova nel comma uno", "2 bis del decreto di prova nel comma uno"):
        placeholder = "\n".join(["Art. 2", "Rubrica di prova", "1. Testo di prova.", line + "."])
        words = _entry(vss, article="Art. 2", paragraph="1", excerpt=line)
        outcome = vss.check_reading(words, _reading(vss, articles=[("Art. 2", placeholder)]))
        assert outcome["status"] == "verified", line


def test_check_reading_reads_a_number_that_goes_on_from_the_line_above_as_text(vss):
    # Where a line can end inside a sentence, a number at the start of a line that
    # goes on from the one above opens nothing, with the full stop or without it
    # (placeholder words, not law).
    placeholder = "\n".join(
        [
            "Art. 2",
            "Rubrica di prova",
            "1. Riga di prova del comma uno che finisce col n.",
            "45 Euro di prova restano nel comma uno.",
            "2. Testo di prova del comma due.",
        ]
    )
    entry = _entry(
        vss, article="Art. 2", paragraph="1", excerpt="Euro di prova restano nel comma uno"
    )
    articles = [("Art. 2", placeholder)]
    assert vss.check_reading(entry, _reading(vss, articles=articles))["status"] == "verified"
    # In a text whose lines end with their paragraph, "45 Euro" opens a line.
    whole = vss.check_reading(entry, _reading(vss, articles=articles, wrapped=False))
    assert whole["status"] == "failed"
    assert whole["detail"] == _not_checked(
        "l'articolo ha una riga che comincia col numero 45 senza il punto fermo, che "
        "potrebbe aprire un paragrafo",
        "paragrafo",
        "1",
    )


def test_check_reading_does_not_read_the_paragraphs_an_article_quotes_as_its_own(vss):
    # "5." is paragraph 5 of Art. 34 of Directive 2013/34/EU, which the text quotes
    # after "«4.": only the first quoted paragraph has the quotation mark.
    reading = vss.Reading(
        version="02022L2464-20260318",
        version_label="testo consolidato al 18/03/2026",
        articles=[("Art. 29 quinquies", CSRD_29_QUINQUIES_IT)],
        consolidated_as_of="2026-03-18",
    )
    in_paragraph_5 = _entry(
        vss,
        kind="eurlex",
        act="32022L2464",
        article="Art. 29 quinquies",
        paragraph="5",
        excerpt="A decorrere dal 6 gennaio 2027, uno Stato membro che ha esercitato l'opzione",
    )
    outcome = vss.check_reading(in_paragraph_5, reading)
    assert outcome["status"] == "failed"
    assert outcome["detail"] == _not_checked(
        "l'articolo riporta tra virgolette un paragrafo numerato (la riga che comincia "
        "con «4.), e i paragrafi numerati che seguono possono essere di un altro atto, "
        "che l'articolo modifica",
        "paragrafo",
        "5",
    )

    # With no numbered line below the quoted paragraphs, the numbers are read as
    # they are: commi 8 and 8-bis, which Art. 43 quotes, stand in its comma 2.
    reading = _reading(
        vss,
        version="vigente al 2026-12-07",
        version_label="testo vigente al 2026-12-07 (Normattiva)",
        articles=[("Art. 43", ART_43_138_2024)],
        in_force_from=None,
    )

    def comma(paragraph, excerpt):
        return _entry(vss, article="Art. 43", paragraph=paragraph, excerpt=excerpt)

    own = comma("2", "Per assicurare la coerenza con gli obblighi di cui al capo IV")
    assert vss.check_reading(own, reading)["status"] == "verified"
    outcome = vss.check_reading(
        comma("8", "La notifica d'incidente ai sensi del comma 3, lettera a)"), reading
    )
    assert outcome["status"] == "failed"
    assert outcome["detail"] == "il passaggio è al paragrafo 2, non al 8"


def test_the_readers_say_whether_a_line_can_end_inside_a_sentence(vss, monkeypatch):
    article = {
        "articoloHtml": ARTICLE_HTML,
        "articoloDataInizioVigenza": "20241016",
        "articoloDataFineVigenza": "99999999",
    }
    answer = json.dumps({"data": {"atto": article}}).encode("utf-8")
    monkeypatch.setattr(vss, "http_request", lambda *args, **kwargs: answer)
    assert vss.read_normattiva(_entry(vss), "2026-11-11").wrapped

    monkeypatch.setattr(vss, "http_request", lambda *args, **kwargs: b"%PDF-1.7")
    monkeypatch.setattr(vss, "pdf_text", lambda data: "Articolo 1\n1. Primo comma.")
    document = _entry(vss, kind="document", url="https://www.acn.gov.it/determina.pdf")
    assert vss.read_document(document).wrapped

    class Version:
        celex = "02024R1689-20260727"
        label = "testo consolidato al 27/07/2026"
        as_of = "2026-07-27"

        def url(self, lang):
            return "https://example.invalid/consolidato"

    class Article:
        label = "Art. 87"
        text = ART_87_IT

    class Source:
        def versions(self, celex):
            return [Version()]

        def articles(self, version, lang):
            return [Article()]

    eurlex = _entry(vss, kind="eurlex", act="32024R1689", article="Art. 87", paragraph="")
    assert not vss.read_eurlex(eurlex, "2026-12-07", Source()).wrapped


def test_check_reading_does_not_check_a_number_the_text_gives_twice(vss):
    # Point 1 of Annex III holds lists numbered on their own: "3." there is the
    # third item of a list, not point 3 of the annex.
    text = vss.normattiva_text(_keep80(ANNEX_III_138))
    reading = _reading(vss, articles=[("Allegato III", text)])

    def entry(paragraph, excerpt):
        return _entry(vss, article="Allegato III", annex=3, paragraph=paragraph, excerpt=excerpt)

    for paragraph, excerpt in (
        ("3", "i Comuni capoluoghi di regione"),
        ("6", "gli Istituti zooprofilattici sperimentali"),
        ("1", "la Presidenza del Consiglio dei ministri e i Ministeri"),
    ):
        outcome = vss.check_reading(entry(paragraph, excerpt), reading)
        assert outcome["status"] == "failed", paragraph
        assert outcome["detail"] == _not_checked(
            "l'allegato ha più punti col numero 1", "punto", paragraph
        )
    # With no point stated, the excerpt is looked for in the whole annex.
    whole = vss.check_reading(entry("", "i Comuni capoluoghi di regione"), reading)
    assert whole["status"] == "verified"
    # Twice is enough (placeholder words, not law).
    placeholder = "\n".join(
        ["Art. 2", "1. Testo di prova.", "2. Testo di prova del comma due.", "1. Testo di prova."]
    )
    outcome = vss.check_reading(
        _entry(vss, article="Art. 2", paragraph="2", excerpt="Testo di prova del comma due"),
        _reading(vss, articles=[("Art. 2", placeholder)]),
    )
    assert outcome["status"] == "failed"
    assert outcome["detail"] == _not_checked(
        "l'articolo ha più paragrafi col numero 1", "paragrafo", "2"
    )


def test_check_reading_does_not_verify_a_number_the_text_does_not_have(vss):
    reading = vss.Reading(
        version="02024R1689-20260727",
        version_label="testo consolidato al 27/07/2026",
        articles=[("Art. 87", ART_87_IT)],
        consolidated_as_of="2026-07-27",
    )

    def entry(paragraph):
        return _entry(
            vss,
            kind="eurlex",
            act="32024R1689",
            article="Art. 87",
            paragraph=paragraph,
            excerpt="si applica alla segnalazione di violazioni del presente regolamento",
        )

    assert vss.check_reading(entry(""), reading)["status"] == "verified"
    unnumbered = vss.check_reading(entry("1"), reading)
    assert unnumbered["status"] == "failed"
    assert unnumbered["detail"] == _not_checked(
        "l'articolo non ha paragrafi numerati col punto fermo", "paragrafo", "1"
    )


def test_build_record_keeps_an_earlier_verification_through_an_outage(vss):
    entry = _entry(vss)
    verified = vss.build_record(
        entry, vss.check_reading(entry, _reading(vss)), "2026-11-11", previous=None
    )
    assert verified["status"] == "verified" and verified["verified_on"] == "2026-11-11"

    outage = {"status": "unreachable", "detail": "fonte non raggiungibile: timeout"}
    kept = vss.build_record(entry, outage, "2026-11-18", previous=verified)
    assert kept["status"] == "verified"
    assert kept["verified_on"] == "2026-11-11"
    assert kept["checked_on"] == "2026-11-18"
    assert kept["official_quote"] == verified["official_quote"]

    # A changed entry is a new claim: the old verification does not cover it.
    changed = _entry(vss, excerpt="comunque entro 24 ore da quando sono venuti a conoscenza")
    dropped = vss.build_record(changed, outage, "2026-11-18", previous=verified)
    assert dropped["status"] == "unreachable" and dropped["verified_on"] is None

    # A failure is never papered over by an old success.
    failed = vss.build_record(
        entry, {"status": "failed", "detail": "x"}, "2026-11-18", previous=verified
    )
    assert failed["status"] == "failed" and failed["verified_on"] is None


class _Response:
    def __init__(self, size):
        self.size = size

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, limit=-1):
        return b"x" * (self.size if limit < 0 else min(limit, self.size))


def test_http_request_refuses_an_answer_larger_than_any_official_text(vss, monkeypatch):
    monkeypatch.setattr(vss, "MAX_BYTES", 10)
    monkeypatch.setattr(vss.urllib.request, "urlopen", lambda *a, **k: _Response(10))
    assert vss.http_request("https://example.invalid/a", attempts=1) == b"x" * 10
    monkeypatch.setattr(vss.urllib.request, "urlopen", lambda *a, **k: _Response(11))
    with pytest.raises(vss.NotFoundError):
        vss.http_request("https://example.invalid/a", attempts=1)


def test_http_request_reports_unreachable_after_its_attempts(vss, monkeypatch):
    def timeout(*args, **kwargs):
        raise TimeoutError("timed out")

    monkeypatch.setattr(vss.urllib.request, "urlopen", timeout)
    with pytest.raises(vss.UnreachableError):
        vss.http_request("https://example.invalid/a", attempts=2, pause=0)


def test_a_check_of_some_entries_does_not_move_the_day_of_the_last_full_one(
    vss, tmp_path, monkeypatch
):
    """The site shows `generated_on` as the last check of its sources: three entries are not all."""
    entry = {
        "kind": "eurlex",
        "act": "32024R1689",
        "article": "Art. 50",
        "paragraph": "1",
        "lang": "IT",
        "excerpt": "siano informate del fatto di stare interagendo con un sistema di IA",
    }
    registry = tmp_path / "sources.json"
    registry.write_text(
        json.dumps({"sources": [{**entry, "id": "old"}, {**entry, "id": "new"}]}), encoding="utf-8"
    )
    monkeypatch.setattr(vss, "check_entry", lambda entry, reader: {"status": "verified"})

    def run(output, *args):
        files = ["--registry", str(registry), "--output", str(output), "--cache", str(tmp_path)]
        assert vss.main([*files, *args]) == 0
        outcomes = json.loads(output.read_text(encoding="utf-8"))
        days = {r["id"]: r["verified_on"] for r in outcomes["sources"]}
        return outcomes["generated_on"], days

    output = tmp_path / "sources.verified.json"
    assert run(output, "--date", "2026-11-11") == (
        "2026-11-11",
        {"old": "2026-11-11", "new": "2026-11-11"},
    )
    assert run(output, "--date", "2026-12-02", "--only", "new") == (
        "2026-11-11",
        {"old": "2026-11-11", "new": "2026-12-02"},
    )
    assert run(output, "--date", "2026-12-03")[0] == "2026-12-03"
    # With no outcomes, or none that state a day, there is no full check to keep the day of.
    first = tmp_path / "first.json"
    for content in (None, "", "[]", "{}", '{"generated_on": null}', '{"generated_on": "ieri"}'):
        if content is not None:
            first.write_text(content, encoding="utf-8")
        assert run(first, "--date", "2026-12-04", "--only", "new") == (
            "2026-12-04",
            {"new": "2026-12-04"},
        ), content


def test_load_registry_refuses_malformed_entries(vss, tmp_path):
    def registry(**fields):
        path = tmp_path / "sources.json"
        entry = {
            "id": "ok-1",
            "kind": "eurlex",
            "act": "32024R1689",
            "article": "Art. 50",
            "paragraph": "1",
            "lang": "IT",
            "excerpt": "siano informate del fatto di stare interagendo con un sistema di IA",
        }
        path.write_text(json.dumps({"sources": [{**entry, **fields}]}), encoding="utf-8")
        return path

    assert [e.id for e in vss.load_registry(registry())] == ["ok-1"]
    for bad in (
        {"id": "Not Valid"},
        {"kind": "blog"},
        {"act": "AI Act"},
        {"article": "da qualche parte"},
        {"excerpt": ""},
        {"in_force_from": "2026-10-23"},  # only for texts read on Normattiva
        {"paragraph": "1, lettera a)"},  # a number the check could not read
        {"paragraph": "primo"},
        {"kind": "document", "url": "https://example.com/determina.pdf"},
        {"kind": "document", "url": "http://www.acn.gov.it/determina.pdf"},
    ):
        with pytest.raises(ValueError):
            vss.load_registry(registry(**bad))


def test_the_committed_registry_is_well_formed(vss):
    entries = vss.load_registry(REGISTRY)
    assert len(entries) > 50
    assert len({e.id for e in entries}) == len(entries)
