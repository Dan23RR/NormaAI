# Pilota: un risolutore sul testo degli articoli 111 e 113 dell'AI Act

Relazione del lavoro della sera del 1/12/2026, chiusa nella notte del 2/12/2026. Non è un
parere legale. Il testo usato è quello di EUR-Lex (CELLAR),
che non fa fede: fa fede la Gazzetta ufficiale dell'Unione europea.

**In una frase:** messi in forma logica gli articoli 113 e 111 dell'AI Act consolidato al
27/7/2026, con 16 clausole citate alla lettera e verificate da NormaAI; due forme scritte
separatamente (indipendenza parziale), confrontate dal risolutore Z3, e le sei domande del
passo 5 danno 11 esiti, il primo dei quali è che l'art. 111(2), dopo l'Omnibus, rinvia a «la
data» di applicazione del capo III mentre l'art. 113 ne dà quattro; la taratura ha trovato 32
alterazioni su 32 sull'art. 113 e 51 su 55 sull'art. 111 (le 4 perse sono date dentro letture
che aveva solo una delle due forme).

**Da dove vengono gli esiti** (aggiunto il 2/12/2026 di mattina: la prima stesura lasciava
credere che li avesse trovati il risolutore). Dal confronto automatico delle due forme ne è
uscito uno, la scheda 6. La scheda 5 e «as from that date» della scheda 11 le ha viste l'agente
mentre scriveva la forma B. Gli altri li ho notati io leggendo i due articoli o scrivendo la
forma A, prima di interrogare il risolutore; il conflitto della scheda 4 l'hanno scritto tutte
e due le forme. Le due prove della domanda 3 («immesso dopo, trattato meglio» e «obbligo che si
spegne») le ho scritte sapendo già delle schede 2 e 8. Il risolutore ha dato un caso concreto
per ogni lettura e ha dimostrato dove non c'è nessun caso. Il pilota quindi non prova che il
risolutore trovi da solo i difetti di un testo mai letto.

**Aggiunta del 2/12/2026, pomeriggio: i considerando.** Nel pilota non li avevo letti. I
considerando 39 e 40 del regolamento (UE) 2026/1744 (testo pubblicato, letto su CELLAR)
spiegano l'art. 111(2) e le date del capo III:

- *Quale unità conta per l'art. 111(2)* (considerando 39): la prima di quel tipo e modello, non
  ogni unità venduta: «the decisive factor is the date on which the first unit of that type and
  model of high-risk AI system was placed on the market or put into service on the Union market
  for the first time». Dove le schede applicano l'art. 111(2), «immesso il giorno X» va letto
  come il giorno della prima unità. Per i paragrafi 1, 3 e 4 il considerando non dice niente:
  lì le risposte valgono quando la prima unità e quella in esame hanno lo stesso giorno.
- *Scheda 1, quale data:* il considerando 39 parla dei sistemi «già immessi sul mercato o messi
  in servizio prima che si applichino le pertinenti disposizioni del regolamento (UE)
  2024/1689»; il considerando 40 fissa «la data di applicazione del capo III, sezioni 1, 2 e 3»
  al 2/12/2027 e al 2/8/2028. Sono due indizi per la lettura a (la data della lettera c), ma il
  primo non nomina una data e il secondo non nomina l'art. 111: la domanda resta aperta, e ora
  li cita tutti e due.
- *Scheda 5, tutto il regolamento o solo il capo III* (considerando 39): a progettazione
  invariata le altre unità possono restare sul mercato «senza ulteriori obblighi, requisiti o la
  necessità di certificazioni aggiuntive», un indizio per «tutto il regolamento»; dopo una
  modifica significativa il fornitore dovrebbe «conformarsi pienamente a tutte le pertinenti
  disposizioni di tale regolamento applicabili ai sistemi di IA ad alto rischio», un indizio per
  «solo le regole sull'alto rischio». Gli artt. 4 e 50 non sono nominati: resta aperta.

Un considerando aiuta a interpretare, non è una norma. Gli altri considerando li ho solo
cercati per parole (art. 111, capo III, sistemi già sul mercato), non letti tutti.

## Decisioni per te

1. **Mandare la domanda del primo esito al Service Desk dell'AI Act.** Consiglio: sì, dopo
   averla riletta (testo in fondo, in inglese semplice). La mandi tu.
2. **Prima di mandarla, ricontrollare i passi citati sulla Gazzetta ufficiale** (regolamento
   2026/1744: articolo che modifica gli artt. 111 e 113, considerando 39 e 40). Consiglio: sì,
   dieci minuti; io ho letto il testo consolidato e, per i considerando, quello pubblicato, tutti
   e due su CELLAR.
