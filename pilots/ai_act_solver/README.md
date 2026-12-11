# Pilota: un risolutore sul testo di un atto UE

Gli articoli 113 (da quando si applica che cosa) e 111 (sistemi già sul mercato) del
regolamento (UE) 2024/1689, l'AI Act, nella versione consolidata al 27/7/2026, scritti in
forma logica e interrogati con il risolutore Z3 per trovare incoerenze, lacune e casi limite.
Non è un parere legale; il testo di EUR-Lex non fa fede, fa fede la Gazzetta ufficiale.

Il pilota l'ha fatto un assistente IA (Claude): nelle note «io» è lui, e «tu», nella relazione,
è chi gli ha chiesto il pilota. La forma B l'ha scritta un secondo agente IA, separato dal primo:
le «different people» di `forms/README.md` sono questi due agenti, come dice la nota aggiunta in
cima a quel file; senza la nota, il file è nel commit 6e97b03.

Da leggere: `RELAZIONE.md` (esiti e decisioni), le schede in `cards/`, `CRITERI.md` (scritti
prima del codice), `RICERCA.md` (chi l'ha già fatto), `REGISTRO.md` (le due forme a confronto),
`CONSEGNA_1_ART113.md` (prima consegna).

## Due ambienti

- **NormaAI** (`poetry run`, dalla radice del repository): legge e blocca i testi, verifica le
  citazioni. Usa il codice esistente senza cambiarlo: `CellarTextSource`, l'impronta del file
  di blocco, `verify_citation`.
- **Il risolutore** (un Python con `z3-solver`, vedi `requirements-solver.txt`; provato con
  Python 3.13 e z3-solver 4.16.0), dalla cartella `pilots/ai_act_solver`. Non tocca
  `pyproject.toml`: la CI non cambia e non lancia questi script.

## Comandi

Dalla radice, con NormaAI (`APP_ENV=testing LLM_PROVIDER=gemini GOOGLE_API_KEY=test-key-not-real`):

```
poetry run python scripts/check_document.py --ricontrolla pilots/ai_act_solver/texts/ai_act_20260727.norma-lock.json
poetry run python scripts/check_document.py --ricontrolla pilots/ai_act_solver/texts/reg_2026_1744.norma-lock.json
poetry run python pilots/ai_act_solver/fetch_texts.py 113 111 4 4a 5 6 7 10 50 78 101 102 103 104 105 106 107 108 109 110 --modifica 4
poetry run python pilots/ai_act_solver/verify_quotes.py pilots/ai_act_solver/forms/agreed.py
```

I primi due dicono se, dopo le versioni bloccate in `texts/`, è uscita una versione nuova in
vigore e, se sì, se gli articoli sono cambiati; scrivono un resoconto accanto,
`*.ricontrollo.html`, e non cambiano i file del ramo. Gli altri due li cambiano: il terzo
riscrive i quattro file JSON di `texts/` con il testo letto da CELLAR (o dalla sua copia in
`.cache/`) e la data del giorno; il quarto verifica le citazioni di un file, qui la forma
concordata, e ne riscrive la ricevuta in `receipts/`.

Dalla cartella del pilota, con il Python che ha Z3 (ognuno meno di 10 secondi, tranne la
taratura dell'art. 111, circa 10 minuti):

```
python solver/export_texts.py                  # texts/en/*.txt, per leggere
python solver/engine.py check forms/agreed.py  # forma, date nelle citazioni, citazioni nel testo
python solver/engine.py compare forms/form_a.py forms/form_b.py
python solver/calibrate.py 113                 # e 111: la taratura
python solver/questions.py                     # le sei domande del passo 5
python solver/cards.py all                     # ogni scheda; "omnibus" per R1 a R4
```

`compare`, `calibrate.py`, `questions.py` e `cards.py` rifiutano una forma senza la ricevuta
delle citazioni, o cambiata dopo; `check` no, perché è il controllo che si fa prima di
chiedere la ricevuta.

## File

- `texts/`: testi bloccati (file di blocco di NormaAI con impronta e SHA-256; struttura dei
  capi; testo del 2024 per il confronto; art. 4 del regolamento 2026/1744).
- `forms/`: la forma A (mia), la forma B (agente separato), la forma concordata, l'art. 113
  del 2024; `forms/README.md` sono le istruzioni date all'agente.
- `solver/`: vocabolario, motore, taratura, domande, schede.
- `cards/`: le undici schede e `passi.py`, i passi che citano.
- `receipts/`: le ricevute di `verify_citation`. `runs/`: i risultati del risolutore.
