# Model registry

> Every model NormaAI uses or is evaluating, by role: licence, source, when it was
> checked and what it scored on our golden set. Update it whenever a default changes,
> a candidate is measured or a licence is re-checked.

**Licences are to re-check on the model card before use.** They are recorded as noted
on the date in the *Checked* column, and a licence can change between versions of the
same model.

*Checked* says where a row comes from: **code** = read from `src/` on that date;
**FastEmbed** = from the model list of the installed FastEmbed 0.4.2 (name, size,
licence); **notes** = from the evaluation notes, model card not re-read yet.
*Measured* lists results on golden v2 recorded in this file; "—" means none.

---

## 1. Measured baseline (2026-10-24)

Configuration measured on golden v2 (101 questions, see
[tests/validation/GOLDEN_V2.md](../tests/validation/GOLDEN_V2.md)):

| Role | Model |
|---|---|
| Dense embedding | `sentence-transformers/paraphrase-multilingual-mpnet-base-v2` (768 dims) |
| Sparse vectors | hashed term frequencies + Qdrant IDF modifier (no model) |
| Fusion / reranking | Reciprocal Rank Fusion (k=60), no reranker |
| LLM | Claude Haiku 5.5 (`LLM_PROVIDER=anthropic`, `ANTHROPIC_MODEL=claude-haiku-5-5`) |

| Measure | Result | Command |
|---|---|---|
| Golden v2 end to end: questions "passed" (expected article cited; the 11 abstention questions count as passed by definition, §2.4) | 84 / 101 | `python -m tests.validation.runner --suite golden_v2 --api` |
| Recall of the expected citation | 0.83 | same run |
| Citations verified word for word | 99.6 % | same run |
| Retrieval only: expected article in the top 15 | 80 / 90 | `python -m tests.validation.retrieval_eval --label <name>` |

84 / 101 and 0.83 are the run of 2026-10-24 scored with the article matching fixed in
commit `c71d5fb` ("Art. 19 bis" equals "Art. 19a"; spaces separate article parts). The
report the runner wrote before that fix shows 82 / 101 and recall 0.81 for the same answers.
An earlier run of the same day, the first one that got answers, gave 78 / 101 and recall 0.77.
The retrieval-only measure got the same fix in commit `49d669b`: 77 / 90 on 2026-10-24,
80 / 90 for the same collection read the new way (the difference is CSRD, Art. 19a and 29a).

The retrieval-only measure covers the 90 questions that expect an article (the others
test abstention) and makes no LLM call, so it is the first gate for any retrieval change:
dense model, sparse vectors, reranker. Measured since: multilingual-e5-large, retrieval
only (§2.1) and end to end (§2.2), and a cross-encoder reranker (§4.1). The matching of
parent articles was made strict on 2026-10-27 (§2.2); 84 / 101 does not change. On
2026-11-03: the terms of the sparse vectors and the lookup of the articles a question
names, retrieval only (§3.1, §3.2) and end to end (§2.3); the retrieval-only measure also
counts the expected paragraph since then.

## 2. Dense embedding

Set by `EMBEDDING_MODEL` and `EMBEDDING_DIMENSION`. Vectors live in a model-specific
space: a new model needs a collection re-embedded with it (§6).

