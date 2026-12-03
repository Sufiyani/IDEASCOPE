# Deploying IdeaScope

Owner: Member 1 (Naqi). This guide takes a new Ubuntu server to a running IdeaScope with HTTPS.
Everything here was first tested on a laptop with the same limits as the server (see "Resources").

## What runs on the server

```
internet ──► web (Caddy, ports 80/443) ──► /        React app (production build)
                                        └► /api/*   api (FastAPI, 2 workers) ──► db (PostgreSQL + pgvector)
                                                    worker (AI jobs, BGE-M3, PlantUML, LibreOffice) ──┘
```

- Only `web` has public ports. The database and the API are reachable only inside Docker.
- Caddy gets and renews the HTTPS certificate by itself (Let's Encrypt).
- The API runs the database migrations each time it starts.
- Files: `docker-compose.prod.yml`, `deploy/Caddyfile`, `deploy/web.Dockerfile`, `deploy/backup.sh`.

## 1. Server

Contabo Cloud VPS (4 vCPU, 8 GB RAM, 100 GB SSD), Ubuntu 24.04, European Union region.
Write down the server's IP address (below: `203.0.113.10`, an example).

First harden the server: [server_hardening.md](server_hardening.md) (user, SSH key, firewall, updates).
Then work as the `ideascope` user, not as root.

## 2. Docker

```bash
curl -fsSL https://get.docker.com -o get-docker.sh   # official Docker install script
sudo sh get-docker.sh
sudo usermod -aG docker ideascope                    # log out and in again afterwards
docker compose version                               # check
```

## 3. Code

```bash
cd ~
git clone https://github.com/Sufiyani/IDEASCOPE.git
cd IDEASCOPE
```

## 4. Settings (`.env`)

```bash
cp .env.example .env
chmod 600 .env
nano .env
```

| Setting | Server value |
|---|---|
| `POSTGRES_PASSWORD` | a long random value: `openssl rand -hex 24`; use the same value inside `DATABASE_URL` |
| `JWT_SECRET` | `openssl rand -hex 32` |
| `MAIN_ADMIN_EMAIL`, `MAIN_ADMIN_PASSWORD` | the main admin's login (change the password after the first login) |
| `LLM_PROVIDER` | `claude` |
| `ANTHROPIC_API_KEY` | a **separate server key** from the Claude Console, with its own spend limit (never the developer's key) |
| `CLAUDE_MODEL` | `claude-opus-5-5` |
| `EMBEDDING_PROVIDER` | `real` |
| `SITE_ADDRESS` | the server's name. Without a domain use sslip.io: `203-0-113-10.sslip.io` (the IP with dashes). With a domain: `ideascope.example.com` |
| `CORS_ORIGINS` | `https://203-0-113-10.sslip.io` (the same address with https; nothing else) |
| `ENABLE_API_DOCS` | `false` (the public server does not show the API documentation) |
| `WORKER_CONCURRENCY` | `3` (AI jobs at the same time; one model in memory). Check `docker stats` after a busy day before raising it |
| `WEB_HTTP_PORT`, `WEB_HTTPS_PORT` | `80`, `443` |

The `.env` file stays on the server only. It is never committed and never sent in chat.

## 5. Start

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml ps        # api and db show "healthy"
docker compose -f docker-compose.prod.yml exec -e PYTHONPATH=/code api python scripts/setup_initial_data.py
```

- The first build takes several minutes (the API image is about 3.7 GB).
- The first AI job downloads the BGE-M3 model (about 2.3 GB) into the `hf_cache` volume; later starts reuse it.
- Open `https://203-0-113-10.sslip.io`. With `ENABLE_API_DOCS=false` there is no `/api/docs` (use the laptop for the docs).
- The first HTTPS request can take a few seconds while Caddy gets the certificate.

## 6. First data

1. Log in as the main admin (from `.env`) and change the password.
2. Set this year's quotas and check the settings.
3. Upload the abstracts Excel and enter the batch (e.g. 2022F). The worker processes every project
   with Claude and BGE-M3; 49 abstracts take a few minutes and cost about $1–2 of Claude credit.
4. Use test data until the supervisor approves real student data on the server.

## 7. Updates (after each merge into main)

```bash
cd ~/IDEASCOPE
git pull
docker compose -f docker-compose.prod.yml up -d --build   # migrations run when the API starts
docker image prune -f                                      # remove old images (disk space)
```

## 8. Everyday commands

```bash
C="docker compose -f docker-compose.prod.yml"
$C ps                     # status
$C logs -f --tail 100 api # API log (also: worker, web, db)
$C restart worker         # restart one service
docker stats --no-stream  # memory and CPU per container
df -h                     # disk space
```

## 9. Backups

Contabo makes no backups, so `deploy/backup.sh` saves the database and all uploaded and generated
files every night into `~/IDEASCOPE/backups/` and keeps 14 days.

```bash
crontab -e
# add this line:
15 2 * * *  cd /home/ideascope/IDEASCOPE && ./deploy/backup.sh >> backups/backup.log 2>&1
```

**Copy the backups off the server** at least once a week, e.g. from a laptop:

```bash
scp -r ideascope@203.0.113.10:~/IDEASCOPE/backups ./ideascope-backups
```

Restore (tested): stop the app, restore the newest dump, start again.

```bash
C="docker compose -f docker-compose.prod.yml"
$C stop api worker web
$C exec -T db dropdb -U ideascope ideascope
$C exec -T db createdb -U ideascope ideascope
$C exec -T db pg_restore -U ideascope -d ideascope --no-owner < backups/db_<date>.dump
$C run --rm -T --no-deps api tar -C /data -xzf - < backups/uploads_<date>.tar.gz
$C up -d
```

## Resources (measured on the laptop, 2026-12-01)

Production compose with the server's limits (CPU about 4 vCPU), real BGE-M3, mock LLM, the real
2022F Excel: import of 65 rows → 49 projects, AI processing of all 49, idea analysis, proposal
generation (DOCX + PDF + 3 diagrams) and admin review, all through Caddy: **31/31 checks, 137 s**.

| Container | Peak memory | Limit |
|---|---|---|
| worker (BGE-M3, LibreOffice, PlantUML) | 1.1 GB | 4 GB |
| api (2 workers) | 0.2 GB | 1 GB |
| db | 0.1 GB | 1 GB |
| web (Caddy) | 15 MB | 256 MB |
| **all together** | **1.5 GB** | of 8 GB |

No container ran out of memory. The 8 GB server leaves plenty of room for more data and users.

## Troubleshooting

| Problem | What to check |
|---|---|
| No certificate / browser warning | Ports 80 and 443 open in the firewall; `SITE_ADDRESS` is exactly the server's name; `$C logs web` |
| `api` not healthy | `$C logs api`: usually a wrong value in `.env` (database password in `DATABASE_URL`, empty `JWT_SECRET`) |
| AI jobs stay "queued" | `$C logs worker`; is `LLM_PROVIDER=claude` with a valid key? Claude credits left? |
| Proposal has no PDF or diagrams | `$C logs worker`; the job result lists what was missing |
| Server slow or out of memory | `docker stats --no-stream`; `free -h` |
