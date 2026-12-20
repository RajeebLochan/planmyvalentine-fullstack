<div align="center">

# 💞 PlanMyValentine

### Plan beautiful moments together.

A privacy-first planner for couples. AI-built date plans, a private "find the yes you share" match game, surprise invitations, milestone reminders and a shared memory garden, all in one calm space.

[![CI](https://github.com/RajeebLochan/planmyvalentine-fullstack/actions/workflows/ci.yml/badge.svg)](https://github.com/RajeebLochan/planmyvalentine-fullstack/actions/workflows/ci.yml)
![React](https://img.shields.io/badge/React_19-20232A?logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Django](https://img.shields.io/badge/Django_5.2-092E20?logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL_16-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis_7-DC382D?logo=redis&logoColor=white)
![Docker](https://img.shields.io/badge/Docker_Compose-2496ED?logo=docker&logoColor=white)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

<br/>

<img src="docs/screenshots/landing.png" alt="PlanMyValentine landing page" width="900"/>

</div>

---

## ✨ Why PlanMyValentine?

"What should we do this weekend?" is a small question that often ends in scrolling, guessing and settling. PlanMyValentine turns **a budget, a free evening and what you both love** into a plan you can actually follow, with times, travel, costs, backups and the little touches that make it feel personal.

It's built for ordinary evenings as much as big occasions. It's built for every kind of couple, and it's **private by default**: your partner never sees what you skipped, and nothing about your relationship is shared without consent.

> Launch city: **Bhubaneswar, India** 🇮🇳. Cities, currencies and time zones are configurable.

---

## 🖼️ A look inside

<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/dashboard.png" alt="Dashboard"/>
      <p align="center"><b>Your little corner</b>: what's next, your partner, and recent memories at a glance.</p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/plan.png" alt="AI date plan"/>
      <p align="center"><b>AI date plans</b>: a timed itinerary with costs, travel, backups and "little thoughtful extras".</p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/wizard.png" alt="Planning wizard"/>
      <p align="center"><b>Six-step planner</b>: occasion, mood, budget and timing, saved as you go.</p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/match.png" alt="Private match"/>
      <p align="center"><b>Private match</b>: both partners answer separately; only mutual "yes" picks are revealed.</p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/milestones.png" alt="Milestones"/>
      <p align="center"><b>Milestones</b>: anniversaries and firsts with in-app and email reminders.</p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/memories.png" alt="Memories"/>
      <p align="center"><b>Memory garden</b>: turn a finished date into a shared story, with private notes kept separate.</p>
    </td>
  </tr>
</table>

### 📱 Mobile-first

<p align="center">
  <img src="docs/screenshots/mobile-landing.png" alt="Mobile landing" width="260"/>
  &nbsp;&nbsp;
  <img src="docs/screenshots/mobile-dashboard.png" alt="Mobile dashboard" width="260"/>
  &nbsp;&nbsp;
  <img src="docs/screenshots/mobile-plan.png" alt="Mobile plan" width="260"/>
</p>

---

## 🚀 Features

| | Feature | What it does |
|---|---|---|
| 🪄 | **AI date planning** | Structured, budget-aware itineraries from the OpenAI Responses API. Every response is validated and the arithmetic is recalculated on the server. A mock provider keeps development and CI offline. |
| 💞 | **Private partner match** | A small game for two: react to food, places, moods and timing on your own. Only mutual likes and maybes are revealed. |
| 💌 | **Surprise invitations** | Shareable invitation links with optional PIN, expiry and revocation. Tokens are stored hashed, and the recipient RSVPs in one tap. |
| 🎁 | **Milestones & reminders** | Anniversaries and personal firsts, with reminders delivered by Celery workers. |
| 📸 | **Memories** | Turn a completed plan into a memory with a story, a favourite moment and photos in private storage. |
| 🧮 | **Free tools** | Anniversary calculator, relationship-days counter, random and budget date ideas, and a romantic-message helper. No account needed. |
| 👥 | **Couple space** | Invite your partner. Both people have equal control of the shared space, and either can leave it. |
| 💳 | **Premium** | Razorpay payments (INR), founding lifetime plan, and webhook-reconciled refunds and disputes. |
| 📅 | **Calendar export** | Add any plan to your calendar in one click. |

---

## 🏗️ Architecture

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

The browser never receives OpenAI, database, email, storage or payment secrets. In production only ports 80 and 443 are public; PostgreSQL and Redis stay on a private Docker network.

### Tech stack

| Layer | Tools |
|---|---|
| **Frontend** | React 19, TypeScript, Vite 7, Tailwind CSS, TanStack Query, React Router 7, React Hook Form + Zod, Framer Motion, Radix UI, Lucide icons |
| **Backend** | Django 5.2, Django REST Framework, SimpleJWT (HttpOnly cookies), drf-spectacular (OpenAPI), Celery + Redis, django-storages (S3) |
| **AI** | OpenAI Responses API with structured output, plus a deterministic mock provider |
| **Data** | PostgreSQL 16, Redis 7 |
| **Infra** | Docker Compose (dev + prod), Nginx gateway, Let's Encrypt, GitHub Actions CI |
| **Testing** | Pytest, Ruff, Vitest + Testing Library, Playwright (mobile + desktop) |

### Repository layout

```text
PlanMyValentine/
├── backend/                  Django, DRF, Celery, domain services and tests
│   ├── apps/core/            Couples, plans, matches, invitations, milestones, memories, payments
│   ├── apps/ai_services/     AI provider abstraction (OpenAI + mock)
│   └── config/               Settings, URLs, Celery app
├── frontend/                 React + TypeScript + Vite app, unit and e2e tests
├── nginx/                    Production gateway image and host/VPS configs
├── docs/                     Deployment guide and screenshots
├── .github/workflows/ci.yml  Backend + frontend CI
├── docker-compose.yml        Development stack
└── docker-compose.prod.yml   Production stack
```

---

## ⚡ Quick start

### Option 1: Try the UI in 30 seconds (no backend)

The frontend ships a demo mode that keeps all data in local storage, with a sample couple already set up:

```bash
cd frontend
npm ci
VITE_DEMO_MODE=true npm run dev      # PowerShell: $env:VITE_DEMO_MODE="true"; npm run dev
```

Open <http://localhost:5173>. Demo mode is for UI exploration and tests only; never use it in a production build.

### Option 2: Full stack with Docker

**Prerequisites:** Docker Desktop / Engine with Compose v2.

```bash
git clone https://github.com/RajeebLochan/planmyvalentine-fullstack.git
cd planmyvalentine-fullstack
cp .env.example .env                 # PowerShell: Copy-Item .env.example .env
docker compose up --build
```

`AI_PROVIDER=mock` is the default, so no OpenAI key is needed to get started. Then:

| Service | URL |
|---|---|
| React app | <http://localhost:5173> |
| REST API | <http://localhost:8000/api/v1/> |
| Django admin | <http://localhost:8000/admin/> |
| Swagger UI | <http://localhost:8000/api/docs/> |
| ReDoc | <http://localhost:8000/api/redoc/> |

Create an admin user and load the demo data:

```bash
docker compose exec backend python manage.py createsuperuser
docker compose exec backend python manage.py seed_initial_data
```

The `Makefile` has shortcuts for common tasks (`make up`, `make test`, `make lint`, `make backup`, …). Run `make help` to list them.

---

## 🧪 Testing

```bash
# Backend
cd backend
ruff check . && ruff format --check .
python manage.py check
pytest -q

# Frontend
cd frontend
npm run lint
npm test
npm run build
npx playwright install --with-deps chromium
npm run test:e2e      # register → plan → invite → RSVP → memory, on mobile + desktop
```

GitHub Actions runs all of this, against real PostgreSQL and Redis, on every push and pull request to `main`.

---

## 🌍 Deployment

The full guide is in **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)**. It covers native development, production environment variables, Ubuntu VPS setup, DNS and HTTPS with Certbot, updates and rollback, PostgreSQL backup and restore, and the security checklist.

---

## 🔐 Privacy & security principles

Relationship data deserves more care than ordinary profile data:

- **No partner surveillance.** No live location tracking, and one partner's private match choices are never shown to the other.
- **Private by default.** Memories, notes, media and match responses are protected by object-level permissions.
- **Secrets stay on the server.** Only `VITE_*` values reach the browser, and they never hold secrets.
- **Safer invitations.** Tokens are stored hashed, can carry a PIN, expire, can be revoked, and are kept out of access logs.
- **Careful AI logging.** Raw prompts and sensitive request bodies are never logged; only bounded usage metadata is stored.
- **Hardened uploads.** Type and size are checked on the server, image metadata is stripped, and files go to private storage with signed URLs.
- **Your data, your call.** Data export, account deletion and leaving a couple are complete workflows.

Found a vulnerability? Please open a private security advisory on GitHub instead of a public issue.

---

## 🤝 Contributing

Contributions are welcome:

1. Fork the repo and create a branch: `git checkout -b feat/your-idea`
2. Make your change, with tests
3. Run the lint and test commands above
4. Open a pull request describing what changed and why

---

## 📄 License

Released under the [MIT License](LICENSE). You're free to use, modify and distribute this code, including commercially, as long as the copyright notice is kept.

---

<div align="center">

Made with 💗 in Bhubaneswar · by [Rajeeb Lochan](https://github.com/RajeebLochan)

<sub>If this project made you smile, consider giving it a ⭐</sub>

</div>
