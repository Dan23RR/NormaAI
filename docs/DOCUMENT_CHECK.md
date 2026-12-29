# Document check (prototype)

> Checks the legal references in a document a consultant already has (privacy notice, AI
> policy, contract clause, an assistant's answer) against the texts in force, EU law on
> CELLAR and Italian law on Normattiva, and records the provisions it cites so a later run
> says which ones changed. Prototype of "controlla un documento", started on 2026-10-28;
> Italian law since 2026-11-11. The sections from «Versioni consolidate con una data futura» to
> «Limiti di dimensione e di tempo» are in Italian.

## What it does

For every reference it finds ("art. 13 del GDPR", "Article 6(1)(f) GDPR", "art. 50, par. 5,
AI Act", "artt. 15-17", "considerando 47", "Allegato III", "paragrafo 9 dell'articolo 50"):

1. **Act.** The act written next to the reference, a name the document defines
   ("(di seguito «Regolamento»)"), the document itself, something the check does not know,
   or an act deduced from the rest of the document: see «Di chi è un articolo». Italian acts
   are resolved to their URN:NIR (see "Italian law" below); an act that cannot be resolved
   without guessing is reported, not checked. An act that amends another does not take the
   article: "Article 50(2), as amended by Regulation (EU) 2026/1744" is checked in the
   consolidated AI Act, and so is an article in a paragraph that names only the Omnibus
   (not an article written as the amending act's own: "Regulation (EU) 2026/1744, Article
   4"). Nor does a law that converts a decree-law: in "D.L. 30 giugno 2025, n. 95,
   convertito con modificazioni dalla L. 8 agosto 2025, n. 118: articolo 10, comma 1-bis"
   the article is the decree-law's. "Art. 1" written there has no act, and the message says
   why: the converting law has an article 1, the one that converts, and the decree-law has
   one too. The amending or converting act right before the article also wins over an act
   written after it, when it is nearer: in "Il D.L. n. 18/2020, conv. in l. n. 27/2020, art.
   83 e la Dir. 2013/34/UE" and in "Il Regolamento (UE) 2024/1689, come modificato dal
   Regolamento (UE) 2026/1744, art. 50 e la Direttiva (UE) 2022/2464" the article is the
   decree-law's and the AI Act's (on `main`, the converting law's and the directive's). When
   an article of its own follows the act after ("... art. 83 e la Direttiva 2013/34/UE, art.
   19 bis"), the rule for two joined articles (point 2 of «Di chi è un articolo») leaves the
   first without act, as it may be that act's too; its check ends at a full stop, so with
   "Dir." it does not apply and art. 83 is the decree-law's.
   Acts named side by side ("Regulation (EU) 2016/679, Regulation (EU) 2018/1725 or
   Directive (EU) 2016/680") are acts to choose from: a bare article further on takes none
   of them, while an article written right after the last one ("del Regolamento (UE)
   2016/679 e del d.lgs. 196/2003, art. 2-ter") is that act's.
2. **Provision.** The article, recital or annex must exist in the latest CELLAR consolidated
   text dated no later than the day of the check (see «Versioni consolidate con una data
   futura»; for Italian law: the article in force today on Normattiva), and so must each cited
   paragraph or comma. A provision missing today but present in an earlier version is
   reported as repealed or renumbered. A recital is read in the act as adopted when the
   consolidated text has none: EUR-Lex leaves the recitals out of consolidated texts, and
   "considerando 47 del GDPR" used to be reported as missing. A recital that is not in the
   act as adopted either is reported as missing there, and the message says that the
   consolidated texts carry no recitals. When the recitals cannot be read at all, a quote
   next to one is not searched: the message says so.
3. **Quotes.** Each quote («...», “...”, "...") goes through the production verifier
   (`src/agents/citation_verifier.py`, same normalisation and thresholds): in the cited
   provision, then elsewhere in the act, then in the earlier versions. A quote found only in
   an earlier version is **outdated**, and the report shows the provision then and now.
   Which reference a quote belongs to, and when words between quotation marks are a name
   and no quote, is told in «Di chi è un articolo». When the check recognises the title of a
   document, the words of an authority or the document's own words, and they are not in the
   official text, it lists them apart and does not call them a mistake: see «Added on 29
   December 2026».
4. **Document date** (`--data`). The provision in force on that date is compared with
   today's. When paragraphs are cited, only those paragraphs count.
5. **Statements.** A sentence that states in its own words a rule an amendment changed
   ("the obligations for Annex III systems apply from 2 August 2026") is reported too: see
   "Statements about rules that changed".

Every provision found in force goes into a lock file (`*.norma-lock.json`): source
(`fonte`: `eurlex` or `normattiva`), act (CELEX or URN:NIR), version, article, text, SHA-256
of the normalised text. For an Italian article `versione` and `consolidato_al` are the day
the text in force was read. `--ricontrolla` compares a lock file with the texts in force and
reports what changed: "which documents to redo". A recital is compared with the act as
adopted, where recitals are: "Considerando 47 è uguale nel testo originale"; when that text
cannot be read today the re-check says so, and does not call the recital removed. When the
official source does not answer, the re-check never says "unchanged" of an older text in the
cache: the outcome is that the text could not be read today. A lock file written before Italian
law was read has no `fonte`: its entries are EU provisions.

## Outcomes

| Outcome (report label) | Group | Meaning |
|---|---|---|
| Citazione superata | da correggere | The quote matches only an earlier wording; the card shows before and after |
| Affermazione superata | da correggere | A sentence states, in its own words, a rule an amendment changed; the card shows the passage of the provision in force |
| Cambiato dopo la data del documento | da correggere | The provision in force on `--data` differs from today's (in the cited paragraphs or commi, when cited); for a statement, the rule changed after that date |
| Non esiste nel testo vigente | da correggere | Article, paragraph, comma, letter or point not in the text in force: never existed, repealed (the card shows the last wording), or not yet in force |
| Citazione diversa dal testo ufficiale | da correggere | The quote almost matches but words differ (a number, a negation, a short word); the card lists the differing words |
| Citazione non trovata | da correggere | The quote is in no wording of the cited provision |
| Citazione in un altro paragrafo, Citazione in un altro comma | da correggere | La citazione è nell'articolo citato, parola per parola, ma non nel paragrafo o comma indicato dal riferimento: il messaggio dice in quale è |
| Citazione in un altro articolo | da controllare | EU law: the quote is in another article of the act |
| Numero del paragrafo da controllare | da controllare | The quote is in the cited article, but the text read does not allow the number of the paragraph to be checked |
| Lettera da controllare | da controllare | The article is there, but the text read does not tell whether the letter is. A letter, or a point of an annex, that is surely not there is "Non esiste nel testo vigente" |
| Citazione senza il «non» che la precede | da controllare | The words quoted are in the text, but a negation stands just before them and the document leaves it out |
| Citazione dopo un «non» del documento | da controllare | The words quoted are in the text, but the document writes a negation just before them that turns the obligation round, and that the text does not have |
| Abrogato, con regime transitorio | da controllare | EU law: the act is repealed, and part of it still applies |
| Testo ufficiale non raggiungibile | da controllare | CELLAR or Normattiva did not answer and nothing is cached |
| Versione più recente non leggibile | da controllare | EU law: a later consolidated text exists but could not be read; the check used an older one |
| Affermazione da controllare | da controllare | A sentence states an old rule, but the text in force that was read does not confirm the change (older than the change, or changed again) |
| Estremi dell'atto da controllare | da controllare | The document gives an act a name and the number of another one ("the AI Act, Regulation (EU) 2024/1698", "NIS2 (UE) 2022/2554"); for Italian law also: Normattiva has no act with this type, year and number, or its date differs from the document's |
| Articolo letto solo in parte | da controllare | Italian law: the API gives only the first 100 commi of a very long article |
| Modifica pubblicata, non ancora in vigore | da controllare | Italian law: the wording in force already has its last day set (a repeal or an amendment published) |
| Sentenza della Corte costituzionale in nota | da controllare | Italian law: Normattiva reports a ruling of unconstitutionality under the article; the text is unchanged |
| Atto non indicato | da controllare | A reference whose act cannot be told: the document names two acts it could belong to, has an article of its own with that number, writes next to it a name the check does not recognise, or says "dello Statuto" where it names the workers' statute and may mean the company's (the message says which, when the words give a reason). Also a provision that is missing from an act the document never wrote for it: the only act it names among those the check reads, the act of the line that opens the list, or the act named earlier on the line for another article or in another sentence (the message says where it was looked for, and what was found there) |
| Riferimento valido, Citazione verificata | a posto | The provision exists; the quote is in the text in force, word for word. The table says "(atto dedotto dal contesto)" when the act was not written next to the reference, "(1 passo tra virgolette non giudicato)" when words quoted next to it were listed apart, and "(«nono paragrafo» non controllato)" when a part written with the article was not looked for |
| Atto che il controllo non legge | fuori copertura | Regional laws, ministerial decrees, d.P.C.M., circulars, annexes of Italian acts; the EU treaties, the Charter of Fundamental Rights and the ECHR; and anything the check does not know, under the name the document gives it (a collective agreement, a company regulation, another contract, a foreign code) |

**What "a posto" means.** The provision exists in the text read, and a quote long enough to be
compared is there word for word. Dates, thresholds, amounts and what the sentence says are not
checked, except for the four rules of the next section, and nothing says whether the provision is
the right one. The report writes this above the table.

## Added on 28 December 2026

Each line was tried on that day with `scripts/check_document.py`, on the texts of EUR-Lex and
Normattiva.

- **Letters and points** (`letters.py`). "art. 21, par. 2, lett. k), NIS2" is "Non esiste nel testo
  vigente": the list stops at j). The same for a point of an annex ("allegato III, punto 9, dell'AI
  Act"). A letter is said to be missing only where the list begins with a) and the letter is written
  nowhere else in the text.
- **A name and a number that disagree.** "Article 26 of the AI Act (Regulation (EU) 2024/1698)" is
  "Estremi dell'atto da controllare": the AI Act is Regulation (EU) 2024/1689.
- **Articles with two letters.** "Article 29ca" is the Italian "articolo 29 quater bis"
  (`src/nlp/article_numbers.py`). "Article 29zz" does not exist. Before, both were read as Article 29.
- **Quotes.** A quote is now compared also when it stands on the line after the colon, when its lines
  are broken in the middle of a sentence, when the reference is under it, and between „ “, ‘ ’ or
  doubled apostrophes (''). The passages that are not judged are listed at the end of the report, under
  «Passi tra virgolette non giudicati»: longer than 1,500 characters, far from any reference, or
  shorter than 20 characters or four words, beside a reference and with a number or a negation. A
  quote that begins right after a "non" of the official text is "Citazione senza il «non» che la
  precede", also when "[...]" stands in its place.
- **Paragraphs.** Lists and ranges are read in full ("paragrafi 1 e 9", "commi da 1 a 9"; of more
  than twenty, the two ends), also before the article ("paragraph 9 of Article 33") and in lists of
  articles ("Articles 13(1) and 14(2)"). Before, only the first one was read, or none.
- **Codes.** A heading of the civil code written without brackets is no longer counted as the first
  comma: "art. 2086, terzo comma, c.c." does not exist, and the second one does.
- **Acts whose articles come after a table of contents or an annex** (REACH, the VAT Directive and
  others) are read. When no article can be read in a text, the outcome is "Testo ufficiale non
  raggiungibile", never "Non esiste nel testo vigente".
- **Repealed acts of the Union** (`validity.py`). An article of an act that CELLAR gives as repealed is
  "Non esiste nel testo vigente", with the act that repealed it and the date: the first NIS Directive
  (EU) 2016/1148, repealed from 18 October 2024. The report gives the last wording when CELLAR has it as
  text (not for Directive 95/46/EC). An act that still applies in part, such as Directive 2006/66/EC on
  batteries, is "Abrogato, con regime transitorio". When CELLAR does not answer this question, or its data are not
  clear, the article can still come out as valid, and the report says so next to it ("non so se l'atto è
  ancora in vigore"), at the top and in the terminal. The outcome is the same when the document says
  itself that the act is repealed ("l'art. 7 della direttiva 95/46/CE, oggi abrogata"), as it is for a
  repealed article of an Italian law.
- The texts of EUR-Lex are downloaded over HTTPS. Texts already in the cache are not downloaded again.

Tried on the same day or on the next, and still missed:

- In these forms a paragraph is not looked for and no note says so; the column «Norma» of the report
  shows what was read: "GDPR art. 5(1)(f), (9) il titolare risponde" (the "(9)" may be the next item of
  a list) and "art. 33 Reg. (UE) 2016/679 - GDPR, comma 9". The same for the points of a section of an
  annex ("allegato XI, sezione 1, punti 1 e 2, dell'AI Act").
- A paragraph of another text, written right after the act with no word that says whose it is, is taken
  for the article's: "art. 28 GDPR, paragrafo 14 accordo quadro" and "informativa ex art. 13 GDPR, par.
  8" are false "Non esiste nel testo vigente".
- A quote between single straight apostrophes, or set apart without quotation marks (a block quote in
  Markdown), is not compared, and the report does not list it.
- Article 33(1) of the GDPR requires notice “72 hours after having become aware of it”: the outcome is
  "Citazione senza il «non» che la precede" (da controllare), because the law says "not later than 72
  hours". The check does not know what the sentence means.
- In a PDF the words of two cells of a table can be read as one line. The guide to the CSRD of the
  website gives two false "Non esiste nel testo vigente" as a PDF, and none as a web page.
- Two documents with the same name and another extension, in one folder ("nota.txt", "nota.docx"),
  write the same report and the same list of provisions: the second one replaces the first.

## Added on 29 December 2026

The reviews, the trials from the command line and the blind test of 28 and 29 December found these
faults. Each one has a test (`tests/test_document_check_points.py`, `..._parts.py`, `..._lists.py`,
`..._names_and_numbers.py`, `..._own_words.py`, `..._command.py`).

- **Points of a definition and of an Italian article.** "art. 4, punto 27, del GDPR" does not exist
  (the definitions are 26), also written "n. 27" or "numero 27", and in a list ("punti 7 e 27",
  "allegato III, punti 4 e 9, dell'AI Act", "Article 5(1)(h)(i) and (iv)").
  "art. 640, secondo comma, n. 2-bis, c.p." is repealed. A point under a letter is looked for under that
  letter ("lett. a), n. 9"), and so are the roman points of the AI Act ("lett. h), punto iv)"). When the
  check cannot tell whether a point is there, the outcome says so: "(punto 9 non controllato)".
- **Parts written after the act, before the article or between brackets.** "art. 33 GDPR, par. 9", "art.
  640 c.p., comma 9", "il comma 9, lett. a), dell'art. 24 del D.Lgs. 138/2024", "il par. 9 dello stesso art.
  5 del GDPR", "Paragraph 9(a) of Article 6 GDPR", "art. 33 (par. 9) del GDPR" and "Article 33 GDPR
  (paragraph 9)" do not exist. Before, only the article was read, and the report did not say it. A
  paragraph that the next words give to another text is left alone ("art. 28 GDPR, paragrafo 14
  (Subfornitori) dell'accordo"); one that may be of a judgment is not looked for, and is named next to the
  outcome ("Article 46 GDPR, paragraph 134 (Schrems II)").
- **A part that no rule reads is named.** "art. 33, nono paragrafo, GDPR", "art. 6, paragrafo 1, nono
  comma, GDPR", "Article 5(1), second sentence, GDPR" and "paragraph 2 of Articles 13 and 14 GDPR" are
  "Riferimento valido («nono paragrafo» non controllato)", each with its words: the article is there, and
  that part is to be looked at by hand. Before, the outcome was "Riferimento valido" and nothing else.
- **The last item of a list** is read also after "o", "oppure", "e/o", "e anche", "nonché", "or", "as well
  as", "&" and "/". "Artt. 13 o 140 del GDPR", "art. 33, par. 1, o par. 9, GDPR", "art. 13/140 GDPR", "art.
  33, par. 1 / 9, GDPR", "art. 24, commi 1° e 9°, del D.Lgs. 138/2024", "allegati III e XV dell'AI Act" and
  "recitals 47 to 247 of the GDPR" name a provision that does not exist.
  Before, only the first items were read, and the outcome was "Riferimento valido". After ";" an article
  or a letter is read only if the act comes right after the list, on the same line ("artt. 13; 140 del
  GDPR", "lett. a); z), GDPR"): in "artt. 13, 14; 23. Foro competente" and "lett. f); g) codice etico" it is
  the next item of the document's own list. Each article of a list keeps its own parts: "dell'articolo 6,
  paragrafo 1, lettera a), dell'articolo 9, paragrafo 2, lettera a), del GDPR".
- **An act that the title of another one names** no longer takes the articles near it. In "Regulation (EU)
  2016/679, repealing Directive 95/46/EC, Article 33(1)" the article is of the regulation, and so is a bare
  "art. 33" later in a privacy notice that quotes this title and names no other act. "La direttiva (UE)
  2022/2555, che abroga la direttiva (UE) 2016/1148, art. 21, par. 2" was looked for in the directive
  repealed, and "D.Lgs. 138/2024, di recepimento della direttiva (UE) 2022/2555, art. 25" in the directive.
  An article is of the act that the title names when it says so ("l'art. 21 della direttiva"), and when it is
  written as only acts of the Union are ("D.Lgs. 138/2024, di recepimento della direttiva (UE) 2022/2555,
  art. 21, par. 2"). It is of the directive too after another law that repeals it or puts it into effect,
  when the check knows the word for that law ("legge", "decreto", "normativa", "rules", "framework" and the
  like): "Oltre al GDPR, la legge che attua la direttiva 2002/58/CE, art. 5, par. 3".
- **An act of the Union of before 1999 named after another act** ("Il GDPR, a differenza della direttiva
  95/46/CE, prevede all'art. 20 la portabilità", "Il GDPR ha sostituito la direttiva 95/46/CE. L'art. 33
  impone la notifica") takes only the articles that say so or that a comma or a bracket ties to it ("l'art. 7
  della direttiva 95/46/CE", "direttiva 95/46/CE, art. 7"): the others are of the GDPR. So are they when the
  old act comes first ("Rispetto alla direttiva 95/46/CE, il GDPR introduce all'art. 35 la valutazione"). In
  "D.P.R. 357/1997 (Regolamento recante attuazione della direttiva 92/43/CEE), art. 5" the article is of the
  decree. These years, in two digits, are read now, and before the check often did not see such an act at
  all.
- **An act in the brackets after an article** that has its own right before it is not the act of that
  article: in "GDPR, art. 33 (NIS2, art. 23)" article 33 is of the GDPR and article 23 of NIS2, and in
  "D.Lgs. 231/2001, art. 25-septies (D.Lgs. 81/2008)" the article is of decree 231. Before, the act in the
  brackets took the article too. It still does after a colon or a dash, when the brackets hold only an act,
  and not one of the Union of before 1999: "Reati presupposto del D.Lgs. 231/2001: art. 640-ter (c.p.), art.
  2621 (c.c.)".
- **The points of the document's own lists** are not taken for letters of an article: in "(i) act on
  instructions, Article 28(3)(a), (ii) keep the data confidential" the "(ii)" comes after "(i)", and is the
  next point. In "(f) the processor shall: (i) act on instructions, (ii) help, Article 28(3)(a), (g) audits"
  the "(g)" comes after the "(f)" of the list outside. So is a letter or a number at the start of a line a
  point, unless what follows it goes on with the reference, as when "Article 6(1)" is at the end of a line
  and "(z) GDPR" on the next one. A "(9)" that starts a line after "Article 33" is its paragraph, when no
  line near it starts with "(8)" or "(10)". After a space, or after "e" or "and", a letter or a number that
  comes next may be a part of the article too, and it is named: "g) marketing, GDPR, art. 6, par. 1, lett. f)
  e h) per finalità di marketing" is "Riferimento valido («e h)» non controllato)", and the "e 6)" of "5)
  liceità, GDPR, art. 5 e 6) conservazione dei dati" is named the same way. So it is after a comma,
  when what follows may go on with the reference: the "b)" of "a) avviso, GDPR, art. 33, par. 1, b), ove
  previsto, registro", and the "z)" of "y) marketing, GDPR, art. 6, par. 1, a), z): consenso". A roman
  number, as the "(ii)" of "and (ii) for profiling", is not named. Where there is no doubt the letters are
  read: when the list ends with its act, a full stop or one more article, and when a letter comes right
  after a plural and another one. "(a) consent, Article 6(1)(a), (b) or (z) of the GDPR" and "y) GDPR, art.
  6, par. 1, lettere a) e z), compresa la profilazione" name a letter that does not exist.
