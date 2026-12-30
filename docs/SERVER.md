# The server: questions and answers, API, accounts

The repository also holds a web application: it answers questions on 18 acts of the Union and
checks the quotes of every answer, keeps the documents already checked and says which ones to
review. **No server runs today**: the one of 2026 was cancelled in September, and accounts are
suspended. This page is for whoever wants to run it, or to read how it is made. The document
check needs none of this: see the [README](../README.md).

## What works and what does not

| Capability | Status | Where |
|---|---|---|
| Documents HTTP API: check, storage, re-check, HTML report, alerts | wired | `src/api/routers/documents.py`, `src/document_check/service.py` |
| Weekly surveillance of watched documents, digest email | wired, a cron job | `src/document_check/surveillance.py`, `src/email_client.py` |
| Web screen for the document check ("Controlla"): upload or paste, outcome by group, differing words, before and after, list with "da rivedere" | wired; works on sample data in the declared demo, needs the backend for real documents | `frontend/src/app/app/controlla/`, `frontend/src/components/controlla/` |
| Q&A on 18 EU acts, IT and EN, with word-for-word citation check | wired | `src/agents/nodes.py`, `src/agents/citation_verifier.py` |
| Abstention when retrieval finds nothing (decided in code, no model call) | wired | `_abstain_without_sources` in `src/agents/nodes.py` |
| Italian law in the Q&A corpus | not built | see below |
| Citation check on gap-analysis and monitor answers | not built: only Q&A answers are checked | `src/agents/nodes.py` |
| Chain-of-Verification (CoVe) | partial: only when a request sets `enable_cove`; no live EUR-Lex lookup | `src/agents/cove/` |
| Multi-sampling trust layer (SNC) | wired, off by default (`SNC_ENABLED=false`) | `src/agents/snc_layer.py` |
| Cross-encoder reranker | wired, off by default (no model directory set) | `src/nlp/embedding/reranker.py` |
| Streaming of answers | partial: the answer is sent in 80-character slices after it is generated, not token by token | `src/api/streaming/generators.py` |
| Corpus freshness check against CELLAR | wired, nightly cron; reports, does not reseed | `src/pipeline.py`, `GET /api/v1/stats` |
| Corpus update | by hand (`--action update`): the tracked acts in every corpus language, only the texts CELLAR changed, and the corpus date; the in-process scheduler is off | `src/pipeline.py`, `src/crawler/scheduler.py` |
| Gap analysis | partial: a requirements checklist written by the model from the retrieved passages and the profile you type, not an assessment of your documents | `src/agents/nodes.py`, `prompts/` |
| PDF reports, GDPR export and erasure (admin) | wired | `src/api/routers/reports.py`, `src/api/routers/gdpr.py` |
| Password reset: a single-use emailed link, or minted by staff from the command line | wired | `src/auth/password_reset.py`, `scripts/staff.py` |
| Multi-factor authentication, single sign-on | not built | |

## The Q&A corpus

`TRACKED_ACTS` in `src/crawler/eurlex/client.py` lists 18 EU acts, seeded in English and
Italian (`CORPUS_LANGUAGES=EN,IT`), from the latest CELLAR consolidated text when one exists
(`EURLEX_PREFER_CONSOLIDATED=true`) and from the original publication otherwise (the amending
acts):

| Framework | Acts (CELEX) |
|---|---|
| CSRD | 32022L2464 (CSRD), 32013L0034 (Accounting Directive), 32023R2772 (ESRS Set 1), 32025L0794 (Stop-the-Clock, amending), 32026L0470 (Omnibus I, amending) |
| CSDDD | 32024L1760 |
| AI Act | 32024R1689, 32026R1744 (Digital Omnibus on AI, amending) |
| DORA | 32022R2554, 32024R1773, 32024R1774, 32024R2956 |
| NIS2 | 32022L2555 |
| Taxonomy | 32020R0852, 32023R2486 |
| GDPR | 32016R0679 |
| CRA | 32024R2847, 32025R2392 |

**No Italian law in the Q&A corpus.** The seed indexes the EU acts above only. The old
Normattiva client it used to call for Italian law (`DATA_SOURCE=both`) was removed in November
2026: its endpoints (`https://www.normattiva.it/opendata/api/...`) answered on 2026-11-11 with
HTTP 409 and a page of the Poligrafico's protection systems, so it never indexed an Italian
passage. `DATA_SOURCE` defaults to `eurlex`; `both` and `normattiva` only log that no Italian law
is indexed. The document check reads Italian law through the newer open data API
(`src/document_check/normattiva.py`).

