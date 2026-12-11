# Scheda 11. Parole di confine: «by» e «as from that date»

Tipo 3, data di confine. Peso: **minore**. Due punti piccoli dell'art. 111.

## Il caso

1. «by 2 August 2027» (art. 111(3)): il 2/8/2027 il fornitore di un modello già sul mercato
   deve essere in regola, o lo deve essere dal giorno dopo? Lo stesso vale per il 2/12/2026,
   il 2/8/2030 e il 31/12/2030.
2. «only if, as from that date, those systems are subject to significant changes» (art.
   111(2)): un sistema modificato in modo significativo il 1/12/2027, un giorno prima della data
   del capo III (2/12/2027 per l'allegato III), conta come modificato?

## Il testo (passi verificati da NormaAI)

- Art. 111(3), passo `111.3`, impronta art. 111 `sha256:5fbb49ed…0726de7`: «… shall take the
  necessary steps in order to comply with the obligations laid down in this Regulation by
  2 August 2027.»
- Art. 111(2), passo `111.2`: «… only if, as from that date, those systems are subject to
  significant changes in their designs.»

## Il ragionamento

1. «by» una data: la forma B l'ha letto, senza segnare dubbi, come «in regola quel giorno»;
   la forma A ha scelto la stessa lettura e ha segnato anche l'altra («dal giorno dopo»). Il
   risolutore mostra che la risposta cambia solo nel giorno stesso della scadenza: il
   2/8/2027, obbligo con la prima lettura, nessun obbligo con la seconda.
2. «as from that date»: la forma B ha visto due letture. Una modifica fatta prima della data
   non conta (la lettera), oppure conta dalla data. Il risolutore, il 1/1/2028, sistema
   dell'allegato III immesso nel 2024 e modificato il 1/12/2027: nessun obbligo con la prima,
   obbligo con la seconda.
3. Con la prima lettura, chi ha modificato il sistema un giorno prima della data resta fuori dal
   regolamento finché non lo modifica di nuovo.

## Come si rifà

`python solver/cards.py 11`

## Domanda per l'ufficio

In Article 111(2), does a significant change made before the date of application of Chapter
III count? And does "by [date]" in Article 111 mean that compliance is required on that date?

## Stato

- Letto alla fonte: art. 111. Provato: i punti 1 e 2. Non deciso: le letture.
- Già noto? Il punto 1 di solito sì (le date «entro» si leggono incluse); il punto 2 non
  l'ho trovato nelle FAQ (riferito). neurosymbolica legge «by» come noi (riferito).
