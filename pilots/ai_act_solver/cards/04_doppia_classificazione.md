# Scheda 4. Sistema ad alto rischio per l'art. 6(1) e per l'art. 6(2): due date

Tipo 1, due risposte opposte nello stesso testo. Peso: **medio** (riguarda solo sistemi in due
classi insieme). Nasce dal regolamento (UE) 2026/1744, che ha scritto due date; nel 2024 c'era
al massimo un dubbio (punto 5).

## Il caso

Un'IA che è componente di sicurezza di un prodotto dell'allegato I soggetto a valutazione di
terzi (art. 6(1)) e che è anche in un'area dell'allegato III (art. 6(2)). Il 1/1/2028 il capo
III, sezioni 1, 2 e 3, si applica?

## Il testo (passi verificati da NormaAI)

- Art. 113, passo `113.c`, impronta art. 113 `sha256:b1cd15f1…7abe1ad`: «… shall apply from:
  (i) 2 December 2027 as regards AI systems classified as high-risk pursuant to Article 6(2)
  and Annex III; and (ii) 2 August 2028 as regards AI systems classified as high-risk pursuant
  to Article 6(1) and Annex I».
- Art. 6, passi `6.1` e `6.2`, impronta art. 6 `sha256:e7e68e8b…db698a85`: «that AI system
  shall be considered to be high-risk where both of the following conditions are fulfilled»;
  «In addition to the high-risk AI systems referred to in paragraph 1, AI systems referred to
  in Annex III shall be considered to be high-risk.»
- Testo del 2024, passo `orig.113.c`: «(c) Article 6(1) and the corresponding obligations in
  this Regulation shall apply from 2 August 2027.»

## Il ragionamento

1. Il sistema è classificato ad alto rischio per l'art. 6(1) e anche per l'art. 6(2).
2. Il punto i) gli dà il 2/12/2027, il punto ii) il 2/8/2028. Tra le due date una regola
   dice «si applica», l'altra «non ancora».
3. Le due forme, ognuna per conto suo, hanno scritto entrambe le regole: il risolutore
   segnala «due risposte» (il 1/1/2028: punto i sì, punto ii non ancora).
4. Se «In addition to the high-risk AI systems referred to in paragraph 1» vuol dire che l'art.
   6(2) riguarda solo i sistemi non coperti dal paragrafo 1, resta il 2/8/2028: con questa
   lettura il risolutore dimostra che non c'è nessun conflitto, per nessuna unità.
5. Nel testo del 2024 la lettera c) era una regola sola (passo `orig.113.c`): la forma del
   2024 (`forms/original_113.py`) dà al sistema doppio solo il 2/8/2027, e il risolutore non
   trova nessun conflitto. Restava solo il dubbio su che cosa sono «the corresponding
   obligations».

## Come si rifà

`python solver/cards.py 4`

## Domanda per l'ufficio

For an AI system classified as high-risk both under Article 6(1) and Annex I and under
Article 6(2) and Annex III, do Sections 1, 2 and 3 of Chapter III apply from 2 December 2027
or from 2 August 2028?

## Stato

- Letto alla fonte: artt. 6 e 113, testi del 2024 e del 2026. Provato: i punti 3 e 4.
  Non deciso: quale data vale.
- Già noto? La FAQ dell'Omnibus dà solo «fino a 12 mesi» e «fino a 16 mesi» di rinvio
  (riferito). In neurosymbolica il caso non è scritto; secondo l'agente che l'ha letto, la
  loro sequenza di regole gli dà il 2/12/2027 senza dirlo.