3. **Allargare il pezzo** (art. 4 bis, art. 49, contenuto degli obblighi). Consiglio: no, non
   ora. Prima la risposta dell'ufficio sul primo esito; le piste fuori dal pezzo sono scritte
   sotto, senza risolutore.
4. **Commit e pubblicazione del pilota.** Oggi la cartella `pilots/ai_act_solver/` è fatta di
   file non tracciati sul ramo `feat/pilot-solver-ai-act`: nessun commit, nessun push.
   Consiglio: commit sul ramo e PR in bozza, dopo la suite completa verde sullo stesso commit.
   Il pilota non tocca `src/` né `tests/` né `pyproject.toml`.
5. **Z3 fuori da `pyproject.toml`.** Consiglio: sì per il pilota (gira col Python di sistema,
   z3-solver 4.16.0 era già installato; vedi `requirements-solver.txt`). Se il pilota entra in
   NormaAI, si aggiunge come dipendenza opzionale.

## Che cosa è stato messo in forma logica

- Testo: 02024R1689-20260727, inglese (italiano bloccato per la lettura), letto il 1/12/2026
  con `CellarTextSource` di NormaAI e bloccato in `texts/` nel formato del file di blocco del
  controllo documenti, con impronta NormaAI e SHA-256 di ogni articolo. Più il testo adottato
  nel 2024, solo per confronto, e l'art. 4 del regolamento (UE) 2026/1744.
- Articolo 113: 7 regole (`forms/agreed.py`), una per ogni data, con le eccezioni (art. 5
  nuovo, art. 101, art. 6(5)); date come numeri; classi dei sistemi come variabili.
- Articolo 111: i quattro paragrafi, letti insieme all'art. 113, come risposta a «il giorno X
  l'operatore deve rispettare questa parte del regolamento per questo sistema?».
- Le disposizioni nominate entrano come unità con una data (25 unità) e per i rinvii che
  contengono; dell'art. 6 solo le condizioni della classificazione.
- Ogni clausola porta la citazione esatta: 16 nella forma concordata, 20 nelle schede, tutte
  verificate da `verify_citation` di NormaAI (corrispondenza esatta, nello stesso articolo),
  con ricevuta in `receipts/`.

## Il confronto delle due forme (passo 4, `REGISTRO.md`)

La forma B l'ha scritta un agente separato (modello Sonnet) che ha visto solo il testo, il
vocabolario, il motore e le istruzioni, non la forma A. Risultato: sull'art. 113 zero
differenze su 25 unità; sull'art. 111 un errore della mia forma (E-A1, l'art. 50(2) preso per
sbaglio come art. 5: corretto) e un'ambiguità vera (scheda 6). Ogni forma ha anche segnato dove
il testo, per lei, permette più letture: la forma concordata le tiene tutte (otto scelte) e le
domande le provano tutte. Una di queste, `annex_listed` (il punto i della lettera c) letto
come «ogni sistema dell'allegato III»), le parole non la sostengono: la tengo solo per
mostrare che cosa cambierebbe, e non conta come lettura nelle schede. Tre scelte invece le due
forme le hanno fatte uguali senza segnarle, e il confronto non le può vedere: vedi «Limiti».

I pesi delle schede: **importante** se la lettura decide se tutto il regolamento o un capo
intero si applica a dei sistemi, per mesi o anni; **medio** se decide un solo obbligo o una
sola data, o riguarda solo sistemi che stanno in due classi insieme; **minore** se riguarda
obblighi della Commissione o delle autorità, un rinvio che il contesto chiarisce, o un solo
giorno. Li ho definiti dopo la prima stesura, su rilievo del revisore (`CRITERI.md`).

## Gli esiti (passi 5 e 7)

