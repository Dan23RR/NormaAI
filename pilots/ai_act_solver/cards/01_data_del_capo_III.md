# Scheda 1. Art. 111(2): quale è «la data di applicazione del capo III»?

Tipo 1, due risposte opposte secondo la lettura. Peso: **importante**. Nasce dal regolamento
(UE) 2026/1744: nel testo del 2024 al suo posto c'era una data scritta, il 2/8/2026.

## Il caso

Un sistema ad alto rischio dell'allegato III, immesso sul mercato il 1/9/2026, mai modificato;
non è un componente dei sistemi IT su larga scala dell'allegato X (art. 111(1)) e non è
destinato ad autorità pubbliche (art. 111(2), secondo periodo). Il 1/1/2028 il suo fornitore
deve rispettare il capo III, sezione 2 (i requisiti)? Se «la
data di applicazione del capo III» è il 2/12/2027, no: il sistema è «già sul mercato» e il
regolamento si applica ai suoi operatori solo dopo una modifica significativa. Se la data è il
2/8/2025 o il 2/8/2026, sì.

## Il testo (consolidato al 27/7/2026, inglese; passi verificati da NormaAI)

- Art. 111(2), passo `111.2`, impronta art. 111 `sha256:5fbb49ed…0726de7`: «this Regulation
  shall apply to operators of high-risk AI systems, other than the systems referred to in
  paragraph 1 of this Article, that have been placed on the market or put into service before
  the date of application of Chapter III referred to in Article 113, only if, as from that
  date, those systems are subject to significant changes in their designs.»
- Art. 113, passi `113.b`, `113.c`, `113.p2`, impronta art. 113 `sha256:b1cd15f1…7abe1ad`:
  «(b) Chapter III Section 4, … shall apply from 2 August 2025, with the exception of Article
  101»; «(c) Chapter III, Sections 1, 2, and 3, with the exception of Article 6(5), shall
  apply from: (i) 2 December 2027 as regards AI systems classified as high-risk pursuant to
  Article 6(2) and Annex III; and (ii) 2 August 2028 as regards AI systems classified as
  high-risk pursuant to Article 6(1) and Annex I»; «It shall apply from 2 August 2026.»
- Testo del 2024, art. 111(2), passo `orig.111.2`: «that have been placed on the market or put
  into service before 2 August 2026, only if, as from that date, …».

## Il ragionamento

1. L'art. 111(2) parla di «the date», una sola data, di applicazione del capo III «referred
   to in Article 113».
2. L'art. 113 dà al capo III quattro date: 2/8/2025 (sezione 4, lettera b); 2/8/2026 (sezione
   5 e art. 6(5), che nessuna lettera nomina: regola generale); 2/12/2027 e 2/8/2028 (sezioni 1,
   2 e 3, secondo la classe del sistema, lettera c).
3. Le parole non dicono quale. Quattro letture: **a** la data della lettera c) per la classe
   del sistema (2/12/2027 per l'allegato III, 2/8/2028 per l'allegato I), la lettura che le due
   forme hanno scelto ognuna per conto suo; **b** la prima data, 2/8/2025; **c** la data
   generale, 2/8/2026; **d** l'ultima, 2/8/2028.
4. Il risolutore, sul caso: a nessun obbligo; b obbligo; c obbligo; d nessun obbligo.
   Lo stesso sistema immesso il 1/3/2028, il 1/4/2028: a, b, c obbligo; d nessun obbligo.
5. Per un sistema ad alto rischio sia per l'allegato I sia per l'allegato III anche la
   lettura a dà due date (scheda 4).

## Come si rifà (meno di un secondo)

`python solver/cards.py 1`, dalla cartella `pilots/ai_act_solver`, con il Python che ha
z3-solver 4.16.

## Domanda per l'ufficio (AI Act Service Desk)

Which date is "the date of application of Chapter III referred to in Article 113" in Article
111(2): the date of Article 113, third paragraph, point (c), for the class of the system
(2 December 2027 for Annex III systems, 2 August 2028 for Annex I systems), or another date?
Is this already addressed in a Commission document? Testo intero: `RELAZIONE.md`.

## Aggiunta del 2/12/2026: i considerando 39 e 40

Regolamento (UE) 2026/1744, testo pubblicato. Il considerando 39 parla dei sistemi «già immessi
sul mercato o messi in servizio prima che si applichino le pertinenti disposizioni del
regolamento (UE) 2024/1689», senza nominare una data. Il considerando 40 fissa «la data di
applicazione del capo III, sezioni 1, 2 e 3» al 2/12/2027 e al 2/8/2028, senza nominare l'art.
111. Sono due indizi per la lettura a; la domanda resta aperta. Il considerando 39 dice anche
che per l'art. 111(2) conta la prima unità di quel tipo e modello: nel caso qui sopra la prima
unità è del 1/9/2026.

## Stato

- Letto alla fonte: il testo consolidato su CELLAR, il 1/12/2026 (EUR-Lex non fa fede: fa fede
  la Gazzetta ufficiale). Provato col risolutore: le risposte del punto 4, sulla forma
  concordata. Non deciso: quale lettura è giusta.
- Già noto? Nelle FAQ del Service Desk (tutte le pagine, lette da agenti il 1/12/2026) non c'è;
  la FAQ sui sistemi già sul mercato usa ancora il 2/8/2026 (riferito). neurosymbolica usa le
  date della lettera c) senza segnalare la scelta (riferito). Commenti di studi legali: non
  cercati.
