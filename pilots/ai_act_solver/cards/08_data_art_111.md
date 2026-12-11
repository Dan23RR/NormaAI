# Scheda 8. L'art. 111 si applica dal 2/8/2026: obblighi che si spengono e tornano

Tipo 3, data di confine: attorno al 2/8/2026 la risposta cambia secondo da quando si applica
l'art. 111. Peso: **minore**. C'era già nel testo del 2024, per un anno intero.

## Il caso

Il fornitore di un modello di IA per finalità generali immesso nel 2024. Il capo V (obblighi
dei fornitori di modelli) si applica dal 2/8/2025. L'art. 111(3) gli dà tempo fino al
2/8/2027. Ma l'art. 113 non nomina l'art. 111 in nessuna lettera: per la regola generale
l'art. 111 si applica dal 2/8/2026.

## Il testo (passi verificati da NormaAI)

- Art. 113, passi `113.b` e `113.p2`, impronta art. 113 `sha256:b1cd15f1…7abe1ad`: «(b) Chapter
  III Section 4, Chapter V, Chapter VII and Chapter XII and Article 78 shall apply from
  2 August 2025, …»; «It shall apply from 2 August 2026.»
- Art. 111(3), passo `111.3`, impronta art. 111 `sha256:5fbb49ed…0726de7`: «Providers of
  general-purpose AI models that have been placed on the market before 2 August 2025 shall
  take the necessary steps in order to comply with the obligations laid down in this
  Regulation by 2 August 2027.»
- Art. 111(1), passo `111.1` (componenti dell'allegato X, «by 31 December 2030»).

## Il ragionamento

1. Lettera per lettera: prima del 2/8/2026 conta solo l'art. 113, dal 2/8/2026 anche l'art. 111.
2. Il risolutore, modello immesso nel 2024, capo V: il 28/7/2026 obbligo; il 2/8/2026 nessun
   obbligo (art. 111(3)); il 2/8/2027 di nuovo obbligo. Un obbligo che c'è, si spegne e torna,
   senza che cambi niente nel caso.
3. Lo stesso per un componente dell'allegato X e il capo I (art. 4): obbligo fino al 1/8/2026,
   poi niente fino al 31/12/2030.
4. Lettura alternativa, che il testo non scrive: le regole transitorie valgono dall'entrata in
   vigore. Allora lo spegnimento non c'è. È la lettura che le due forme fanno senza dirlo: il
   confronto e le altre domande contano l'art. 111 già dal 27/7/2026; solo questa scheda usa
   la lettura alla lettera. Le domande del pilota riguardano i giorni dal 27/7/2026: dentro
   restano sei giorni (27/7 a 1/8/2026); nel testo del 2024 era un anno.

## Come si rifà

`python solver/cards.py 8`

## Domanda per l'ufficio

Article 113 gives Article 111 no date of its own, so Article 111 applies from 2 August 2026,
while Chapter V applies from 2 August 2025. Did Article 111(3) give providers of
general-purpose AI models placed on the market before 2 August 2025 time until 2 August 2027
also before 2 August 2026?

## Stato

- Letto alla fonte: artt. 111 e 113. Provato: i punti 2 e 3, con la lettura lettera per
  lettera. Non deciso: quale lettura.
- Già noto? Probabilmente sì nella pratica: secondo l'agente che ha letto le FAQ, una FAQ
  parla dei modelli immessi prima del 2/8/2025; il suo testo non l'ho letto.