- **A letter without its word** is read right after the number, when whose it is comes next ("art. 6, par.
  1, z) GDPR", "art. 6(1) z) del GDPR", "Article 6, paragraph 1, (z), GDPR", "art. 6, primo comma, z) GDPR"),
  when a sign, "e" or nothing does ("GDPR, art. 6, par. 1, z).", "GDPR, art. 6, par. 1, z): consenso"), or when a
  word joins another to it ("GDPR, art. 6, par. 1, a) oppure z)"). All these name a letter that does not
  exist. Before, the letter was lost and the outcome was "Riferimento valido". "Art. 6.1, lett. z), GDPR" and
  "art. 6.1.z GDPR" were taken for an article of the document itself, and now are read. After a space, what
  stands between brackets is a letter only if it is like those of the official texts: "GDPR, art. 32 (IT)",
  "D.Lgs. 81/2008, art. 17 (DL)" and "GDPR, art. 28, par. 3 (ok)" hold a note of whoever writes. So do "(x)"
  and a capital letter alone: the "(Z)" of "GDPR, art. 6(1) (Z)" is not read, and nothing says so.
- **How long and how much are not items**: "par. 1 o 72 ore dopo", "Article 33(1) or 72h after the breach",
  "o 30 (trenta) giorni", "Article 83(5) or 4 % of the turnover". What may be a quantity is not read and is
  named: "GDPR, artt. 13 e 14 o 120 interessati" is "Riferimento valido («o 120» non controllato)". So is a
  number with its own act: "art. 13 GDPR o 140 GDPR" is "Riferimento valido («o 140» non controllato)".
- **A second paragraph after a letter** ("art. 6, par. 1, lett. f), e par. 9", "Article 6(1)(f) and
  (4)"), "§ 9", "cc. 1 e 2", "c. 99" and the articles after "ss." or "ff." in a list ("artt. 44 ss. e 49")
  are read. A number alone after a letter may be a paragraph or an article. After one letter it is read as an
  article when the list starts with "artt." or "Articles"; and after "art." when it is higher than the article
  before it, has no letter of its own, is joined by a comma or by a word and not by both, and does not come
  after "parr." or "commi": the 140 of "GDPR, art. 6, par. 1, lett. f), 5 e 140" does not exist. Elsewhere it
  is not read and is named, like the 5 there and the 140 of "lett. a) e f), 140" and "lett. f), e 140": "GDPR,
  art. 13, par. 1, lett. f) e 2, lett. f)" is "Riferimento valido («e 2, lett. f)» non controllato)".
- **What is not a quote of the law.** The check looks at the words around the quote, and at the quote:
  - the title of a document: "La procedura «Registro delle attività di trattamento aziendali» attua
    l'art. 30 del GDPR", "La «Procedura per la gestione dei fornitori» recepisce l'art. 33 del GDPR";
  - the document's own words: "La clausola «...» viola l'art. 1229 c.c.", "Our terms state "..."";
  - the words of an authority, only when the sentence says that it speaks: "Il Garante ha scritto che
    «...»". In "L'art. 33 impone di notificare la violazione all'autorità di controllo «entro 48 ore»" the
    words are given as the law's, and are a mistake.

  They are looked for in the official text all the same. When they are there, or almost, they are
  judged as any quote. When they are not, they go to the passages not judged, with the reason, and the
  outcome of the reference says it: "Riferimento valido (1 passo tra virgolette non giudicato)". A title
  after the name of something the law has too (a section, a register, a contract) is compared with the
  law: with one word changed it is "Citazione diversa dal testo ufficiale". A title that the check does
  not recognise stays "Citazione non trovata".
- **A "non" of the document right before the quote** is "Citazione dopo un «non» del documento" when it
  turns the obligation round: "Il titolare non «notifica la violazione all'autorità di controllo»".
  Not when the document tells a fact ("La società non ha notificato «...»") or says that the law was
  broken, nor when the law itself prohibits ("È vietato trattare ..." and "Il titolare non può «trattare
  ...»"). A "non" said of something else in the sentence no longer hides one that the quote leaves out.
- **A name and another number without a bracket** ("NIS2 (UE) 2022/2554", "GDPR 2018/1725") are to be
  checked too. The CER Directive, (EU) 2022/2557, is known by its name.
- **DSA and DMA** are the regulations, unless the document gives the initials to a contract of its own
  ("Data Sharing Agreement (the "DSA")").
- **Links.** The link to an act of the Union opens EUR-Lex at the article cited (older acts, whose
  web text has no such marks, open at the top).
- **Without a network.** See «Use».

## Statements about rules that changed

A document can state a rule without quoting it: "the obligations for Annex III systems apply
from 2 August 2026 (Article 113)". The reference is valid and there is nothing to quote, but
the Digital Omnibus on AI (Regulation (EU) 2026/1744, in force since 27 July 2026) changed the
date. `src/document_check/stale_facts.py` holds a short list of such rules. A rule fires on a
sentence (split at a line break, a semicolon or a full stop, never after "art.", "par.", "n.",
"d.lgs.") when its words of the old rule are there outside quotation marks (an old wording
quoted is a "Citazione superata"), the sentence is about the rule's topic, it is not a correct
statement with the same words, it neither states the new rule nor says that the rule changed
("originally", "postponed", "no longer", "Omnibus", "inizialmente", "rinviato", "non più"), and
none of its references belongs to another act.

| Rule | Old rule, English and Italian | The sentence must mention | Left alone when it mentions | Provision now |
|---|---|---|---|---|
| R1 | 2 August 2026 ("August 2, 2026", "02/08/2026", "dall'agosto 2026") | high-risk, alto rischio, Annex III, Article 6(2) | Article 50, transparency, general-purpose, GPAI, finalità generali, uso generale, sandboxes, 2030, an exception ("except", "ad eccezione"), 2 December 2027, 2 August 2028 | art. 113, terzo comma, lettera c), punto i) |
| R2 | 2 August 2027 | Annex I, safety components, Article 6(1), Union harmonisation legislation | as R1, and delegated acts | art. 113, terzo comma, lettera c), punto ii) |
| R3 | "sufficient level of AI literacy", "to their best extent", "livello sufficiente di alfabetizzazione", "nella misura del possibile" | AI literacy, alfabetizzazione; and Article 4, the AI Act, the Regulation, providers, deployers or an obligation (a company's own aim is left alone) | "support the development of AI literacy", "specific level", "sostenere lo sviluppo", "livello specifico" | art. 4, par. 1 |
| R4 | Article 10(5), art. 10, par. 5 | special categories, sensitive data, bias, categorie particolari, distorsioni | Article 4a, art. 4 bis | art. 4 bis |

Each statement is a finding of its own, on the provision now in force, read on CELLAR at run
time in the document's language. The card shows the sentence with the outdated words marked,
the rule's message, the passage of the official text that states the rule now (point (c) of
art. 113, paragraph 1 of art. 4 and of art. 4 bis), the article before and after the change
when the rule stayed in it, and the EUR-Lex link. The message is given only when that passage
says what the rule expects (the new dates, the new wording of art. 4, art. 4 bis on special
categories of data); otherwise the outcome is "Affermazione da controllare", or "Testo
ufficiale non raggiungibile". A document dated (`--data`) before 27 July 2026 was right when
written: "Cambiato dopo la data del documento". The provision goes into the lock file like a
cited one. The terminal summary counts statements apart from the provisions cited and quotes
their outdated words; the API returns them with `rule` set ("R1").

