# PlanMyValentine — Development & Deployment Guide

**Plan beautiful moments together.**

PlanMyValentine is a privacy-conscious, full-stack couple experience planner. It combines an accessible React application with a Django REST API, structured AI date planning, private partner matching, surprise invitations, milestones, reminders, and memories. Bhubaneswar is the launch city, while locations, currencies, and time zones remain configurable.

## Architecture

```mermaid
flowchart LR
    B["Browser / mobile PWA"] -->|HTTPS| H["Host Nginx + Let's Encrypt"]
    H --> G["Container Nginx gateway"]
    G -->|SPA and cached assets| B
    G -->|/api, /admin, protected media| W["Django + Gunicorn"]
    W --> P[(PostgreSQL)]
    W --> R[(Redis)]
    R --> C["Celery workers"]
    R --> CB["Celery beat"]
    C --> P
    W --> O["OpenAI Responses API"]
    C --> E["Email provider"]
    W --> S["Private S3-compatible media"]
```

The browser never receives OpenAI, database, email, storage, or Razorpay secrets. In production, only host ports 80 and 443 are public. PostgreSQL and Redis live on a private Docker network; the application gateway is bound to `127.0.0.1:8080` for the host Nginx proxy.

## Repository layout

```text
PlanMyValentine/
├── backend/                  Django, DRF, Celery, domain services, and tests
├── frontend/                 React, TypeScript, Vite, and frontend tests
├── nginx/                    Production image, gateway, and VPS configurations
├── .github/workflows/ci.yml  Backend and frontend CI
├── .env.example              Complete configuration template
├── docker-compose.yml        Development stack
└── docker-compose.prod.yml   Production stack
```

## Prerequisites

The Docker workflow requires Docker Engine/Desktop with Compose v2. Native development additionally requires Python 3.12+, Node.js 22+, npm, PostgreSQL 16, and Redis 7. On Windows, use PowerShell for the commands shown as PowerShell and run Celery with its solo pool.

## Quick start with Docker

1. Create a local environment file.

   PowerShell:

   ```powershell
   Copy-Item .env.example .env
   ```

   macOS/Linux:

   ```bash
   cp .env.example .env
   ```

2. Edit `.env`. The provided `AI_PROVIDER=mock` is safe for local development and automated tests. Replace all example passwords even on a shared development machine. When changing a PostgreSQL or Redis password, update the corresponding URL values in the same file.

3. Build and start the complete development stack.

   ```bash
   docker compose up --build
   ```

4. Open the services:

   - React: <http://localhost:5173>
   - Django API: <http://localhost:8000/api/v1/>
   - Django admin: <http://localhost:8000/admin/>
   - OpenAPI schema: <http://localhost:8000/api/schema/>
   - Swagger UI: <http://localhost:8000/api/docs/>
   - ReDoc: <http://localhost:8000/api/redoc/>

The backend service applies migrations before starting. To run administration commands explicitly:

```bash
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py createsuperuser
docker compose exec backend python manage.py seed_initial_data
```

Seeded Bhubaneswar venues are demonstration records and remain visibly unverified; the seed command does not invent ratings, phone numbers, exact addresses, or offers.

Useful lifecycle commands:

```bash
docker compose ps
docker compose logs -f --tail=200 backend worker beat
docker compose stop
docker compose down
```

`docker compose down` preserves named database, Redis, media, and dependency volumes. Do not add `--volumes` unless permanent local data removal is intentional.

## Native development

Start only PostgreSQL and Redis in Docker:

```bash
docker compose up -d db redis
```

For native processes, change `DATABASE_URL`, `REDIS_URL`, `CELERY_BROKER_URL`, and `CELERY_RESULT_BACKEND` in `.env` from the Compose host names (`db`, `redis`) to `127.0.0.1`.

### Django

PowerShell:

```powershell
Set-Location backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_initial_data
python manage.py createsuperuser
python manage.py runserver 0.0.0.0:8000
```

macOS/Linux:

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_initial_data
python manage.py createsuperuser
python manage.py runserver 0.0.0.0:8000
```

### Celery

Run the worker and scheduler in separate terminals from `backend/`:

```bash
celery -A config worker --loglevel=INFO
celery -A config beat --loglevel=INFO
```

On native Windows, use:

```powershell
celery -A config worker --loglevel=INFO --pool=solo
celery -A config beat --loglevel=INFO
```

The worker executes reminders and other background jobs. Beat only schedules jobs; both processes and Redis must be running for scheduled reminders to be delivered.

### React

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Vite reads only `VITE_*` variables. Treat every `VITE_*` value as public because it is compiled into browser assets. `VITE_API_URL` should be `http://localhost:8000/api/v1` for native development and `/api/v1` for production. Keep `VITE_DEMO_MODE=false` for normal use; the isolated local-storage adapter exists only for UI tests and never belongs in a production build.

