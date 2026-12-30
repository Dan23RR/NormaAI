# NormaAI

**An open-source prototype that checks the legal references in a document against the text in force, for EU law and Italian law.**

[![CI](https://github.com/Dan23RR/NormaAI/actions/workflows/ci.yml/badge.svg)](https://github.com/Dan23RR/NormaAI/actions)
[Versione italiana](README.it.md) | [normaai.org](https://normaai.org)

You give it a document. It finds the articles that the document cites, opens the text in force on
EUR-Lex (EU law) or Normattiva (Italian law), and tells you what to correct. The check follows
fixed rules. It does not use a language model.

| In the document | What NormaAI reports |
|---|---|
| "The obligations for high-risk AI systems listed in Annex III of the AI Act apply from 2 August 2026." | Out of date. Regulation (EU) 2026/1744 changed Article 113 of the AI Act: the date is now 2 December 2027. |
| A breach is notified "not later than 48 hours after having become aware of it" (Article 33(1) of the GDPR). | The quote is different. The text in force says 72 hours. |
| "See also Article 100 of the GDPR." | This article does not exist. |

These are the real results of 28 December 2026 on [examples/note_en.txt](examples/note_en.txt).
The report is in Italian; this table gives it in English.

![Part of the report on the example: the quote with 48 hours, and the official text with 72](docs/img/report-example.png)

**Who made it.** Daniel Culotta, Inverigo, Italy. I work on NormaAI alone, and I write the code
with an AI assistant, Claude Code.

Contact: info@normaai.org, read at least once a month.

**Status on 28 December 2026.** This is a prototype, not a company and not a service. No server is
running and accounts are suspended. You can run the check on your own computer (below), or look at
the [demo with sample data](https://normaai.org/demo).

## Try it on your computer

You need Git, Python 3.11, 3.12 or 3.13, and an internet connection. No account, no database, no API
key. The installation takes about a minute and 60 MB. (With Python 3.14 it stops: the version of
`lxml` that the project uses has no package ready for it.)

On Windows, in PowerShell:

```powershell
git clone https://github.com/Dan23RR/NormaAI.git
cd NormaAI
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-check.txt
.venv\Scripts\python scripts\check_document.py examples\note_en.txt
```

On Linux and macOS:

```bash
git clone https://github.com/Dan23RR/NormaAI.git
cd NormaAI
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-check.txt
.venv/bin/python scripts/check_document.py examples/note_en.txt
```

What it printed on 28 December 2026:

```
Controllo di note_en.txt (28/12/2026): 3 disposizioni citate, 1 affermazione su norme cambiate.
3 da correggere, 0 da controllare, 1 a posto, 0 fuori copertura.
- riga 1, AI Act, art. 113, terzo comma, lettera c), punto i): Affermazione superata («2 August 2026»)
- riga 2, GDPR, art. 33, par. 1: Citazione diversa dal testo ufficiale
- riga 3, GDPR, art. 100: Non esiste nel testo vigente
Report: examples/note_en.controllo.html
Disposizioni citate: examples/note_en.norma-lock.json
```

The first line counts the provisions cited. The second one gives the outcome: to correct, to check
by hand, fine, not covered. The HTML report lists every reference, with a link to the official text
when there is one, and next to a wrong quote it shows the official words. The lock file (`.norma-lock.json`) keeps the
provisions that the document cites. With it you can ask later what has changed (on Linux and macOS,
write `.venv/bin/python` and `/`):

```powershell
.venv\Scripts\python scripts\check_document.py --ricontrolla examples\note_en.norma-lock.json
```

And with `--data` the check says what changed after the date of the document:

```powershell
.venv\Scripts\python scripts\check_document.py policy.docx --data 2026-03-15
```

It reads `.docx`, `.pdf` (only PDFs with text, not scans), `.html`, `.txt` and `.md` files. All the
outcomes, the ways of citing that it recognises and the measures are in
[docs/DOCUMENT_CHECK.md](docs/DOCUMENT_CHECK.md).

## Where the texts come from

EU acts come from CELLAR, the database behind EUR-Lex: any act that the document cites by its
number, in the latest consolidated version that CELLAR gives as text, with the earlier versions to
recognise an old quote. Italian state laws come from the
[open data of Normattiva](https://dati.normattiva.it/), article by article, as in force on a given
day. Neither is the authentic text: that is the Official Journal of the European Union for EU law,
and the Gazzetta Ufficiale for Italian law. Normattiva data have a CC BY 4.0 licence, and the report
says so.

## How a quote is compared

The rule is in `src/agents/citation_verifier.py`: plain functions, no network, no language model.

1. Upper and lower case, spaces, and the shape of quotation marks and dashes do not count.
2. The quote must be in the official text, word for word. If the quote leaves out some words and
   says so (`[...]`), every piece must be there, in the same order.
3. A quote of fewer than 20 characters or 4 words is too common to prove anything. If it has a
   number or a negation ("48 hours"), the report lists it among the passages that it did not judge.
4. These differences are accepted: punctuation, accents, a word split at the end of a line, and one
   missing or extra letter inside a word of six letters or more ("notifca" for "notifica").
5. A different number, a different short word or a different letter is never accepted. "48 hours" is
   not "72 hours", and "probabile" is not "improbabile". The report shows the words that differ.

A quote can be literal and still mislead, because of what comes before it. When a "not" ("non") stands
just before the quote in the law and not in your document, the report says it. It says it also when your
document puts a "not" before an obligation of the law (`Il titolare non «notifica la violazione
all'autorità di controllo»`).

Not everything between quotation marks is a quote of the law. The check tries to recognise the title of
a document, the words of an authority and your own words. When it does, and the words are not in the
official text, it lists them apart with the reason, and it does not call them mistakes. When it does not
recognise them, it says that the quote was not found, and you have to look.

## How well it works

Two measures of 29 December 2026. AI agents wrote the documents and the answers, and no lawyer has
reviewed them.

**Documents that the code had never seen.** Six documents, three in Italian and three in English, with
132 references, 64 of them wrong on purpose:

| | To correct | To check by hand | Fine | Not checked |
|---|---|---|---|---|
| 64 wrong references | 16 | 15 | 26 | 7 |
| 68 right references | 0 | 12 | 39 | 17 |

It accused no right reference, and it found one error in four. Only 26 of the 64 errors are of the kinds
that it looks for: a provision that does not exist or is repealed, a quote with other words or from an
old text. Of these it found 15, asked you to look at 8 and missed 3. The other 38 are mostly provisions
that exist but are not the right ones, and wrong dates or amounts. The check does not read what your
sentence says, and it called 24 of these fine. One defect that the test showed was corrected afterwards.
The table keeps the first result.

**Documents used to correct the code.** Ten documents, six in Italian and four in English, with 215
references, 102 of them wrong on purpose. The code was corrected with these errors in view: before, it
found 69 of them and called 25 fine. So this table shows the kinds of error that it was made to find,
and not what to expect on your document:

| | To correct | To check by hand | Fine |
|---|---|---|---|
| 102 wrong references | 84 | 6 | 12 |
| 113 right references | 0 | 4 | 109 |

## Limits and known gaps

- **"Fine" (a posto) has a narrow meaning.** The article exists, and the words between quotation marks
  are its words. The dates, the amounts and the thresholds in your own sentence are not checked,
  except for four rules of the AI Act that Regulation (EU) 2026/1744 changed. It does not say
  whether the article is the right one for your case.
- **Not read:** regional laws, ministerial decrees, the EU Treaties and the annexes of Italian acts:
  the report lists them as not covered. Court rulings and guidelines of authorities are not read, and
  the report does not list them. The same is true of an act cited without an article ("Regulation (EU)
  2023/2854"), so a wrong number is not seen there.
- **Repealed acts of the Union.** The check asks CELLAR whether an act is still in force, and an
  article of Directive 95/46/EC is reported as a mistake, with the act that repealed it. This happens
  also when your document says that the directive is repealed. When CELLAR does not answer, or its data
  are not clear, an article of a repealed act can come out as fine: the report says next to it that it
  does not know.
- **The report is only in Italian**, also for a document in English.
- **References written in an unusual way** can be missed. The report shows what it read, and next to
  the outcome it names a part that it did not look for ("nono paragrafo", "second sentence").
- **CSRD checker on the website.** In the revenue field, in millions of euros, "4.993 milioni" is read
  the Italian way, as 4,993 million, without asking whether 4.993 million was meant.
- The other limits are in [docs/DOCUMENT_CHECK.md](docs/DOCUMENT_CHECK.md), "Known limits".

This is not legal advice.

## What is in the folders

- `scripts/check_document.py` is the command above. Most of its code is in `src/document_check/`, and
  `examples/` has the two notes to try it on.
- `frontend/`: the website [normaai.org](https://normaai.org), with two short questionnaires (does the
  CSRD apply to us? does Article 50 of the AI Act apply to us?), a guide to the CSRD in PDF and a demo
  with sample data. Next.js and React.
- A web application that answers questions on 18 acts of the Union and checks the quotes of every
  answer, with accounts and an API: the rest of `src/` (the check uses some parts of it too),
  `prompts/`, `alembic/` and `infra/`. It needs a server, and no server runs today:
  [docs/SERVER.md](docs/SERVER.md) says how it is made, how to run it and what does not work. The
  measures of the answers are in [docs/MODELS.md](docs/MODELS.md).
- `docs/`: [ARCHITECTURE.md](docs/ARCHITECTURE.md) explains how the code is made, and
  [CONTRIBUTING.md](docs/CONTRIBUTING.md) how to work on it.
- [SECURITY.md](SECURITY.md) says how to report a security problem.

## Tests

```
poetry install
poetry run pytest tests/test_document_check.py tests/test_citation_verifier.py -q
cd frontend
npm ci
npx vitest run
```

`poetry install` installs the whole project, about 2 GB, and needs Python 3.11 or 3.12. The tests of the database and of the search
need the services of `docker-compose.yml`. On every pull request to `main` the
[CI](.github/workflows/ci.yml) runs the whole suite, the type checks, the frontend build and the
security scans.

## Licence

MIT, see [LICENSE](LICENSE).