## Italian law (Normattiva)

Italian acts are read on the Normattiva open data API
(`https://api.normattiva.it/t/normattiva.api`, specification
`https://dati.normattiva.it/assets/come_fare_per/API_Normattiva_OpenData.pdf`), one article
per request, as in force on a day (`POST .../atto/dettaglio-atto-urn` with
`urn:nir:...~art2ter!vig=YYYY-MM-DD`, or `@originale` for the text as first published). No key
is needed; the data are licensed CC BY 4.0. The whole act is never downloaded.

- **Citation forms.** "d.lgs. 196/2003", "D.Lgs. n. 196 del 2003", "decreto legislativo
  30 giugno 2003, n. 196", "d.lg. 30 giugno 2003, n. 196" (as the Garante writes it; not
  "d.lgt.", a lieutenant's decree), "D.Lgs.vo 9 aprile 2008 n. 81", "legge 241/90",
  "l. 300/1970", "legge n° 300 del 1970", "legge 300 del 1970", "decreto-legge", "D.L.",
  "D.P.R.", "r.d.",
  "legge costituzionale", "Cost.", "Carta costituzionale"; the codes and common names: Codice
  civile (c.c., cod. civ.), Codice penale (c.p.), c.p.c., c.p.p., Codice privacy, Statuto dei
  lavoratori ("Statuto lavoratori", "St. lav.", "Stat. Lav."), Codice del consumo (cod.
  cons.), CAD, TUIR, TUF and TUB (also with their official titles, "testo unico delle leggi in
  materia bancaria e creditizia"), TUEL, Codice della crisi (CCII), legge fallimentare (l. fall.,
  l.f.), Codice della strada (C.d.S.), Testo unico sulla sicurezza, legge sul diritto
  d'autore, legge sul procedimento amministrativo, and acts cited by number (d.lgs. 231/2001,
  d.lgs. 81/2008, l. 241/1990, "DL 127/2021", "D.P.R. n. 445 del 28/12/2000"). The names in
  full are read with whatever capitals ("Codice Privacy", "STATUTO DEI LAVORATORI"). The forms
  cut short and the initials ("c.c.", "Cod. Civ.", "C.C.", "Cost.", "St. lav.", "cod. cons.",
  "l. fall.", CAD, TUIR, TUF, TUB, TUEL, CCII, C.d.S., l.d.a.) count only next to an article:
  "regolato dal c.c." names no act. "Cost." and the initials in capitals are read in these
  capitals only (TUIR, TUF, TUB, TUEL also with full stops, "T.U.I.R.", or with the first
  capital alone, "Tuir"). Without their full stops, the initials of the four codes ("cc", "cp",
  "cpc", "cpp", "cod civ") and "Cost" are read only right after an article ("art. 2043 cc",
  "art. 615 ter cp", "art. 3 Cost"). "Costituzione" is the Constitution when the words say so
  ("della Costituzione", "Costituzione italiana", "art. 3 Costituzione"), not at the head of
  a title, with its object after it or said of a company being set up ("Art. 1 - Costituzione
  e denominazione", "Costituzione in mora", "la Società in Costituzione"). A code followed by
  "militare", "svizzero" or the name of another country is another act ("Codice penale
  militare di pace", "Codice civile svizzero", "c.c. svizzero"). An act the document names in
  full can be cited after that by its number alone ("il D.Lgs. 81", "il Decreto 81"); a number
  that no act named in full gives a year to leaves the article without act. "Il Decreto 231"
  is d.lgs. 231/2001, its name in use, unless the document has named in full, before, another
  legislative decree 231 and not that one: in a note on the decree of 2007 against money
  laundering it may be either, and the article stays without act. "Il D.Lgs. 231" is the
  legislative decree 231 the document names in full, d.lgs. 231/2001 when it names none; when
  it names two, the one written in full on the same line, and no act when the line has both
  or neither. A name the document defines for another decree wins. "l.d.a." and "l. aut." are
  the copyright law. In
  English: "Italian Civil Code", "Italian Criminal Code", "Italian Consumer Code", "Italian
  Privacy Code", "Italian Workers' Statute", "Italian Constitution", "Italian Legislative
  Decree No. 231/2001". Without "Italian", an act with its number ("Legislative Decree No.
  196/2003", "Law No. 300/1970") is an Italian act when the document names Italy, and a code
  ("the Civil Code", "the Consumer Code") only when it names no other country; the country
  named last before the act on its line decides ("Italy: Legislative Decree No. 196/2003;
  Portugal: Law No. 58/2019"), and so does a word like "Spanish" or "Greek" right before it.
  Commi: "comma 1-bis", "secondo comma", "commi primo e secondo". A bare "decreto 81/2008", or
  an article that could belong to two acts, is not guessed.
- **Checks.** The article and each cited comma must be in the text in force today. A quote
  is verified word for word with the production verifier on the article in force; failing
  that, on the wording in force on the document's date, the earlier wordings (up to five)
  and the original text: found there, it is "Citazione superata". With `--data`, a wording
  that started after that date is compared with the one in force then.
- **Cache.** One JSON file per article under `<cache>/normattiva`. A wording still in force
  is asked again after a day, a wording that has ended after a month, a missing article or
  act after a day. When the API does not answer, the last answer is used and the report
  says from which day it is.
- **Client.** One request at a time, 0.4 s between requests, 20 s timeout, two retries on a
  network error, HTTP 429 or 5xx. Only the API's own answers for a missing act (HTTP 400
  code 1003, 404 "atto non trovato") or article (404) mean "does not exist"; any other error
  is "Testo ufficiale non raggiungibile".
- **Not official.** Normattiva's texts are not official: the Gazzetta Ufficiale prevails in
  case of discrepancy. The report says so and credits Normattiva (CC BY 4.0). Editorial marks
  and update notes are removed from the text; rulings of the Constitutional Court that sit
  only in the notes are flagged.

## Versioni consolidate con una data futura

CELLAR elenca alcuni testi consolidati prima della loro data: a novembre 2026 la Direttiva
contabile (2013/34/UE) aveva già il testo consolidato al 30/01/2027 (`02013L0034-20270130`).
Il testo vigente è il consolidato più recente con una data non successiva al giorno del
controllo; quelli con una data successiva non si leggono, e ogni esito lo dice: «Esiste già il
testo consolidato al 30/01/2027, non ancora applicabile: il controllo è fatto sul testo
consolidato al 18/03/2026». Le citazioni si confrontano con il testo vigente e con i
precedenti, mai con quello futuro, e il file delle disposizioni registra il testo vigente. Il
ricontrollo (`--ricontrolla`, sorveglianza) segue la stessa regola: un consolidato non ancora
applicabile non è un cambiamento e non fa scattare avvisi; dal giorno della sua data diventa il
testo vigente e, se l'articolo cambia, il ricontrollo lo segnala. Con `--data` il testo alla
data del documento è, come prima, il più recente con una data non successiva a quella.

## Di chi è un articolo

Per ogni riferimento il controllo decide a quale atto appartiene, in due passate (`_link_acts`
in `src/document_check/extract.py`): prima legge ciò che è scritto accanto a ogni riferimento
(punti da 1 a 4), poi deduce ciò che non è scritto (punto 5).
`tests/test_document_check_linking.py` fissa le regole con i loro esempi e
`tests/test_document_check_corpus.py` le misura su documenti interi. Le parole dentro una
citazione tra virgolette (venti caratteri o più) sono della legge citata, non del documento: lì
dentro non si cercano i nomi che il documento si dà («il presente regolamento» in un passo
citato non fa del documento un regolamento).

1. **Le parole dicono che è del documento**: «art. 12 del presente Contratto», «il presente
   art. 6», «art. 5.3», «Allegato 1», le clausole approvate una per una. Vedi «Articoli del
   documento».
2. **L'atto è scritto accanto.** Subito dopo («art. 13 del GDPR», «art. 2043 c.c.»), anche con
   parole che lo descrivono soltanto («del citato Regolamento (UE) 2016/679», «del Regolamento
   DORA», «of the EU AI Act», «del testo consolidato del Regolamento (UE) 2024/1689», «artt. 15
   e seguenti del GDPR», «del nostro Codice civile», «del cosiddetto AI Act»), oltre una breve
   parentesi («art. 5 (principi) del GDPR») o un a capo dopo «del». Subito prima sulla stessa
   riga («GDPR, art. 13», «Codice dell'amministrazione digitale (CAD), art. 20», «il GDPR, il
   cui art. 5», «il GDPR, all'art. 5», «il GDPR nel suo art. 5», «the GDPR, in its Article 5»),
   anche quando è l'ultimo di più atti in fila («del Regolamento (UE) 2016/679 e del d.lgs.
   196/2003, art. 2-ter» è del decreto), ma non quando quell'atto è già scritto per l'articolo
   che precede («Article 1229 of the Civil Code, Article 3»), né quando lo nomina il titolo di un
   altro («il regolamento (UE) 2016/679, che abroga la direttiva 95/46/CE, art. 33» è del
   regolamento: vedi `_named_by_titles`). Oppure poco dopo nella stessa
   frase, entro 90 caratteri e senza un altro articolo in mezzo («l'art. 5, come richiesto dal
   GDPR»); in questo caso, se il documento ha un proprio articolo con quel numero, il controllo
   non sceglie. Due articoli uniti da «e», «o» o da una virgola condividono l'atto scritto dopo
   il secondo («l'art. 13 e l'art. 14 del GDPR»). Con altre parole in mezzo no («l'art. 7 e, in
   caso di violazione dell'art. 82 del GDPR»), salvo che sia lo stesso articolo citato due
   volte nella frase («Article 6(1)(b) and, for service improvement, Article 6(1)(f) of the
   GDPR»).
3. **È scritto il nome di qualcosa che il controllo non conosce**: dopo l'articolo («art. 8
   della Carta dei servizi», «art. 7 del CCNL applicato», «art. 30 c.c.n.l.», «art. 5 del
   Regolamento aziendale», «art. 4 del Regolamento «Carta Beta»», «art. 2 del Codice civile
   svizzero», «Article 6 UK GDPR») o subito prima («Condizioni generali di vendita (art. 8)»,
   «Codice Etico, art. 3», «lo Statuto sociale, all'art. 22», «la Carta della Qualità dei
   Servizi, il cui art. 4»). Il nome finisce dove la frase riprende («art. 8 della Carta dei
   servizi sottoscritta il 3 marzo» tiene «Carta dei servizi»; «art. 8 del Codice del Terzo
   settore il patrimonio è destinato» tiene «Codice del Terzo settore») e non passa sopra un
   atto che il controllo conosce. Il riferimento tiene quel nome, non viene controllato («Atto
   che il controllo non legge») e nessun atto nominato altrove lo prende. I trattati
   dell'Unione (TFUE, TUE), la Carta dei diritti fondamentali («Carta di Nizza») e la CEDU sono
   riconosciuti per nome e trattati come gli altri atti che il controllo non legge. Non sono
   nomi di atti le parole generiche per la legge («art. 15 della normativa privacy», «della
   disciplina vigente»), il titolo di un articolo tra parentesi («art. 11 (Legge applicabile e
   foro competente)»), il nome di una società («ai sensi dell'art. 28 ALFA S.p.A. è nominata»)
   e le sigle d'uso che non sono atti («DPO», «DPIA», «RSPP», «ODV», «PEC»): dopo queste parole
   il riferimento resta da dedurre (punto 5). Un atto citato con il solo numero che il
   documento non scioglie («del D.Lgs. 231» dove sono nominati per esteso il d.lgs. 231/2001 e
   il d.lgs. 231/2007, «del Decreto 81» dove nessun decreto 81 è nominato per esteso) non è una
   cosa sconosciuta: il riferimento resta senza atto, e nessun altro atto lo prende.
4. **È scritto un nome generico**: «del Regolamento», «del Decreto», «della medesima legge»,
   «of the Regulation», «d.lgs. cit.», «Article 28 thereof», e anche prima dell'articolo, con
   la maiuscola («Il Regolamento, all'art. 5»). È l'atto di quel tipo nominato per ultimo sulla
   riga; con una parola che rinvia indietro («medesimo», «stesso», «citato», «sopra citato»,
   «summenzionato», «said», «above») l'ultimo nominato nel documento, quali che siano le
   parole che seguono («della stessa legge sull'abuso di dipendenza economica»); altrimenti
   l'unico atto di quel tipo che il documento nomina. Per «Codice» e «Testo unico» conta solo
   un atto che il documento stesso chiama così («Codice privacy», non «d.lgs. 196/2003» o
   «c.c.»), anche con il nome che gli dà («il Codice dei contratti pubblici (d.lgs. 36/2023)»
   e poi «l'art. 119 del Codice in materia di subappalto»). Se il documento usa la stessa
   parola anche per altro («Codice Etico», «Regolamento aziendale») o nomina due atti di quel
   tipo, nessun atto viene scelto; se ha definito quella parola per un documento che non è un
   atto («il regolamento interno di tesoreria (di seguito, il «Regolamento»)»), è quel
   documento; se chiama così sé stesso («il presente Regolamento»), vale quanto detto in
   «Articoli del documento». Se non nomina nessun atto di quel tipo, il riferimento tiene il
   nome scritto. Un nome generico seguito da parole che il controllo non sa leggere («della
   direttiva whistleblowing») ferma la deduzione: può essere il nome di un altro atto. Detto
   dell'Unione («del Regolamento UE», «del Regolamento europeo sulla privacy», «of the EU
   Regulation»), o scritto per un considerando o un articolo con paragrafi («considerando 47
   del Regolamento»), è sempre un atto dell'Unione, qualunque altra cosa il documento chiami
   così: l'ultimo di quel tipo sulla riga, altrimenti l'unico che il documento nomina. Una
   parola generica per la legge con una parola che rinvia indietro («della citata normativa»,
   «dello stesso») è l'atto nominato per ultimo prima dell'articolo sulla riga.

   **«Statuto» da solo** è un caso a parte: nelle carte di una società «lo Statuto» è il suo,
   in una lettera di contestazione è lo Statuto dei lavoratori, e le parole sono le stesse. Se
   il documento non nomina nessuno statuto che il controllo legge, il riferimento tiene il
   nome scritto («Atto che il controllo non legge»). Se nomina lo Statuto dei lavoratori (o
   quello del contribuente), sulla stessa riga o altrove, il controllo non sceglie: «Atto non
   indicato», con il messaggio che dice le due possibilità. Sceglie lo statuto di legge solo
   quando lo stesso numero di articolo è già stato citato con quello («l'art. 7 della legge
   300/1970 (Statuto dei lavoratori)» e poi «a norma dell'art. 7 dello Statuto»). «Dello
   Statuto medesimo» dopo un «dello Statuto» rimasto senza atto resta senza atto anche lui.

   **«Codice» dopo un'introduzione.** Un atto ufficiale scrive di solito il codice per intero
   una volta, col suo nome e col suo numero uno accanto all'altro, e poi «del Codice»: «VISTO
   il Codice in materia di protezione dei dati personali (d.lg. 30 giugno 2003, n. 196)» e più
   avanti «art. 13 del Codice». Da quell'introduzione in poi «Codice» con la maiuscola, senza
   una parola che rimanda indietro («medesimo», «stesso», «citato», «predetto»), è quel codice
   (atto dedotto), anche se il documento cita altri codici con i loro articoli («l'art. 615-ter
   del codice penale») e anche se uno di loro, dopo il primo «Codice» nudo del documento, è
   nominato prima sulla stessa riga, in un'altra frase («avvisi previsti dal Codice della strada
   [...]. Pertanto, [...] all'art. 13 del Codice»). È un'introduzione solo un codice che il
   controllo conosce come tale e di cui lega il nome al numero (Codice privacy, del consumo,
   dell'amministrazione digitale, della crisi, della strada; non i codici civile, penale e di
   procedura, di cui il controllo non lega il nome al decreto che li approva) e che nessun
   riferimento accanto cita: «artt. 82, 85-87, d.lg. 30 aprile 1992, n. 285, "Nuovo codice
   della strada"» cita il codice, non lo introduce; «Codice Etico (D.Lgs. 231/2001)» non
   introduce il decreto; il d.lgs. 36/2023 («Codice dei contratti pubblici») non è ancora fra i
   codici che il controllo conosce. La regola non vale, e il riferimento resta senza atto,
   quando il documento dà al lettore un altro codice fra cui scegliere in uno di questi modi:
   un secondo codice introdotto prima del riferimento, anche nelle altre forme in cui un atto
   scrive insieme nome e numero («d.lgs. 30 aprile 1992, n. 285, recante «Nuovo codice della
   strada»», «approvato con», «di cui al», il numero tra parentesi sulla riga dopo: bastano per
   un secondo codice, non per introdurre il primo); un codice che il controllo non conosce
   («Codice etico», anche solo nel menu di una pagina web; non quando il nome sta in un passo
   tra virgolette di 20 caratteri o più, «il «Codice etico e di comportamento aziendale»», dove
   il controllo non cerca i nomi dei codici che non conosce, come main); un atto che non è un
   codice chiamato «codice»; un altro codice nominato a parole senza un suo articolo prima del
   primo «Codice» nudo (non una sigla da sola, come «il c.p.», che il controllo non legge come
   un atto), o dopo, nella frase del riferimento e prima di questo, anche subito prima, come se
   il riferimento fosse un suo articolo («Per le infrazioni previste dal Codice della strada,
   l'art. 142 del Codice fissa i limiti di velocità», «dal Codice della strada, artt. 7 e 142
   del Codice»: la frase finisce a capo o a un punto, anche esclamativo o interrogativo, seguito
   da una maiuscola, non al punto e virgola né ai due punti, né a un punto prima di
   un'abbreviazione come «Cfr.» o della maiuscola con cui comincia il riferimento, «Articolo 142
   del Codice»); un codice scritto col solo numero sulla riga del riferimento, prima di questo
   («Per i contratti vale il d.lgs. 206/2005: si veda l'art. 33 del Codice», dove prima della #63
   andava al Codice del consumo). In questi casi il riferimento resta senza atto anche se prima,
   sulla sua riga, è nominato un codice, che prima della #63 gli veniva dato (vedi «Known
   limits»), e con lui gli articoli coordinati («l'art. 7 e l'art. 142 del Codice»), quelli nudi
   che lo seguono sulla riga fino a un altro atto («e anche l'art. 7»), quelli dell'elenco che la
   sua riga apre e lo stesso articolo citato di nuovo («il medesimo art. 142», «art. 142 cit.»).
   Non fermano la regola né un
   codice scritto col solo numero su un'altra riga («VISTO il d.lgs. 7 marzo 2005, n. 82;» fra le
   premesse), né un altro codice nominato dopo il primo «Codice» nudo in un'altra frase o dopo il
   riferimento, né uno citato con un suo articolo, anche nella stessa frase («Si applicano l'art.
   615-ter del codice penale e l'art. 167 del Codice»): lì il
   riferimento va al codice introdotto anche dove il lettore intende l'altro (vedi «Known
   limits»). Un articolo che il codice introdotto non ha mai avuto resta senza atto (vedi sotto,
   gli atti dedotti). Con la minuscola («del codice») vale quanto detto sopra.
5. **Non è scritto niente.** In ordine:
   - l'articolo indicato come già citato («il medesimo art. 6», «ex art. 7 cit.»): è dell'atto,
     o del documento, con cui quel numero è stato citato l'ultima volta;
   - «il successivo art. 14», «il precedente art. 1176» subito dopo un altro articolo: vedi
     «Articoli del documento»;
   - l'atto nominato per ultimo prima dell'articolo sulla stessa riga, o quello dell'articolo
     che lo precede sulla riga;
   - l'atto della riga che apre l'elenco, se quella riga nomina un solo atto e gli articoli
     dell'elenco proseguono quelli citati lì («i diritti degli artt. 15 e seguenti del
     Regolamento. In particolare puoi:» e sotto «- farli correggere (art. 16);»);
   - l'unico atto, fra quelli che il controllo legge, che il documento nomina (un decreto
     ministeriale, un trattato o un contratto collettivo nominati accanto non contano).

   Un riferimento scritto come si citano solo gli atti dell'Unione («art. 6, par. 1»,
   «considerando 47») non va a un atto italiano: va all'unico atto dell'Unione che il
   documento nomina. Il controllo non sceglie, e il messaggio dice perché, quando: il
   documento ha un proprio articolo con quel numero; l'articolo che precede sulla riga è di
   qualcosa che il controllo non conosce («l'art. 8 della Carta dei servizi e l'art. 9»);
   l'atto della riga è uno che il controllo non legge e il documento ne nomina altri che
   legge («... e art. 8 CEDU; si veda anche l'art. 45»). Non sceglie nemmeno, senza altre
   parole nel messaggio, quando l'atto è nominato in fila con altri, o con cose che il
   controllo non conosce («copia dello Statuto dei lavoratori, del CCNL e del Regolamento
   aziendale»: è uno fra tanti), e quando l'articolo è unito a un altro che ha il suo atto
   scritto («ex art. 2043 sulla responsabilità e art. 2050 c.c.»: può essere dell'atto scritto
   al secondo, non di quello nominato prima nella riga). Lo stesso numero di articolo citato
   prima con un atto non basta: su documenti mai visti una regola così sbagliava una volta su
   tre (era l'articolo di un altro atto, o del documento).
6. **Altrimenti nessun atto**: «Atto non indicato», da controllare. Il messaggio dice che
   cosa ha fermato il controllo: il documento ha un articolo con quel numero, oppure nomina
   qualcosa che il controllo non legge e a cui il riferimento può appartenere.

Un atto dedotto (punti 4 e 5) è segnato: nelle schede con «Atto dedotto dal contesto», nella
tabella dei riferimenti a posto con «(atto dedotto dal contesto)»; l'API lo dice con
`act_inferred`. Alcune deduzioni sono più deboli delle altre: l'unico atto del documento,
l'atto della riga che apre l'elenco, e l'atto nominato prima sulla stessa riga per altro, cioè
scritto per un altro articolo («non opera il divieto dell'art. 22 del GDPR, e gli obblighi
seguono il calendario dell'art. 113») o in un'altra frase («Il GDPR chiede trasparenza. Il
preavviso è regolato dall'art. 2118»; anche dopo un punto e virgola). Se la disposizione
nell'atto dedotto così non esiste, l'esito è «Atto non indicato» e non «Non esiste nel testo
vigente»: il documento non ha mai scritto che l'articolo è di quell'atto. Il messaggio dice in
quale atto è stato cercato e che cosa è stato trovato. Così anche il codice introdotto per un
«Codice» nudo (punto 4), ma solo per un articolo che Normattiva non dà in quel codice, né in
vigore né abrogato: dopo «VISTO il Codice in materia di protezione dei dati personali (d.lg. 30
giugno 2003, n. 196)», «L'art. 2059 del Codice prevede il danno non patrimoniale» è «Atto non
indicato», perché il Codice privacy non ha un art. 2059 (può essere del codice civile); lo
stesso per un numero sbagliato, che il codice non ha («art. 300 del Codice»), e il messaggio
dice che il numero può essere sbagliato. Un articolo abrogato del codice introdotto resta «Non
esiste nel testo vigente», da correggere: il Garante cita articoli del Codice privacy abrogati
nel 2018 («art. 13 del Codice»). Resta «Non esiste nel testo vigente» quando l'atto è scritto
accanto all'articolo, anche con un nome che il documento definisce («D.Lgs. 30 giugno 2003, n.
196 (di seguito «Codice»)»), è nominato prima dell'articolo nella sua stessa frase senza essere
di un altro («Il GDPR chiede trasparenza: si veda l'art. 114») o è indicato con il suo tipo
(«art. 114 del Regolamento»).

**Come si riconosce un atto dell'Unione.** «Regolamento (UE) 2016/679», «Regolamento UE
2016/679», «Regolamento U.E. 2016/679», «Reg. UE 2016/679», «Reg.to UE 2016/679», «Regolamento
europeo n. 679/2016», «Regolamento (UE) n. 679 del 2016», «Regolamento (UE) 27 aprile 2016, n.
679», «EU Regulation 2016/679», «Regolamento 2016/679/UE», «Direttiva 2013/34/UE», «Dir.
2006/43/CE», «Reg. 2016/679/UE», «Regolamento (CE) n. 1907/2006»; in inglese anche con chi
ha adottato l'atto e di che tipo è («Commission Implementing Regulation (EU) 2024/2690»,
«Council Regulation (EC) No 1/2003»); i
nomi (GDPR, «G.D.P.R.», RGPD, «Regolamento generale sulla protezione dei dati», «General Data
Protection Regulation», AI Act, «Artificial Intelligence Act», NIS2, DORA, CSRD e gli altri atti
che NormaAI segue). L'anno con due cifre («Reg. UE 679/16») si legge solo per gli atti che
NormaAI segue. Senza l'Unione («Regolamento 2016/679») solo se il numero è quello di un atto
che NormaAI segue o che il documento nomina per esteso: un «Regolamento n. 5/2019» può essere di
chiunque. «UK GDPR» non è il regolamento dell'Unione. Una direttiva o un regolamento scritti in
breve con un numero che non si legge come quello di un atto («Dir. 89/391/CEE», con l'anno in
due cifre) restano, come scritti per esteso («Direttiva 89/391/CEE»), un atto che il controllo
non legge: l'articolo scritto accanto è il loro, non di un atto nominato dopo nella frase («la
Dir. 89/391/CEE, art. 6, e la dir. 2002/21/CE, art. 2»).

**I principi ESRS.** «ESRS» è il regolamento delegato (UE) 2023/2772, il cui allegato I
contiene i principi («ESRS 1», «ESRS 2», «ESRS E1» ...). Il regolamento delegato (UE)
2026/1563 sostituisce quell'allegato: dopo di lui sulla stessa riga «ESRS 1», «ESRS E1» sono
principi del suo allegato e non nominano il 2023/2772. In «Regolamento delegato (UE)
2026/1563: considerando 2, articoli da 1 a 3, allegato I (ESRS 1, punti 2, 11 ...)» gli
articoli sono del 2026/1563. Da soli, o dopo un altro atto («la CSRD e l'ESRS 1»), restano
il 2023/2772.

**I nomi che il documento definisce.** Un nome definito vale da lì in poi. Può stare tra
parentesi dopo l'atto («(di seguito «Regolamento»)», «(nel seguito: Decreto)», anche da solo,
«(TUE)», «(decreto NIS)», e anche dopo le parole del titolo dell'atto: «Regulation (EU)
2024/1689 laying down harmonised rules on artificial intelligence (the "Regulation")»); prima
della parentesi in cui sta l'atto, come sigla o per esteso («il TUE (d.P.R. 380/2001)», «il
Codice dei contratti pubblici (d.lgs. 36/2023)», «the Whistleblowing Decree (Legislative Decree
No. 24/2023)»), e allora vale anche accorciato («del Codice delle assicurazioni» dopo «il
Codice delle assicurazioni private (d.lgs. 209/2005)»); o in una clausola di definizioni
(«"Regulation" means Regulation (EU) 2016/679», «per «Decreto» si intende il d.lgs.
231/2001»). Vale solo un nome che può essere quello di un atto: con una parola come
Regolamento, Decreto, Codice, Legge, Normativa, Act, oppure una sigla («GDPR», «TUF»). Non
sono nomi dell'atto: una parola per altro («(di seguito, il «Modello»)», «(di seguito, il
«Gestore»)»); una sigla che abbrevia le parole scritte prima dell'atto («This Data Processing
Agreement [...] (the "DPA")») o che è già scritta prima sulla riga; la sigla di un ruolo o di
un documento («(the "DPIA")», «(di seguito «DPO»)»); una sigla in una parentesi che nomina
anche una parte («(di seguito «BSP» o «Titolare»)»). Dopo un atto che ne modifica un altro, il
nome tra parentesi è dell'atto modificato; scritto prima della parentesi è dell'atto che sta
nella parentesi. Dopo la legge che converte un decreto-legge decide la prima parola del nome
che dice un decreto («Decreto», «D.L.») o una legge («Legge», «conversione»): «(di seguito
«Decreto Cura Italia»)» è del decreto-legge, «(la «Legge di conversione»)» della legge; un
nome senza nessuna di queste parole («(di seguito «DCI»)», «(di seguito «Normativa
Emergenziale»)») non è di nessuno dei due, e l'articolo scritto con quel nome è di un atto
che il controllo non riconosce. Un nome definito vince sul nome d'uso di un altro atto, e
seguito da un'altra parola è un altro nome («Regolamento interno», «Regolamento DORA»).