Google sign-in is intentionally disabled. The backend exposes fail-closed `GOOGLE_AUTH_*` configuration boundaries for a future server-side OAuth adapter; setting credentials alone does not enable a partially implemented login flow.

## Tests, linting, and builds

Backend:

```bash
cd backend
ruff check .
ruff format --check .
python manage.py check
pytest -q
```

Frontend:

```bash
cd frontend
npm run lint
npm test
npm run build
npx playwright install --with-deps chromium
npm run test:e2e
```

With the development containers already running:

```bash
docker compose exec backend pytest -q
docker compose exec frontend npm test
```

GitHub Actions repeats backend checks/tests against PostgreSQL and Redis, and frontend lint, unit tests, production build, and the Playwright happy path on every pull request and push to `main`. AI calls use the mock provider in CI.

Build the production images without starting them:

```bash
docker compose -f docker-compose.prod.yml build
```

The production gateway image compiles the Vite application, serves fingerprinted assets with long-lived cache headers, disables caching for `index.html`, applies security headers and gzip, limits uploads to 12 MB at the edge, proxies API/admin/protected media requests, and falls back to `index.html` for React Router routes.

## Production environment

Create a dedicated `.env` on the server and restrict its permissions:

```bash
cp .env.example .env
chmod 600 .env
openssl rand -base64 48
```

Use independently generated values for `SECRET_KEY`, `POSTGRES_PASSWORD`, and `REDIS_PASSWORD`. At minimum, set:

```dotenv
DEBUG=false
SECRET_KEY=<long-random-value>
ALLOWED_HOSTS=planmyvalentine.app,www.planmyvalentine.app,web
CORS_ALLOWED_ORIGINS=https://planmyvalentine.app,https://www.planmyvalentine.app
CSRF_TRUSTED_ORIGINS=https://planmyvalentine.app,https://www.planmyvalentine.app
FRONTEND_URL=https://planmyvalentine.app
BACKEND_URL=https://planmyvalentine.app
VITE_API_URL=/api/v1
VITE_DEMO_MODE=false
SECURE_SSL_REDIRECT=true
SESSION_COOKIE_SECURE=true
CSRF_COOKIE_SECURE=true
AUTH_COOKIE_SECURE=true
AI_PROVIDER=openai
OPENAI_API_KEY=<server-side-secret>
OPENAI_MODEL=gpt-5.6-terra
OPENAI_REQUEST_TIMEOUT=18
OPENAI_TOTAL_DEADLINE=45
OPENAI_MAX_RETRIES=1
PAYMENT_PROVIDER=razorpay
PAYMENT_CURRENCY=INR
PREMIUM_PRICE_SUBUNITS=<monthly-price-in-paise>
PREMIUM_BILLING_DAYS=30
FOUNDING_LIFETIME_PRICE_SUBUNITS=<one-time-price-in-paise>
FOUNDING_LIFETIME_ENABLED=true
RAZORPAY_KEY_ID=<live-key-id>
RAZORPAY_KEY_SECRET=<live-key-secret>
RAZORPAY_WEBHOOK_SECRET=<independent-webhook-secret>
CONTACT_EMAIL=hello@planmyvalentine.app
MEDIA_STORAGE_BACKEND=s3
NGINX_BIND_ADDRESS=127.0.0.1
NGINX_PORT=8080
```

Prices are integer subunits (paise for INR) and production refuses to start unless they are explicitly configured. Configure the Razorpay webhook URL as `https://planmyvalentine.app/api/v1/public/payments/razorpay/webhook/` with its own secret. Subscribe to `payment.captured`, `refund.processed`, and the supported `payment.dispute.*` lifecycle events so access can be reconciled after asynchronous capture, refund, or chargeback changes. Also configure production SMTP and a private S3-compatible bucket. Keep `AWS_QUERYSTRING_AUTH=true`. Bucket objects must not be public; serve relationship media through authorized backend views or short-lived signed URLs. Never put secrets in a `VITE_*` variable.

