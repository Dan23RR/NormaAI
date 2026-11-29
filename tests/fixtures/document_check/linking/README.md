# Sample documents: whose article is it

Forty documents written for the tests (contracts, a lease, terms, bylaws,
minutes, letters, data processing and joint controller agreements, privacy and
cookie notices, AI and whistleblowing policies in Italian and in English, legal
opinions, internal notes, a tender specification), each with a JSON file that
says, for every reference to an article, a recital or an annex, whose it is.

They are fiction: companies, people and facts are made up (the names are the
usual ones of law textbooks: Alfa, Beta, Tizio, Caia), and the e-mail addresses
are on `esempio.example`. Any likeness to a real company is by chance. Public
authorities and courts are named as they are (the Garante, Consob, the Bank of
Italy, the Court of Milan): what the documents say of them is made up too.

## The labels

```json
{"n": 5, "line": 12, "written": "art. 4 del Listino", "articles": ["4"],
 "belongs_to": "other", "how": "written", "note": "..."}
```

- `line`: the line of the `.txt` file (from 1); `written`: the words of that
  line that hold the reference and, when it is there, the act next to it;
- `belongs_to`: the key of an act the check reads (`32016R0679`, `IT:cc`,
  `IT:dlgs:2003:196`), `own` (an article or an annex of the document itself),
  `other` (an act or a document the check does not read: a collective
  agreement, a company regulation, another contract, a treaty) or `unclear`
  (not even a careful reader can tell);
- `how`: `written` when the words next to the reference say it, `context` when
  it is understood from the rest of the document.

The documents and their labels were written with an AI assistant (Claude), in
separate sessions that saw neither the extractor nor its rules: four sessions
for the first two series, a fifth for the third. Two of the first four sets
were then labelled again, without the answers, in another session: the two
readings differed on one reference out of 426. No lawyer has reviewed the
labels.

## Three series

- Documents 01 to 18 are the ones the linking rules of 29 November 2026 were
  written on.
- Documents 21 to 38 were written after those rules, in sessions that had seen
  neither the rules nor the first series, to measure them. On that first
  reading the extractor gave 14 of their 469 references to the wrong act and
  left 5 citations of law unchecked (`main` gave 59 to the wrong act). What
  those documents showed was then corrected: a rule that gave a bare article
  the act its number had been cited with before was wrong one time in three,
  and was removed.
- Documents 41 to 48 were written after those corrections, again without the
  rules or the other documents, and were measured once before anybody opened
  them: 3 of their 237 references went to the wrong act and 1 citation of law
  was left unchecked (`main`: 14 and 1). One of the three is now left without
  act ("lo Statuto" alone, in the papers of a company, may be its own or the
  workers' statute named some lines above: the words do not tell). The other
  two and the one left unchecked are in the lists of the test, as what the
  rules cannot settle: an article after another on its line that belongs to
  another act, and an article of law with the number of one of the document's
  own.

## The law they cite

Every article of law in these documents comes from a list read on Normattiva
and on EUR-Lex on 29 November 2026, and the documents were then run through
`scripts/check_document.py` on the same day: no cited article, paragraph or
comma was missing from the text in force. Letters and numbers inside a
paragraph ("lett. u)", "n. 1") are below what the check reads and were not
checked one by one. Articles of what the check does not read (collective
agreements, regional laws, ministerial decrees, foreign laws) are part of the
fiction.

`tests/test_document_check_corpus.py` measures the extractor on them.
