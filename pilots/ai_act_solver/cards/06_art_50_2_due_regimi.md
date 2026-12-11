# Scheda 6. Art. 50(2) per i sistemi sotto due regole transitorie

Tipo 1, la differenza vera trovata dal confronto delle due forme (D-1 nel `REGISTRO.md`).
Peso: **medio**. Nasce dal regolamento (UE) 2026/1744, che ha aggiunto il paragrafo 4.

## Il caso

Un componente di un sistema IT su larga scala dell'allegato X che genera contenuti sintetici,
immesso nel 2024. Il 1/1/2027 il fornitore deve marcare i contenuti come generati dall'IA
(art. 50(2))?

## Il testo (passi verificati da NormaAI)

- Art. 111(4), passo `111.4`, impronta art. 111 `sha256:5fbb49ed…0726de7`: «Providers of AI
  systems, including general-purpose AI systems, generating synthetic audio, image, video or
  text content, that have been placed on the market before 2 August 2026 shall take the
  necessary steps in order to comply with Article 50(2) by 2 December 2026.»
- Art. 111(1), passo `111.1`: «… AI systems which are components of the large-scale IT
  systems established by the legal acts listed in Annex X that have been placed on the market
  or put into service before 2 August 2027 shall be brought into compliance with this
  Regulation by 31 December 2030.»
- Art. 50(2), passo `50.2`, impronta art. 50 `sha256:8c65a0ee…84bb37dd`: «Providers of AI
  systems, … generating synthetic audio, image, video or text content, shall ensure that the
  outputs of the AI system are marked in a machine-readable format …»

## Il ragionamento

1. Il paragrafo 4 dice: in regola con l'art. 50(2) entro il 2/12/2026. Il paragrafo 1 dice: in
   regola con il regolamento entro il 31/12/2030. Nessuno dei due dice di prevalere.
2. La forma A faceva prevalere il paragrafo 4, la B il paragrafo 1: è l'unica differenza che
   il confronto ha trovato dopo la correzione dell'errore E-A1.
3. Il risolutore, il 1/1/2027: paragrafo 4 prevale sui paragrafi 1 e 2, obbligo; prevale solo
   sul 2, nessun obbligo; i paragrafi 1 e 2 prevalgono, nessun obbligo.
4. Un sistema ad alto rischio dell'allegato III già sul mercato (paragrafo 2), che genera
   contenuti sintetici: obbligo nelle prime due letture, nessun obbligo nella terza (finché
   non c'è una modifica significativa).

## Come si rifà

`python solver/cards.py 6`

## Domanda per l'ufficio

A provider of an AI system generating synthetic content, placed on the market before
2 August 2026, whose system is also an Annex X component (Article 111(1)) or a high-risk
system already on the market (Article 111(2)): does the 2 December 2026 deadline of Article
111(4) apply to it?

## Stato

- Letto alla fonte: artt. 50 e 111. Provato: i punti 3 e 4. Non deciso: quale regola prevale.
- Limite: l'art. 111(4) dice solo «placed on the market»; il vocabolario delle forme ha un
  solo giorno per «immesso sul mercato o messo in servizio», quindi non distingue un sistema
  solo messo in servizio prima del 2/8/2026, a cui il paragrafo 4 non darebbe il rinvio.
- Già noto? La FAQ dell'Omnibus parla di sei mesi per i sistemi generativi, senza questi casi
  (riferito). neurosymbolica rinvia il paragrafo 4 (riferito).
