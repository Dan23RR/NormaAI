# Scheda 7. Art. 6(5): scadenza il 2/2/2026, applicazione dal 2/8/2026

Tipo 5, scadenza prima dell'applicazione. Peso: **minore** (l'obbligo è della Commissione).
C'era già nel testo del 2024.

## Il caso

L'art. 6(5) chiede alla Commissione le linee guida sulla classificazione «no later than
2 February 2026». Ma per l'art. 113 l'art. 6(5) si applica dal 2/8/2026.

## Il testo (passi verificati da NormaAI)

- Art. 6(5), passo `6.5`, impronta art. 6 `sha256:e7e68e8b…db698a85`: «The Commission shall,
  after consulting the European Artificial Intelligence Board (the ‘Board’), and no later than
  2 February 2026, provide guidelines specifying the practical implementation of this Article».
- Art. 113, passi `113.c` («with the exception of Article 6(5)») e `113.p2` («It shall apply
  from 2 August 2026.»), impronta art. 113 `sha256:b1cd15f1…7abe1ad`.
- Regolamento (UE) 2026/1744, art. 4, passo `1744.4`, impronta `sha256:fbf37e1f…0ea884e0`:
  «This Regulation shall enter into force on the third day following that of its publication
  in the Official Journal of the European Union.»

## Il ragionamento

1. La lettera c) esclude l'art. 6(5) dal rinvio; nessun'altra lettera lo nomina: vale la regola
   generale, 2/8/2026.
2. La scadenza scritta nell'art. 6(5) è il 2/2/2026, sei mesi prima.
3. Il risolutore dimostra che in nessun caso l'art. 6(5) si applica entro il 2/2/2026.
4. Il regolamento 2026/1744, che ha scritto l'eccezione per l'art. 6(5), è stato pubblicato
   nella GU L 1744 del 24/7/2026 (lo dice l'intestazione del testo consolidato bloccato:
   «►M1 REGULATION (EU) 2026/1744 … of 8 July 2026 L 1744 1 24.7.2026») ed è entrato in
   vigore il terzo giorno dopo, il 27/7/2026, che è anche la data della versione consolidata.
   La scadenza era già passata, e non è stata cambiata.

## Come si rifà

`python solver/cards.py 7`

## Domanda per l'ufficio

Article 6(5) asks for guidelines "no later than 2 February 2026", but under Article 113
Article 6(5) applies from 2 August 2026. Was the deadline binding from 2 February 2026, and
have the guidelines been adopted?

## Stato

- Letto alla fonte: artt. 6 e 113, art. 4 del 2026/1744. Provato: il punto 3.
- Riferito da un agente: la pagina del Service Desk sulle linee guida per la classificazione
  le chiama ancora «draft Guidelines», in consultazione fino al 23/7/2026, prima
  dell'adozione formale. La data di pubblicazione del 2026/1744 l'ho letta nell'intestazione
  del testo consolidato, non nella Gazzetta.