| Scheda | Esito | Tipo | Peso | Da quando |
|---|---|---|---|---|
| 1 | Art. 111(2): «la data di applicazione del capo III» non è una sola: secondo la lettura lo stesso sistema è «già sul mercato» o no | 1 | importante | Omnibus |
| 2 | Componenti dell'allegato X immessi dal 2/8/2027 alla data del capo III (1/12/2027 per l'allegato III, 1/8/2028 per l'allegato I) passano dal par. 1 al par. 2 dell'art. 111 | 3 | importante | Omnibus |
| 3 | Sistemi dell'allegato III non ad alto rischio (art. 6(3)): sezione 1 dal 2/8/2026 o senza data | 2 e 1 | medio | Omnibus |
| 4 | Sistema ad alto rischio per l'art. 6(1) e per l'art. 6(2): due date (2/12/2027 e 2/8/2028) | 1 | medio | Omnibus (nel 2024 solo un dubbio) |
| 5 | Art. 111(2): tutto il regolamento (artt. 4 e 50 compresi) o solo il capo III | 1 | importante | il dubbio anche 2024 |
| 6 | Art. 50(2): il par. 4 dell'art. 111 contro i par. 1 e 2 | 1 | medio | Omnibus |
| 7 | Art. 6(5): scadenza 2/2/2026, applicazione dal 2/8/2026 | 5 | minore | anche 2024 |
| 8 | L'art. 111 si applica dal 2/8/2026: obblighi che si spengono e tornano | 3 | minore | anche 2024 |
| 9 | Art. 78(3): già applicabile, rinvia a classificazione e documentazione che si applicano dopo | 4 | minore | anche 2024 |
| 10 | «Article 113(3)» nell'art. 111(1): l'art. 113 non ha paragrafi numerati | 6 | minore | anche 2024 |
| 11 | «By» una data e «as from that date»: il giorno di confine | 3 | minore | anche 2024 |

Le sei domande, una per una (`python solver/questions.py`, risultati in `runs/questions.json`):

1. Due risposte opposte: il conflitto interno della scheda 4; e le otto scelte di lettura, che
   cambiano la risposta in casi concreti (schede 1, 3, 4, 5, 6, 11).
2. Nessuna risposta: solo con una lettura della lettera c) (scheda 3); con le altre due il
   risolutore dimostra che non c'è nessuna lacuna.
3. Date di confine: la finestra dell'allegato X (scheda 2), il sistema ad alto rischio che
   genera contenuti immesso il 2/8/2026 (scheda 5, punto 4), gli obblighi che si spengono
   (scheda 8), le parole «by» e «as from that date» (scheda 11).
4. Rinvii in avanti: 16 trovati dall'estrattore; contano per i criteri solo quelli dell'art.
   78 (scheda 9). Gli articoli da 102 a 109, che chiedono di tenere conto dei requisiti del
   capo III, sezione 2 («shall be taken into account»; all'art. 105 «shall take into
   account»), e l'art. 6(5) preparano il futuro senza dipenderne. L'art. 110 non rinvia.
5. Scadenze prima dell'applicazione: una, l'art. 6(5) (scheda 7). Le scadenze dell'art. 111
   cadono tutte dopo il 2/8/2026.
6. Rinvii che non ci sono: uno, «Article 113(3)» (scheda 10).

Ogni scheda ha il caso in parole semplici, i passi alla lettera con l'impronta, il
ragionamento, il comando che lo rifà in meno di un secondo (`python solver/cards.py N`) e la
domanda per l'ufficio.

## La taratura (passo 6)

Alterazioni decise prima di lanciarla (`solver/calibrate.py`), su copie della forma
concordata, confrontate con la forma B intatta e col controllo «ogni data è nella sua
citazione»:

- **Art. 113: trovate 32 su 32.** 27 dal confronto, 5 solo dal controllo delle date: le date
  del 2/2/2025 e del 2/8/2025 spostate di un giorno avanti o indietro, e il 27/7/2026
  anticipato al 26. Cambiano solo giorni prima del 27/7/2026, che le domande non coprono.
- **Art. 111: trovate 51 su 55, 4 non trovate, più 4 equivalenti.** 43 dal confronto, 8 solo
  dal controllo delle date.
  - Le 4 non trovate sono date dentro i rami di letture che aveva solo la forma A (le tre
    letture alternative di «la data del capo III» e la lettura larga di «In any case»),
    scambiate con un'altra data del testo. Con quelle letture cambiano una risposta, ma il
    confronto con la forma B non le vede (la B non ha quelle letture) e il controllo delle
    date nemmeno (la data scambiata è in una citazione). È un buco vero del metodo: una
    lettura che ha una sola forma non ha nessuno che la controlli.
  - Le 4 equivalenti non cambiano nessuna risposta in nessuna delle 1152 combinazioni di
    letture: una condizione ripetuta (il par. 1 è già escluso prima) e tre condizioni che
    l'ambito delle domande rende inutili (solo fornitori, solo contenuti sintetici).
- Due errori miei nella taratura, corretti: la prima esecuzione sull'art. 111 non alterava le
  4 date scritte con `_due(...)`, e il controllo delle date non le guardava; poi la prova
  delle equivalenti usava solo le letture di base, e chiamava equivalenti quei 4 buchi (lo
  ha trovato il revisore). Con la prova su tutte le letture la taratura dell'art. 111 dura
  circa 10 minuti.

