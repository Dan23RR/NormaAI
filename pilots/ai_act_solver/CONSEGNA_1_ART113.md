# Prima consegna: l'articolo 113 in forma logica e la taratura (1/12/2026)

**In una frase:** l'articolo 113 dell'AI Act consolidato al 27/7/2026 è in forma logica con 7
regole, ognuna con la sua citazione verificata da NormaAI; una seconda forma scritta da un
agente che non ha visto la mia dà le stesse date per tutte le 25 parti del regolamento, e la
taratura ha trovato 32 alterazioni su 32.

Non è un parere legale. Il testo è quello di EUR-Lex (CELLAR), che non fa fede: fa fede la
Gazzetta ufficiale dell'Unione europea.

## Il testo

- Versione 02024R1689-20260727, inglese, letta oggi alle 22:54 con `CellarTextSource` di
  NormaAI (`fetch_texts.py`) e bloccata in `texts/ai_act_20260727.norma-lock.json`, nel
  formato del file di blocco del controllo documenti (`check_document.py --ricontrolla` lo
  rilegge).
- Articolo 113: impronta NormaAI `sha256:b1cd15f1…abe1ad`, SHA-256 del testo
  `4d4c7631…a5aea2`. Il file XHTML scaricato oggi è identico, byte per byte, a quello in
  cache dall'11/11/2026.

## La forma logica dell'articolo 113 (`forms/agreed.py`)

| Parte del regolamento | Si applica dal | Clausola, parole del testo |
|---|---|---|
| Capo I (artt. 1 a 4 bis) e art. 5, tranne le parti qui sotto | 2/2/2025 | 113.a: «(a) Chapters I and II shall apply from 2 February 2025» |
| Art. 5(1), primo comma, lettere ba) e bb); art. 5(1a) e (1b) | 2/12/2026 | 113.a.exc: «with the exception of Article 5(1), first subparagraph, points (ba) and (bb), and Article 5(1a) and (1b) which shall apply from 2 December 2026» |
| Capo III sezione 4, capi V, VII e XII, art. 78 (non l'art. 101) | 2/8/2025 | 113.b: «(b) Chapter III Section 4, Chapter V, Chapter VII and Chapter XII and Article 78 shall apply from 2 August 2025, with the exception of Article 101» |
| Capo III sezioni 1, 2 e 3 (non l'art. 6(5)), sistemi ad alto rischio per l'art. 6(2) e l'allegato III | 2/12/2027 | 113.c.i: «… shall apply from: (i) 2 December 2027 as regards AI systems classified as high-risk pursuant to Article 6(2) and Annex III» |
| Le stesse sezioni, sistemi ad alto rischio per l'art. 6(1) e l'allegato I | 2/8/2028 | 113.c.ii: «(ii) 2 August 2028 as regards AI systems classified as high-risk pursuant to Article 6(1) and Annex I» |
| Articoli da 102 a 110 | 27/7/2026 | 113.d: «(d) Articles 102 to 110 shall apply from 27 July 2026.» |
| Tutto il resto: capo III sezione 5, art. 6(5), capo IV con l'art. 50, capi VI, VIII, IX (tranne l'art. 78), X, XI, art. 101 | 2/8/2026 | 113.p2: «It shall apply from 2 August 2026.» |

Le date sono numeri (il giorno del calendario), le classi di sistemi sono variabili vere o
false (allegato I con valutazione di terzi, allegato III, deroga dell'art. 6(3),
profilazione). Le 16 citazioni della forma (7 dell'art. 113, 4 dell'art. 6, 5 dell'art. 111)
sono tutte **verificate** da `verify_citation` di NormaAI: corrispondenza esatta,
nell'articolo citato (`receipts/quotes_agreed.json`, con l'impronta di ogni articolo).

Due punti dove il testo permette più letture, che il passo 5 porterà al risolutore:

1. Un sistema ad alto rischio sia per l'art. 6(1) sia per l'art. 6(2): le lettere c) i) e
   c) ii) gli danno due date (2/12/2027 e 2/8/2028). Le due forme, ognuna per conto suo,
   hanno scritto entrambe le regole: il risolutore segnala il conflitto.
2. Un sistema dell'allegato III che l'art. 6(3) rende non ad alto rischio: la lettera c)
   non lo nomina. Secondo come si legge, le sezioni 1 a 3 (con l'obbligo dell'art. 6(4) di
   documentare la valutazione) valgono per lui dal 2/8/2026, oppure il testo non dà nessuna
   data. (Qui c'era anche una terza lettura, dal 2/12/2027: la seconda revisione ha notato che
   le parole non la sostengono, vedi `RELAZIONE.md`.)

## Il confronto con la seconda forma (passo 4, `REGISTRO.md`)

Sull'art. 113: **zero differenze** su 25 parti, per tutti i casi dal 27/7/2026. Sull'art.
111 il confronto ha trovato un errore mio (E-A1, corretto) e un'ambiguità vera (D-1:
art. 111(1) contro art. 111(4) per un componente dell'allegato X che genera contenuti
sintetici). L'art. 111 è il passo successivo.

## La taratura (passo 6, `runs/calibration_113.json`)

Elenco fissato prima di lanciarla: ogni data delle 7 regole spostata di un giorno indietro,
di un giorno avanti e scambiata con la data della regola dopo (21); le tre eccezioni tolte
(art. 5 nuovo, art. 101, art. 6(5)); le condizioni della lettera c) tolte o rovesciate (8).
Ogni alterazione su una copia della forma concordata, confrontata con la forma B intatta.

**Trovate 32 su 32**, nessuna equivalente:

- 27 dal confronto con la forma B, ognuna con un caso concreto;
- 5 solo dal controllo «ogni data è nella sua citazione»: le date del 2/2/2025 e del
  2/8/2025 spostate di un giorno, e il 27/7/2026 anticipato al 26. Il confronto non le vede
  perché le domande riguardano i giorni dal 27/7/2026, quando il testo consolidato è il
  diritto vigente: un errore che cambia solo giorni precedenti resta fuori. Lo dico come
  limite del confronto; il controllo delle date lo copre.

## Come si rifà (meno di un minuto)

Dalla cartella `pilots/ai_act_solver`, con il Python che ha z3-solver 4.16:

```
python solver/engine.py check forms/agreed.py
python solver/engine.py compare forms/agreed.py forms/form_b.py
python solver/calibrate.py 113
```

e, per le citazioni, dalla radice del repository: `poetry run python
pilots/ai_act_solver/verify_quotes.py pilots/ai_act_solver/forms/agreed.py`.

## Verificato e non verificato

- Letto alla fonte: il testo da CELLAR, oggi. Provato col risolutore: le 7 regole, il
  confronto, la taratura. Verificato da NormaAI: le 16 citazioni.
- Non verificato: il testo della Gazzetta ufficiale. L'indipendenza della forma B è
  parziale: stesso vocabolario (scritto da me) e modello della stessa famiglia; gli errori
  che le due forme avessero in comune non si vedono nel confronto. Le alterazioni della
  taratura le ho scelte io.
- Z3 gira con il Python di sistema (z3-solver 4.16.0 era già installato): `pyproject.toml` e
  `poetry.lock` non sono toccati, la CI non cambia.

Nessuna decisione serve adesso: vado avanti con l'art. 111, le domande del passo 5 e le
schede.