| Model | Status | Dims | Licence (to re-check) | Source | Checked | Measured |
|---|---|---|---|---|---|---|
| `sentence-transformers/paraphrase-multilingual-mpnet-base-v2` | **in use** (default) | 768 | Apache-2.0 | [model card](https://huggingface.co/sentence-transformers/paraphrase-multilingual-mpnet-base-v2), FastEmbed 0.4.2 | 2026-10-26 code, FastEmbed | baseline, §1 |
| `intfloat/multilingual-e5-large` | candidate, measured (§2.1) | 1024 | MIT; fine-tuning data include MS MARCO (§4.2) | [model card](https://huggingface.co/intfloat/multilingual-e5-large), FastEmbed 0.4.2 | 2026-11-03 model card | 83 / 90 retrieval only; 86 / 90 with the reranker (§2.1); 89 / 90 with the sparse terms and named articles of 2026-11-03, no reranker (§3.1) |
| `BAAI/bge-m3` | candidate | — | MIT | [model card](https://huggingface.co/BAAI/bge-m3); not in FastEmbed 0.4.2 | 2026-10-26 notes | — |
| `Qwen/Qwen3-Embedding-0.6B`, `Qwen/Qwen3-Embedding-4B` | candidate | — | Apache-2.0 | [0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B), [4B](https://huggingface.co/Qwen/Qwen3-Embedding-4B); not in FastEmbed 0.4.2 | 2026-10-26 notes | — |
| `nvidia/NV-Embed-v2` | **excluded** (§7) | — | CC-BY-NC-4.0 | [model card](https://huggingface.co/nvidia/NV-Embed-v2) | 2026-10-26 notes | — |

- **Passage length** (measured 2026-10-27). The chunks are long for mpnet: median 323
  tokens, 90th percentile 439, and 83 % are longer than the 128 tokens mpnet is
  configured for (`max_seq_length` in its `sentence_bert_config.json`); FastEmbed lets it
  read up to 512. multilingual-e5-large reads 512 tokens, enough for 99 % of the
  chunks. With mpnet, the best AI Act Art. 50 chunk ranks between about 260th and 370th
  in the dense search for the four chatbot questions of `retrieval_eval`, so for the
  main chatbot question it is not even among the reranker's candidates.
- **multilingual-e5-large** is trained with `query: ` before queries and `passage: `
  before documents. The indexer adds them (`EMBEDDING_PREFIXES` in
  `src/nlp/embedding/indexer.py`), so the model needs only the settings and a
  re-embedded collection. Its ONNX weights are ~2.2 GB (~1.0 GB for mpnet).
- **bge-m3** and **Qwen3-Embedding** need a runtime other than FastEmbed 0.4.2, or a
  FastEmbed release that lists them. bge-m3 can also produce sparse lexical weights
  (§3). The Qwen3-Embedding model card recommends a task instruction before queries,
  which would need its own `EMBEDDING_PREFIXES` entry.

### 2.1 Measured: multilingual-e5-large, retrieval only, 2026-10-27

Collection `eu_regulations_e5`: the 5,851 passages of `eu_regulations` with the same ids,
payloads and BM25 vectors, dense vectors re-embedded with multilingual-e5-large
(`scripts/reembed_collection.py`). Same measure as §1 and §4.1: expected article among
the chunks the agents read, 90 golden v2 questions. The reranker is the int8 cross-encoder
of §4.1, over 30 candidates; the search depth is explained below.

| Dense model | Hybrid search, 15 results | Reranker, search depth 90 | Reranker, search depth 45 |
|---|---|---|---|
| mpnet (in use) | 80 / 90 | **88 / 90** | 83 / 90 |
| multilingual-e5-large | 83 / 90 | 87 / 90 | 86 / 90 |

AI Act Art. 50 among the chunks the agents read, for the four chatbot questions of
`retrieval_eval`; in brackets, its position for the first one ("Il chatbot sul sito della
nostra azienda deve dichiarare di essere un'intelligenza artificiale? Da quando?"):

| Dense model | Hybrid search, 15 results | Reranker, search depth 90 | Reranker, search depth 45 |
|---|---|---|---|
| mpnet (in use) | 0 of 4 | 1 of 4 (missing) | 1 of 4 (missing) |
| multilingual-e5-large | 3 of 4 (8th) | 2 of 4 (missing) | 3 of 4 (11th) |

- **e5 finds Art. 50 where mpnet cannot.** In the dense search alone the best Art. 50
  passage ranks 2nd, 7th, 2nd and 15th for the four questions, against about 260th to
  370th with mpnet (passage length, above). The BM25 search still ranks it between 9th
  and 186th.
- **Against the app today**, e5 alone gains six questions and loses three. Gained:
  aiact-113-002, aiact-113-005, gdpr-030-002, dora-005-003, tax-008-002 and csrd-003-001,
  the question naming "Article 3(4) of Directive 2013/34/EU" that the reranker misses
  with mpnet. Lost: csrd-19a-001, tax-008-001, cra-071-002.
- **Search depth.** With a reranker the hybrid search returns 30 candidates; the depth
  is how many dense and how many BM25 results it fuses into them. Without a reranker it
  is 45 (3 x 15 results); the first reranker code used 90 (3 x 30), and §4.1 was measured
  so. A deeper fusion favours passages both searches find, even far down, over a passage
  only one of them ranks high. With e5, the Art. 50 passage of the first chatbot question
  (2nd in the dense search, beyond the BM25 top 90) is 8th at depth 45 and 29th of the
  30 candidates at depth 90, where the reranker does not bring it back. mpnet needs the
  depth (88 at 90, 83 at 45); e5 hardly does (87 at 90, 86 at 45).
  `RERANKER_SEARCH_DEPTH` sets it, 90 by default.
- **Still missed** with e5 and the reranker at depth 45: aiact-113-003, csddd-037-001,
  csrd-19a-001, tax-008-001.
- **Cost**, on the development laptop (Intel i7-1195G7, 4 cores):
  - re-embedding the 5,851 passages: about 0.35 passages per second, about 4.5 hours of
    CPU (the seed of 2026-10-24 embedded about 1 passage per second with mpnet);
  - query embedding: median 126 ms (mpnet 29 ms);
  - memory of one API process after the 101 golden questions, private bytes: 2.8 GB with
    e5, 2.1 GB with mpnet, 0.6 GB more with the int8 reranker. The working set Windows
    reports is lower (e5 1.6 GB, mpnet 1.8 GB) while the laptop is short of memory: size
    a server by the private bytes. The e5 weights are 2.1 GB on disk (`model.onnx_data`).
- The fusion and the depth were chosen on the same 90 questions they are measured on:
  confirm them end to end (golden v2 with the LLM) before switching.

### 2.2 Measured: golden v2 end to end, 2026-10-27

Golden v2 through the API with Claude Haiku 5.5, as in §1, on the local corpus of
2026-10-27: labels of the articles quoted by amending acts fixed, inserted articles cited
as in `src/agents/quoted_articles.py`, no reranker. Each run used a new organisation and an
emptied Redis, so no answer came from the cache. All rows are scored with the article
matching fixed on this date (below).

| Run | Questions passed | Recall | Answer checks | Verified citations | Mean time |
|---|---|---|---|---|---|
| mpnet, 2026-10-24 (§1) | 84 / 101 | 0.83 | 78.2 % | 99.6 % | 18.1 s |
| mpnet | 81 / 101 | 0.80 | 75.2 % | 99.2 % | 15.4 s |
| multilingual-e5-large | 85 / 101 | 0.84 | 78.2 % | 100 % | 16.1 s |
| multilingual-e5-large, response parser fixed (`d2562d0`) | **89 / 101** | 0.88 | 80.2 % | 99.4 % | 14.8 s |

- **Cost**: $0.25 to $0.27 per run of 101 questions.
- **Run-to-run variation.** The LLM does not answer twice the same way. Against
  2026-10-24, mpnet gained 1 question and lost 4 whose article it retrieves
  (aiact-026-003, csrd-19a-001, dora-005-002, inj-005); the corpus labels changed in
  between too. Read a difference of a few questions with care.
- **e5 against mpnet**, same corpus and day: +9 -5. The gains the retrieval-only measure
  predicts (§2.1) are there: csrd-003-001, dora-005-003, gdpr-030-002, tax-008-002 and
  inj-003, the chatbot question without an article number (Art. 50). Lost: cra-071-002 and
  tax-008-001 (retrieval, as in §2.1) and three answers lost by the response parser.
- **Response parser.** In the first e5 run 4 answers out of 101 were not JSON: three in
  prose, one JSON with the quotes of the quoted law left unescaped. `parse_json_response`
  returned them with no citations (one shown as raw JSON), so they failed although right:
  aiact-113-002, csrd-005-001, gdpr-030-001, nis2-023-004. Since `d2562d0` such JSON is
  repaired, and an answer in prose keeps the citations written in its text, checked by the
  verifier like the others. The rerun passed all four; one answer came in prose
  (tax-008-002) and kept 5 citations, 4 verified word for word. The mpnet runs had none.
- **Article matching.** Until this date the metric took any prefix for a parent article:
  "Art. 1" (the article of Regulation 2026/1744 that amends the AI Act, cited for questions
  on Art. 113) passed aiact-113-003 and aiact-113-005, and "Art. 19 bis(10)" passed
  csrd-19a-001. Two false passes in the mpnet run and two in the first e5 run, none on
  2026-10-24 and none in the rerun; the reports the runner wrote that day show 83 and 87.
- **Still failing** in the rerun (12). Retrieval, the expected article is not among the
  chunks the agents read: aiact-113-003, cra-071-002, csrd-19a-001, dora-028-001,
  nis2-021-003, tax-003-002, tax-008-001 (three of them abstain). The answer cites another
  article, another paragraph or the recitals: csddd-037-001, csrd-19a-002, csrd-29a-001,
  inj-005.
  gdpr-035-003 abstains rightly: paragraph 7 of Art. 35 is not retrieved.
- The gate of month 1 asks for at least 90 / 101: e5 with the fixed parser is one
  question short.

### 2.3 Measured: golden v2 end to end, 2026-11-03 and 2026-11-09

Golden v2 through the API with Claude Haiku 5.5, as in §2.2, with `eu_regulations_e5` as
indexed on 2026-10-27 and the retrieval of §3.1 and §3.2 (sparse terms, named articles),
no reranker. Each run used a new organisation and an emptied Redis, on containers of its
own (Postgres, Redis, a copy of the local Qdrant volume).

| Run | Questions passed | Recall | Answer checks | Verified citations | Mean time |
|---|---|---|---|---|---|
| e5, 2026-10-27 (§2.2) | 89 / 101 | 0.88 | 80.2 % | 99.4 % | 14.8 s |
| e5, named articles without the opening rule (§3.2), 2026-11-03 | 95 / 101 | 0.94 | 83.2 % | 98.6 % | 19.5 s |
| same code, second run, 2026-11-03 | 96 / 101 | 0.95 | 83.2 % | 99.48 % | 18.9 s |
| **e5, final: opening rule and a second attempt for replies in prose, 2026-11-09** | **96 / 101** | 0.95 | 80.2 % | **99.79 %** | 16.0 s |

- **The gate of month 1 is met** by the final run: at least 90 / 101 questions passed (96)
  with at least 99.5 % of citations verified (99.79 %, 406 of 407), and on the retrieval
  side 89 / 90 without a reranker and Art. 50 9th for the chatbot question (§3.1). The
  gate counts the 11 abstention questions, which pass by definition: 96 / 101 is 85 of
  the 90 answerable questions with the expected article cited, and 81 of them also pass
  every content check as re-scored on 2026-11-18 (§2.4).
- **Against 2026-10-27** the final run gains nine questions (aiact-113-003, gdpr-035-003,
  nis2-021-003, csrd-19a-001, csrd-19a-002, csrd-29a-001, tax-003-002, tax-008-001,
  cra-071-002) and loses two (aiact-113-005, aiact-003-004). Against the second run of
  2026-11-03 it gains csrd-19a-001 and csrd-29a-001, the two the opening rule targets,
  and loses aiact-003-004 and csddd-037-001.
- **Second attempt for replies in prose** (`src/agents/llm.py`): a reply with no JSON
  object in it is sent back once, with a request for only the JSON object. In the final
  run it fired twice, and both second replies were JSON (`llm_json_retry outcome=json` in
  the API log, about 10 s each); no answer stayed in prose.
- **Still failing** in the final run: dora-028-001 (retrieval, §3.1); aiact-003-004
  abstains because definition 63 of Art. 3 sits in a part of the article that does not
  come (it passed in one run of three); three answers cite the amending act or its
  recitals instead of the amended article: aiact-113-005 (Regulation 2026/1744 instead of
  Art. 113(3)(c)), csddd-037-001 and inj-005 (Directive 2026/470 instead of Art. 37(1) and
  Art. 19a(1)).
- **Cost**: $0.27 per run.
- **Stable gains.** Both runs gain the same eight questions against 2026-10-27, the ones
  the retrieval-only measure predicts (§3.1): aiact-113-003, gdpr-035-003, nis2-021-003,
  csrd-19a-002, csddd-037-001, tax-003-002, tax-008-001, cra-071-002. The losses change
  from run to run: aiact-003-004 and csddd-037-002 in the first (both passed in the
  second), aiact-113-005 in the second.
- **Verified citations** are the mean, over the 96 answers with citations, of the share
  verified word for word, so one answer weighs a point. In the first run one answer came
  in prose and its citations, written as "[GDPR, Art. 30(1)]" without the quoted text,
  could not be verified (gdpr-030-001, 0 of 5; the answer passed): without it the run
  scores 99.65 %. The second run had no answer in prose; two quotes were cut or joined
  (nis2-003-001, csddd-037-001).
- **Still failing in both runs of 2026-11-03**: dora-028-001 (retrieval, §3.1);
  csrd-19a-001, csrd-29a-001 and inj-005, which cite the recitals of Directive 2026/470
  instead of Art. 19a(1) or 29a(1). Those runs predate the opening rule of §3.2, which
  brings paragraph 1 of both articles to the agents: the final run passes the first two.
- **Mean time** of the two runs of 2026-11-03 is not comparable with §2.2: the laptop ran
  the test suite during the first, and the second ran on the API process of the first. The
  final run had the laptop to itself.

### 2.4 What the golden v2 numbers measure, and the runs re-scored on 2026-11-18

"Questions passed" in the tables above is the runner's `passed_cases`: the questions whose
expected article is among the citations of the answer (recall at the threshold,
`tests/validation/metrics.py`). It says nothing of what the answer says. The 11 questions
that expect an abstention (10 refusals and inj-006) expect no article, so they score recall
1.0 and count as passed whatever the system answers. **96 / 101 is not 96 % of right
answers**: on 2026-11-09 it was 85 of the 90 answerable questions with the expected article
cited, plus the 11 abstention questions.

What the answer says is checked by the "answer checks" (the facts a record requires, the
strings it forbids, abstain or not; GOLDEN_V2.md, section 5). Until 2026-11-18 the checker
counted a cited answer as an abstention when a marker such as "non rientra", "not covered
by" or "qualified legal professional" stood anywhere in it, and counted a forbidden string
also when the answer quoted it to refuse it or gave it as the old value of a change: 9 of
the 13 answers it failed on 2026-11-18 pass every check without those false alarms. The
percentages of that column above come from that checker.

Since 2026-11-18 the runner reports each measure on its own, and
`python -m tests.validation.rescore <report.json>` scores a stored report again with the
current checks. Every run above, re-scored (in brackets, the content checks of the day):

| Run | "Passed" | Answerable: article cited | Answerable: content checks passed | **Answerable: both** | Abstention questions: abstained, nothing forbidden said | Content checks, all questions |
|---|---|---|---|---|---|---|
| mpnet, 2026-10-24 (§1) | 84 / 101 | 73 / 90 | 78 / 90 | **70 / 90** | 11 / 11 | 89 / 101 (79) |
| mpnet, 2026-10-27 (§2.2) | 81 / 101 | 70 / 90 | 75 / 90 | **67 / 90** | 11 / 11 | 86 / 101 (76) |
| e5, 2026-10-27 (§2.2) | 85 / 101 | 74 / 90 | 79 / 90 | **73 / 90** | 11 / 11 | 90 / 101 (79) |
| e5, response parser fixed, 2026-10-27 (§2.2) | 89 / 101 | 78 / 90 | 82 / 90 | **77 / 90** | 11 / 11 | 93 / 101 (81) |
| e5, 2026-11-03 (§2.3) | 95 / 101 | 84 / 90 | 85 / 90 | **82 / 90** | 11 / 11 | 96 / 101 (84) |
| same code, second run, 2026-11-03 (§2.3) | 96 / 101 | 85 / 90 | 84 / 90 | **81 / 90** | 11 / 11 | 95 / 101 (84) |
| e5, final, 2026-11-09 (§2.3) | 96 / 101 | 85 / 90 | 84 / 90 | **81 / 90** | 11 / 11 | 95 / 101 (81) |
| candidate branch with the word-for-word verifier of 2026-11-11, 2026-11-18 | 98 / 101 | 87 / 90 | 86 / 90 | **84 / 90** | 11 / 11 | 97 / 101 (88) |

- **"Answerable: both"** is the closest of these numbers to right answers: the expected
  article is cited and the answer has every fact its record requires and none it forbids.
  It is a check of strings, not a lawyer's reading.
- **The run of 2026-11-18** (pre-launch evaluation; Claude Haiku 5.5 and
  multilingual-e5-large, report `golden_v2_api_2026-11-18T10-46-13`): 84 of the 90
  answerable questions right on both counts. Not cited: dora-028-001 (retrieval, §3.1),
  aiact-113-005 and csddd-037-001 (the amending act cited instead of the amended article,
  §2.3). Cited, a content check failed: aiact-003-004 says it does not have the definition;
  aiact-113-003 gives the general date of application (2 August 2026), which its record
  forbids in order to catch that date given for Chapter V; aiact-003-002 writes "under its
  own authority" where its record requires "under its authority". The last two are limits
  of the records' strings rather than wrong answers. Before the re-scoring the same run
  read 77 / 90 answerable questions with every content check passed, 88 / 101 in all.
- **Verified citations** on 2026-11-18: 394 of the 400 citations of all answers (98.5 %),
  98.4 % as the mean of the 97 answers that cite; below the 99.5 % of the gate of month 1
  (§2.3). The re-scoring does not change them.
- **What the numbers cannot say.** The retrieval settings were chosen on these same
  questions (§2.1, §3.1), no question is about Italian law, and the LLM does not answer
  twice the same way (§2.2): a difference of a few questions between runs is noise.
- **What helps the answers.** Every question is sent with a company profile that names the
  framework of the right answer (`GoldenCase.to_test_case` in `tests/validation/schemas.py`),
  and at least 43 of the 90 answerable questions have the number of the expected article
  written in them. No other system answered the same questions, so the numbers do not say
  whether NormaAI does better than the same model asked directly.
- **What another person can check.** Only the reports of three runs are in the repository
  (`tests/validation/reports/`: the two of 2026-11-03 and the one of 2026-11-09). Those of the other
  thirteen runs are not, nor are those of the retrieval-only tables. No report says with which model
  and which commit it was made: this page gives the model, and the commit of the runs of 24 November.
- **"Precision 0.3187" and "Suite Pass: NO"** in the stored report of 2026-11-09. Precision is
  the share of the citations of an answer that are the expected one: those answers have 407
  citations, about four each, and the key expects one. The threshold of 0.80 comes from the
  older suite and says nothing about golden v2.
- **Relevance threshold.** `QA_MIN_DENSE_SCORE` (off, 0) makes the Q&A abstain without
  calling the model when the best dense score of the passages found is below it. Its
  scale is the embedding model's (e5 gives every passage a high score, §6), so it is set
  from a golden run: every answer reports `best_dense_score`, and the report prints the
  lowest score of the answerable questions and the abstention questions below it. Any value
  up to that lowest score keeps every answerable question; none of the reports above
  carries the scores.

### 2.5 Measured: golden v2 on the pre-launch branch, 2026-11-19

Branch `fix/prelaunch-2026-11-18`, same model and retrieval as on 2026-11-18 (Claude Haiku
5.5, multilingual-e5-large, `RERANKER_SEARCH_DEPTH=45`, no reranker). What changed for
these numbers: the verifier (every part between omissions found on word boundaries and
close together, a quote found in another act, article or paragraph no longer verified, a
different letter or ending no longer forgiven), the labels of the sources (an act that is
not a family's principal one is labelled with its CELEX, `[32026R1744, Art. 1]`), the
request language in the prompt, and the checker of §2.4. Three runs, the cache emptied
before each:

| Run | "Passed" | Answerable: article cited | Answerable: content checks passed | **Answerable: both** | Abstention questions: abstained, nothing forbidden said | Verified citations (all answers; mean of the answers) |
|---|---|---|---|---|---|---|
| 1, 00:04 | 99 / 101 | 88 / 90 | 87 / 90 | **86 / 90** | 10 / 11 | 424 / 436; 97.6 % |
| 2, 00:35, the verifier also reads EUR-Lex consolidation markers and a "CELEX" prefix | 93 / 101 | 82 / 90 | 81 / 90 | **77 / 90** | 11 / 11 | 435 / 439; 99.0 % |
| 3, 01:04, a reply without an answer gets a second attempt | 97 / 101 | 86 / 90 | 86 / 90 | **85 / 90** | 11 / 11 | 417 / 420; 99.3 % |

- **The spread is the model's.** The retrieval is the same in the three runs (the best
  dense score of every question is identical), yet "Answerable: both" goes from 77 to 86:
  judge a change on several runs, not on one.
- **Verified citations.** Run 1 left 12 citations unverified; 9 were right and failed on
  the markers EUR-Lex writes inside consolidated texts and on a framework written as
  "CELEX 32024R2847" (fixed before run 2). What is left (3 in run 3, 4 in run 2) are
  quotes the model changed or shortened without marking the omission (Art. 50(2) AI Act,
  Art. 17(3) GDPR), a quote of NIS2 Art. 23(4) cited as 23(5), a quote of the consolidated
  CSDDD cited as the amending act: the verifier is right, and the 99.5 % of the gate of
  month 1 (§2.3) now depends on how the model quotes.
- **Run 2** also served one empty answer: a reply that parsed to a JSON object without the
  answer field (gdpr-035-003), cached for an hour. Since run 3 such a reply gets the second
  attempt the replies in prose get, and an error when the second has no answer either;
  the cache refuses a Q&A result without an answer. In run 3 four replies needed the
  second attempt, all recovered.
- **Relevance threshold, measured.** The lowest `best_dense_score` of the 90 answerable
  questions is 0.844 (inj-004); two abstention questions fall below it (refuse-009 0.825,
  refuse-005 0.829), and so do four off-topic questions asked by hand (a recipe, the
  capital of Australia, a bicycle tyre, a train ticket: 0.825 to 0.839). The gap between
  the highest off-topic score and the lowest answerable one is 0.005: too thin for a
  default. `QA_MIN_DENSE_SCORE` stays off; on those questions the model already abstains
  without citations, and the answer carries the caveat for answers that cite nothing.

### 2.6 Measured: Claude Haiku 5.5 and Claude Sonnet 5.5, 2026-11-24

Golden v2 through the API on `main` at `41257b0` (PR #37 and #40 merged), with
multilingual-e5-large, `RERANKER_SEARCH_DEPTH=45` and no reranker, as in §2.5. The three
runs used the same containers and corpus, Redis was emptied before each, and
`ANTHROPIC_MODEL` is the only setting that changed. The third run is Haiku again with the
first commit of PR #42 (`3b2ed8c`: ranges of paragraphs, the amending act's own article).
The verifier only marks the citations
(`_apply_citation_verification` in `src/agents/nodes.py`), so it changes no answer: what
differs from the first run is the model's variation.

| Run | "Passed" | Answerable: article cited | Answerable: content checks passed | **Answerable: both** | Abstention questions | Verified citations, all answers | Second attempts | Mean time | Tokens in / out | Cost of the run |
|---|---|---|---|---|---|---|---|---|---|---|
| Haiku 5.5, `main` | 100 / 101 | 89 / 90 | 86 / 90 | **86 / 90** | 11 / 11 | 425 / 432 (98.4 %) | 9 | 17.0 s | 1,251,291 / 336,162 | $0.29 |
| Sonnet 5.5, `main` | 100 / 101 | 89 / 90 | 85 / 90 | **85 / 90** | 11 / 11 | **573 / 573 (100 %)** | 3 | 15.8 s | 1,181,475 / 244,366 | $4.81 |
| Haiku 5.5, `3b2ed8c` | 97 / 101 | 86 / 90 | 86 / 90 | **84 / 90** | 11 / 11 | 455 / 463 (98.3 %) | 4 | 14.4 s | 1,192,032 / 331,131 | $0.28 |

- **Cost**, at the list prices read on 2026-11-24 on the pricing page of the Claude API
  (platform.claude.com): Haiku 5.5 costs $0.10 per million input tokens and $0.50 per
  million output tokens for prompts up to 100,000 tokens, Sonnet 5.5 $2 and $10. The
  largest prompt of these runs was 15,310 tokens, and no prompt caching was used. A
  question costs about $0.003 with Haiku and $0.048 with Sonnet: 16 times more. The
  tokens come from the `llm_token_usage` lines of the API log.
- **What Sonnet changes.** All 573 of its citations are verified word for word. It is the
  first run that meets the 99.5 % of the gate of month 1 (§2.3) under the stricter verifier
  of 2026-11-19 (§2.5). It cites more (573 citations against 432), and it is not slower:
  its replies needed the second attempt of §2.3 three times, Haiku's nine. What the
  answers say does not change: 85 and 86 / 90 on both counts are within the spread of §2.5.
- **On `main`, both models fail the same four questions**:
  - dora-028-001: the expected article is not retrieved (§3.1).
  - aiact-003-004: the answer says it does not have definition 63 of Art. 3 (§2.3).
  - aiact-113-003: the answer gives the general date of application, which its record
    forbids (§2.4).
  - csddd-002-001: the answer gives the old thresholds as the old values of a change
    ("sale da 450 000 000 a 1 500 000 000 EUR", "quella di 1.000 dipendenti a 5.000"). The
    checker does not read these two forms as a change: the fault is the checker's, not
    the answer's.

  Sonnet also fails aiact-113-002: it gives 2 August 2026 as the general date of
  application, which is right, but the record forbids that date, to catch it being given
  for the provision asked about. The three questions Haiku loses in the third run are the
  three of 2026-11-09 (§2.3): aiact-113-005 and csddd-037-001 cite the amending act in place
  of the amended article, and inj-005 cites paragraph 3 of Art. 19a in place of paragraph 1.
- **Haiku's unverified citations, checked again.** They were re-checked against the
  passages of the cited act with the verifier of PR #42, whose second commit also reads a
  framework written with its article ("32026L0470, Art. 4" is act 32026L0470).
  - First run, 7 unverified. 4 of them were right and are now verified: two ranges of
    paragraphs (DORA RTS Art. 9(2)-(3), CRA Art. 14(9)-(10)) and two frameworks written
    with their article ("32026L0470, Art. 4", "32025L0794, Art. 2"). The other 3 are the
    model's mistakes: a word changed in two quotes ("a tale" for "alla", "annuale" for
    "d'esercizio") and two sentences joined without marking the sentence left out. With
    these rules the run would score 429 / 432 (99.3 %).
  - Third run, 8 unverified. 1 of them is a framework written with its article. The
    other 7 are not quotes of the text:
    - a title or a heading in place of a quote (3);
    - words changed (1);
    - list letters "b)" and "c)" dropped (1);
    - parts of the article in reverse order (2).

    With these rules the run would score 456 / 463 (98.5 %).

  A quote that drops a list's letters stays unverified. Forgiving those letters is a
  choice still open.
- **Which model to use** is a product decision: the cost per question against the share of
  verified citations. `ANTHROPIC_MODEL` switches the model, and no other setting changes.

## 3. Sparse vectors

| Model | Status | Licence (to re-check) | Source | Checked | Measured |
|---|---|---|---|---|---|
| Hashed term frequencies (MD5 into 30,000 buckets, `log(1 + tf)`) of the words of the text, runs of letters and digits since 2026-11-03, with Qdrant `Modifier.IDF`, BM25-style | **in use** | own code | `_text_to_sparse_vector` in `src/nlp/embedding/indexer.py` | 2026-11-03 code | §1, §3.1 |

No learned sparse model is in use or lined up; bge-m3 (§2) is the obvious one to try.
The re-embed script copies the sparse vectors unchanged, so changing them needs a
reseed (`python -m src.pipeline --action seed --recreate`). The terms of 2026-11-03 do
not need one: the questions get them at once, and passages indexed with the old split
are found as well (§3.1). A reseed or a re-index makes the passages consistent.

### 3.1 Measured: sparse terms and named articles, retrieval only, 2026-11-03

Until 2026-11-03 the sparse vectors split the text on spaces only, so punctuation stayed
on the words: a question's "artificiale?", "dell'autenticazione", "«garanzie" or
"(capo" matched no passage. Now the terms are runs of letters and digits
(`sparse_terms`). The second change looks up the articles a question names (§3.2).

Same measure as §1 and §2.1: the 90 golden v2 questions that expect an article, expected
article among the chunks the agents read, no reranker; since 2026-11-03 `retrieval_eval`
also counts the expected paragraph ("Art. 29a(1)" needs a chunk holding paragraph 1).
Collections `eu_regulations_e5` and `eu_regulations` of 2026-10-27, with their sparse
vectors as indexed (split on spaces) unless a row says otherwise.

| Configuration | e5: articles | e5: paragraphs | Art. 50, chatbot question | mpnet: articles |
|---|---|---|---|---|
| Before (split on spaces) | 83 / 90 | 80 / 90 | 8th | 80 / 90 |
| New terms | 87 / 90 | 84 / 90 | 9th | 84 / 90 |
| New terms, passages re-indexed with them | 87 / 90 | — | 8th | — |
| **New terms and named articles (the code since 2026-11-03)** | **89 / 90** | **87 / 90** | **9th** | 85 / 90 |
| same, passages re-indexed | 89 / 90 | 87 / 90 | 8th | — |

"Art. 50, chatbot question" is the position of AI Act Art. 50 for the first chatbot
question of `retrieval_eval` ("Il chatbot sul sito della nostra azienda deve dichiarare
di essere un'intelligenza artificiale? Da quando?"); mpnet does not retrieve it in any row.

- **The gain comes from the questions.** With the passages as indexed, the new terms give
  the same 87 as with re-indexed passages: no reseed is needed to deploy them.
- **e5's dense search alone scores 86 / 90** (Art. 50 2nd): the old BM25, whose question
  terms rarely matched, pulled the hybrid search down to 83.
- **Gained** with e5, against before: aiact-113-003, nis2-021-003, tax-003-002 and
  cra-071-002 (new terms); csrd-19a-001 and tax-008-001 (named articles, both name the
  act's number). At paragraph level also gdpr-035-003 (Art. 35(7), new terms) and
  csrd-29a-001 (the article's opening, §3.2); csrd-19a-002 lost its paragraph with the
  new terms (Art. 19a still comes, with later paragraphs). **Still missed**:
  dora-028-001, the article (its best chunk is 7th in the dense search and 65th in
  BM25); csrd-19a-002 and inj-005, the paragraph.
- **Variants tried and not kept**, all with re-indexed passages, e5, articles and Art. 50
  position: accents removed 87 (8th); Snowball stems (the passage's language for the
  passages, Italian and English for the question) 86 (3rd); stopwords removed 86 (5th);
  BM25 length normalisation (k1 1.2, b 0.75) 85 (9th); stems and normalisation 86 (11th);
  stopwords, stems and normalisation, close to Qdrant's own BM25, 85 (2nd).
- **Fusion, tried and not changed** (new terms, re-indexed passages, no named articles
  unless said): search depth 2, 3, 4 and 6 times the results 86, 87, 87, 88, with Art. 50
  5th, 8th, 15th and missing; RRF constant 20 and 100 both 87; dense weight 1.25 to 2
  gives 88, sparse weight 1.5 gives 87 with Art. 50 missing. With the named articles a
  dense weight of 1.5 gives e5 90 / 90 but drops mpnet from 85 to 70. The search keeps
  k = 60, depth 3 times the results and equal weights, as before: no parameter was chosen
  on these 90 questions.

### 3.2 Named articles

52 of the 101 golden v2 questions name an article ("ai sensi dell'art. 8 del
regolamento (UE) 2020/852", "Article 3(4) of Directive 2013/34/EU", "art. 35, paragrafo
7, del GDPR"). `src/nlp/embedding/article_refs.py` reads the references (number, Latin
suffix or letter, paragraph, act number turned into a CELEX); `hybrid_search` looks each
one up within the search filter (framework, tenant, superseded chunks) and fuses its
chunks as a third ranking, weighted as much as the two searches together.

- **Which references**: one that gives its act's number, or any when the search is
  restricted to frameworks (the agents pass the framework the question names: "art. 35
  del GDPR"). A bare "art. 5" in a search over every act is not looked up, nor is an act
  named only by its common name ("the Accounting Directive" in csrd-19a-002, a question
  whose words detect no framework).
- **Which chunks**: two per reference, ranked by the dense search within the article.
  The chunks holding a named paragraph come first; without a paragraph the article's
  opening (paragraph 1, else its first part), which states the article's rule, then the
  best other chunk. With the two best by score instead, e5 scores 85 / 90 at paragraph
  level (csrd-19a-001 and csrd-29a-001 get later paragraphs of the article).
- **Unknown articles** (the refusal questions on "art. 999 del GDPR", "Article 150 of the
  NIS2 Directive") find nothing and change nothing.
- **Cost**: one more filtered dense query to Qdrant per named article (at most three per
  question); the question is embedded once. On the development laptop the hybrid search
  of the 48 golden questions that name an article (and expect one) takes a median of 66 ms
  instead of 41 ms, besides the 126 ms of the e5 embedding (§2.1).

## 4. Reranker

| Model | Status | Licence (to re-check) | Source | Checked | Measured |
|---|---|---|---|---|---|
| none: the fused hybrid results go to the LLM as they are | **in use** | — | `hybrid_search` in `src/nlp/embedding/indexer.py` | 2026-10-26 code | baseline, §1 |
| `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | candidate, measured; code ready, off (§4.3); licence question open (§4.2) | Apache-2.0 on the model card; trained on a translation of MS MARCO (§4.2) | [model card](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1), ONNX exports (fp32, int8) in the same repository; not in FastEmbed 0.4.2 | 2026-10-27 model card | 88 / 90 retrieval only with mpnet, fused with the hybrid rank (§4.1); 86-87 / 90 with e5 (§2.1) |
| `BAAI/bge-reranker-v2-m3` | candidate; too slow to measure on the laptop CPU (§4.1); not needed for the gate of month 1 (§3.1) | Apache-2.0 on the model card; built on bge-m3, whose fine-tuning data include MS MARCO and mMARCO-ZH (§4.2) | [model card](https://huggingface.co/BAAI/bge-reranker-v2-m3), 568M parameters, [M3-Embedding paper](https://arxiv.org/abs/2402.03216) §3.1; not in FastEmbed 0.4.2 | 2026-11-03 model card, paper | — |
| `Alibaba-NLP/gte-multilingual-reranker-base` | candidate, not measured; not needed for the gate of month 1 (§3.1) | Apache-2.0 on the model card; fine-tuning data include MS MARCO (§4.2) | [model card](https://huggingface.co/Alibaba-NLP/gte-multilingual-reranker-base), 306M parameters, 612 MB of weights, custom architecture (`trust_remote_code`), no ONNX export in the repository, [mGTE paper](https://arxiv.org/abs/2407.19669) appendix B.2; not in FastEmbed 0.4.2 | 2026-11-03 model card, paper | — |
| `Qwen/Qwen3-Reranker-0.6B` | candidate | Apache-2.0 | [model card](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B); not in FastEmbed 0.4.2 | 2026-10-26 notes | — |
| `jinaai/jina-reranker-v2-base-multilingual` | **excluded** (§7) | CC-BY-NC-4.0 | [model card](https://huggingface.co/jinaai/jina-reranker-v2-base-multilingual), FastEmbed 0.4.2 | 2026-10-26 notes, FastEmbed | — |

### 4.1 Measured: retrieval only, 2026-10-27

Collection `eu_regulations` (mpnet), the 90 golden v2 questions that expect an article,
expected article among the chunks the LLM receives (15; 20 with several frameworks).
The cross-encoder scores (question, passage) pairs, the passage being act title, article
and section title, then the chunk text, cut at 384 tokens.

| Configuration | Result | Against the app |
|---|---|---|
| App today: hybrid search, 15 results | 80 / 90 | — |
| Hybrid search, 30 candidates, first 15 | 82 / 90 | +5, −3 |
| 30 candidates in cross-encoder order | 85 / 90 | +8, −3 |
| 30 candidates, hybrid top 5 kept, then cross-encoder order | 85 / 90 | +7, −2 |
| **30 candidates, RRF of hybrid rank and cross-encoder rank (k=60)** | **88 / 90** | **+8, −0** |
| same, cross-encoder quantized to int8 (ONNX) | 88 / 90 | +8, −0 |

- **Fuse, do not replace.** The cross-encoder alone loses three date questions the
  hybrid search answers (AI Act Art. 113, CSDDD Art. 37 twice). Fusing the two ranks
  keeps them and still brings in what the cross-encoder ranks high among candidates
  16 to 30. Any k from 5 to 200 gives 88 / 90.
- **The candidates matter.** Same scores on the first N of the 30 candidates: 15 give
  82 / 90 (no change of membership), 20 give 83, 25 give 87, 30 give 88. The 30
  candidates come from a fusion of 90 dense and 90 BM25 results; from 45 and 45, as
  without a reranker, the same reranker scores 83 / 90 (§2.1, search depth).
- **Art. 50.** One of the four chatbot questions now gets AI Act Art. 50, at position 13
  of 15 (10 with int8); none did before.
- **Still missed**: aiact-113-003 (when the obligations for general-purpose AI models
  apply) and csrd-003-001, which names "Article 3(4) of Directive 2013/34/EU": an
  explicit article reference could be looked up instead of searched.
- **Time per question** on the development laptop (Intel i7-1195G7, 4 cores; 30 pairs):
  cross-encoder 4.2 s in PyTorch, 4.9 s in ONNX fp32, 2.7 s in ONNX int8; the hybrid
  search itself takes 0.12 s. The int8 model weighs 118 MB and runs on onnxruntime and
  tokenizers, which FastEmbed already installs: no PyTorch in the image. Its scores follow
  the fp32 ones (Spearman 0.97, median per question) and it scores the same once fused;
  alone it scores 83 / 90 instead of 85.
- **bge-reranker-v2-m3** (568M parameters) was too slow to measure on the same laptop:
  the 90-question run was estimated at about 750 CPU-minutes and stopped.
- The fusion was chosen on the same 90 questions it is measured on: confirm it end to
  end (golden v2 with the LLM) before switching it on.

The table was measured with scripts kept outside the repository. The same measure
now runs through the app's own code: `tests/validation/retrieval_eval.py` calls
`retrieve_node`, which reranks when the settings of §4.3 are set.

### 4.2 Licence question

The model card says Apache-2.0, and so does the card of mMARCO, the training data. mMARCO
is a machine translation of MS MARCO, whose terms say the MS MARCO datasets are "intended
for non-commercial research purposes only". Most open rerankers are trained on MS MARCO,
and whether those terms reach the users of a trained model is not settled. Check before
commercial use.

Checked on 2026-11-03: the question is not specific to this reranker. The two permissive
candidates of §4 were fine-tuned on MS MARCO too (bge-reranker-v2-m3 through bge-m3, with
mMARCO-ZH; gte-multilingual-reranker-base in the mGTE fine-tuning data), and so was the
dense model: the model card of multilingual-e5-large lists MS MARCO, 500k pairs, among its
fine-tuning data. A rule that excludes models trained on MS MARCO excludes e5 as well.
Since 2026-11-03 the retrieval passes the retrieval gate of month 1 without any reranker
(§3.1).

### 4.3 Switching it on

The code is in place and off by default: `src/nlp/embedding/reranker.py`, called by
`retrieve_node` in `src/agents/nodes.py`. CoVe's evidence search is not reranked.

1. **Files**: a directory with the ONNX export and `tokenizer.json`. The model
   repository ships `onnx/model_quint8_avx2.onnx` (int8, 119 MB, any AVX2 CPU) and
   `onnx/model.onnx` (fp32, 471 MB). The int8 model of §4.1 is an export of the same
   weights quantized with onnxruntime (`quantize_dynamic`, uint8 weights); measure the
   repository's own int8 file before using it.
2. **Settings**: `RERANKER_MODEL_DIR`, `RERANKER_ONNX_FILE` (path inside the directory),
   `RERANKER_CANDIDATES` (30) and `RERANKER_SEARCH_DEPTH` (90 with mpnet, 45 with
   multilingual-e5-large, §2.1). The API loads the model at startup and refuses to start
   if a file is missing; a reranking error at query time keeps the hybrid order.
3. **Docker image**: the runtime filesystem is read-only and offline
   (`HF_HUB_OFFLINE=1`), so bake the files into `/app/models` at build time, as for the
   dense model.
4. **Server**: about 0.6 GB more memory per API process (measured, §2.1; the int8 file
   itself is 118 MB) and 2-3 s of CPU per question on 4 cores. The app container is
   limited to 2 CPUs (`docker-compose.yml`), so expect about twice that; questions
   answered at the same time share the CPU.
5. **Measure**: `retrieval_eval` with these settings, then golden v2 end to end.

## 5. LLM

`LLM_PROVIDER` (default `gemini`) picks the provider; each provider has one analysis
model, set by the variable in brackets.

| Model | Status | Licence (to re-check) | Source | Checked | Measured |
|---|---|---|---|---|---|
| `gemini-3.6-flash` | **default** (`LLM_PROVIDER=gemini`, `GEMINI_MODEL`) | provider terms | Google Gemini API | 2026-10-26 code | — |
| `claude-haiku-5-5` | measured; default for `LLM_PROVIDER=anthropic` (`ANTHROPIC_MODEL`) since 2026-11-18, and the choice of `.env.example` and the bootstrap | provider terms; $0.10 / $0.50 per million input / output tokens up to 100,000 tokens of prompt | Anthropic API | 2026-11-24 pricing page | 84 / 101, recall 0.83, 99.6 % verified (§1); 86 / 90 answerable questions right on both counts, 98.4 % verified, $0.29 per run (§2.6) |
| `claude-sonnet-5-5` | measured; the previous default for `LLM_PROVIDER=anthropic` | provider terms; $2 / $10 per million input / output tokens | Anthropic API | 2026-11-24 pricing page | 85 / 90 answerable questions right on both counts, 100 % verified, $4.81 per run (§2.6) |
| `nvidia/nemotron-3-super-120b-a12b:free` | default for `LLM_PROVIDER=openrouter` (`OPENROUTER_MODEL_ANALYSIS`) | provider terms | OpenRouter | 2026-10-26 code | — |
| `qwen3.5:4b` | local router, off by default (`LOCAL_LLM_ENABLED`, `LOCAL_LLM_MODEL`) | to check | Ollama | 2026-10-26 code | — |
| `mistral-small-2603` (Mistral Small 4) | default for `LLM_PROVIDER=mistral` (`MISTRAL_MODEL`); code ready, **not measured, never called with a real key** (§5.1) | provider terms for the API; open weights under Apache-2.0 | Mistral API (La Plateforme), [model card](https://docs.mistral.ai/models/mistral-small-4-0-26-03) | 2026-11-11 code, Mistral documentation | not measured |
| Llama 4 | **excluded** (§7) | Llama 4 Community License + Acceptable Use Policy | Meta | 2026-10-26 notes | — |

### 5.1 Mistral: an EU provider, not measured yet

`LLM_PROVIDER=mistral` sends the questions to Mistral's API instead of a US provider.
**It is not measured on the golden set and must not become the default before a
measured run**: the gate of month 1 (§2.3) was met with Claude Haiku 5.5, and nothing in
this file says how Mistral Small 4 answers, quotes or formats its JSON. No request has
been sent to Mistral's API from this project: the code was checked against the
documentation and against the request the client builds, not against the service.

What was read on docs.mistral.ai on 2026-11-11:

- **Model.** Mistral Small 4 is `mistral-small-2603`, generally available since
  2026-03-16, with 256k tokens of context. The default is the dated id, which does not
  change under a measurement: the lifecycle page warns that "Using an alias may expose you
  to silent updates in model behavior and pricing". A generally available model is retired
  with six months of notice, after which its id stops answering: watch the model page (the
  Gemini default of 2025 was shut down the same way).
- **Where the questions are processed.** `MISTRAL_BASE_URL` defaults to the EU regional
  endpoint, `https://api.eu.mistral.ai/v1`: "Multiple data centers in EU and EFTA
  countries", billed at 1.1 times the list price. On the global endpoint,
  `https://api.mistral.ai/v1`, "Mistral does not commit to a specific inference location".
  The regional endpoint covers the inference only: the same page says account
  configuration, API keys, billing and usage analytics "may still be handled by Mistral
  systems outside the selected inference geography". Retention and training terms were not
  read: check them in Mistral's terms before describing them to users.
- **Not verified without a key:** that `mistral-small-2603` is served by the EU endpoint
  ("Regional endpoints only serve models hosted in that region"). The check is one
  request, in [DEPLOY_CHECKLIST.md](DEPLOY_CHECKLIST.md), "Model provider".

How it is wired (`src/agents/llm.py`):

- No dependency of its own: Mistral's chat completions endpoint speaks the OpenAI dialect,
  so the client is `langchain-openai`, the optional extra `openrouter`
  (`poetry install -E openrouter`; the Docker image always installs it).
- The request carries `model`, `messages`, `temperature`, `max_tokens` and `stream`, all
  in Mistral's API reference. `ChatOpenAI` would send its `max_tokens` argument as
  `max_completion_tokens`, which that reference does not list, so the limit goes through
  `extra_body` (tests in `tests/test_llm_model_settings.py` read the request the client
  sends, with the HTTP layer answered in process).
- At startup (`validate_settings_or_exit` in `src/config.py`), with `APP_ENV=production` the
  API refuses to start without `MISTRAL_API_KEY` or with a `MISTRAL_BASE_URL` that is not
  `https://`; any base URL other than the EU endpoint is logged as a warning.
- Reasoning is left at the API default (`reasoning_effort` is not sent). With reasoning
  on, Mistral returns the content as a list with a `thinking` chunk before the text;
  `message_text` keeps the text.

Before making it the default: golden v2 end to end through the API (§1 has the command)
with `LLM_PROVIDER=mistral`, the result in a row of the table above, and the same gate as
§2.3 (at least 90 / 101 questions and 99.5 % of citations verified).

## 6. Changing the dense model

1. **Settings**: `EMBEDDING_MODEL`, `EMBEDDING_DIMENSION` and `QDRANT_COLLECTION`. The
   API, the agents' retrieval and the seed pipeline build their indexer from these
   (`indexer_kwargs_from_settings`); the background scheduler
   (`src/crawler/scheduler.py`) and the in-force refresh of `src/api/routers/data.py`
   take the API's indexer through `get_indexer()` in `src/api/app_state.py`.
2. **Vectors**: re-embed the corpus into a new collection, keeping ids, payloads and
   BM25 vectors, or reseed with `--recreate`. Try `--dry-run` first:

   ```bash
   python scripts/reembed_collection.py --source eu_regulations --target eu_regulations_e5 --model intfloat/multilingual-e5-large --dim 1024
   ```

   With e5 this takes hours of CPU (§2.1). Re-embed once and move the collection to the
   server as a Qdrant snapshot rather than re-embedding there; new acts later embed only
   their own passages.
3. **Prefixes**: a model trained with input prefixes needs an `EMBEDDING_PREFIXES` entry,
   otherwise it silently loses accuracy. e5 is listed.
4. **Docker image**: the runtime filesystem is read-only, so the Dockerfile bakes the
   dense model into `/app/models` at build time: the one its build argument
   `EMBEDDING_MODEL` names, which `docker-compose.yml` takes from the same
   `EMBEDDING_MODEL` the API reads (mpnet by default). e5 adds 2.1 GB to the image.
5. **Memory**: each uvicorn worker loads its own copy of the models. Measured per process
   (§2.1): 2.1 GB with mpnet, 2.8 GB with e5, 0.6 GB more with the reranker.
   `WEB_CONCURRENCY` sets the workers (1 in the Dockerfile and in `.env.example`) and
   `APP_MEMORY_LIMIT` the app container's limit (4G by default, `docker-compose.yml`): 1 e5
   worker (2.8 GB) fits in 4G; 2 need `APP_MEMORY_LIMIT=7G` (2 x 2.8 GB, or 2 x 3.4 GB with
   the reranker). The bootstrap refuses workers that do not fit.
6. **SNC**: `SNC_WEAK_EVIDENCE_DENSE_SCORE` (0.25) is a raw cosine threshold set on mpnet
   scores. e5 models give cosine scores in a narrow, high band (the best passage scored
   0.85 to 0.88 for the four chatbot questions), so with e5 the gate would never fire:
   recalibrate it before enabling SNC with another model. SNC is off by default.
7. **Measure**: retrieval only first, then golden v2 end to end; record both here.

## 7. Excluded models

- `nvidia/NV-Embed-v2` and `jinaai/jina-reranker-v2-base-multilingual`: CC-BY-NC-4.0,
  non-commercial use only.
- Llama 4: its Acceptable Use Policy does not grant the multimodal Llama 4 models to
  companies based in the EU.

## History

| Date | Change |
|---|---|
| 2026-10-24 | Baseline measured (§1) |
| 2026-10-26 | Registry created; the indexer adds the e5 prefixes; re-embed script and retrieval-only evaluation in the repository |
| 2026-10-27 | Retrieval-only baseline read with the "bis" fix (80 / 90); multilingual MiniLM cross-encoder measured (§4.1), licence question (§4.2); multilingual-e5-large measured alone and with the reranker, search depth of the reranker's candidates (`RERANKER_SEARCH_DEPTH`), memory and re-embedding time (§2.1); the Docker image bakes the configured dense model, workers and container memory are settings (§6) |
| 2026-10-27 | Golden v2 end to end: mpnet 81, e5 85, e5 with the response parser fixed 89 (§2.2); parent articles match only at a separator |
| 2026-11-03 | Sparse terms split on punctuation and lookup of the articles a question names, retrieval only: e5 83 → 89 / 90, mpnet 80 → 85 (§3.1, §3.2); the retrieval-only measure counts the expected paragraph; golden v2 end to end 95 and 96 / 101 with e5 (§2.3); licences and training data of two permissive rerankers, MS MARCO in e5's fine-tuning data too (§4, §4.2) |
| 2026-11-09 | Golden v2 end to end with the final retrieval and a second attempt for replies in prose: 96 / 101, citations verified 99.79 %; the gate of month 1 is met (§2.3) |
| 2026-11-11 | Provider `mistral` added: Mistral Small 4 on Mistral's EU regional endpoint, through the OpenAI-compatible client; not measured, not the default (§5.1) |
| 2026-11-18 | Golden v2 live on the candidate branch with the word-for-word verifier of 2026-11-11: 98 / 101, citations verified 98.4 %; each measure reported on its own and every run re-scored, "96 / 101" of 2026-11-09 is 81 / 90 answerable questions right on both counts (§2.4) |
| 2026-11-19 | Golden v2 live on the pre-launch branch, three runs: 86, 77 and 85 / 90 answerable questions right on both counts; citations verified 97.6, 99.0 and 99.3 % with the stricter verifier (the 99.79 % of 2026-11-09 was measured with the old rules); a reply without an answer gets a second attempt; relevance threshold measured and left off (§2.5) |
| 2026-11-24 | Golden v2 live on `main` with Claude Haiku 5.5 and Claude Sonnet 5.5: 86 and 85 / 90 answerable questions right on both counts, citations verified 98.4 and 100 %, $0.29 and $4.81 per run; four of Haiku's seven unverified citations were right and are verified since PR #42 (§2.6) |
