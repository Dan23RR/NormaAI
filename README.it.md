# NormaAI

**Un prototipo open source che controlla i riferimenti di legge di un documento sul testo in vigore, per il diritto dell'Unione europea e per quello italiano.**

[English version](README.md) | [normaai.org](https://normaai.org)

Gli dai un documento. NormaAI trova gli articoli che il documento cita, apre il testo in vigore su
EUR-Lex (diritto UE) o su Normattiva (diritto italiano) e ti dice che cosa correggere. Il controllo
segue regole fisse. Non usa un modello linguistico.

| Nel documento | Che cosa dice NormaAI |
|---|---|
| «Gli obblighi per i sistemi di IA ad alto rischio dell'allegato III dell'AI Act si applicano dal 2 agosto 2026.» | Superato. Il regolamento (UE) 2026/1744 ha cambiato l'articolo 113 dell'AI Act: ora la data è il 2 dicembre 2027. |
| La violazione si notifica «entro 48 ore dal momento in cui ne è venuto a conoscenza» (articolo 33, paragrafo 1, del GDPR). | La citazione è diversa. Il testo in vigore dice 72 ore. |
| «Si veda anche l'articolo 100 del GDPR.» | L'articolo non esiste. |

Sono i risultati veri del 28 dicembre 2026 su [examples/nota_it.txt](examples/nota_it.txt).

**Chi l'ha fatto.** Daniel Culotta, Inverigo (Como). Lavoro a NormaAI da solo.

Contatto: info@normaai.org

**Stato al 28 dicembre 2026.** È un prototipo, non una società e non un servizio. Nessun server è
acceso e gli account sono sospesi. Puoi lanciare il controllo sul tuo computer (qui sotto) oppure
guardare la [demo con dati di esempio](https://normaai.org/demo).

## Provalo sul tuo computer

Servono Git, Python 3.11, 3.12 o 3.13 e una connessione a internet. Nessun account, nessuna base di
dati, nessuna chiave API. L'installazione richiede circa un minuto e 60 MB. (Con Python 3.14 si ferma:
la versione di `lxml` che il progetto usa non ha un pacchetto pronto.)

Su Windows, in PowerShell:

```powershell
git clone https://github.com/Dan23RR/NormaAI.git
cd NormaAI
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-check.txt
.venv\Scripts\python scripts\check_document.py examples\nota_it.txt
```

Su Linux e macOS:

```bash
git clone https://github.com/Dan23RR/NormaAI.git
cd NormaAI
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-check.txt
.venv/bin/python scripts/check_document.py examples/nota_it.txt
```

Il comando scrive accanto al documento un report da aprire nel browser. Il report elenca ogni
riferimento, con il collegamento al testo ufficiale quando c'è, e accanto a una citazione sbagliata
mostra le parole ufficiali. Scrive anche un file con le disposizioni citate (`.norma-lock.json`). Con
quel file chiedi più avanti che cosa è cambiato (su Linux e macOS scrivi `.venv/bin/python` e `/`):

```powershell
.venv\Scripts\python scripts\check_document.py --ricontrolla examples\nota_it.norma-lock.json
```

Legge file `.docx`, `.pdf` (solo con il testo, non le scansioni), `.html`, `.txt` e `.md`.

## Quanto funziona

Misura del 29 dicembre 2026 su 10 documenti scritti per la prova, sei in italiano e quattro in
inglese, con 215 riferimenti, 102 dei quali sbagliati apposta:

| | Da correggere | Da controllare a mano | A posto |
|---|---|---|---|
| 102 riferimenti sbagliati | 80 | 8 | 14 |
| 113 riferimenti giusti | 0 | 4 | 109 |

Dei 14 errori dati per buoni, 12 sono una data sbagliata, una soglia sbagliata o un articolo che
esiste ma non è quello giusto, e 2 sono articoli di una direttiva abrogata. Il controllo non legge che cosa dice la tua
frase. Il codice è stato corretto conoscendo questi errori (prima ne trovava 69 e ne dava per buoni
25): la tabella non è quindi una prova alla cieca. Documenti e risposte li hanno scritti agenti IA, e
nessun giurista li ha riletti.

## Limiti

- **«A posto» vuol dire poco, e di preciso:** l'articolo esiste e le parole tra virgolette sono le sue.
  Date, importi e soglie scritti con parole tue non sono controllati, tranne quattro regole dell'AI
  Act cambiate dal regolamento (UE) 2026/1744. Non dice se l'articolo è quello giusto per il tuo caso.
- **Non legge** sentenze, linee guida delle autorità, leggi regionali, decreti ministeriali, i
  trattati dell'Unione e gli allegati degli atti italiani.
- I testi consolidati di EUR-Lex e i testi di Normattiva non sono quelli che fanno fede: valgono la
  Gazzetta ufficiale dell'Unione europea e la Gazzetta Ufficiale.
- Non è un parere legale.

Tutti gli altri limiti, le regole del confronto e il resto del progetto sono nella
[versione inglese](README.md).

Licenza MIT, vedi [LICENSE](LICENSE).