Measured quality is in [MODELS.md](MODELS.md). In the last three runs, on 24 November 2026,
with two models, 84, 85 and 86 of the 90 questions that have an answer passed both automatic
checks: the right article and the right content. The code that verifies the quotes changed
after those runs, and this version is not measured. `.env.example` and the server
bootstrap write the measured configuration (`LLM_PROVIDER=anthropic`,
`ANTHROPIC_MODEL=claude-haiku-5-5`, the e5 model and collection, `RERANKER_SEARCH_DEPTH=45`,
one worker). The defaults of the code are not it: the mpnet embedding model
(`EMBEDDING_MODEL`) and Google Gemini (`LLM_PROVIDER=gemini`), for which MODELS.md reports no
golden-set run; with `LLM_PROVIDER=anthropic` and no `ANTHROPIC_MODEL` the code answers with
Haiku 5.5.

## Running the full stack

### Prerequisites

- Python 3.11 or 3.12 (`pyproject.toml`), Poetry
- Docker with Compose
- An API key of one language-model provider (`LLM_PROVIDER`): Anthropic, the measured one and
  the choice of `.env.example`; Google Gemini, the default of the code; OpenRouter; or Mistral
- Node.js for the frontend

### 1. Configure

```bash
poetry install                           # extras: -E observability, -E openrouter (also Mistral), -E local-llm
cp .env.example .env
poetry run python -c "import secrets; print(secrets.token_urlsafe(64))"   # a value for APP_SECRET_KEY
```

In `.env` set at least:

- `APP_SECRET_KEY` and the key of your model provider;
- `POSTGRES_PASSWORD`, and the same password in `DATABASE_URL` and `DATABASE_URL_SYNC`, which
  come with another one;
- `GRAFANA_PASSWORD`: `docker compose` refuses to start any service without it;
- the ports of your own machine (below): Postgres on 5433, Redis on 6380, Qdrant on 6335.

JWT signing uses an RSA key pair. Generate it once (the files are git-ignored):

```bash
openssl genrsa -out jwt_private.pem 2048
openssl rsa -in jwt_private.pem -pubout -out jwt_public.pem
```

Without the pair the API falls back to HS256 in development and refuses to start with
`APP_ENV=production`.

### 2. Infrastructure, schema, corpus

```bash
docker compose up -d postgres qdrant redis
poetry run alembic upgrade head                     # the migrations in alembic/versions/
poetry run python -m src.pipeline --action seed     # the 18 acts, EN + IT
poetry run python -m src.pipeline --action seed --acts AI_ACT --lang IT   # a subset (CELEX ids or framework names)
poetry run python -m src.pipeline --action seed --recreate                # drop and rebuild the Qdrant collection
```

Locally `docker compose` also reads `docker-compose.override.yml`, which publishes Postgres on
5433, Redis on 6380 and Qdrant on 6335: point `DATABASE_URL`, `REDIS_URL` and `QDRANT_PORT` in
`.env` at those ports, or start with `docker compose -f docker-compose.yml`. The seed downloads
from CELLAR and embeds every passage on the CPU: count on a long first run.

### 3. API and frontend

```bash
poetry run uvicorn src.api.main:app --reload --port 8000    # Swagger UI at http://localhost:8000/docs
cd frontend && npm ci && NEXT_PUBLIC_API_BASE_URL=http://localhost:8000 npm run dev
```

`docker compose up -d` builds and starts the app container as well, with Prometheus, Grafana
and Jaeger.

### Scheduled jobs

These run from cron, not from the API process
([docs/RUNBOOK.md](RUNBOOK.md), section 10):

```bash
poetry run python -m src.pipeline --action check-freshness     # nightly: indexed versions against CELLAR
poetry run python -m src.pipeline --action recheck-documents   # weekly: watched documents, alerts, digest email
poetry run python -m src.pipeline --action update              # by hand: the tracked acts that CELLAR changed
```

`update` compares the text of every tracked act, in every language of `CORPUS_LANGUAGES` (EN
and IT), with the one indexed, re-indexes only what changed and records the corpus date that
the answers show. A cron job that fails is reported to Sentry (`SENTRY_DSN`) and by email to
`OPS_ALERT_EMAIL` (`src/ops_alerts.py`).

The digest email needs a Resend key and the public address of the API (`API_PUBLIC_URL` or
`API_DOMAIN`): with neither address no digest is sent.

## API overview

Registration is invite-only by default (`REGISTRATION_MODE=invite`; also `open` or
`closed`). The first invite is minted on the server:

```bash
poetry run python scripts/create_invite.py --email name@example.com
```

