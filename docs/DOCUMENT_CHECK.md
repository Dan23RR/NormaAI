# Document check (prototype)

> Checks the legal references in a document a consultant already has (privacy notice, AI
> policy, contract clause, an assistant's answer) against the texts in force, EU law on
> CELLAR and Italian law on Normattiva, and records the provisions it cites so a later run
> says which ones changed. Prototype of "controlla un documento", started on 2026-10-28;
> Italian law since 2026-11-11.

## What it does

For every reference it finds ("art. 13 del GDPR", "Article 6(1)(f) GDPR", "art. 50, par. 5,
AI Act", "artt. 15-17", "considerando 47", "Allegato III", "paragrafo 9 dell'articolo 50"):

1. **Act.** The act written next to the reference, a name the document defines
   ("(di seguito «Regolamento»)"), or the act named earlier on the same line. Italian acts
   are resolved to their URN:NIR (see "Italian law" below); an act that cannot be resolved
   without guessing is reported, not checked. An act that amends another never takes the
   article: "Article 50(2), as amended by Regulation (EU) 2026/1744" is checked in the
   consolidated AI Act, and so is an article in a paragraph that names only the Omnibus.
   Acts named side by side ("Regulation (EU) 2016/679, Regulation (EU) 2018/1725 or
   Directive (EU) 2016/680") leave the article after them without act.
2. **Provision.** The article, recital or annex must exist in the latest CELLAR consolidated
   text dated no later than the day of the check (see «Versioni consolidate con una data
   futura»; for Italian law: the article in force today on Normattiva), and so must each cited
   paragraph or comma. A provision missing today but present in an earlier version is
   reported as repealed or renumbered.
3. **Quotes.** Each quote («...», “...”, "...") goes through the production verifier
   (`src/agents/citation_verifier.py`, same normalisation and thresholds): in the cited
   provision, then elsewhere in the act, then in the earlier versions. A quote found only in
   an earlier version is **outdated**, and the report shows the provision then and now.
4. **Document date** (`--data`). The provision in force on that date is compared with
   today's. When paragraphs are cited, only those paragraphs count.
5. **Statements.** A sentence that states in its own words a rule an amendment changed
   ("the obligations for Annex III systems apply from 2 August 2026") is reported too: see
   "Statements about rules that changed".

Every provision found in force goes into a lock file (`*.norma-lock.json`): source
(`fonte`: `eurlex` or `normattiva`), act (CELEX or URN:NIR), version, article, text, SHA-256
of the normalised text. For an Italian article `versione` and `consolidato_al` are the day
the text in force was read. `--ricontrolla` compares a lock file with the texts in force and
reports what changed: "which documents to redo". A lock file written before Italian law was
read has no `fonte`: its entries are EU provisions.

## Outcomes

| Outcome (report label) | Group | Meaning |
|---|---|---|
| Citazione superata | da correggere | The quote matches only an earlier wording; the card shows before and after |
| Affermazione superata | da correggere | A sentence states, in its own words, a rule an amendment changed; the card shows the passage of the provision in force |
| Cambiato dopo la data del documento | da correggere | The provision in force on `--data` differs from today's (in the cited paragraphs or commi, when cited); for a statement, the rule changed after that date |
| Non esiste nel testo vigente | da correggere | Article, paragraph or comma not in the text in force: never existed, repealed (the card shows the last wording), or not yet in force |
| Citazione diversa dal testo ufficiale | da correggere | The quote almost matches but words differ (a number, a negation, a short word); the card lists the differing words |
| Citazione non trovata | da correggere | The quote is in no wording of the cited provision |
| Citazione in un altro paragrafo, Citazione in un altro comma | da correggere | La citazione è nell'articolo citato, parola per parola, ma non nel paragrafo o comma indicato dal riferimento: il messaggio dice in quale è |
| Citazione in un altro articolo | da controllare | EU law: the quote is in another article of the act |
| Testo ufficiale non raggiungibile | da controllare | CELLAR or Normattiva did not answer and nothing is cached |
| Versione più recente non leggibile | da controllare | EU law: a later consolidated text exists but could not be read; the check used an older one |
| Affermazione da controllare | da controllare | A sentence states an old rule, but the text in force that was read does not confirm the change (older than the change, or changed again) |
| Estremi dell'atto da controllare | da controllare | Italian law: Normattiva has no act with this type, year and number, or its date differs from the document's |
| Articolo letto solo in parte | da controllare | Italian law: the API gives only the first 100 commi of a very long article |
| Modifica pubblicata, non ancora in vigore | da controllare | Italian law: the wording in force already has its last day set (a repeal or an amendment published) |
| Sentenza della Corte costituzionale in nota | da controllare | Italian law: Normattiva reports a ruling of unconstitutionality under the article; the text is unchanged |
| Atto non indicato | da controllare | A reference whose act cannot be told |
| Riferimento valido, Citazione verificata | a posto | The provision exists; the quote is in the text in force, word for word |
| Atto che il controllo non legge | fuori copertura | Regional laws, ministerial decrees, d.P.C.M., circulars, annexes of Italian acts |

## Statements about rules that changed

A document can state a rule without quoting it: "the obligations for Annex III systems apply
from 2 August 2026 (Article 113)". The reference is valid and there is nothing to quote, but
the Digital Omnibus on AI (Regulation (EU) 2026/1744, in force since 27 July 2026) changed the
date. `src/document_check/stale_facts.py` holds a short list of such rules. A rule fires on a
sentence (split at a line break, a semicolon or a full stop, never after "art.", "par.", "n.",
"d.lgs.") when its words of the old rule are there outside quotation marks (an old wording
quoted is a "Citazione superata"), the sentence is about the rule's topic, it is not a correct
statement with the same words, it neither states the new rule nor says that the rule changed
("originally", "postponed", "no longer", "Omnibus", "inizialmente", "rinviato", "non più"), and
none of its references belongs to another act.

| Rule | Old rule, English and Italian | The sentence must mention | Left alone when it mentions | Provision now |
|---|---|---|---|---|
| R1 | 2 August 2026 ("August 2, 2026", "02/08/2026", "dall'agosto 2026") | high-risk, alto rischio, Annex III, Article 6(2) | Article 50, transparency, general-purpose, GPAI, finalità generali, uso generale, sandboxes, 2030, an exception ("except", "ad eccezione"), 2 December 2027, 2 August 2028 | art. 113, terzo comma, lettera c), punto i) |
| R2 | 2 August 2027 | Annex I, safety components, Article 6(1), Union harmonisation legislation | as R1, and delegated acts | art. 113, terzo comma, lettera c), punto ii) |
| R3 | "sufficient level of AI literacy", "to their best extent", "livello sufficiente di alfabetizzazione", "nella misura del possibile" | AI literacy, alfabetizzazione; and Article 4, the AI Act, the Regulation, providers, deployers or an obligation (a company's own aim is left alone) | "support the development of AI literacy", "specific level", "sostenere lo sviluppo", "livello specifico" | art. 4, par. 1 |
| R4 | Article 10(5), art. 10, par. 5 | special categories, sensitive data, bias, categorie particolari, distorsioni | Article 4a, art. 4 bis | art. 4 bis |

Each statement is a finding of its own, on the provision now in force, read on CELLAR at run
time in the document's language. The card shows the sentence with the outdated words marked,
the rule's message, the passage of the official text that states the rule now (point (c) of
art. 113, paragraph 1 of art. 4 and of art. 4 bis), the article before and after the change
when the rule stayed in it, and the EUR-Lex link. The message is given only when that passage
says what the rule expects (the new dates, the new wording of art. 4, art. 4 bis on special
categories of data); otherwise the outcome is "Affermazione da controllare", or "Testo
ufficiale non raggiungibile". A document dated (`--data`) before 27 July 2026 was right when
written: "Cambiato dopo la data del documento". The provision goes into the lock file like a
cited one. The terminal summary counts statements apart from the provisions cited and quotes
their outdated words; the API returns them with `rule` set ("R1").