Before every production start, validate interpolation and inspect the rendered service definitions:

```bash
docker compose --env-file .env -f docker-compose.prod.yml config --quiet
docker compose --env-file .env -f docker-compose.prod.yml config --services
```

## Ubuntu VPS deployment

The recommended layout uses Docker Compose for the application and the Ubuntu host's Nginx for TLS termination. A small VPS should have at least 2 GB RAM plus swap; size CPU, memory, disk, worker concurrency, and external storage for observed traffic.

### 1. Prepare the server

Run as a sudo-capable deployment user on a supported Ubuntu LTS release:

```bash
sudo apt update
sudo apt upgrade -y
sudo apt install -y ca-certificates curl git nginx certbot python3-certbot-nginx ufw
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo \"$VERSION_CODENAME\") stable" | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker nginx
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw --force enable
```

Use Docker's current official Ubuntu installation guide if its repository setup changes. Granting membership in the `docker` group is effectively root-level access; either continue to use `sudo docker` or grant it only to a trusted deployment account.

### 2. Deploy the application

```bash
sudo mkdir -p /opt/planmyvalentine
sudo chown "$USER":"$USER" /opt/planmyvalentine
git clone https://github.com/RajeebLochan/planmyvalentine-fullstack.git /opt/planmyvalentine
cd /opt/planmyvalentine
cp .env.example .env
chmod 600 .env
# Edit and verify every production value before continuing.
docker compose --env-file .env -f docker-compose.prod.yml config --quiet
docker compose --env-file .env -f docker-compose.prod.yml up -d --build
docker compose --env-file .env -f docker-compose.prod.yml ps
curl --fail http://127.0.0.1:8080/healthz
```

The one-shot `migrate` service applies migrations and collects Django static files before Gunicorn, Celery, and Nginx become healthy.

### 3. Connect the domain

At the DNS provider, create:

- An `A` record for `@` pointing to the VPS public IPv4 address.
- A `CNAME` record for `www` pointing to `planmyvalentine.app` (or a second `A` record).
- An `AAAA` record only when the VPS has correctly configured public IPv6.

Remove stale conflicting records. DNS propagation can be checked before certificate issuance:

```bash
dig +short planmyvalentine.app A
dig +short www.planmyvalentine.app A
```

Both names must resolve to this VPS, and inbound ports 80/443 must be permitted by the cloud firewall as well as UFW.

### 4. Configure host Nginx and HTTPS

Install the initial HTTP proxy:

```bash
sudo mkdir -p /var/www/certbot
sudo cp nginx/host/planmyvalentine.http.conf /etc/nginx/sites-available/planmyvalentine
sudo ln -s /etc/nginx/sites-available/planmyvalentine /etc/nginx/sites-enabled/planmyvalentine
sudo nginx -t
sudo systemctl reload nginx
```

If the symlink already exists, do not recreate it. Confirm `http://planmyvalentine.app` reaches the app, then request and install the certificate:

```bash
sudo certbot --nginx -d planmyvalentine.app -d www.planmyvalentine.app --redirect
sudo cp nginx/host/planmyvalentine.https.conf.example /etc/nginx/sites-available/planmyvalentine
sudo nginx -t
sudo systemctl reload nginx
sudo certbot renew --dry-run
```

The hardened HTTPS file is intentionally installed only after Certbot creates the referenced certificate paths. It keeps credential-like invitation URLs out of the host access log, canonicalises `www`, and applies the host TLS/security policy. If Certbot created a certificate under a different live-directory name, update both certificate paths before copying the file. Always run `nginx -t` before reload and inspect `/etc/nginx/sites-enabled/planmyvalentine` to confirm it resolves to this hardened configuration. Verify the canonical redirect, cookies, CSP, upload behavior, and external payment/storage domains after changes. Certbot's systemd timer handles renewal; monitor it rather than assuming renewals succeeded.

### 5. Updates and rollback preparation

Back up first, then deploy reviewed revisions:

```bash
cd /opt/planmyvalentine
git pull --ff-only
docker compose --env-file .env -f docker-compose.prod.yml config --quiet
docker compose --env-file .env -f docker-compose.prod.yml build --pull
docker compose --env-file .env -f docker-compose.prod.yml up -d --remove-orphans
docker compose --env-file .env -f docker-compose.prod.yml ps
docker compose --env-file .env -f docker-compose.prod.yml logs --tail=200 web worker beat nginx
```

