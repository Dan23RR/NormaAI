# Registro: differenze tra le due forme ed errori corretti

Passo 4. La forma A (`forms/form_a.py`) l'ho scritta io; la forma B (`forms/form_b.py`) l'ha
scritta un agente separato (modello Sonnet) che ha letto solo il testo bloccato
(`texts/en/`), il vocabolario (`solver/vocab.py`), il motore (`solver/engine.py`) e le
istruzioni (`forms/README.md`), non la forma A. Il risolutore le ha confrontate su 25 unità
(da quando si applicano, art. 113) e su 11 unità per gli obblighi (art. 111 con art. 113),
per tutti i casi dal 27/7/2026.

## Primo confronto (1/12/2026, `runs/compare_a_b_v1.json`)

3 differenze, tutte sull'obbligo dell'art. 50(2) per fornitori di sistemi che generano
contenuti sintetici: per la forma A l'obbligo c'era subito, per la B no.

- **E-A1, errore della forma A.** In `binding` la regola «fatta salva l'applicazione
  dell'articolo 5» era scritta `unit.startswith("Art.5")`, che prende anche «Art.50(2)»:
  per la forma A l'art. 111(4) non contava mai. Rileggendo il testo: l'art. 111(4) dà tempo
  fino al 2/12/2026. Corretto con l'elenco esplicito delle unità dell'art. 5.

## Secondo confronto, dopo la correzione (`runs/compare_a_b_v2.json`)

3 differenze, tutte dello stesso tipo: un componente di un sistema IT su larga scala
dell'allegato X che genera contenuti sintetici, immesso prima del 2/8/2026; per l'art. 50(2),
tra il 2/12/2026 e il 30/12/2030, la forma A dice «obbligo», la B «nessun obbligo».

- **D-1, ambiguità vera.** L'art. 111(1) dice che quei componenti «shall be brought into
  compliance with this Regulation by 31 December 2030»; l'art. 111(4) dice che i fornitori di
  sistemi che generano contenuti sintetici immessi prima del 2/8/2026 «shall take the
  necessary steps in order to comply with Article 50(2) by 2 December 2026». Il testo non
  dice quale dei due prevale per un sistema che sta in entrambi. La forma A faceva prevalere
  il paragrafo 4, la B il paragrafo 1. Nella forma concordata è la lettura
  `art50_2_transition`.

Sull'art. 113 le due forme non hanno nessuna differenza: stesse date per tutte le 25 unità.

Confronto finale (`runs/compare_a_b_final.json`, 1/12/2026 alle 23:29, dopo il formato del
codice, tranne la forma B, lasciata come l'ha scritta l'agente, e con i casi distinti per
fatti e non più per ruolo dell'operatore): 4 casi, tutti del tipo D-1. La forma concordata,
con le letture della forma B, ha zero differenze con la forma B.

Tre scelte che le due forme hanno fatto uguali, senza segnarle come letture (la prima l'ho
vista io, le altre due la seconda revisione). Il confronto non le può vedere:

1. per un sistema ad alto rischio sia per l'art. 6(1) sia per l'art. 6(2), «la data del capo
   III» dell'art. 111(2) è il 2/12/2027 (la B lo scrive in un commento: «I take the earlier
   date»); la scheda 1 la dice;
2. l'art. 111 conta già dal 27/7/2026, mentre per l'art. 113 si applica dal 2/8/2026; la
   scheda 8 usa la lettura alla lettera;
3. «immesso» vuol dire «immesso sul mercato o messo in servizio» anche nell'art. 111(3) e (4),
   che dicono solo «placed on the market»: la scelta è nel vocabolario comune
   (`solver/vocab.py`, il giorno `placed`).

Una lettura che la forma A ha scritto, `c_scope=annex_listed` (il punto i della lettera c)
letto come «ogni sistema dell'allegato III»), le parole non la sostengono: il punto i dice
«classified as high-risk». Resta nella forma concordata solo per mostrarne l'effetto.

## Letture che solo una delle due forme aveva visto

Entrambe le forme hanno scritto le letture dove il testo, per loro, ne permetteva più di una.
La forma concordata le tiene tutte (`READINGS` in `forms/agreed.py`):

| Lettura | Vista da | Che cosa decide |
|---|---|---|
| `c_scope` | A | per i casi fuori dai punti i) e ii) della lettera c) (per esempio un sistema dell'allegato III che l'art. 6(3) rende non ad alto rischio): vale il 2/8/2026, nessuna data, o la data dell'allegato III |
| `overlap` | A (B ha scritto le due regole e il conflitto, senza lettura) | un sistema ad alto rischio sia per l'art. 6(1) sia per l'art. 6(2): due date, o prevale l'art. 6(1) |
| `ch3_date` | A (B ha preso la data della lettera c) per la classe del sistema, senza lettura) | che cosa è «the date of application of Chapter III referred to in Article 113» dell'art. 111(2) |
| `by` | A (B ha scelto «il giorno stesso», senza lettura) | se «by» una data vuol dire in regola quel giorno o dal giorno dopo |
| `in_any_case` | A (B ha scelto la prima, senza lettura) | se la scadenza del 2/8/2030 per le autorità pubbliche vale anche per i componenti dell'allegato X |
| `art50_2_transition` | A e B, con impostazioni diverse (D-1) | quale regola transitoria vale per l'art. 50(2) |
| `scope_111_2` | B | se l'art. 111(2) sospende tutto il regolamento o solo il capo III |
| `change_before_date` | B | se una modifica significativa fatta prima della data conta |

## Che cosa vuol dire, e che cosa no

- Il confronto ha trovato un errore vero nella mia forma, che non avevo visto.
- Due formalizzatori che leggono allo stesso modo sbagliano allo stesso modo: il confronto non
  trova gli errori comuni. Qui le due forme usano lo stesso vocabolario, scritto da me, e due
  modelli della stessa famiglia: l'indipendenza è parziale.
- La forma B non porta citazioni per le condizioni dell'art. 6 (le ha scritte nel codice);
  la forma concordata le prende dalla forma A, con le citazioni verificate.
