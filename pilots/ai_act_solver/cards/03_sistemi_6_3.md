# Scheda 3. Sistemi dell'allegato III non ad alto rischio per l'art. 6(3)

Tipo 2, nessuna risposta in una lettura, e tipo 1, due risposte. Peso: **medio** (decide una
sezione che, per questi sistemi, è in pratica un obbligo solo). Nasce dal regolamento (UE)
2026/1744.

## Il caso

Un fornitore immette il 1/9/2026 un sistema dell'allegato III che ritiene non ad alto rischio
(art. 6(3)). Da quando si applica a lui il capo III, sezione 1 (artt. 6 e 7), e quindi l'art.
6(4), che gli chiede di documentare la sua valutazione? Il contenuto dell'art. 6(4) è fuori dal
pezzo dei criteri: lo uso solo per dire che cosa c'è in gioco.

## Il testo (passi verificati da NormaAI)

- Art. 113, passo `113.c`, impronta art. 113 `sha256:b1cd15f1…7abe1ad`: «(c) Chapter III,
  Sections 1, 2, and 3, with the exception of Article 6(5), shall apply from: (i) 2 December
  2027 as regards AI systems classified as high-risk pursuant to Article 6(2) and Annex III;
  and (ii) 2 August 2028 as regards AI systems classified as high-risk pursuant to Article
  6(1) and Annex I»; passo `113.p2`: «It shall apply from 2 August 2026.»
- Art. 6, passi `6.3` e `6.4`, impronta art. 6 `sha256:e7e68e8b…db698a85`: «By derogation from
  paragraph 2, an AI system referred to in Annex III shall not be considered to be high-risk
  where it does not pose a significant risk of harm …»; «A provider who considers that an AI
  system referred to in Annex III is not high-risk shall document its assessment before that
  system is placed on the market or put into service. Such provider shall be subject to the
  registration obligation set out in Article 49(2).»

## Il ragionamento

1. La lettera c) dà date alle sezioni 1, 2 e 3 solo «as regards AI systems classified as
   high-risk». Il sistema del caso, per l'art. 6(3), non è classificato ad alto rischio.
2. Due letture che le parole permettono: **a** la lettera c) toglie le sezioni alla regola
   generale solo per i sistemi ad alto rischio, per gli altri resta il 2/8/2026 (la lettura
   scelta da tutte e due le forme); **b** la lettera c) toglie le tre sezioni alla regola
   generale per tutti, e per questo sistema non c'è nessuna data. Una terza, **c**, il punto
   i) per ogni sistema dell'allegato III, ad alto rischio o no (dal 2/12/2027), è una lettura
   di scopo che le parole non sostengono: il punto i) dice «classified as high-risk». La forma
   la tiene solo per vederne l'effetto.
3. Il risolutore, il 1/10/2026, sezione 1: a si applica; b nessuna risposta; (c non ancora).
   Con la lettura b il risolutore trova la lacuna per le tre sezioni; con la a dimostra che
   non ce n'è nessuna.
4. Con la lettura a, il 1/1/2028 il fornitore del sistema non ad alto rischio ha l'obbligo
   della sezione 1, mentre il fornitore di un sistema dell'allegato III ad alto rischio
   immesso lo stesso giorno non ce l'ha: è «già sul mercato» per l'art. 111(2) (scheda 1). Il
   risolutore dà «nessun obbligo» al secondo in tutte e tre le letture.
5. L'art. 6(4) rinvia anche alla registrazione dell'art. 49(2), nella sezione 5, che per l'art.
   113 si applica dal 2/8/2026 in ogni lettura. L'art. 49 non l'ho letto: è fuori dal pezzo.

## Come si rifà

`python solver/cards.py 3`

## Domanda per l'ufficio

From when do Article 6(3) and (4) apply to an AI system referred to in Annex III that its
provider considers not high-risk: from 2 August 2026, under the second paragraph of Article
113, or only when point (c) of its third paragraph covers it (which it does not do for
systems that are not high-risk)?

## Stato

- Letto alla fonte: artt. 6 e 113. Provato: i punti 3 e 4. Non deciso: la lettura giusta.
- Già noto? Le FAQ dell'Omnibus parlano di ridurre la registrazione di questi sistemi, senza
  date né articoli (riferito). neurosymbolica non tratta il caso (riferito).