## Italian law (Normattiva)

Italian acts are read on the Normattiva open data API
(`https://api.normattiva.it/t/normattiva.api`, specification
`https://dati.normattiva.it/assets/come_fare_per/API_Normattiva_OpenData.pdf`), one article
per request, as in force on a day (`POST .../atto/dettaglio-atto-urn` with
`urn:nir:...~art2ter!vig=YYYY-MM-DD`, or `@originale` for the text as first published). No key
is needed; the data are licensed CC BY 4.0. The whole act is never downloaded.

- **Citation forms.** "d.lgs. 196/2003", "D.Lgs. n. 196 del 2003", "decreto legislativo
  30 giugno 2003, n. 196", "legge 241/90", "l. 300/1970", "decreto-legge", "D.L.", "D.P.R.",
  "r.d.", "legge costituzionale", "Cost."; the codes and common names: Codice civile (c.c.,
  cod. civ.), Codice penale (c.p.), c.p.c., c.p.p., Codice privacy, Statuto dei lavoratori,
  Codice del consumo, CAD, TUIR, legge fallimentare, and acts cited by number (d.lgs.
  231/2001, d.lgs. 81/2008, l. 241/1990). The names are read with whatever capitals
  ("Codice Privacy", "STATUTO DEI LAVORATORI", "Cod. Civ.", "C.C."); "Costituzione", "Cost."
  and the initials CAD, TUIR, TUF, TUB, TUEL only in these capitals (the last four also with
  full stops, "T.U.I.R."). The full name of a code followed by "militare" or "svizzero" is
  another act, not the Italian code ("Codice penale militare di pace", "Codice civile
  svizzero"); cut short or by its initials ("c.c. svizzero") it is still read as the Italian
  code. Commi: "comma 1-bis", "secondo comma", "commi primo e secondo". A bare "decreto
  81/2008", or an article that could belong to two acts, is not guessed.
- **Checks.** The article and each cited comma must be in the text in force today. A quote
  is verified word for word with the production verifier on the article in force; failing
  that, on the wording in force on the document's date, the earlier wordings (up to five)
  and the original text: found there, it is "Citazione superata". With `--data`, a wording
  that started after that date is compared with the one in force then.
- **Cache.** One JSON file per article under `<cache>/normattiva`. A wording still in force
  is asked again after a day, a wording that has ended after a month, a missing article or
  act after a day. When the API does not answer, the last answer is used and the report
  says from which day it is.
- **Client.** One request at a time, 0.4 s between requests, 20 s timeout, two retries on a
  network error, HTTP 429 or 5xx. Only the API's own answers for a missing act (HTTP 400
  code 1003, 404 "atto non trovato") or article (404) mean "does not exist"; any other error
  is "Testo ufficiale non raggiungibile".