## Le quattro regole scritte a mano sull'Omnibus (`python solver/cards.py omnibus`)

- R1 (allegato III, dal 2/8/2026 al 2/12/2027) e R2 (allegato I, dal 2/8/2027 al 2/8/2028):
  **ritrovate** dal risolutore, confrontando la forma del 2024 (`forms/original_113.py`) con
  quella concordata.
- R3 (art. 4) e R4 (art. 10(5) diventato art. 4 bis): **non ritrovabili** con questa forma
  logica, perché dicono che cosa chiedono gli articoli, non da quando. Le impronte dei testi
  bloccati mostrano il cambiamento: l'art. 4 è diverso, l'art. 10 non ha più il paragrafo 5,
  l'art. 4 bis c'è solo nel 2026.

## Limiti

- Il testo è quello di EUR-Lex, non della Gazzetta ufficiale.
- Le due forme usano lo stesso vocabolario, scritto da me, e due modelli della stessa
  famiglia: gli errori che avessero in comune il confronto non li vede. Su 25 unità le due
  forme hanno dato le stesse date: o il testo è chiaro lì, o sbagliano allo stesso modo.
- Le alterazioni della taratura le ho scelte io: misurano quanto il metodo vede un errore
  messo in una sola forma, non gli errori comuni.
- Tre scelte comuni alle due forme, senza lettura, che il confronto non può vedere (le ha
  trovate la seconda revisione):
  1. per un sistema ad alto rischio sia per l'art. 6(1) sia per l'art. 6(2), la data del capo
     III dell'art. 111(2) è il 2/12/2027 (la scheda 1, punto 5, dice a parole che le date sono
     due);
  2. l'art. 111 conta già dal 27/7/2026, mentre per l'art. 113 si applica dal 2/8/2026: per
     i sei giorni dal 27/7 al 1/8/2026 confronto e domande usano questa lettura; solo la
     scheda 8 usa quella alla lettera;
  3. il vocabolario ha un solo giorno, «immesso sul mercato o messo in servizio», mentre
     l'art. 111(3) e (4) dicono solo «placed on the market»: per un sistema solo messo in
     servizio prima del 2/8/2026 le forme danno il rinvio al 2/12/2026 dell'art. 111(4), che
     il testo non gli dà.
- Non è modellato il secondo comma dell'art. 111(1) (la valutazione dei sistemi IT su larga
  scala): l'art. 111 non è quindi «intero» come dicono i criteri.
- Le domande riguardano i giorni dal 27/7/2026; un caso ha un solo giorno di prima modifica
  significativa; l'art. 111 come unità a sé l'ho aggiunto solo nella domanda 3.
- I rinvii li legge un estrattore a espressioni regolari: ho ricontrollato l'elenco a mano
  (`runs/questions.json`, voce `4_rinvii_letti`), ma un rinvio scritto in un modo che non
  prevede gli sfugge (per esempio «Annex IV», che ho letto io).
- «Già noto?»: ho guardato le FAQ del Service Desk (tutte, lette da agenti) e neurosymbolica
  (letto da un agente); non articoli di studi legali o di dottrina.
- Piste fuori dal pezzo, senza risolutore: l'art. 4 bis è nel capo I (si applica dal
  2/2/2025) ma esiste dal 27/7/2026 e rinvia all'art. 10, che si applica dal 2/12/2027; la
  registrazione dell'art. 49(2), nella sezione 5, si applica dal 2/8/2026; il contenuto
  dell'art. 6(4) (documentare la valutazione), che la scheda 3 usa per spiegare il caso.

## Passo 1, in breve (`RICERCA.md`)

Non ho trovato nessuno che lo faccia sugli atti UE con esiti confermati da un ufficio. Il più
vicino è neurosymbolica/clausal-rules-as-code, che ha messo in regole gli articoli 111 e 113
dello stesso testo, ma per rispondere a domande. Vernie e Grabmair (arXiv 2605.25186) usano
lo stesso metodo dei due formalizzatori su altre disposizioni. Catala in Francia: riferito,
non verificato alla fonte (la pagina della DGFiP blocca gli accessi automatici).

## La domanda per il primo esito (da mandare tu)

Prima di mandarla: la frase sulle FAQ (domanda 3) l'ho scritta perché le FAQ le hanno lette
degli agenti e non hanno trovato la risposta; se vuoi tenerla, dai tu un'occhiata alle FAQ.

