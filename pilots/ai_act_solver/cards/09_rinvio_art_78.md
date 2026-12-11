# Scheda 9. Art. 78(3): già applicabile, rinvia a cose che si applicano dopo

Tipo 4, rinvio in avanti. Peso: **minore**.

## Il caso

Dal 2/8/2025 l'art. 78 si applica (lettera b dell'art. 113). Il suo paragrafo 3 chiede alle
autorità di contrasto, immigrazione o asilo che forniscono certi sistemi ad alto rischio di
tenere nei loro locali la documentazione tecnica dell'allegato IV, e di farla vedere alle
autorità di vigilanza dell'art. 74(8) e (9).

## Il testo (passi verificati da NormaAI)

- Art. 78(3), secondo comma, passi `78.3.second` e `78.3.second.access`, impronta art. 78
  `sha256:ea260854…51edb417`:
  «When the law enforcement, immigration or asylum authorities are providers of high-risk AI
  systems referred to in point 1, 6 or 7 of Annex III, the technical documentation referred to
  in Annex IV shall remain within the premises of those authorities.» «Those authorities shall
  ensure that the market surveillance authorities referred to in Article 74(8) and (9), as
  applicable, can, upon request, immediately access the documentation or obtain a copy
  thereof.»
- Art. 113, passi `113.b` e `113.c`, impronta art. 113 `sha256:b1cd15f1…7abe1ad`.

## Il ragionamento

1. «high-risk AI systems referred to in point 1, 6 or 7 of Annex III» è la classificazione
   dell'art. 6(2), nel capo III, sezione 1: si applica dal 2/12/2027.
2. La documentazione tecnica dell'allegato IV la chiede l'art. 11, nella sezione 2: dal
   2/12/2027 per i sistemi dell'allegato III.
3. L'art. 74 è nel capo IX: dal 2/8/2026.
4. Il risolutore, il 1/9/2026: art. 78 si applica; sezioni 1 e 2 per un sistema dell'allegato
   III, non ancora; il 1/8/2026 il capo IX non ancora. Quindi tra il 2/8/2025 e il 1/12/2027
   l'art. 78(3) chiede di custodire una documentazione che nessuno è ancora tenuto a redigere,
   per sistemi la cui classificazione non si applica ancora.
5. Come è stato trovato: «Article 74(8)» e «high-risk AI systems … Annex III» li ha letti
   l'estrattore automatico dei rinvii; «Annex IV» l'ho letto io. Altri rinvii in avanti del
   pezzo non contano per i criteri, perché preparano il futuro senza dipenderne: gli articoli
   da 102 a 109 («… shall be taken into account»; all'art. 105 «shall take into account») e
   l'art. 6(5) (linee guida sull'art. 6). L'art. 110 non rinvia.

## Come si rifà

`python solver/cards.py 9`

## Domanda per l'ufficio

Between 2 August 2025 and 1 December 2027, does the second subparagraph of Article 78(3)
apply to law enforcement, immigration or asylum authorities that provide AI systems listed in
points 1, 6 or 7 of Annex III, although Article 6(2) and Article 11 do not apply yet?

## Stato

- Letto alla fonte: artt. 78 e 113. Provato: il punto 4. Non deciso: come si applica prima.
- Già noto? Non cercato oltre le FAQ del Service Desk, dove non c'è (riferito).