- **Not official.** Normattiva's texts are not official: the Gazzetta Ufficiale prevails in
  case of discrepancy. The report says so and credits Normattiva (CC BY 4.0). Editorial marks
  and update notes are removed from the text; rulings of the Constitutional Court that sit
  only in the notes are flagged.

## Versioni consolidate con una data futura

CELLAR elenca alcuni testi consolidati prima della loro data: a novembre 2026 la Direttiva
contabile (2013/34/UE) aveva già il testo consolidato al 30/01/2027 (`02013L0034-20270130`).
Il testo vigente è il consolidato più recente con una data non successiva al giorno del
controllo; quelli con una data successiva non si leggono, e ogni esito lo dice: «Esiste già il
testo consolidato al 30/01/2027, non ancora applicabile: il controllo è fatto sul testo
consolidato al 18/03/2026». Le citazioni si confrontano con il testo vigente e con i
precedenti, mai con quello futuro, e il file delle disposizioni registra il testo vigente. Il
ricontrollo (`--ricontrolla`, sorveglianza) segue la stessa regola: un consolidato non ancora
applicabile non è un cambiamento e non fa scattare avvisi; dal giorno della sua data diventa il
testo vigente e, se l'articolo cambia, il ricontrollo lo segnala. Con `--data` il testo alla
data del documento è, come prima, il più recente con una data non successiva a quella.

## Articoli del documento

Un contratto numera i propri articoli e li richiama: non sono articoli della legge che nomina.
Non vengono controllati né messi nel file delle disposizioni (quindi la sorveglianza non li
segue); il report HTML e la riga di comando li elencano come «Articoli del documento, non
controllati». L'API e l'interfaccia per ora non li mostrano: non sono salvati con il controllo.