Pin immutable application image tags or Git revisions for repeatable rollbacks. Database migrations may not be reversible; take a verified backup and read each migration before deploying it.

## PostgreSQL backup and restore

Create a custom-format logical backup on the Ubuntu host:

```bash
cd /opt/planmyvalentine
mkdir -p backups
chmod 700 backups
docker compose --env-file .env -f docker-compose.prod.yml exec -T db \
  sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
  > "backups/planmyvalentine-$(date -u +%Y%m%dT%H%M%SZ).dump"
```

Check it before transferring an encrypted copy off the VPS:

```bash
docker compose --env-file .env -f docker-compose.prod.yml exec -T db \
  sh -c 'pg_restore --list' < backups/<backup-file>.dump | head
```

Practice restores regularly on a separate database/server. For an in-place restore, schedule downtime and verify the exact database target first. The following procedure destroys and recreates the configured application database:

```bash
docker compose --env-file .env -f docker-compose.prod.yml exec -T db \
  sh -c 'printf "Target database: %s\n" "$POSTGRES_DB"'
docker compose --env-file .env -f docker-compose.prod.yml stop nginx web worker beat
docker compose --env-file .env -f docker-compose.prod.yml exec -T db \
  sh -c 'dropdb --maintenance-db=postgres -U "$POSTGRES_USER" --if-exists "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'
docker compose --env-file .env -f docker-compose.prod.yml exec -T db \
  sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --no-privileges' \
  < backups/<backup-file>.dump
docker compose --env-file .env -f docker-compose.prod.yml up -d
```

Database backups do not include uploaded media. Back up the private object-storage bucket (or the `backend_media` volume when local storage is deliberately used), environment/secrets through an approved secret manager, and any provider configuration separately. Define retention, encryption, access controls, restore objectives, and deletion handling before accepting production users.

## Security and privacy operations

Relationship data deserves stricter handling than ordinary profile data:

- Keep production `DEBUG=false`; use exact hosts/origins and secure HttpOnly authentication cookies.
- Keep match responses, personal memory notes, media, exports, and couple data private by default and enforce object-level permissions in the API.
- Store only hashed invitation tokens where practical, expire/revoke invitations, rate-limit public endpoints, and never log PINs or full tokens.
- Purge expired or revoked invitation records after the configured `INVITATION_RETENTION_DAYS` window; align backups and provider logs with the published retention schedule.
- Do not log raw AI prompts or sensitive request bodies. Record bounded usage metadata and provider request IDs instead.
- Strip image metadata where practical, validate type and size server-side, malware-scan uploads at scale, and use private storage with signed access.
- Rotate leaked credentials immediately. Review container/base-image, Python, npm, OS, Nginx, and TLS updates on a regular schedule.
- Restrict staff/admin access, use individual accounts and MFA at infrastructure/providers, retain audit events, and review them.
- Test account deletion, data export, leaving a couple, invitation revocation, private notes, and backup deletion as complete workflows.
- Do not add live location tracking, partner surveillance, or disclose one partner's private match choices.
- Obtain appropriate legal/privacy review for consent text, data retention, cross-border providers, payment processing, and launch-country obligations.

The Nginx request-size limit is only a first layer. Django must independently validate uploads, permissions, and content. Likewise, Nginx rate limits complement—but do not replace—user-aware API throttling.

## Operations checklist

Before launch:

- Run all backend, frontend, and Playwright tests against a staging deployment.
- Confirm the AI provider is server-side, structured responses are validated, arithmetic is recalculated, and mock responses cannot leak into production.
- Verify email sender authentication, password-reset links, invitation expiry/PIN/revocation, webhook signatures, and Celery reminder delivery.
- Exercise database and media restores, data export, account deletion, and secret rotation.
- Check mobile layouts from 320 px, keyboard navigation, reduced motion, screen readers, and WCAG 2.1 AA contrast.
- Run `python manage.py check --deploy`, inspect headers with an external scanner, and monitor application errors without capturing sensitive payloads.

For routine diagnosis:

```bash
docker compose --env-file .env -f docker-compose.prod.yml ps
docker compose --env-file .env -f docker-compose.prod.yml logs --tail=200 web worker beat nginx
docker compose --env-file .env -f docker-compose.prod.yml exec web python manage.py check --deploy
docker compose --env-file .env -f docker-compose.prod.yml exec worker celery -A config inspect ping
```

Never publish `.env`, database dumps, media exports, provider credentials, or raw production logs in issues or support chats.
