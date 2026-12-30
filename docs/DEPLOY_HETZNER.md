# Deploy backend su Hetzner (G10) - guida operativa

> Obiettivo: `api.normaai.org` live con TLS, in ~1 ora. Prerequisiti: account
> Hetzner Cloud, dominio `normaai.org` su Cloudflare, repo su GitHub.
> Tutto il materiale è già nel repo: `docker-compose.prod.yml`, `infra/Caddyfile`,
> `scripts/bootstrap_hetzner.sh`, `scripts/deploy.sh`, `scripts/backup.sh`. In caso di
> problemi: [RUNBOOK.md](RUNBOOK.md).
>
> La procedura in vigore è [DEPLOY_CHECKLIST.md](DEPLOY_CHECKLIST.md), con lo script di
> bootstrap: questa guida manuale descrive ancora un server da 4 GB e mpnet. Le parti su
> configurazione, migrazioni, backup e aggiornamenti qui sotto dicono come funzionano oggi.

## 1. Server (5 min)

Hetzner Cloud → Create Server:
- **CX22** (2 vCPU / 4 GB - basta per il pilot; l'app ha limit 4G ma i servizi
  insieme stanno in ~3 GB con swap), immagine **Ubuntu 24.04**, location **Falkenstein/Norimberga** (data residency DE).
- SSH key: aggiungi la tua chiave pubblica (mai password).
- Firewall Hetzner (o `ufw`): in ingresso solo **22, 80, 443**.

## 2. DNS (2 min)