| Area | Routes | Notes |
|---|---|---|
| Auth (`/api/v1/auth`) | `POST /register`, `/login`, `/refresh`, `/logout`, `/verify-email`, `/resend-verification`, `/password-reset`, `/password-reset/confirm`, `POST`/`GET /invites`, `GET /members`, `PATCH`/`DELETE /members/{id}`, `GET /me` | per-IP limits on register, login, refresh, verification, password reset; invites and members admin only |
| Documents (`/api/v1/documents`) | `POST /check`, `GET /checks`, `GET`/`DELETE /checks/{id}`, `POST /checks/{id}/recheck`, `GET /checks/{id}/report`, `GET`/`PATCH /preferences`, `GET`/`POST /unsubscribe` | no language model; own hourly limit (`DOCUMENT_CHECK_RATE_LIMIT`, 30/hour) |
| Intelligence (`/api/v1`) | `POST /qa`, `/gap-analysis`, `/monitor`, each with `/stream` | count against the daily LLM quota per organisation (`LLM_DAILY_QUOTA_PER_ORG`, 200) |
| Conversations, clients, alerts, reports (`/api/v1`) | `/conversations`, `/clients`, `/alerts`, `/reports/*` | a `viewer` only reads clients and alerts; deleting a client is admin only; the PDF reports count against the LLM quota, one unit per framework |
| Data (`/api/v1`) | `POST /crawl` (staff only: `users.is_staff`, set with `scripts/staff.py`), `POST /documents/upload` (closed: 410), `GET /processors` | the legacy upload no longer indexes anything; documents go to `POST /documents/check` |
| GDPR (`/api/v1/gdpr`) | `GET /export`, `POST /erase` | admin only |
| System | `GET /health`, `/readyz`, `/api/v1/stats` (with corpus `freshness`), `/api/v1/system/quota`, `/api/v1/metrics` (admin), `/api/v1/metrics/prometheus` (scrape token) | |

`POST /api/v1/documents/check` takes a file (multipart, field `file`, at most 10 MB) or a text:

```bash
curl -X POST http://localhost:8000/api/v1/documents/check \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"text": "Ai sensi dell articolo 13 del GDPR ...", "filename": "nota.txt", "document_date": "2026-03-15"}'
```

The file is read in memory and not kept. What is stored: its name, its SHA-256, the dates,
the findings (the reference, at most 160 characters around it, the quotes, the outcome) and
the official text of each provision it cites. Checking, re-checking and deleting are refused
to the `viewer` role. The full request and response shapes are in the router's docstrings and
at `/docs` (not served with `APP_ENV=production`).

## Operations

- [docs/DEPLOY_CHECKLIST.md](DEPLOY_CHECKLIST.md): putting a new server in production.
- [docs/RUNBOOK.md](RUNBOOK.md): incidents, deploy and rollback, recurring jobs.
- [docs/BACKUP_STRATEGY.md](BACKUP_STRATEGY.md): nightly encrypted off-site copies with
  restic, kept outside the hosting account; a monthly restore test that loads the database and
  the search index into throwaway containers, and a restore drill to run away from the server.
  Data loss (RPO) up to 24 hours with a working nightly job; time to be back (RTO) not
  measured. As of 2026-11-18 no backup has been sent to a real repository and no restore has
  been done.

## Limits of the server

- **Sessions.** Access and refresh tokens are kept in the browser's `localStorage`
  (`frontend/src/lib/auth.ts`), not in HTTP-only cookies; access tokens last 15 minutes,
  logout revokes the session on the server and no session lasts more than 30 days. There is
  no multi-factor authentication and no single sign-on.
- **Audit trail.** Audit events are log lines (logger `normaai.audit`), not rows of a table,
  and are lost when the container is recreated.
- **Tenant isolation in the database** needs the overlay `docker-compose.rls.yml`: without it
  the app connects as the database superuser, which bypasses row-level security, and isolation
  rests on the queries' `org_id` filters alone.
- **Models.** The EU-hosted option (`LLM_PROVIDER=mistral`) has never been called with a real
  key and is not measured. The measured configuration is the one of `.env.example` and the
  bootstrap, not the default of the code (see "The Q&A corpus").
- **Freshness.** A Q&A citation is checked against the corpus as seeded; the nightly
  freshness job reports a newer consolidated version, it does not reseed.
- **Monitoring.** No Alertmanager is connected: the Prometheus rules are seen only by opening
  Prometheus. What warns someone: `uptime.yml` (site and `/readyz`, which asks the model
  provider whether it takes the key and the model), Sentry with `SENTRY_DSN`, and the emails to
  `OPS_ALERT_EMAIL` for failed cron jobs, backups and restore tests. An exhausted credit at the
  provider shows up only as failed answers: set a spending limit there.
- **Verifier.** Gap-analysis and monitor answers are not checked: only the answers of the
  question-and-answer part are.
- **Small defects, known and not corrected**, because no server runs. `APP_ENV` accepts any text, and
  only `production` turns on the checks at start-up. The scheduler inside the process does nothing,
  also when it is turned on. In a passage, a sentence longer than the limit is split only when it is
  the last one. The Codex route of the API, which the site does not use, tells whether an address asked
  for the guide in the last 24 hours, and answers with an error 500 to a name made of spaces. The
  management summary shows the text of internal errors. Requests to addresses that do not exist have no
  rate limit.
- **The "Deploy" workflow is green also when it publishes nothing**: without its secrets it skips the
  steps.
- **Two alarms never ring.** `infra/prometheus.rules.yml` watches the circuit breakers of
  Redis and Qdrant, which the code creates and never uses.
- **The CSRD rule is written twice**, in `frontend/public/scope-csrd.html` and in
  `frontend/src/lib/scope/rules.ts`: a test compares them.