- **Riferimenti al documento stesso**: l'articolo seguito da «del presente contratto», «accordo»,
  «atto», «documento», «regolamento», «disciplinare», «statuto»; «delle presenti condizioni
  (generali)»; «delle Condizioni Generali (di contratto, di servizio, di vendita, di fornitura,
  d'uso)»; «del contratto» (non «del contratto collettivo»); «dell'accordo» (non «dell'accordo
  di», «sul», «quadro»); «of this Agreement», «of this Contract», «of this Addendum» (anche con
  «the»), «of this Policy», «of these Terms», «of the Terms and Conditions», «hereof», «herein»,
  «hereunder», «hereto». Vale anche se dopo è nominato un atto. «Del Regolamento» da solo non
  conta: è il modo in cui un documento chiama il GDPR definito come «Regolamento».
- **Titoli degli articoli**: una riga che comincia con un articolo seguito solo da un titolo
  («Art. 5 - Durata», «Articolo 5 (Durata)», «Art. 5. Durata», «ARTICOLO 5 - OGGETTO», «Article
  5 - Term»), senza un atto scritto accanto. Conta solo in un documento che ha articoli propri:
  che si dice contratto, accordo, condizioni generali o termini («il presente Contratto», «these
  Terms», «hereof»), o che ha una riga per il suo articolo 1 («Art. 1 - Oggetto»). Così in
  un'informativa che elenca «Art. 15 - Diritto di accesso» l'articolo resta quello del GDPR.
  «Section 5. Fees» non è mai stato letto come riferimento. Una riga con il solo «Articolo 5»,
  senza titolo, resta un riferimento normale.
- **Un atto nominato accanto vince**: «Art. 33 GDPR - Notifica», «Articolo 13 del Regolamento
  (UE) 2016/679», «art. 28 del GDPR (Responsabile del trattamento)» restano articoli del GDPR.
  Un'informativa che nomina il GDPR una volta e poi cita «art. 15» continua a dare l'articolo al
  GDPR, e l'articolo entra nel file delle disposizioni.

## Paragrafo e comma citati

Quando il riferimento indica un paragrafo o un comma («art. 33, par. 2», «Article 6(1)», «art.
13, comma 2»), una citazione trovata parola per parola nell'articolo deve stare in quel
paragrafo o comma; altrimenti l'esito è «Citazione in un altro paragrafo» (o «in un altro
comma»), da correggere, con il messaggio «La citazione è nel testo vigente, parola per parola,
ma nel par. 1, non nel par. 2 citato». Per il diritto UE il paragrafo è quello che il
verificatore indica (la riga numerata «1.», «2.» in cui la citazione comincia: un paragrafo
citato come «1-bis» vale come «1»); per il diritto italiano è il comma, tra quelli che
Normattiva dà, che contiene le prime parole del passo trovato. Se il riferimento non indica
paragrafi, o il paragrafo non si capisce (articoli senza paragrafi numerati, commi non
distinguibili), la citazione resta «Citazione verificata».

## Lingua delle citazioni

La lingua del documento si decide sulle sue parole fuori dalle citazioni (le parole citate
contano solo se il resto non ne ha): una policy in inglese che cita la legge in italiano è in
inglese. È la lingua in cui si leggono le disposizioni citate e quella del file delle
disposizioni (`lingua`).