Su Cloudflare, record **A**: `api.normaai.org` → IP del server, **proxy OFF
(grigio/DNS-only)** - Caddy fa Let's Encrypt da solo; il proxy arancione
interferirebbe con la challenge. (Il sito su Vercel resta com'è.)

## 3. Bootstrap server (10 min)

```bash
ssh root@<IP>

# Docker + compose plugin
curl -fsSL https://get.docker.com | sh

# Swap 2G (cuscino per i picchi di embedding)
fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab

# Aggiornamenti di sicurezza automatici
apt-get update && apt-get install -y unattended-upgrades
dpkg-reconfigure -f noninteractive unattended-upgrades

# Codice
mkdir -p /opt && cd /opt
git clone https://github.com/Dan23RR/NormaAI.git normaai
cd normaai
```

## 4. Configurazione produzione (15 min)

```bash
cp .env.example .env
nano .env
```

Valori da impostare (gli altri default vanno bene):

| Variabile | Valore |
|---|---|
| `APP_ENV` | `production` |
| `APP_SECRET_KEY` | nuovo: `python3 -c "import secrets; print(secrets.token_urlsafe(64))"` |
| `POSTGRES_PASSWORD` | nuovo, robusto: password del proprietario dello schema, per i servizi `postgres` e `migrate`; `docker-compose.prod.yml` la azzera nel container dell'app. Nessuna `DATABASE_URL` del proprietario nel `.env`: il `.env` è l'`env_file` dell'app |
| `APP_DB_PASSWORD` | password del ruolo applicativo **non-superuser** `normaai_app` (l'overlay RLS la usa per la `DATABASE_URL` dell'app a runtime) |
| `QDRANT_HOST` / `REDIS_URL` | `qdrant` / `redis://redis:6379/0` (nomi servizio docker) |
| `LLM_PROVIDER`, `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | `anthropic`, chiave di produzione con un limite di spesa nella console, `claude-haiku-5-5` (la configurazione misurata) |
| `EMBEDDING_MODEL`, `EMBEDDING_DIMENSION`, `QDRANT_COLLECTION`, `RERANKER_SEARCH_DEPTH` | `intfloat/multilingual-e5-large`, `1024`, `eu_regulations_e5`, `45` |
| `WEB_CONCURRENCY`, `APP_MEMORY_LIMIT` | `1`, `4G`: un worker con e5 tiene 2,8 GB |
| `SENTRY_DSN`, `OPS_ALERT_EMAIL` | gli allarmi (RUNBOOK §1) |
| `CORS_ORIGINS` | `https://normaai-psi.vercel.app,https://normaai.org,https://www.normaai.org` |
| `NORMAAI_PUBLIC_URL` | `https://normaai-psi.vercel.app` (poi `https://normaai.org` quando il dominio è live) |
| `RESEND_API_KEY` | chiave Resend (conferma dell'indirizzo, link per una nuova password, riepilogo degli avvisi, avvisi a `OPS_ALERT_EMAIL`) |
| `GRAFANA_PASSWORD`, `PROMETHEUS_BEARER_TOKEN` | nuovi |
| `API_DOMAIN` | `api.normaai.org` |
| `ACME_EMAIL` | `info@normaai.org` |

**⚠️ Ruolo DB non-superuser (OBBLIGATORIO per il multi-tenant)**: PostgreSQL
**ignora le policy RLS** per i superuser e i proprietari di tabella, anche sotto
`FORCE ROW LEVEL SECURITY`. Se l'app si connette come `normaai` (owner),
l'isolamento multi-tenant è **inerte** (un tenant può leggere i dati di un altro).
L'app DEVE girare come ruolo non-superuser `normaai_app`, che si attiva con
l'**overlay RLS** (`docker-compose.rls.yml`, vedi §5).

Procedura completa, creazione del ruolo (`scripts/setup_app_role.sql`) e gate di
validazione: **[DEPLOY_READINESS.md §2](DEPLOY_READINESS.md)**. In sintesi: crea
`normaai_app`, imposta `APP_DB_PASSWORD`, e prima di mettere un **secondo tenant
reale** esegui `python scripts/validate_rls_two_tenant.py` (deve dare PASSED) con
`rolsuper | rolbypassrls = f | f`. **In produzione l'app si rifiuta di avviarsi**
se il ruolo connesso è superuser/bypassrls (fail-fast in `lifespan`), quindi
l'overlay non è opzionale.

Chiavi JWT di **produzione** (mai riusare quelle di sviluppo):

```bash
openssl genrsa -out jwt_private.pem 2048
openssl rsa -in jwt_private.pem -pubout -out jwt_public.pem
chmod 600 jwt_private.pem
```

## 5. Avvio (10 min)

```bash
# 1) Migrazioni come ruolo OWNER, nel servizio usa e getta migrate (l'unico che riceve la
#    sua password), poi il seed. Sono comandi CLI one-shot (run --rm): NON avviano il
#    server, quindi il fail-fast del lifespan non scatta. Il seed scarica da EUR-Lex: minuti.
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d postgres qdrant redis
docker compose -f docker-compose.yml -f docker-compose.prod.yml run --rm migrate
# crea il ruolo non-superuser normaai_app (le policy RLS le crea Alembic, migrazione
# 007). Passa la STESSA password che hai messo in APP_DB_PASSWORD nel .env
# (:'app_pw' la quota da solo):
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T postgres \
  psql -U normaai -d normaai -v app_pw="<APP_DB_PASSWORD>" < scripts/setup_app_role.sql
docker compose -f docker-compose.yml -f docker-compose.prod.yml run --rm app python -m src.pipeline --action seed

# 2) Avvia l'app CON l'overlay RLS: gira come normaai_app (RLS attiva e applicata).
docker compose -f docker-compose.yml -f docker-compose.prod.yml -f docker-compose.rls.yml up -d --build
```

Verifica:

```bash
curl https://api.normaai.org/health     # 200 {"status":"ok",...}
curl https://api.normaai.org/readyz     # 200 ready (503 finché qdrant/llm/corpus non sono pronti)
curl https://api.normaai.org/api/v1/stats   # qdrant.points_count > 0 = corpus seedato davvero
# Gate RLS (PRIMA di un secondo tenant): il ruolo app deve essere f | f
docker compose exec -T postgres psql -U normaai -d normaai -c \
  "SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname='normaai_app';"
python scripts/validate_rls_two_tenant.py   # deve dare PASSED
```

## 6. Aggancia il frontend (5 min)

Su Vercel → Project → Settings → Environment Variables:
- `NEXT_PUBLIC_API_BASE_URL` = `https://api.normaai.org` → **Redeploy**.
  (Il nome vecchio `NEXT_PUBLIC_API_URL` viene ignorato dal codice: se è ancora
  presente su Vercel, cancellalo.)

Senza questa variabile la pagina di accesso dice che gli account sono sospesi
e propone la demo. Il sito pubblico non ha moduli e non dipende dal backend.

Primo accesso: la registrazione è solo su invito. Lo script di bootstrap crea
il primo invito amministratore; a mano:

```bash
docker exec normaai-app python scripts/create_invite.py --email tu@dominio.it
```

Il codice compare una volta sola: usalo su `https://normaai.org/login`
(link "Hai un codice di invito?"). Gli inviti successivi si creano
dall'app, in Amministrazione.

Lo staff (crawl del corpus, inviti per nuove organizzazioni) non viene da
un'impostazione: dopo la registrazione,
`docker exec normaai-app python scripts/staff.py grant tu@dominio.it`
([RUNBOOK.md](RUNBOOK.md) §11).

## 7. Backup + cron (5 min)

```bash
bash scripts/backup.sh --install-cron   # backup ogni notte alle 02:00, test di ripristino il 1° del mese
```

Copia fuori dal server, cifrata con restic, in un repository **fuori dall'account Hetzner**
(un altro fornitore, con un accesso suo): a settembre 2026 si è perso l'intero account, e una
Storage Box dello stesso account sarebbe sparita con il server. Indirizzo, password e chiave
dello storage nel password manager; impostazioni in `/etc/normaai/backup.env`
([BACKUP_STRATEGY.md](BACKUP_STRATEGY.md), sezioni 3 e 7).

## 8. Smoke finale

```powershell
# dal laptop
pwsh scripts/verify_live_site.ps1                     # sito Vercel
curl https://api.normaai.org/api/v1/stats              # backend
```

Registra l'esito nel post-mortem log del [RUNBOOK](RUNBOOK.md). Fine G10.

## Aggiornamenti successivi

`.github/workflows/deploy.yml` parte dopo che la CI è riuscita su un push di `main` e installa
quel commit: costruisce l'immagine nella CI, la pubblica su GHCR e, via SSH come utente non root
`deploy` (la sua chiave può lanciare solo `scripts/deploy.sh`), la scarica per digest, esegue le
migrazioni **come owner** nel servizio `migrate`, ricrea la sola app e aspetta il suo
healthcheck, poi verifica che `/health` risponda con la `version` attesa. Segreti `DEPLOY_HOST`,
`DEPLOY_USER` (`deploy`), `DEPLOY_SSH_KEY`, `DEPLOY_KNOWN_HOSTS` (obbligatorio), opzionale
`DEPLOY_PORT`: [DEPLOY_CHECKLIST.md](DEPLOY_CHECKLIST.md) passo 6. A mano, sul server:

```bash
sudo -u deploy -H bash /opt/normaai/scripts/deploy.sh <sha di main> build   # immagine costruita qui
curl https://api.normaai.org/health   # "version" = i primi 7 caratteri dello SHA
```

Rollback: Actions, Deploy, Run workflow con lo `sha` di un commit buono di `main`, oppure lo
stesso comando con quello SHA ([RUNBOOK.md](RUNBOOK.md) §9).