**Elenchi di articoli.** Dopo il plurale («artt.», «articoli», «Articles») l'elenco si legge
anche oltre una virgola prima dell'ultima «e» («artt. 5, 26, par. 7, e 50») e oltre ciò che sta
tra parentesi dopo un articolo. Se è il suo titolo, l'elenco continua («artt. 4 (Durata e
rinnovo), 5 (Corrispettivi) e 11 (Foro competente)»). Se è un atto che il controllo conosce,
ogni articolo prende il suo («artt. 2043 (c.c.) e 185 (c.p.)», «artt. 13 (GDPR), 4 (Statuto dei
lavoratori) e 114 (Codice privacy)»), e gli articoli che seguono senza parentesi sono dedotti
dall'articolo prima («artt. 13 (GDPR) e 14»). Se sono maiuscole o numeri che il controllo non
conosce («artt. 5 (CCNL) e 7») può essere un atto: l'elenco finisce lì, e ciò che segue non è
letto.

**A quale riferimento va una citazione.** Al riferimento più vicino sulla stessa riga, entro
300 caratteri prima della citazione o 150 dopo (quello che la segue conta come lontano il
doppio): prima uno della stessa frase, poi gli altri. Viene prima di tutti il riferimento che
le parole danno come fonte: dopo la citazione (««...», come chiede l'art. 5»,
««...» (art. 1229 c.c.)», «"..." as required by Article 5») o prima («l'art. 5 dispone che i
dati sono «...»»). Un riferimento dopo la citazione che le parole danno come uno in più da
vedere, e non come fonte («(v., altresì, artt. 113 e 114 del Codice)», «(cfr. anche art.
5)», «(see also Article 12)»), viene dopo tutti quelli prima della citazione; «v.» o «cfr.»
da soli danno ancora la fonte. Un nome tra virgolette, con la maiuscola e fino a 80
caratteri, non è una citazione: un nome da solo tra parentesi, di otto parole al più e con
la parentesi chiusa subito dopo le virgolette, anche dopo un articolo e dopo «di seguito»,
«nel seguito», «in seguito», «d'ora in poi», «d'ora in avanti», «c.d.», «cosiddetto» (e
«cosiddetta», «cosiddetti», «cosiddette»), «ossia», «cioè», «anche», «congiuntamente»,
«hereinafter», «collectively» o «together», seguiti al più da una virgola o dai due punti e
da un articolo («Regolamento (UE) 2016/679 ("Regolamento generale sulla protezione dei
dati")», «(di seguito, la «Normativa in materia di protezione dei dati»)»), e il nome che
una clausola definisce («"Normativa Applicabile in materia di Protezione dei Dati"
indica»). Non è una citazione neppure il titolo dell'atto, con la maiuscola e di 25 parole
al più, anche oltre gli 80 caratteri, se viene subito dopo un atto che il controllo
riconosce, sulla stessa riga ed entro 12 caratteri, con in mezzo solo, in quest'ordine e
ognuno al più una volta, una virgola o i due punti, «recante» e una parentesi aperta, oltre
agli spazi (quali spazi, lo dice `_QUOTED_TITLE_GAP_RE` in
`src/document_check/extract.py`), se comincia col nome di un tipo di atto (codice, testo
unico, regolamento, direttiva, decreto, legge o statuto, tutti anche in inglese tranne il
testo unico, e anche dopo «Nuovo» o «Nuova») e se il controllo vi legge di nuovo il nome di
quell'atto e nient'altro: nessun altro atto, nessun articolo, considerando o allegato e,
fuori dal nome di quell'atto, nessuna parola che nomina un tipo di atto (quelle di prima,
anche quella con cui il titolo comincia, e «decisione», «decision» e «act», o «Dir.» e
«Reg.» prima di un numero dell'Unione come «89/391/CEE») («d.lgs. 30 aprile 1992, n. 285,
"Nuovo codice della strada"», «n. 285, recante «Nuovo codice della strada»»). Se nessuna di
queste regole vale, resta una citazione, come su main: così dopo parole che il controllo
non legge come un atto («decr. legisl. ... n. 285, "Nuovo codice della strada"»), quando
fra l'atto e il titolo ci sono altre parole o un altro ordine («n. 285, recante il «Nuovo
codice della strada»», «n. 285 (recante «Nuovo codice della strada»)»), dopo altre parole
tra parentesi («(di seguito denominata «Società Controllante del Gruppo»)»), quando il
titolo comincia con la minuscola («n. 285, recante «nuovo codice della strada»») o ha più
di 25 parole, quando le parole non nominano l'atto («l'art. 2 del GDPR, "Regolamento che si
applica al trattamento [...]"»), quando dicono anche altro (il titolo ufficiale del Codice
del consumo, che nomina la legge da cui viene: «d.lgs. 6 settembre 2005, n. 206, «Codice
del consumo, a norma dell'articolo 7 della legge 29 luglio 2003, n. 229»»; lo stesso titolo
con «della legge delega», parole che il controllo non legge come un atto; anche una sola
parola che nomina un tipo di atto senza nominare un atto, come in «Codice della crisi
d'impresa e dell'insolvenza in attuazione della legge delega», o con cui il titolo comincia
fuori dal nome dell'atto, come in «Regolamento (UE) 2020/852, «Regolamento sulla
tassonomia»», che non è il titolo del regolamento e dove il nome per il controllo è
«tassonomia») e quando il controllo non conosce il titolo («D.Lgs. 36/2023, "Codice dei
contratti pubblici"»). Tra parentesi, invece, un titolo che il controllo non conosce, o che
segue parole che non legge come un atto, è un nome per la prima regola quando ne ha le
condizioni («D.Lgs. 36/2023 ("Codice dei contratti pubblici")»). Se un riferimento della
sua riga lo prende, come detto all'inizio, un titolo che resta una citazione è controllato
con lui, e gli atti e gli articoli scritti nel titolo restano parole della citazione. Se
nessuno lo prende, come in una premessa («VISTO il d.lgs. 6 settembre 2005, n. 206, «Codice
del consumo, a norma dell'articolo 7 della legge 29 luglio 2003, n. 229»;»), gli articoli
scritti nel titolo si leggono come riferimenti (qui l'art. 7 della legge 229/2003), come su
main. Letto come nome, invece, un titolo che dice anche altro darebbe al documento i suoi
atti e i suoi articoli anche quando un riferimento della riga lo prende: un riferimento in
più, o un atto che prende gli articoli scritti dopo il titolo («e l'art. 13 dello stesso»)
o li lascia senza atto. Basta una parola sola, anche quando non nomina un atto: su quei
titoli il controllo fa come main, anche quando segnala «Citazione non trovata» perché
l'articolo che prende il titolo non lo contiene.

## Articoli del documento

Un contratto numera i propri articoli e li richiama: non sono articoli della legge che nomina.
Non vengono controllati né messi nel file delle disposizioni (quindi la sorveglianza non li
segue); il report HTML e la riga di comando li elencano come «Articoli del documento, non
controllati». L'API e l'interfaccia per ora non li mostrano: non sono salvati con il controllo.

- **Riferimenti al documento stesso**: l'articolo seguito da «del presente» o «della presente»
  e un nome qualunque («del presente Contratto», «della presente Policy», «della presente»);
  «delle Condizioni Generali (di contratto, di servizio, di vendita, di fornitura, d'uso)»;
  «del contratto» (non «del contratto collettivo», né un altro contratto con il suo nome: «del
  Contratto di Servizi»); «dell'accordo» (non «dell'accordo di», «sul», «quadro», né un accordo
  con il suo nome: «dell'Accordo Stato-Regioni»); «of this Agreement», «of this Policy», «of
  this Code», «of these Terms», «of the Terms and Conditions», «hereof», «herein»,
  «hereunder», «hereto». Solo «del» e «of» dicono di chi è l'articolo: «l'art. 7 nella
  presente fattispecie» e «Article 6 in this respect» dicono altro, e non sono nomi del
  documento le parole per la legge in genere o per un tipo di cosa («della presente
  disciplina», «of this kind»). Un allegato può anche essere allegato «al» documento:
  «Allegato II al presente Contratto», «Annex I to this Agreement». Le parole valgono anche
  dopo il titolo dell'articolo tra parentesi («artt. 4 (Durata) e 11 (Foro) del contratto») e
  anche se dopo è nominato un atto.
- **Il nome che il documento si dà**: dopo «il presente Codice Etico», «art. 5 del Codice
  Etico» è un articolo del documento; dopo «this Data Processing Agreement (the "DPA")»,
  «Article 7 of the DPA». Quando il nome è solo un tipo di atto («il presente Regolamento», «il
  presente Statuto», «this Code») serve una prova in più, perché anche una nota che riporta le
  parole di una legge scrive «il presente decreto»: lo dice il titolo (una delle prime tre
  righe comincia con quella parola, «REGOLAMENTO AZIENDALE», o in inglese finisce con quella,
  «ACCEPTABLE USE REGULATION») o la prima riga («Il presente Regolamento disciplina»); il
  documento lo definisce tra parentesi («Il presente regolamento (di seguito «Regolamento»)»);
  non nomina nessun atto di quel tipo; oppure lo dice più di una volta e ha articoli propri
  (in una nota senza titoli, due capoversi di una legge riportati non bastano). Il titolo da
  solo non basta: il documento deve chiamarsi così almeno una volta. Poi: se il documento ha
  definito la parola per sé, o non nomina nessun atto di quel tipo, «art. 4 del Regolamento» è
  sempre un suo articolo. Se nomina anche un regolamento di legge (il GDPR): con il GDPR
  nominato prima sulla riga, l'articolo è del GDPR, a meno che il documento abbia un articolo
  con quel numero tra i suoi titoli (allora il controllo non sceglie); con il documento
  nominato sulla riga («del presente Regolamento»), è del documento, a meno che il numero sia
  oltre l'ultimo dei suoi titoli (non sceglie); senza niente sulla riga, è del documento se
  tra i suoi titoli c'è un articolo con quel numero o se non ha titoli, e resta senza atto
  («può essere un articolo del documento stesso») negli altri casi. «Del medesimo
  regolamento» è sempre il regolamento nominato per ultimo.
- **Parole prima dell'articolo**: «il presente art. 6», «this Article 6». «Il successivo art.
  5», «il seguente art. 5», «the following Article 4», «the next Article 5», «il precedente
  art. 3», «the previous Article 3» indicano l'articolo dopo o prima di quello appena citato,
  sulla stessa riga o su quella prima. Se i numeri vanno in quel verso ed è vicino, è un
  articolo dello stesso atto: unito a lui («l'art. 18 del d.lgs. 81/2008 e al successivo art.
  26»), o a non più di cinque numeri sulla stessa riga («l'art. 13 del GDPR impone
  l'informativa; il successivo art. 14 [...]»). Più lontano, o sulla riga prima, un documento
  che ha un articolo con quel numero intende il proprio («l'art. 24 dello statuto sociale
  [...] in coerenza con il precedente art. 9»). Se i numeri non vanno in quel verso («l'art.
  1218 del codice civile; resta salvo il successivo art. 11»), è un articolo del documento,
  quando il documento ha articoli propri; altrimenti nessuno può dirlo: «Atto non indicato».
  «I seguenti artt. 15, 16 e 17» e «the following Articles 15 to 22» annunciano un elenco, non
  l'articolo successivo. Un possessivo dice invece che l'articolo è di ciò che è appena stato
  nominato, non del documento: «al suo art. 1», «its Article 5».
- **Numeri con il punto**: «art. 5.3», «Art. 6.1» sono la numerazione di un contratto o di una
  policy, mai di una legge.
- **Titoli degli articoli**: una riga che comincia con un articolo seguito da un titolo («Art.
  5 - Durata», «Articolo 5 (Durata)», «Art. 5. Durata», «Art. 5) Durata», «Art. 5 Durata»,
  «ARTICOLO 5 - OGGETTO», «Article 5 - Term») o dal solo numero, con il titolo sulla riga dopo.
  Conta solo in un documento che ha articoli propri: che si dice contratto, accordo,
  disciplinare, condizioni o termini («il presente Contratto», «these Terms», «hereof»); che
  ha per titolo, nelle prime tre righe, «Condizioni generali», «Terms and Conditions», «Terms
  of Use»; che è uno statuto o un regolamento (vedi sopra); che ha una riga per il suo articolo
  1 («Art. 1 - Oggetto»); o che ha un titolo come solo i titoli sono scritti («Art. 4 Dei
  soci»). Così in un'informativa che elenca «Art. 15 - Diritto di accesso» l'articolo resta
  quello del GDPR. Le «Condizioni Generali» nominate più sotto nel testo («l'utente accetta le
  Condizioni Generali del sito») sono un altro documento. «Section 5. Fees» non è mai stato
  letto come riferimento.
- **Un titolo che nomina un atto**: «Art. 7 - Riservatezza e Codice Privacy» è un titolo del
  documento se il numero continua quello del titolo prima, o porta a quello dopo; «Art. 15 -
  Diritto di accesso (GDPR)» dopo l'articolo 7 del documento è un articolo del GDPR. L'atto
  scritto al numero vince sempre: «Art. 33 GDPR - Notifica», «Articolo 13 del Regolamento (UE)
  2016/679» restano articoli del GDPR.
- **Articoli senza atto**: in un documento con almeno due titoli propri, che non si dice
  informativa, lettera, nota, parere, comunicazione, relazione, verbale o avviso, un articolo
  senza suddivisioni il cui numero è anche quello di un suo titolo è del documento («di cui
  all'art. 2»). Se sulla riga è nominato un atto, se il documento ha già citato quel numero
  con un atto, o se accanto all'articolo c'è una citazione tra virgolette, il controllo non
  sceglie: «Atto non indicato», con la nota che il documento ha un articolo con quel numero.
  Un articolo con paragrafi o commi («art. 5, par. 1») non è mai preso per un articolo del
  documento.
- **Dopo il nome di un altro documento**: «Condizioni generali di vendita (art. 8)» è
  l'articolo di quel documento. Non vale per un articolo con commi o paragrafi («previsto dal
  Modello (art. 6, comma 1, lett. b)» è del decreto), né dove il documento dice che cos'è («il
  presente Accordo sul trattamento dei dati (art. 28)»: l'articolo è della legge in base a cui
  è fatto), né per un numero che il documento non può avere («Risoluzione del Contratto (art.
  1456)»).
- **Allegati**: un allegato con il numero arabo («Allegato 1», «Annex 2») è del documento, a
  meno che l'atto sia scritto accanto («Allegato 1 al d.lgs. ...»): gli atti dell'Unione
  numerano gli allegati con i numeri romani. «Allegato 2 alla Procedura Incidenti» è
  l'allegato di un altro documento. «Allegato C» non è un riferimento.
- **Clausole approvate una per una**: «dichiara di approvare specificamente gli artt. 5, 7 e
  12», «di accettare espressamente», «specifically approves». Le parole di approvazione da
  sole non bastano («accetta espressamente il trattamento dei dati di cui all'art. 9» non
  approva nessuna clausola): la frase deve citare l'art. 1341 o 1342 del codice civile, oppure
  gli articoli devono essere ciò che è approvato («approva specificamente gli artt. 5 e 7», con
  quelli uniti a loro), oppure stare nelle righe dell'elenco che quelle parole aprono. Nella
  frase che cita l'art. 1341 non sono clausole approvate un articolo citato come si cita una
  legge («ai sensi dell'art. 66-bis», «ex art. 33») e quelli che vengono dopo che la frase ha
  cambiato discorso («..., ma resta ferma la nullità di protezione dell'art. 36»). Gli
  articoli elencati sono del documento; quelli con l'atto scritto accanto («la deroga all'art.
  1218 c.c.») e i numeri che nessun articolo del documento raggiunge restano della legge.
- **Un'informativa resta com'era**: un'informativa che nomina il GDPR una volta e poi cita
  «art. 15» continua a dare l'articolo al GDPR, e l'articolo entra nel file delle
  disposizioni.

## Paragrafo e comma citati

Quando il riferimento indica un paragrafo o un comma («art. 33, par. 2», «Article 6(1)», «art.
13, comma 2»), una citazione trovata parola per parola nell'articolo deve stare in quel
paragrafo o comma; altrimenti l'esito è «Citazione in un altro paragrafo» (o «in un altro
comma»), da correggere, con il messaggio «La citazione è nel testo vigente, parola per parola,
ma nel par. 1, non nel par. 2 citato». Per il diritto UE il paragrafo è quello che il
verificatore indica (la riga numerata «1.», «2.» in cui la citazione comincia: un paragrafo
citato come «1-bis» vale come «1»); per il diritto italiano è il comma, tra quelli che
Normattiva dà, che contiene le prime parole del passo trovato. Se il riferimento non indica
paragrafi, o il paragrafo non si capisce (articoli senza paragrafi numerati, commi non
distinguibili), la citazione resta «Citazione verificata».

## Lingua delle citazioni

La lingua del documento si decide sulle sue parole fuori dalle citazioni (le parole citate
contano solo se il resto non ne ha): una policy in inglese che cita la legge in italiano è in
inglese. È la lingua in cui si leggono le disposizioni citate e quella del file delle
disposizioni (`lingua`).

La lingua di ogni citazione si decide a parte, dalle parole brevi che solo una delle due lingue
ha («il», «della», «che», «è»; «the», «of», «shall», «which»); quando non bastano, vale la
lingua del documento. La citazione si cerca prima nei testi ufficiali della sua lingua
(disposizione citata, resto dell'atto, versioni precedenti); se lì non c'è, nemmeno quasi, si
cerca anche nei testi dell'altra lingua, che vengono letti solo in quel caso. Un esito trovato
nella lingua diversa da quella del documento lo dice («La citazione è nel testo vigente in
italiano, parola per parola»); una citazione superata in quella lingua indica la versione che la
contiene, senza il confronto parola per parola tra prima e dopo, che mischierebbe due lingue.
Una citazione che non è in nessuna delle due risulta «Citazione non trovata», «né in italiano
né in inglese»; se il testo dell'altra lingua non c'è su CELLAR, il messaggio lo dice. Le
ricerche nell'altra lingua contano nel limite di ricerche del controllo (sotto). Il diritto
italiano si legge solo in italiano.

## Limiti di dimensione e di tempo

Un documento costruito apposta non deve tenere occupato il server: il controllo gira in un
thread con un tempo massimo di 120 secondi (`document_check_timeout_seconds`), ma un thread
non si può fermare, quindi è il lavoro stesso a dover finire presto.

- **File e testo.** Il file caricato pesa al massimo 10 MB (`document_check_max_bytes`), il
  suo testo ha al massimo 400.000 caratteri (`document_check_max_chars`) e il documento cita
  al massimo 300 disposizioni (`document_check_max_references`). Di un .docx contano tutte le
  parti che il controllo legge, cioè anche note, intestazioni, piè di pagina e caselle di
  testo. Un .docx è un archivio zip:
  prima di leggerlo, viene rifiutato se le sue parti aperte (testo, stili, immagini) superano
  in tutto 20 MB, o se una parte di più di 1 MB è compressa più di 100 volte (un documento
  vero comprime il testo da 5 a 15 volte, una «bomba zip» migliaia di volte). La risposta è
  «Non riesco a leggere il file». Le dimensioni sono quelle che l'archivio dichiara: il
  lettore zip non dà mai più byte di quelli dichiarati e rifiuta una parte che non torna.
- **Lettura dei riferimenti.** Il tempo cresce con la lunghezza del testo, non con il suo
  quadrato. Un testo di 400.000 caratteri fatto per essere lento (migliaia di atti con nomi
  definiti, riferimenti, citazioni e atti modificativi sulla stessa riga, oppure lunghe file
  di spazi dopo un riferimento o dopo le virgolette che aprono una citazione) si legge in un
  tempo da uno a sette secondi (54 testi, misurati il 29 dicembre 2026 su un portatile). Prima di
  questi limiti ne servivano da 40 secondi a più di 19 minuti, e 20 KB fatti di spazi bastavano
  per 55 secondi. Un elenco di oltre 600 caratteri si mostra accorciato. Un nome definito
  («di seguito "Regolamento"») indica l'atto della sua ultima definizione che lo precede.
  `tests/test_document_check_scale.py` lo controlla in CI con un limite di 15 secondi per
  testo.
- **Le parti di un .docx.** Il tempo di lettura cresce con il file, anche con un file fatto
  per essere lento: 80.000 note in circa 2 secondi, 32.000 note ognuna con un campo mai chiuso
  in circa un secondo, 32.000 segni di nota personalizzati di seguito in meno di un secondo,
  8.000 sezioni in un quinto di secondo. Le etichette restano corte: il segno personalizzato di
  una nota si taglia a 10 caratteri, e le sezioni di un'intestazione si nominano a gruppi e al
  massimo cinque («sezioni 2-40», «sezioni 1, 3, 5, 7, 9 e altre 6»).
- **Citazioni.** Una citazione si cerca prima nella disposizione citata, in pochi millesimi
  di secondo. Solo se lì non c'è si cerca nel resto dell'atto e nelle versioni precedenti, e
  ognuna di queste ricerche rilegge l'intero atto (da un decimo a qualche decimo di
  secondo). Un controllo ne fa al massimo 60 (`check.WIDE_SEARCHES`); una citazione oltre
  questo numero risulta «Citazione non trovata» nella disposizione citata, o «Citazione
  diversa dal testo ufficiale» se lì ci sono quasi le stesse parole, con una nota che dice
  che cosa non è stato cercato e consiglia di dividere il documento. La stessa citazione
  ripetuta si cerca una volta sola.
- **Letture in parallelo.** Nel processo dell'API i controlli girano in più thread
  (`document_check_workers`) e condividono la stessa fonte dei testi ufficiali, con una
  serratura per ogni testo: una versione di un atto in una lingua, un articolo di un atto
  italiano. Due controlli che chiedono lo stesso testo aspettano un solo scaricamento e una sola
  analisi; testi di atti diversi si leggono nello stesso momento (prima una sola serratura
  serializzava tutte le letture). Gli elenchi delle versioni passano per una serratura comune,
  perché il client EUR-Lex interroga SPARQL con un solo oggetto che i thread non possono
  condividere (dalla cache, un elenco si legge subito); a Normattiva va una richiesta alla
  volta, come prima.

Misurato il 18/11/2026 senza rete, con i testi ufficiali già in cache (GDPR in italiano): una
nota con 20 citazioni giuste passa da 3,3 a 0,1 secondi; una nota di 4 KB con 50 citazioni
inventate da 26,6 a 12,6 secondi, una di 27 KB con 300 da 88 a 11 secondi; un documento di 317
KB con 290 riferimenti e quasi 3.500 citazioni inventate finisce in 24 secondi. Un testo di
400 KB costruito per essere lento viene rifiutato per i troppi riferimenti in meno di un
secondo, dopo averlo letto.

## Use

With the `.venv` of the [README](../README.md), write `.venv\Scripts\python` on Windows, or
`.venv/bin/python` on Linux and macOS, in the place of `python`.

```bash
python scripts/check_document.py informativa.docx
python scripts/check_document.py policy_ia.pdf --data 2026-03-15
python scripts/check_document.py --ricontrolla informativa.norma-lock.json
```

Formats: `.docx`, `.pdf` (text layer only, no OCR), `.html`, `.txt`, `.md`; the last three in
UTF-8, UTF-16 with its byte order mark or Windows-1252. Of a `.docx` the check reads, in the
order of the document, the body with its tables (tables in cells too), footnotes and
endnotes, headers and footers, text boxes, content controls, the text Word shows of a field,
text inserted with tracked changes. The body is checked alone, as
before. A note or a text box is read where the body calls it, so "del medesimo regolamento"
in a note is the act of the passage that calls it; headers and footers come last. A reference
outside the body says where it is in Word's words ("nota a piè di pagina 2", "intestazione"),
instead of a line number, which Word does not have. Comments, text deleted with tracked
changes, images, charts, embedded objects and equations are not read. The HTML report and the
command line list what was not read ("Non ho letto: 1 commento, 2 immagini"), with the pages of
a PDF that have no text and the characters of a text file that could not be decoded. On the
site the page does not show the place yet, and nothing says what was not read: see «Known
limits».
The report (`*.controllo.html`) is in Italian. Texts are cached in `$NORMAAI_TEXT_CACHE`
when set, otherwise in `~/.cache/normaai/cellar`, or under the system temporary folder when the
home cache cannot be created (`--cache` to change it); Italian articles go in its `normattiva`
folder. The list of EU versions is asked again after a day.

When something is wrong the command says what, in one line, and ends with code 2 before
reading anything on the network: the document or the lock file is not there, the file is not
what its extension says ("non sembra un file .docx valido"), the document is empty or has no
text to read (a scan has to be turned into text first), a PDF asks for a password, the folder
of `--report` or `--lock` does not exist, or the file given to `--ricontrolla` is not a lock
file written by this command, or `--data` is not a date. A lock file with no provisions is
re-checked to "niente da ricontrollare".

When EUR-Lex or Normattiva do not answer, the texts in the cache are used: the outcome says the day of
the text ("testo letto il 20/11/2026") and a line at the top of the report counts these references.
What is not in the cache is "Testo ufficiale non raggiungibile". When no text at all could be read, the
command says to check the connection, or to try again later when the connection works, and writes no lock
file. A lock file that is already there is not
written over when it would lose provisions whose texts could not be read today.

The last lines of the report give the command for the re-check, with the Python that made the report:
its whole path, when `python` would call another one.

From Python (the API and the scheduled re-check use the same objects):

```python
from src.document_check.sources import default_source   # EU (CELLAR) + Italian (Normattiva)
from src.document_check.check import check_text, build_lock, recheck
check = check_text(text, default_source(), document="nota.docx", document_date="2026-03-15")
changes = recheck(build_lock(check), default_source())
```

## Design

| Module | Role |
|---|---|
| `src/document_check/extract.py` | Acts, provisions, quotes in the document text (no network) |
| `src/document_check/docx_text.py` | The text of a `.docx`: the body, then its text boxes, notes, headers and footers, each with its place in Word's words; what is not read |
| `src/document_check/stale_facts.py` | Rules of statements an amendment made untrue; sentences that state them (no network) |
| `src/document_check/official.py` | Versions and articles from CELLAR: `EurLexClient.list_consolidated_celex`, `download_full_text_html`, the corpus chunker; on-disk cache |
| `src/document_check/normattiva.py` | Italian articles from the Normattiva open data API: client, HTML parsing, on-disk cache |
| `src/document_check/sources.py` | `default_source()`: EU and Italian law behind one object; `default_cache_dir()` |
| `src/document_check/check.py` | Statuses, lock file, re-check |
| `src/document_check/report.py` | HTML report, terminal summary |
| `scripts/check_document.py` | Command line |
| `tests/test_document_check.py` | Offline tests with a fake source |
| `tests/test_document_check_stale_facts.py` | Offline tests of the statements, English and Italian, with a fake source of the AI Act before and after the Omnibus |
| `tests/test_document_check_normattiva.py` | Offline tests on Normattiva answers recorded on 2026-11-11 (`tests/fixtures/normattiva/`) |
| `tests/test_document_check_recognition.py` | The ways an act is written that the check reads, and the ones it leaves alone |
| `tests/test_document_check_linking.py` | Whose article is it: the rules of «Di chi è un articolo», each with its examples |
| `tests/test_document_check_corpus.py` | The extractor measured on forty sample documents with the act of every reference labelled (`tests/fixtures/document_check/linking/`, with a README on how they were made) |
| `tests/test_document_check_recitals.py`, `tests/test_document_check_output.py`, `tests/test_document_check_command.py` | Recitals read in the act as adopted; what the report and the command line say, also without a network |
| `tests/test_document_check_points.py`, `tests/test_document_check_parts.py`, `tests/test_document_check_names_and_numbers.py`, `tests/test_document_check_own_words.py` | Points and paragraphs of an article, also written after its act or before the article; a name and a number of two acts; titles, the document's own words, the "non" before a quote |
| `tests/test_document_check_docx_parts.py` | The parts of a `.docx` and where each reference is, what is not read, empty and unreadable files, encodings of text files |

## Known limits

- EUR-Lex consolidated texts are documentation; only the Official Journal is authentic.
- Unusual ways of citing can be missed; an article without an act ("si veda l'art. 22") is
  reported, not guessed, when the document names more than one act and nothing else says
  whose it is (see «Di chi è un articolo»). The rules that deduce an act read the words, not
  the meaning: "il consenso è revocabile (art. 7)" in a notice that names the GDPR and the
  Codice privacy stays without act, though a reader knows it is the GDPR's.
- An article of the document itself is told by its words or by the document's headings. A
  contract without headings that refers to its own clauses with a bare "art. 5", and names
  one act only, still has that article read as the act's.
- Two things the rules of «Di chi è un articolo» get wrong, found on documents nobody had
  opened before (the third series of `tests/fixtures/document_check/linking/`, pinned in
  `tests/test_document_check_corpus.py`) and again by the trial of 29 November 2026. A bare
  article takes the act named earlier on its line, at another article or in another sentence,
  though the document has moved on to another act: "non opera il divieto dell'art. 22 del
  GDPR, e gli obblighi sui sistemi ad alto rischio si applicheranno secondo il calendario
  dell'art. 113" (the AI Act's). When the act taken has no such article the outcome is "Atto
  non indicato" and not an error of the document; when it has one ("under Article 35 of the
  GDPR [...]; the fundamental rights impact assessment of Article 27", the AI Act's), the
  reference is checked in the wrong act, found valid and marked "atto dedotto dal contesto".
  And a citation of law with the number of one of the document's own articles, under one of
  its headings and with no act on the line ("secondo l'art. 7", the workers' statute, in a
  company regulation that has an article 7), is taken for the document's and not checked.
- "Lo Statuto" alone is left without act wherever the document names the workers' statute:
  the words do not tell it from the statute of the company.
- A code introduced with its name and its number on two lines, or in the other ways an act
  writes them ("d.lgs. 30 giugno 2003, n. 196, recante «Codice in materia di protezione dei dati
  personali»"), is not seen as introduced (see «Codice» dopo un'introduzione: those ways count
  only for a second code), and without an introduction the code named last on the line still
  takes a bare «Codice». The HTML reader starts a new line before and after every element: in
  the Garante's web page of its provision of 8 April 2010 on video surveillance, "VISTO il
  Codice in materia di protezione dei dati personali (d.lg. 30 giugno 2003, n. 196)" falls on
  three lines, and "l'informativa di cui all'art. 13 del Codice", after "gli avvisi previsti dal
  Codice della strada" on its line, is checked in the highway code and found valid, as before.
  Saved as plain text, the body of the provision alone gives it to the Codice privacy, and the
  whole page leaves it without act, because the site's menu names a «Codice etico». For the same
  reason a code written by its number alone in a link of a web page stands on a line of its own
  and does not count on the line of a reference, which goes to the introduced code, as on
  `main`; in a text whose lines were merged it counts in the whole paragraph, before the
  reference.
- Without an introduction, a code written by its number with its title in quotes now counts
  among the codes the document calls «codice» in more texts than on `main`: where the check
  reads the title as a name, and `main` took it for a quote of a reference near it on its line,
  so that the title named the code nowhere in the document (which titles are names, and how near
  a quote goes to a reference: «A quale riferimento va una citazione»). After "VISTO il d.lgs.
  196/2003;", the line "L'informativa è quella dell'art. 13 del Codice. Per le infrazioni si
  applica il d.lgs. 30 aprile 1992, n. 285, recante «Nuovo codice della strada»." checks art. 13
  in the highway code ("Riferimento valido"; `main`: an act it does not read), as `main` does
  with the title on a line of its own; with "Si veda l'art. 5 del GDPR." as the first sentence,
  "Si veda l'art. 7 del Codice." on another line goes to the highway code too ("Riferimento
  valido"; `main`: an act it does not read, and the title a quote of art. 5 of the GDPR, not
  found). After "VISTO il Codice in materia di protezione dei dati personali;", without its
  number, the same texts leave the bare «Codice» without act (`main`: the Codice privacy, "Non
  esiste nel testo vigente").
- After a code is introduced, a bare «Codice» is that code also where the reader means another
  code the document has just named in another sentence, names right after, or cites with an
  article of its own: only another code named in words, without an article of its own, in the
  sentence of the reference and before it stops the rule, also right before it, as if the
  reference were its article ("dal Codice della strada, artt. 7 e 142 del Codice"). The sentence
  ends at a new line or at a full stop, question or exclamation mark before a capital, not at a
  semicolon or a colon; a full stop right before an abbreviation, or before the capital the
  reference itself begins with, does not end it either, as for the other rules ("Si applica il
  Codice della strada. Cfr. l'art. 142 del Codice." and "Si applica il Codice della strada.
  Articolo 142 del Codice: limiti di velocità." leave art. 142 without act). On the line of that
  code, where `main` gave the code named last on the line, which was right: after a first «del
  Codice» ("L'art. 13 del Codice regola l'informativa."), "Per le infrazioni si applica il Codice
  della strada. L'art. 142 del Codice fissa i limiti di velocità" gives art. 142 of the Codice
  privacy, in force ("Riferimento valido", with "Atto dedotto dal contesto"), and so does "Per i
  casi dell'art. 82 del Codice della strada, l'art. 142 del Codice resta applicabile.", in one
  sentence, and "Le infrazioni: Codice della strada, art. 7 e art. 142 del Codice.", where the
  highway code has its art. 7 (written "dal Codice della strada, artt. 7 e 142 del Codice", it is
  named right before the reference, and stops the rule); "Ai sensi dell'art. 2050 del codice
  civile il danno va risarcito. L'art. 2059 del Codice prevede il danno non patrimoniale" is
  looked for in the Codice privacy, which has no art. 2059, and left without act ("Atto non
  indicato"). On a later line, where `main` left it without act: "Si veda l'art. 52 del Codice",
  on the line after "L'art. 33 del Codice del consumo (d.lgs. 206/2005) vieta le clausole
  vessatorie", gives art. 52 of the Codice privacy, in force; with the other code named after the
  reference, "L'art. 142 del Codice fissa i limiti di velocità." followed by "Per le infrazioni si
  applica il Codice della strada." gives art. 142 of the Codice privacy; and so does, after a
  first «del Codice», a sentence broken over two lines, "Per le infrazioni previste dal Codice
  della strada" with "l'art. 142 del Codice fissa i limiti di velocità." on the next one. It is
  the other side of the rule: on its line 329 the Garante's provision writes "gli avvisi previsti
  dal Codice della strada [...]. Pertanto, [...] l'informativa di cui all'art. 13 del Codice" and
  means the Codice privacy, and it names the highway code from its line 95 on, after its first
  «del Codice», in sentences of their own: 64 of the 83 entries of its report that the rule gives
  to the Codice privacy are on later lines, and the rule of the sentence changes none of them.
  Stopping also at a code cited with an article of its own changes none of them either, and would
  leave without act "Si applicano l'art. 615-ter del codice penale e l'art. 167 del Codice", where
  the reader means the Codice privacy. A code written by its number alone on another line does not
  stop the rule either, as on `main`, where a bare «Codice» is the one code the document calls so:
  after "Normativa: D.Lgs. 285/1992; Codice privacy (D.Lgs. 196/2003).", "L'art. 142 del Codice
  fissa i limiti di velocità." gives art. 142 of the Codice privacy, here as on `main`. Writing
  «del codice» or «dello stesso codice» for the code just named is read as before.
- Where the rule stands back, a bare «Codice» stays without act also when a code is named before
  it on its line: `main` gave it that code, and was right: after "VISTO il Codice in materia di
  protezione dei dati personali (d.lg. 30 giugno 2003, n. 196);", the line "Ai sensi del Codice
  civile, l'art. 2059 del Codice prevede il danno non patrimoniale." leaves art. 2059 without
  act (on `main` the civil code's), and so does "Per il recesso vale il Codice del consumo:
  l'art. 52 del Codice dà 14 giorni." after the Codice privacy and the consumer code were both
  introduced; after a first «del Codice», so does "Per le infrazioni previste dal Codice della
  strada, l'art. 142 del Codice fissa i limiti di velocità." (the highway code's before #63, the
  Codice privacy's with #63). It is the price of the lines where `main` was wrong: after the same
  "VISTO", "Gli avvisi previsti dal Codice della strada bastano. Gli avvisi assolvono l'obbligo di
  informativa di cui all'art. 13 del Codice." gave art. 13 to the highway code on `main`, and
  leaves it without act now. And where the reader means the introduced code, another code named
  before the reference in its sentence leaves it without act all the same: after a first «del
  Codice», "Il trattamento dei dati raccolti dalle telecamere previste dal Codice della strada è
  soggetto all'art. 13 del Codice." (the highway code's before #63, the Codice privacy's with
  #63). The articles joined to such a reference share its doubt, and so do the bare ones after it
  on its line, up to another act, the items of a list its line opens and the same article cited
  again ("il medesimo art. 142", "art. 142 cit."): after a first «del Codice», "Per le infrazioni
  previste dal Codice della strada, l'art. 7 e l'art. 142 del Codice si applicano." leaves both
  without act, and so does "Per le infrazioni previste dal Codice della strada si applica l'art.
  142 del Codice, e anche l'art. 7." (both the highway code's before #63, both the Codice
  privacy's with #63); after "Per i contratti vale il d.lgs. 206/2005:", "si veda l'art. 33 e
  l'art. 52 del Codice" leaves art. 33 without act too (before #63 both the consumer code's; with
  #63 art. 33 the consumer code's, art. 52 without act). These articles would otherwise take the
  code named last on the line, or the act of an article cited before with their number, and the
  reader may mean the introduced one: "Il trattamento dei dati raccolti dalle telecamere previste
  dal Codice della strada è soggetto all'art. 13 e all'art. 154 del Codice." leaves both without
  act.
- An act written short and now read («dir. 2002/21/CE», «Reg. 2016/679/UE», «d.lg. 9 aprile
  2008, n. 81») is read as the act written in full, also by the rules that give a bare article
  the act written after it in the sentence: in "Si applica l'art. 6, e la dir. 2002/21/CE, art.
  2" art. 6 is checked in directive 2002/21/EC, repealed, as `main` does with "Direttiva
  2002/21/CE". On `main`, with the short form, it had no act.
- The act that a title names is told by the words before it: "che abroga", "repealing", "recante
  abrogazione della", and after a law of a State "recante attuazione della", "di recepimento
  della", "transposing" and the like. The article goes to the act named last, or to none when
  more than one can be meant:
  - after the second of two acts repealed, each with its kind ("che abroga la direttiva
    2006/42/CE e la direttiva 73/361/CEE, art. 10");
  - after a title that names an act for another reason ("disposizioni per l'adeguamento [...]
    alle disposizioni del regolamento (UE) 2016/679") or only amends it ("Regulation (EU)
    2024/2847, amending [...] Directive (EU) 2020/1828, Article 13");
  - in English after "implementing Directive 93/13/EEC", or when the kind comes last
    ("transposing the NIS2 Directive, Article 25");
  - after words that the check does not know: "La NIS2 ha preso il posto della direttiva (UE)
    2016/1148 e all'art. 23 fissa i termini";
  - in the sentence after ("La NIS2 ha sostituito la direttiva (UE) 2016/1148. L'art. 23 fissa i
    termini", "Il D.Lgs. 138/2024 recepisce la direttiva NIS2. L'art. 25 regola le notifiche"),
    because there the article may be of either: "Per le gare già bandite resta l'art. 80". After
    "Il D.Lgs. 36/2023, che ha abrogato il D.Lgs. 50/2016, vale dal 1° luglio 2023." that article
    goes to the new one, and is wrong.
- After an act of the Union of before 1999 the article goes to the act named before it, and that
  can be wrong: "Il D.Lgs. 206/2005 segue la direttiva 93/13/CEE, che all'art. 3 dice quali
  clausole", "Directive 2014/67/EU supports the enforcement of Directive 96/71/EC. Article 3 lists
  the terms", "Il GDPR riprende l'art. 7 della direttiva 95/46/CE e l'art. 8 sui dati sensibili".
  It goes to none in "Directive 1996/71/EC was amended by Directive (EU) 2018/957.
  Article 3 now refers to remuneration".
- An act named alone and followed by an article takes it, also when the brackets after the article
  say whose it is: in "Si applicano GDPR, art. 50 (AI Act) e art. 21 (NIS2)" article 50 is looked
  for in the GDPR. In "Si applicano GDPR, AI Act (art. 50) e NIS2 (art. 21)" each has its own.
- After another article on the same line, an act followed by its short name in brackets does not keep its
  article from the act in the next brackets: in "art. 5 dell'AI Act; Regolamento (UE) 2016/679 (GDPR), art. 33
  (NIS2, art. 23)" article 33 is looked for in NIS2.
- How often: on 29 December 2026 the 852 titles on CELLAR, Italian and English counted apart, of
  the regulations and directives that name Parliament and Council and repeal or replace an act
  were each written in "Visto il [...], in particolare l'articolo 5." or "Having regard to [...],
  and in particular Article 5 thereof.", without the words in brackets at their end. The article
  got the act with that title in 618 (241 before), no act in 54 (104 before) and another act in
  180 (507 before). In 3 it had the right act before and has not now: titles that repeal acts of
  two kinds, or that name an act for another reason. The check does not take the first act of
  such a sentence, because in "Visto il D.Lgs. 196/2003, si applica il GDPR, in particolare
  l'art. 9" the last one is right.
- In a document that quotes the whole title of the GDPR and names Directive 95/46/EC again
  ("Decisions adopted under Article 25(6) of Directive 95/46/EC"), a bare "Article 33" is left
  without act, as in every document that names two, and an article right after that directive
  ("remain in force (Article 45(9))") is looked for in it. Before, the check did not read that
  directive, and gave both to the GDPR. "L'allegato I della direttiva" is left without act too,
  where two directives are named, and so is "L'art. 7 della direttiva elencava le basi": the
  check takes a word that it does not know there for the name of an act.
- A consolidated text written by its title before its number, and not among the names above
  ("l'art. 3 del testo unico della giustizia tributaria, di cui al decreto legislativo 14
  novembre 2024, n. 175"), is named as an act the check does not know.
- An article between two acts with no sign between them goes to the act after it: "DORA Art.
  19(4) Data Act", as the text of a slide can come out, is looked for in the Data Act.
- An article of another contract cited without a name of its own ("l'art. 7 del contratto di
  appalto principale") is listed among the articles of the document.
- The web page shows less than the HTML report: the API does not store the document's own
  articles, and the page does not show the name of something the check does not know (the API
  returns it in `act.name`, with no `id`; a treaty has an `id`, "INT:tfue").
- The site does not say where a reference outside the body of a `.docx` is, nor what was not
  read. The API returns the place in `part`, with `line` 0, and the page writes "Nel
  documento" (the HTML and PDF reports the site downloads do show the place). The list of what
  was not read (comments, deleted text, images, pages of a PDF without text, characters that
  could not be decoded) is not stored with the check, so neither the page nor those reports say
  "Non ho letto": only the command line does.
- Some consolidated versions have no XHTML in CELLAR (the AI Act of 2024-07-12 in Italian):
  the check falls back to the version before, down to the act as adopted.
- Italian law: only the cited articles of state acts on Normattiva are read; regional
  laws, ministerial decrees, circulars and annexes are listed, not checked. A quote of an
  Italian act is looked for in the cited article only. Of a very long article (art. 1 of a
  budget law) the API gives the first 100 commi. Normattiva does not apply rulings of the
  Constitutional Court to the text.
- Statements: only the four rules of `stale_facts.RULES` (the AI Act after the Digital
  Omnibus). A rule said in other words is missed, and a sentence that also names Article 50,
  transparency, GPAI, the Omnibus or the new dates is left alone, even when another part of
  it is outdated: the rules prefer missing a statement to flagging a right one.
- No case law and no guidance of authorities: a ruling cited in the document is not read, and the
  report does not list it.
- An act cited without an article ("il D.Lgs. 231/2001", "Regulation (EU) 2023/2854") is not checked, and
  the report does not list it: a wrong number is not seen there. The same is true of a reference that
  points back without a number of its article: "il comma 4 del medesimo articolo", "la lett. d) dello
  stesso comma", "point (b) of the same paragraph", "Ibidem, par. 11". Written after a reference to a
  letter, "e la lett. d) dello stesso comma" is named as a part that was not checked.
- "art. 4, GDPR", with a comma, in a document that has an article 4 of its own: the reference is left
  without act ("Atto non indicato"). "Allegato III" alone, with no act on the line, is left without act
  too.
- **Do not check a PDF from somebody you do not trust.** A file of 1 KB made on purpose can take about
  620 MB of memory (tried on 28 December 2026 with pypdf 7.2.0). The command has no limit of its own.
- "direttiva quadro sulle acque", without its number, is not read. A letter is lost, and nothing says so, when
  it has no space before it ("art. 6(1)z GDPR", "par. 1z) GDPR"), when it has neither its word nor a bracket
  ("art. 6, par. 1, z, GDPR", "Article 6(1) z GDPR") and right after another one ("Article 6(1)(b)(z) GDPR").
  In "lett. h), ii)" the roman number, without the word "punto", is taken for a letter and is to be checked.
  In "artt. 13, par. 1, 33, par. 9, e 34 del GDPR" the 33 is taken for a paragraph of Article 13.
- Some items of a list are still lost, and nothing says so: after ";", unless they are articles or letters
  with their act right after the list on the same line (the 14 in "art. 28 GDPR, parr. 3; 14", the 140 in
  "GDPR, artt. 13; 140", the letter z) in "lett. a); z) GDPR"); after other words ("artt. 13, 14 e, per i
  trasferimenti, 144 del GDPR"); and in rare forms ("artt. 13, 14 / 140", "primo - nono comma"). So is a
  letter without its word when other words follow it: "GDPR, art. 6, par. 1, z) consenso", "GDPR, art. 6, par.
  1, a), z) si applicano". So is a letter at the start of a line, when "(z) is the basis" comes after a line
  that ends with "Article 6(1)", and a letter or a number that after a comma has the name of the next point
  of the document's list: the "(h)" in "(g) marketing, GDPR, Article 6(1)(f), (h) for marketing", the "9)" in
  "8) avviso, GDPR, art. 33, paragrafi 1, 2, 9) per i titolari".
- On the other side, what is not an item can still be taken for one, and be "Non esiste nel testo vigente":
  a quantity that the check does not know after a plural, a comma or a dash ("GDPR, artt. 28 o 120
  interessati", "GDPR, art. 33, par. 1 - 120 interessati"), a letter of the document's own list when the one
  before it is not in the text ("GDPR, art. 6, par. 1, lett. f), g) codice etico"), when it is an "a-bis)" and
  a comma or a bracket comes after it ("a) avviso, GDPR, art. 33, par. 1, a-bis), ove previsto, registro"),
  when a comma and an article do ("a) avviso, GDPR, art. 33, par. 1, b), art. 34, comunicazione") or a word
  that may be of an article ("a) avviso, GDPR, art. 33, par. 1, b) e primo riscontro"), and the number of its
  next point before a capital letter in the middle of a line ("8. Registro, GDPR, art. 33, par. 1, 9.
  Formazione"), or before a number or a dash ("8. Avviso, GDPR, art. 33, par. 1, 9. 72 ore").
- "Article 113(3), point (a), of the AI Act" is "Non esiste nel testo vigente": Article 113 does not number
  its paragraphs. Article 111(1) of the act writes it in this way. "Art. 113, terzo comma, lett. a)" is fine.
- "Il Garante ricorda che «...»" gives the words of the law, and the check compares them with the law. A
  guideline recalled in this way is "Citazione non trovata". So is the clause of a contract given next to
  an article: "Ai sensi dell'art. 28 del GDPR il contratto dice: «...»".
- Art. 117 of the consolidated banking law (d.lgs. 385/1993): Normattiva writes a comma number as
  "((6))", and the comma is not found. In article 1 of some codes the title of the code is counted as
  a comma.
- Scanned PDFs (no text layer) give no text: the command and the API stop and say so.

Measured on 2026-12-29 on six documents that the code had never seen (three in Italian, three in English;
132 references, 64 of them wrong on purpose), opened only after the corrections of 28 and 29 December: of the
64, 16 are "da correggere", 15 "da controllare", 26 "a posto" and 7 are not read; of the 68 right ones
none is "da correggere", 12 are "da controllare", 39 "a posto", 2 not covered and 15 not read. The code
before those corrections gave 14, 16, 26 and 7 (1 not covered) and, on the right ones, 3 "da correggere",
12 "da controllare", 35 "a posto", 3 not covered and 15 not read. The 26 are a provision that exists and is not
the right one (17), a date or an amount in the words of the document (6), a rule that has moved to another
article (1), and two references written "comma 5 dello stesso art. 1-bis" and "comma 2 dello stesso art. 2-octies",
whose comma was not read. That was
corrected after the measure: one of the two is now "da correggere", and the numbers above are those of
the first reading. Of the 26 errors of the kinds that the check looks for (a provision that does not exist,
4; one repealed or deleted, 8; a quote with other words, 11; one from an old text, 3) 15 are "da
correggere", 8 "da controllare", 2 "a posto" and 1 is not read. Those not read are acts cited without an article and references that point back without a
number. The author of the documents and of their key was an AI agent that had not read the code; no lawyer
has reviewed them.

Measured on 2026-12-29 on ten documents written for the test (six in Italian, four in English; 215
references, 102 of them wrong on purpose): 84 of the 102 are "da correggere", 6 "da controllare" and
12 "a posto"; of the 113 right ones none is "da correggere", 4 are "da controllare" and 109 "a posto".
The code before the corrections of 28 and 29 December gave 69, 5 and 25 (3 not covered) and, on the
right ones, 2 "da correggere", 4 "da controllare" and 105 "a posto" (2 not covered). The code was corrected with
these errors in view, so the second measure is not blind. The 12 are a date or a threshold out of date,
or an article that exists and is not the right one. The documents and their key were written by AI
agents; no lawyer has reviewed them.

Measured on 2026-10-28 on a sample AI policy (12 provisions cited, 3 planted errors: an
outdated quote of AI Act art. 4, a paragraph that does not exist, an invented quote): all
three found, 7 provisions confirmed, 2 Italian references listed; 21 s on the first run,
7 s with the cache.

Measured on 2026-11-11 (live, empty cache): the sample note of 2026-03-15 with seven EU
provisions and two Italian ones (art. 24 d.lgs. 138/2024, art. 13 l. 132/2025, both found in
force) took 79 s, 64 s with the cache (almost all of it reading the EU texts); a note of six
Italian references with four planted errors (a number changed in a quote, an article that does
not exist, a repealed article, a quote of a wording replaced after the note's date) and a
provision amended after that date: all found, 13 s on the first run, 4 s with the cache.

Measured on 2026-11-29 on the forty sample documents of
`tests/fixtures/document_check/linking/` (1,115 references, each labelled with what it belongs
to; the README there says how they were made, and that no lawyer has reviewed the labels): 993
read as labelled, 119 on which the extractor does not decide, 1 citation of law left unchecked
and 2 given to the wrong act. `main` on the same documents: 612, 412, 2 and 89. The 993 are 537
citations of law given to their act, 306 articles of the document itself, 132 references to
something the check does not read, 10 that not even a reader can settle (left without act) and
8 that are not read as references at all (annexes with a letter, an article of a foreign
code). The 119 are 114 references left without act and 5 articles of another document taken
for the document's own. Of the 619 citations of law alone: 537 right, 79 left without act, 1
unchecked, 2 wrong. The documents came in three series, each written without seeing the
rules. The rules were written on the first and corrected on what the second showed: on its
first reading the second series had 14 references given to the wrong act and 5 left unchecked
out of 469 (`main`: 59 wrong). The third was read once before anybody opened it: 3 wrong and 1
left unchecked out of 237 (`main`: 14 and 1). Of those three, "lo Statuto" alone is now left
without act; the other two and the one left unchecked are in «Known limits». The whole check,
with EUR-Lex and Normattiva, on the same day: 576 provisions found in force, 156 to check (126
references without act, 30 Italian articles with a ruling of the Constitutional Court in the
notes), 148 outside what the check reads, none to correct; 312 articles of the documents
themselves listed and not checked.
