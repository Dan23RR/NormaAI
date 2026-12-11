# Passo 2: criteri, scritti prima del codice (1/12/2026)

Questi criteri valgono per tutto il pilota. Si cambiano solo scrivendo qui che cosa è
cambiato, quando e perché, prima di rilanciare le domande.

Nota del 2/12/2026: li ho scritti prima delle forme logiche, ma dopo aver letto gli articoli
111 e 113, e avevo già notato alcuni dei punti che poi sono diventati schede. Non sono quindi
criteri scritti alla cieca.

## Il pezzo, e non di più

- Testo: regolamento (UE) 2024/1689 (AI Act), versione consolidata 02024R1689-20260727
  (27/7/2026, dopo il regolamento (UE) 2026/1744), in inglese, letto su CELLAR con
  `CellarTextSource` di NormaAI e bloccato in `texts/` con l'impronta. L'italiano è bloccato
  solo per la lettura. I testi di EUR-Lex e CELLAR non fanno fede: fa fede la Gazzetta
  ufficiale dell'Unione europea.
- In forma logica: l'articolo 113 intero e l'articolo 111 intero.
- Le disposizioni che i due nominano entrano solo come serve alle loro regole:
  - capi e sezioni (I, II, III e le sue sezioni, V, VII, XII) come insiemi di articoli, letti
    dalla struttura del testo; il loro contenuto no;
  - art. 5, paragrafo 1, lettere ba) e bb), e paragrafi 1 bis e 1 ter; art. 6, paragrafi 1, 2
    e 3 (solo le condizioni della classificazione, che la lettera c) usa) e paragrafo 5;
    art. 50, paragrafo 2; art. 78; art. 101; articoli da 102 a 110: come unità con una data,
    e per i rinvii che contengono;
  - allegati I, III e X: un sistema ci sta o no (è un dato del caso, non si legge l'allegato);
  - del regolamento 2026/1744 solo la data di entrata in vigore (art. 4).
- Fuori: che cosa chiedono gli obblighi, che cosa vuol dire «modifica significativa» o
  «immissione sul mercato» (sono dati del caso), linee guida, norme tecniche, diritto
  nazionale, gli altri articoli.

## Che cosa conta come esito

Un esito è una cosa piccola che un giurista controlla in pochi minuti: un caso concreto
(date, classe del sistema, ruolo dell'operatore) e i passi citati da cui viene. Sei tipi, uno
per domanda del passo 5:

1. **Due risposte opposte**: per lo stesso caso e lo stesso giorno, due clausole del testo,
   lette come sono scritte, danno risposte diverse (si applica, non si applica; due date).
2. **Nessuna risposta**: per un caso il testo non dà nessuna data né regola.
3. **Data di confine**: attorno a una data del testo la risposta cambia in modo che due
   letture delle parole («from», «before», «by») danno risposte diverse quel giorno; oppure
   due regole che dovrebbero toccarsi lasciano un intervallo scoperto o doppio.
4. **Rinvio in avanti**: una disposizione già applicabile usa, come condizione o come
   contenuto, una nozione o un obbligo di una disposizione non ancora applicabile, e per
   questo non si sa come applicarla. Non conta il rinvio che prepara il futuro senza
   dipenderne (per esempio: «se ne tiene conto quando si adottano atti»).
5. **Scadenza prima dell'applicazione**: una scadenza scritta in una disposizione cade prima
   del giorno da cui quella disposizione si applica.
6. **Rinvio a una disposizione che non c'è**: un rinvio punta a un articolo, paragrafo o
   punto che nel testo consolidato non esiste (anche quando l'uso permette di capire a che
   cosa voleva puntare: lo si dice).

Una **differenza tra le due forme logiche** (passo 4) non è un esito da sola: si rilegge il
testo e diventa o un errore di una delle due forme (si corregge e va nel registro degli
errori) o un'ambiguità vera, cioè due letture che le parole permettono entrambe e che danno
risposte diverse in un caso concreto. Solo l'ambiguità vera diventa un esito (tipo 1).

## Esiti ammessi per ogni domanda

- **Trovato**: un caso concreto, ripetibile con uno script in meno di un minuto.
- **Nessun caso, con questa forma logica**: il risolutore dimostra che nella forma concordata
  il caso non esiste. È un esito valido e si scrive così. Non dice niente oltre la forma
  logica: se la forma sbaglia, sbaglia anche questo.
- **Non deciso**: la domanda non si può fare con questa forma (per esempio serve una nozione
  fuori dal pezzo), con il motivo scritto.

## Che cosa non conta

- Gli errori di formalizzazione corretti rileggendo il testo (vanno nel registro, non negli
  esiti).
- Le opinioni sulla politica («questa data è tardi»).
- Lo stile, se il rinvio arriva comunque a una disposizione che esiste.
- Le cose fuori dal pezzo trovate per caso: si scrivono a parte come piste, senza risolutore e
  senza scheda.

## Quando ci si ferma

- Ogni domanda del passo 5 è stata fatta al risolutore, sulla forma concordata, per ogni unità
  del pezzo, e ha uno dei tre esiti ammessi.
- Ogni differenza tra le due forme è stata classificata.
- La taratura è stata fatta sull'elenco di alterazioni scritto prima di lanciarla.
- Poi ci si ferma, anche con zero esiti. Non si allarga il pezzo e non si inventano domande
  nuove per trovare qualcosa.

## Fonti e verifiche

- Ogni clausola della forma logica porta la citazione esatta del passo da cui viene, in
  inglese, verificata da `verify_citation` di NormaAI (corrispondenza esatta, nello stesso
  articolo) sul testo bloccato, con l'impronta dell'articolo.
- Ogni data della forma logica deve comparire, scritta come nel testo, nella citazione della
  sua clausola.
- In ogni scheda si distingue: letto alla fonte, riferito, provato col risolutore, non deciso.
- Non è un parere legale.

## Il peso delle schede (aggiunto il 2/12/2026)

Aggiunto dopo la prima stesura delle schede, perché la seconda revisione ha notato che i pesi
erano scritti senza una regola. Non cambia nessun esito, solo come si ordinano.

- **importante**: la lettura decide se tutto il regolamento, o un capo intero, si applica a
  dei sistemi, per mesi o anni;
- **medio**: la lettura decide un solo obbligo o una sola data, oppure riguarda solo sistemi
  che stanno in due classi insieme;
- **minore**: riguarda obblighi della Commissione o delle autorità, un rinvio che il contesto
  chiarisce, oppure un solo giorno.

Una lettura conta come lettura di un esito solo se le parole la permettono; una lettura di
scopo che le parole non sostengono si può tenere nella forma per vederne l'effetto, ma si
dice così e non fa un esito.

## Taratura (passo 6)

- Prima di lanciarla si scrive l'elenco delle alterazioni della copia della forma concordata:
  ogni data spostata di un giorno avanti e indietro e scambiata con un'altra data dello stesso
  articolo; ogni eccezione tolta; ogni condizione tolta o rovesciata.
- Un'alterazione è **trovata** se il metodo la segnala con almeno un caso concreto: il
  confronto con l'altra forma (che non è stata alterata) o il controllo date e citazioni.
- Un'alterazione non trovata o è equivalente (il risolutore dimostra che non cambia nessuna
  risposta: si conta a parte) o è un buco del metodo e si dice.
- Si scrive «trovate X su Y», con le equivalenti a parte.