> Subject: AI Act, Article 111(2) after Regulation (EU) 2026/1744: which date is "the date
> of application of Chapter III"?
>
> Dear AI Act Service Desk,
>
> I have a question on Article 111(2) of Regulation (EU) 2024/1689, as amended by
> Regulation (EU) 2026/1744.
>
> Article 111(2) now says that the Regulation applies to operators of high-risk AI systems
> "that have been placed on the market or put into service before the date of application of
> Chapter III referred to in Article 113", only if, as from that date, those systems are
> subject to significant changes in their designs.
>
> Article 113 now gives Chapter III more than one date:
> - Section 4 applies from 2 August 2025 (third paragraph, point (b));
> - Sections 1, 2 and 3 apply from 2 December 2027 for AI systems classified as high-risk
>   under Article 6(2) and Annex III, and from 2 August 2028 for AI systems classified as
>   high-risk under Article 6(1) and Annex I (point (c));
> - Section 5 is not named in points (a) to (d), and Article 6(5) is excluded from point (c),
>   so they apply from 2 August 2026 (second paragraph).
>
> Recital 39 of Regulation (EU) 2026/1744 says that the decisive factor is the date of the
> first unit of that type and model. It speaks of AI systems "already placed on the market
> or put into service before the relevant provisions of Regulation (EU) 2024/1689 apply".
> This seems to point to the dates of point (c), but the recital does not name a date.
> Recital 40 gives 2 December 2027 and 2 August 2028 as the dates of application of
> Sections 1, 2 and 3 of Chapter III, but it does not mention Article 111(2).
>
> Example: a high-risk AI system referred to in Annex III. The first unit of that type and
> model was placed on the market on 1 September 2026, and its design has not changed since.
> It is not a component of the large-scale IT systems of Annex X, and it is not intended to
> be used by public authorities. If the date in Article 111(2) is 2 December 2027, the
> system is covered by Article 111(2), and the Regulation applies to its operators only
> after a significant change. If the date is 2 August 2025 or 2 August 2026, the system is
> not covered, and Sections 1 to 3 of Chapter III apply to it from 2 December 2027.
>
> My questions:
> 1. Is "the date of application of Chapter III" the date given by Article 113, third
>    paragraph, point (c), for the class of the system (2 December 2027 for Annex III
>    systems, 2 August 2028 for Annex I systems)?
> 2. For a system classified as high-risk both under Article 6(1) and under Article 6(2),
>    which of the two dates applies?
> 3. Is this already explained in a Commission document? I did not find it in the Service
>    Desk FAQ.
>
> I ask as part of NormaAI, an open-source prototype that checks references to EU law
> against the texts published on EUR-Lex. I do not ask for legal advice.
>
> Kind regards,
> [firma]

## Verificato e non verificato

- **Letto alla fonte:** i testi su CELLAR il 1/12/2026 (identici a quelli in cache dall'11/11);
  i considerando 39 e 40 del regolamento 2026/1744 il 2/12/2026, italiano e inglese;
  COM(2026) 380 (copia del Consiglio); README di neurosymbolica e di Pushpavie/acta.
- **Letto alla fonte, ma non nella Gazzetta:** la data di pubblicazione del regolamento
  2026/1744, nell'intestazione del testo consolidato bloccato («►M1 REGULATION (EU) 2026/1744
  … of 8 July 2026 L 1744 1 24.7.2026»): GU L 1744 del 24/7/2026, in vigore il terzo giorno
  dopo, il 27/7/2026.
- **Riferito:** arXiv 2605.25186, nkrimmel, il manifesto di neurosymbolica, le FAQ del Service
  Desk (letti da agenti); Catala e la DGFiP (estratto di ricerca).
- **Provato col risolutore:** ogni risposta delle schede, le domande del passo 5, il
  confronto delle forme, la taratura, R1 e R2.
- **Verificato da NormaAI:** 16 citazioni della forma concordata, 16 della forma A, 12 della
  forma B, 4 della forma del 2024, 20 delle schede.
- **Non deciso:** quale lettura è giusta, in ogni scheda. È il compito dell'ufficio.

## Come si rifà tutto

Vedi `README.md`. In breve: `fetch_texts.py` e `verify_quotes.py` con `poetry run` dalla
radice; poi, dalla cartella del pilota col Python che ha Z3, `solver/engine.py check|compare`,
`solver/calibrate.py 113|111`, `solver/questions.py`, `solver/cards.py all|omnibus`. Ogni
comando del risolutore dura meno di 10 secondi, tranne la taratura dell'art. 111 (circa 10
minuti, per la prova delle equivalenti su tutte le letture).