La lingua di ogni citazione si decide a parte, dalle parole brevi che solo una delle due lingue
ha («il», «della», «che», «è»; «the», «of», «shall», «which»); quando non bastano, vale la
lingua del documento. La citazione si cerca prima nei testi ufficiali della sua lingua
(disposizione citata, resto dell'atto, versioni precedenti); se lì non c'è, nemmeno quasi, si
cerca anche nei testi dell'altra lingua, che vengono letti solo in quel caso. Un esito trovato
nella lingua diversa da quella del documento lo dice («La citazione è nel testo vigente in
italiano, parola per parola»); una citazione superata in quella lingua indica la versione che la
contiene, senza il confronto parola per parola tra prima e dopo, che mischierebbe due lingue.
Una citazione che non è in nessuna delle due risulta «Citazione non trovata», «né in italiano
né in inglese»; se il testo dell'altra lingua non c'è su CELLAR, il messaggio lo dice. Le
ricerche nell'altra lingua contano nel limite di ricerche del controllo (sotto). Il diritto
italiano si legge solo in italiano.

## Limiti di dimensione e di tempo

Un documento costruito apposta non deve tenere occupato il server: il controllo gira in un
thread con un tempo massimo di 120 secondi (`document_check_timeout_seconds`), ma un thread
non si può fermare, quindi è il lavoro stesso a dover finire presto.

- **File e testo.** Il file caricato pesa al massimo 10 MB (`document_check_max_bytes`), il
  suo testo ha al massimo 400.000 caratteri (`document_check_max_chars`) e il documento cita
  al massimo 300 disposizioni (`document_check_max_references`). Un .docx è un archivio zip:
  prima di leggerlo, viene rifiutato se le sue parti aperte (testo, stili, immagini) superano
  in tutto 20 MB, o se una parte di più di 1 MB è compressa più di 100 volte (un documento
  vero comprime il testo da 5 a 15 volte, una «bomba zip» migliaia di volte). La risposta è
  «Non riesco a leggere il file». Le dimensioni sono quelle che l'archivio dichiara: il
  lettore zip non dà mai più byte di quelli dichiarati e rifiuta una parte che non torna.
- **Lettura dei riferimenti.** Il tempo cresce con la lunghezza del testo, non con il suo
  quadrato. Un testo di 400.000 caratteri fatto per essere lento (migliaia di atti con nomi
  definiti, riferimenti, citazioni e atti modificativi sulla stessa riga, oppure lunghe file
  di spazi dopo un riferimento o dopo le virgolette che aprono una citazione) si legge in uno o
  due secondi; prima ne servivano da 40 secondi a più di 19 minuti, e 20 KB fatti di spazi
  bastavano per 55 secondi. Un nome definito («di seguito "Regolamento"») indica l'atto della
  sua ultima definizione che lo precede. `tests/test_document_check_scale.py` lo controlla in
  CI con un limite di 15 secondi per testo.
- **Citazioni.** Una citazione si cerca prima nella disposizione citata, in pochi millesimi
  di secondo. Solo se lì non c'è si cerca nel resto dell'atto e nelle versioni precedenti, e
  ognuna di queste ricerche rilegge l'intero atto (da un decimo a qualche decimo di
  secondo). Un controllo ne fa al massimo 60 (`check.WIDE_SEARCHES`); una citazione oltre
  questo numero risulta «Citazione non trovata» nella disposizione citata, o «Citazione
  diversa dal testo ufficiale» se lì ci sono quasi le stesse parole, con una nota che dice
  che cosa non è stato cercato e consiglia di dividere il documento. La stessa citazione
  ripetuta si cerca una volta sola.
- **Letture in parallelo.** Nel processo dell'API i controlli girano in più thread
  (`document_check_workers`) e condividono la stessa fonte dei testi ufficiali, con una
  serratura per ogni testo: una versione di un atto in una lingua, un articolo di un atto
  italiano. Due controlli che chiedono lo stesso testo aspettano un solo scaricamento e una sola
  analisi; testi di atti diversi si leggono nello stesso momento (prima una sola serratura
  serializzava tutte le letture). Gli elenchi delle versioni passano per una serratura comune,
  perché il client EUR-Lex interroga SPARQL con un solo oggetto che i thread non possono
  condividere (dalla cache, un elenco si legge subito); a Normattiva va una richiesta alla
  volta, come prima.

Misurato il 18/11/2026 senza rete, con i testi ufficiali già in cache (GDPR in italiano): una
nota con 20 citazioni giuste passa da 3,3 a 0,1 secondi; una nota di 4 KB con 50 citazioni
inventate da 26,6 a 12,6 secondi, una di 27 KB con 300 da 88 a 11 secondi; un documento di 317
KB con 290 riferimenti e quasi 3.500 citazioni inventate finisce in 24 secondi. Un testo di
400 KB costruito per essere lento viene rifiutato per i troppi riferimenti in meno di un
secondo, dopo averlo letto.

