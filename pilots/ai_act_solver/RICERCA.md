# Passo 1: chi l'ha già fatto (ricerca del 1/12/2026)

Domanda: nelle ultime settimane qualcuno ha scritto in forma logica un pezzo di un atto UE e
ha chiesto a un risolutore di trovarne incoerenze, lacune e casi limite, con esiti confermati
da un ufficio? Risposta breve: **non l'ho trovato**. Il lavoro più vicino è
neurosymbolica/clausal-rules-as-code, che ha messo in regole gli articoli 111 e 113 dello
stesso testo consolidato, ma per rispondere a domande, non per cercare difetti del testo, e
senza conferme di un ufficio. «Non trovato» non vuol dire «non esiste»: ho fatto quattro
ricerche in rete (tre normali, una estesa) e ho letto le fonti qui sotto.

Legenda: **letto da me** (ho letto la fonte), **letto da un agente** (un aiutante ha letto la
fonte e mi ha riferito: non l'ho riletta io), **riferito** (lo dice un estratto di ricerca o
una fonte secondaria), **non letto**.

## Le fonti indicate nel compito

| Fonte | Come | Che cosa dice, per il pilota |
|---|---|---|
| arXiv 2605.25186, Vernie e Grabmair (TU München), «By Their Fruits You Will Know Them: Comparing Formalizations of Law by the Decisions They Encode», v1 24/5/2026, v2 17/9/2026, accettato a EMNLP 2026 | letto da un agente (pagina dell'abstract e testo HTML v2; la parte centrale solo come riassunto dell'agente) | Nove modelli linguistici scrivono in alberi logici dieci disposizioni UE (tra cui l'art. 5 dell'AI Act); Z3 elenca gli ingressi su cui due alberi danno risposte diverse; 148 casi limite. È lo stesso metodo del nostro passo 4 (due forme, il risolutore elenca le differenze). Le differenze sono tra formalizzazioni, non difetti del testo; nessuna conferma di un ufficio; niente sugli articoli 111 e 113 né sull'Omnibus. Codice e dati dichiarati su Zenodo (non aperti). |
| github.com/neurosymbolica/clausal-rules-as-code | letto da me (README, indice AI Act, README e cartella `sources` del dominio `eu/ai_act/high_risk_requirements`, commit `fbbf872`) | Leggi scritte come programmi Prolog, 184 domini, 14 sull'AI Act. Il dominio `high_risk_requirements` usa le date dell'art. 113, terzo comma, lettera c), e l'art. 111, paragrafi 1 e 2, sul testo consolidato **02024R1689-20260727**, bloccato con URL e SHA-256 (Formex). Ogni citazione è controllata parola per parola; prove di mutazione e un'implementazione indipendente esistono ma non sono pubblicate. Dichiarano: letture generate e provate da processi automatici, non validate da un avvocato. Le letture ambigue dovrebbero stare nel `manifest.yaml` (`operative_readings`): non l'ho letto io; dopo l'ha letto un agente (con `SIGNATURE.md`), e riferisce che una sezione `operative_readings` lì non c'è e che le date che usano per gli artt. 111 e 113 non sono segnate come ambigue. Domini aggiunti dal 16/11/2026. |
| github.com/nkrimmel/eu-ai-act-classifier | letto da un agente (README e CHANGELOG) | Classificatore a regole (YAML, nessun risolutore): dà la classe di rischio e gli obblighi di un sistema. Usa le date del testo **originale** (2/8/2026 e 2/8/2027), non quelle dopo l'Omnibus; nessuna impronta del testo; nessun difetto del testo dichiarato. Versione 0.1.0 del 6/9/2026. |
| github.com/Pushpavie/acta | letto da me (README) | Triage a regole dell'AI Act per un progetto di laurea (Westminster), con le regole del testo modificato dall'Omnibus (`rules_v2026.11.json`) e 18 scenari di prova. Nessun risolutore, nessun difetto del testo dichiarato. |
| COM(2026) 380 final, «A Simpler, Clearer and Better Enforced EU Rulebook», 28/4/2026 | letto da me (copia del Consiglio, ST 8435/26, 22 pagine, testo estratto dal PDF) | Pag. 5: rendere le leggi UE leggibili dalle macchine, più testi consolidati e più in fretta; i testi consolidati di EUR-Lex sono «texts without legal effect». Pag. 7: le tecnologie, compresa l'IA, possono migliorare la qualità delle leggi e ridurre le discordanze tra testi; la Commissione sviluppa un nuovo strumento informatico per gestire le leggi e trovare sovrapposizioni, lacune e complessità inutili; EdiT, lo strumento di redazione, sarà migliorato per chiarezza e coerenza. Nessun cenno a risolutori, a «rules as code» né all'AI Act. |

## Il fatto riferito su Catala

«In Francia esiste (Catala)»: **riferito, non verificato alla fonte**. Catala è un linguaggio
per scrivere la legge come codice (Inria). Un estratto di ricerca della pagina GitLab della
DGFiP (progetto `ir-catala`, imposta sul reddito) dice che alcune interpretazioni giuridiche
emerse nel lavoro sono state convalidate dalla DGFiP. Non l'ho potuto leggere: la pagina
blocca gli accessi automatici con un controllo anti robot, che non aggiro; il sito
catala-lang.org ha dato allo strumento una pagina vuota. Prima di scriverlo fuori va riletto
da un browser, oppure da una pubblicazione di Catala.

## Ricerche fatte e risultati visti ma non letti

- «arXiv 2605.25186 Vernie Grabmair»: il motore non lo trova; letto direttamente su arXiv.
- «SMT solver Z3 formalization EU AI Act application dates inconsistencies»: nessun lavoro con
  un risolutore; solo calendari dell'AI Act di studi legali e associazioni (non letti).
- Ricerca estesa su verifica formale di atti UE e segnalazioni alla Commissione: niente;
  visti e non letti COM(2026) 715 del 4/11/2026 (rapporto 2026 su semplificazione e
  applicazione) e un documento della FIA del settembre 2026 sulla migliore regolazione.
- Catala e DGFiP: vedi sopra.

## Che cosa ne segue per il pilota

1. Il metodo dei due formalizzatori confrontati da un risolutore esiste (Vernie e Grabmair):
   il pilota non lo inventa, lo applica a un'altra domanda (il testo ha difetti?) e su date e
   regimi transitori, che quel lavoro, nelle parti lette dall'agente, non tocca.
2. Gli articoli 111 e 113 consolidati al 27/7/2026 sono già stati messi in regole
   (neurosymbolica). Per ogni esito del pilota bisogna guardare se lì è già scritto come
   lettura ambigua: è parte della domanda «è una cosa già nota?».
3. Nessuno dei lavori letti porta esiti confermati da un ufficio.
