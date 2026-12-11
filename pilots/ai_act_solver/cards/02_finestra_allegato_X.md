# Scheda 2. Componenti dell'allegato X immessi dal 2/8/2027 alla data del capo III

Tipo 3, data di confine: due regole che dovrebbero toccarsi lasciano un intervallo. Peso:
**importante**. Nasce dal regolamento (UE) 2026/1744.

## Il caso

Un'IA che è componente di un sistema IT su larga scala dell'allegato X (per esempio un
sistema dell'area dell'allegato III, punto 7) immessa il 2/8/2027. L'art. 111(1), con la data
che l'Omnibus non ha cambiato, vale per i componenti immessi «before 2 August 2027»: questo
non c'entra. Ma è immesso prima della data del capo III dell'art. 111(2) (il 2/12/2027, nella
lettura a della scheda 1): cade nel paragrafo 2, il regime degli altri sistemi.

## Il testo (passi verificati da NormaAI)

- Art. 111(1), passo `111.1`, impronta art. 111 `sha256:5fbb49ed…0726de7`: «… AI systems which
  are components of the large-scale IT systems established by the legal acts listed in Annex X
  that have been placed on the market or put into service before 2 August 2027 shall be
  brought into compliance with this Regulation by 31 December 2030.»
- Art. 111(2), passi `111.2` e `111.2.second`: «… before the date of application of Chapter
  III referred to in Article 113, only if, as from that date, those systems are subject to
  significant changes in their designs.» «In any case, the providers and deployers of
  high-risk AI systems intended to be used by public authorities shall take the necessary
  steps to comply with the requirements and obligations laid down in this Regulation by
  2 August 2030.»
- Testo del 2024, art. 111(2), passo `orig.111.2`: «… before 2 August 2026, only if, …».

## Il ragionamento

1. Prima dell'Omnibus il limite del paragrafo 2 (2/8/2026) cadeva prima di quello del
   paragrafo 1 (2/8/2027): un componente dell'allegato X era o nel paragrafo 1 o soggetto
   subito al regolamento. Ora il limite del paragrafo 2 è dopo (2/12/2027).
2. Il risolutore (forma concordata), sezione 2 del capo III, componente non destinato ad
   autorità pubbliche: immesso il 1/8/2027, il 2/1/2031 obbligo; immesso il 2/8/2027, nessun
   obbligo finché non c'è una modifica significativa. Un giorno dopo, trattato meglio.
3. Componente destinato ad autorità pubbliche (il caso normale per l'allegato X): immesso il
   1/8/2027, in regola entro il 31/12/2030 (il 1/9/2030 nessun obbligo); immesso il 2/8/2027,
   entro il 2/8/2030 (il 1/9/2030 obbligo).
4. Seconda lettura, vista dalla forma A: se «In any case» vale anche per i componenti del
   paragrafo 1, anche quello del 1/8/2027 ha il 2/8/2030, e la data del 31/12/2030 non serve
   più per i componenti ad alto rischio destinati ad autorità pubbliche.
5. Per un componente ad alto rischio per l'art. 6(1) (allegato I), la data del capo III è il
   2/8/2028 e la finestra va dal 2/8/2027 al 1/8/2028: il 2/1/2031, sezione 2, immesso il
   1/8/2027 obbligo, immesso il 2/12/2027 nessun obbligo, immesso il 2/8/2028 obbligo.
6. Letto, non calcolato (nessuna forma lo modella): il secondo comma del paragrafo 1, sulla
   valutazione dei sistemi IT su larga scala, parla dei sistemi del paragrafo 1, quindi
   sembra non valere per i componenti della finestra.

## Come si rifà

`python solver/cards.py 2`

## Domanda per l'ufficio

Is it intended that AI systems which are components of the large-scale IT systems of Annex X,
placed on the market from 2 August 2027 to the date of application of Chapter III (1 December
2027 for Annex III systems, 1 August 2028 for Annex I systems), fall under Article 111(2) and
not under Article 111(1)? Does the 2 August 2030 deadline of the second sentence of Article
111(2) also apply to the components covered by Article 111(1)?

## Stato

- Letto alla fonte: i testi del 2024 e del 2026 su CELLAR. Provato: i punti 2, 3, 4 e 5
  (`cards.py 2`; il punto 5 l'ha trovato il revisore). Non provato: il punto 6. Non deciso:
  se l'effetto è voluto.
- Già noto? La FAQ del Service Desk parla solo dei componenti immessi prima del 2/8/2027
  (riferito). neurosymbolica non lo registra (riferito).