## Use

```bash
python scripts/check_document.py informativa.docx
python scripts/check_document.py policy_ia.pdf --data 2026-03-15
python scripts/check_document.py --ricontrolla informativa.norma-lock.json
```

Formats: `.docx` (tables included), `.pdf` (text layer only, no OCR), `.html`, `.txt`, `.md`.
The report (`*.controllo.html`) is in Italian. Texts are cached in `$NORMAAI_TEXT_CACHE`
when set, otherwise in `~/.cache/normaai/cellar`, or under the system temporary folder when the
home cache cannot be created (`--cache` to change it); Italian articles go in its `normattiva`
folder. The list of EU versions is asked again after a day.

From Python (the API and the scheduled re-check use the same objects):

```python
from src.document_check.sources import default_source   # EU (CELLAR) + Italian (Normattiva)
from src.document_check.check import check_text, build_lock, recheck
check = check_text(text, default_source(), document="nota.docx", document_date="2026-03-15")
changes = recheck(build_lock(check), default_source())
```

## Design

| Module | Role |
|---|---|
| `src/document_check/extract.py` | Acts, provisions, quotes in the document text (no network) |
| `src/document_check/stale_facts.py` | Rules of statements an amendment made untrue; sentences that state them (no network) |
| `src/document_check/official.py` | Versions and articles from CELLAR: `EurLexClient.list_consolidated_celex`, `download_full_text_html`, the corpus chunker; on-disk cache |
| `src/document_check/normattiva.py` | Italian articles from the Normattiva open data API: client, HTML parsing, on-disk cache |
| `src/document_check/sources.py` | `default_source()`: EU and Italian law behind one object; `default_cache_dir()` |
| `src/document_check/check.py` | Statuses, lock file, re-check |
| `src/document_check/report.py` | HTML report, terminal summary |
| `scripts/check_document.py` | Command line |
| `tests/test_document_check.py` | Offline tests with a fake source |
| `tests/test_document_check_stale_facts.py` | Offline tests of the statements, English and Italian, with a fake source of the AI Act before and after the Omnibus |
| `tests/test_document_check_normattiva.py` | Offline tests on Normattiva answers recorded on 2026-11-11 (`tests/fixtures/normattiva/`) |

## Known limits

- EUR-Lex consolidated texts are documentation; only the Official Journal is authentic.
- Unusual ways of citing can be missed; an article without an act ("si veda l'art. 22") is
  reported, not guessed, when the document names more than one EU act.
- Some consolidated versions have no XHTML in CELLAR (the AI Act of 2024-07-12 in Italian):
  the check falls back to the version before, down to the act as adopted.
- Italian law: only the cited articles of state acts on Normattiva are read; regional
  laws, ministerial decrees, circulars and annexes are listed, not checked. A quote of an
  Italian act is looked for in the cited article only. Of a very long article (art. 1 of a
  budget law) the API gives the first 100 commi. Normattiva does not apply rulings of the
  Constitutional Court to the text.
- Statements: only the four rules of `stale_facts.RULES` (the AI Act after the Digital
  Omnibus). A rule said in other words is missed, and a sentence that also names Article 50,
  transparency, GPAI, the Omnibus or the new dates is left alone, even when another part of
  it is outdated: the rules prefer missing a statement to flagging a right one.
- No case law, no authority guidance yet.
- Scanned PDFs (no text layer) give no text.

Measured on 2026-10-28 on a sample AI policy (12 provisions cited, 3 planted errors: an
outdated quote of AI Act art. 4, a paragraph that does not exist, an invented quote): all
three found, 7 provisions confirmed, 2 Italian references listed; 21 s on the first run,
7 s with the cache.

Measured on 2026-11-11 (live, empty cache): the sample note of 2026-03-15 with seven EU
provisions and two Italian ones (art. 24 d.lgs. 138/2024, art. 13 l. 132/2025, both found in
force) took 79 s, 64 s with the cache (almost all of it reading the EU texts); a note of six
Italian references with four planted errors (a number changed in a quote, an article that does
not exist, a repealed article, a quote of a wording replaced after the note's date) and a
provision amended after that date: all found, 13 s on the first run, 4 s with the cache.
