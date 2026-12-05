<div align="center">
  <img src="docs/logo/logo.png" alt="Hotel AI logo" width="140" />

# Hotel AI — AI Reception & Hotel Operations Platform
</div>

**Hotel AI** is a full-stack hotel reception and operations application built with **Django**. Guests interact with a tool-using AI reservation agent through **text chat** or **browser voice**, while staff run the front desk from a real-time **operations dashboard** and a comprehensive **REST API**. The application is fully bilingual (**English / Polish**) and ships with a complete booking engine, payments (Stripe), guest accounts with Google sign-in, loyalty points, and production-style Docker deployment.

> **Status:** Alpha / internal prototype. Core flows are live-tested; external integrations (Google Calendar, OpenLine, Twilio) are best-effort and opt-in.

---

## Table of Contents

1. [Features](#features)
2. [Screenshots](#screenshots)
3. [Technology Stack](#technology-stack)
4. [Architecture](#architecture)
5. [Quick Start](#quick-start)
6. [Docker Deployment](#docker-deployment)
7. [AI Provider Setup](#ai-provider-setup)
8. [Testing](#testing)
9. [Project Layout](#project-layout)
10. [Key Routes](#key-routes)
11. [Documentation](#documentation)
12. [User Guide](#user-guide)
13. [Known Limitations](#known-limitations)
14. [License](#license)

---

## Features

### For guests
- **Web booking engine** — search real-time availability, compare room types with per-date pricing, and confirm a reservation in minutes (`/booking/`).
- **AI receptionist (chat)** — a natural-language agent at `/chat/` that can check availability, quote prices, create and modify bookings, answer policy questions, and hand off to staff. Supports conversation summarization for long sessions.
- **Voice receptionist** — the same agent over your microphone at `/voice/`, with streamed voice responses and live transcript.
- **Guest accounts** — email registration plus optional Google single sign-on (django-allauth). A self-service portal at `/accounts/profile/` for bookings, profile, and loyalty balance.
- **Loyalty points** — earned automatically on completed stays (redemption is on the roadmap; see [ROADMAP.md](ROADMAP.md)).

### For staff
- **Operations dashboard** (`/dashboard/`) — occupancy KPIs, live room grid, today's arrivals/departures, and recent booking activity at a glance.
- **Full booking lifecycle** — confirm, modify, cancel, check-in, check-out, and no-show actions with automatic pricing and cancellation-policy calculation.
- **Inventory & pricing management** — room types, rooms, date-based pricing rules, rate plans, promo codes, and surcharges via REST API and Django admin.
- **Front-desk extras** — group bookings, split stays, waitlist, digital keys, pre-arrival messages, and PDF invoices.
- **Daily flash report** — one-page operational summary at `/reports/flash/`.

### Platform
- **Payments** — Stripe PaymentIntents can be attached to bookings (`/api/payments/`), with status polling, webhook support, and cancellation-policy refund estimates (automatic capture/refund execution is not yet wired).
- **Provider failover** — the AI agent switches to fallback providers automatically, with a circuit breaker protecting repeated failures (`ai_providers/factory.py`).
- **Observability** — correlation-ID middleware (`X-Corr-Id` response header) and structured JSON logging on every request.
- **Bilingual** — all guest-facing templates localized for English and Polish.
- **REST API** — ~50 DRF endpoints covering bookings, inventory, pricing, payments, AI configuration, and calendar sync.

---

## Screenshots

Captured during live end-to-end testing (see [Testing](#testing)).

| | |
|---|---|
| ![Landing page](docs/screenshots/01-homepage.png) *Public landing page with room showcase* | ![Booking search](docs/screenshots/02-booking-search-results.png) *Real-time availability search* |
| ![Confirmation form](docs/screenshots/03-booking-confirm-form.png) *Guest details & live pricing* | ![Booking confirmed](docs/screenshots/04-booking-confirmed.png) *Instant booking confirmation* |
| ![AI chat](docs/screenshots/05-chat-reception.png) *AI receptionist chat* | ![Voice reception](docs/screenshots/06-voice-reception.png) *Voice receptionist* |
| ![Staff dashboard](docs/screenshots/07-dashboard.png) *Staff operations dashboard* | ![Guest portal](docs/screenshots/08-account-portal.png) *Guest account portal* |
| ![Landing page in Polish](docs/screenshots/10-landing-polish.png) *Bilingual: the same page in Polish* | ![Dashboard after check-in](docs/screenshots/11-dashboard-checked-in.png) *Room grid after a live check-in* |

---

## Technology Stack

| Layer | Technology | Notes |
|---|---|---|
| Language | Python 3.11 | Matches the Docker image (`python:3.11-slim`) |
| Web framework | Django 4.2.16 | LTS release |
| REST API | Django REST Framework 3.15.2 | Session + Token authentication |
| Database | SQLite (dev) / PostgreSQL 16 (Compose) | Configured via `DATABASE_URL` (dj-database-url) |
| Cache / broker | Redis 7 (Compose service) | Available for deployments; not yet used by app code |
| AI providers | OpenAI 1.40, Anthropic 0.27, Ollama | Runtime-switchable, per-language agent settings |
| Payments | Stripe SDK | PaymentIntents + webhooks, API version 2024-09-30 |
| Auth | django-allauth 65.22.1 | Email + Google OAuth SSO |
| Notifications | Twilio 7.11 (SMS/WhatsApp), SMTP email | Event-driven on booking lifecycle |
| Calendar | Google API client 2.149 | Best-effort booking sync |
| Frontend | Server-rendered templates + vanilla JS | No build step; dark mode included |
| Voice | Web Speech API + streaming turn endpoint | Optional OpenLine telephony integration |
| Static files | WhiteNoise 6.7 | Direct from Django, CDN-ready |
| WSGI server | Gunicorn 23.0 | 3 workers × 4 threads in Docker |
| Testing | pytest 8.2, pytest-django 4.9, pytest-cov, Playwright | 293 tests; human-mimicking E2E script |
| Deployment | Docker (multi-stage), Docker Compose, Nginx, Certbot | Non-root container, `/health/` probe |

---

## Architecture

Business logic lives in service layers (`services.py` per app), not in views. The AI agent is a tool-using loop over swappable provider clients, wrapped in a failover chain with a circuit breaker. Every request carries a correlation ID propagated to logs via `X-Corr-Id`.

```text
 Guest (browser: chat / voice / booking)     Staff (dashboard / admin / API)
        │                                            │
        ▼                                            ▼
 ┌────────────────── Django 4.2 ────────────────────┐
 │  chat · voice · bookings · payments · accounts   │
 │  ai_providers                                    │
 │      │               │                  │        │
 │      ▼               ▼                  ▼        │
 │  AI provider    Stripe / Twilio /    Service     │
 │  chain (OpenAI  Google Calendar      layer + ORM │
 │  → Anthropic → Ollama, circuit breaker)          │
 └──────────────────────────────────────────────────┘
        │
        ▼
  SQLite (dev) / PostgreSQL 16 (prod) · WhiteNoise static · Gunicorn
```

See [DOCUMENTATION.md](DOCUMENTATION.md) Appendix A for the full data-flow diagram and Appendix B for the booking lifecycle state machine.

---

## Quick Start

Requires Python 3.11 (or a compatible version). Without `DATABASE_URL`, Django uses SQLite automatically.

```powershell
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

```sh
# macOS / Linux
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

1. **Migrate and seed** the AI provider configuration:

   ```sh
   python manage.py migrate
   python manage.py seed_providers
   ```

2. **Configure an AI provider** (see [AI Provider Setup](#ai-provider-setup)).

3. **Optionally load demo data** — sample rooms, pricing rules, rate plans, promo codes, and one demo booking:

   ```sh
   python manage.py seed_data
   ```

   > ⚠️ `seed_data` is for fresh development databases only: re-running it deletes and recreates inventory and bookings.

4. **Run the server** and open [http://localhost:8000/](http://localhost:8000/):

   ```sh
   python manage.py runserver
   ```

Key pages: landing `/` · dashboard `/dashboard/` · chat `/chat/` · voice `/voice/` · booking `/booking/`.

## Docker Deployment

The development Compose file defines `web`, PostgreSQL 16, and Redis 7 services:

```sh
cp .env.example .env
docker compose up --build
```

The web container applies migrations, collects static files, and seeds AI provider settings on startup (see `entrypoint.sh`). The app is exposed at [http://localhost:8888/](http://localhost:8888/). To load demo data into the running container:

```sh
docker compose exec web python manage.py seed_data
```

`docker-compose.prod.yml` adds Nginx, Certbot (TLS), resource limits, and health checks for production-style deployment. **Note:** if you point Django at the Compose PostgreSQL service, add a PostgreSQL driver (e.g. `psycopg[binary]`) to the image — `requirements.txt` currently ships without one because the default setup uses SQLite.

## AI Provider Setup

The `seed_providers` management command configures the agent to use **Ollama** with `qwen2.5:3b` for both English and Polish:

```sh
ollama pull qwen2.5:3b
```

Alternatively, create an active `AIProvider` + `AgentSettings` pair in Django (admin or `/api/ai/`) for **OpenAI** or **Anthropic**, supplying credentials through environment variables (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY` — see `.env.example`). Never commit real credentials. When the primary provider is unreachable, the agent fails over down the configured provider chain; if every provider fails, guests see a graceful "service unavailable" message.

## Testing

```sh
python -m pytest            # full suite (293 tests)
python -m pytest --cov      # with coverage report
```

The suite covers bookings, the AI agent and providers, accounts, chat, and voice. A small number of pre-existing failures are known: one `django-openline` packaging test and two voice history tests (tracked for cleanup).

For end-to-end, human-mimicking testing there is a standalone Playwright script that drives the real application like a person would — searching availability, completing a booking, chatting with the receptionist, signing in as staff, and checking the guest in — with assertions, video recording, and screenshot capture:

```sh
pip install playwright && playwright install chromium
python manage.py runserver                            # terminal 1
python playwright_tests/mimic_human_booking_flow.py   # terminal 2 (19 assertions)
```

It covers 12 stages: health probe, landing page, EN→PL language switch, availability search, room selection with live pricing, guest details + confirmation, AI chat (reply or graceful fallback), voice page, staff sign-in, dashboard, a live front-desk check-in (arrival badge flips to *Checked-in*), and the guest portal/admin. Every screenshot in [docs/screenshots/](docs/screenshots/) is produced by this test, so the docs can be regenerated any time with one command.

## Project Layout

```text
hotel_ai/
├── accounts/             Guest profiles, account portal, booking linking
├── ai_providers/         Provider clients, failover/circuit breaker, reservation agent
├── bookings/             Inventory, pricing, reservations, REST API, reporting
├── payments/             Stripe PaymentIntents, status, webhooks
├── calendar_integration/ Google Calendar synchronization
├── chat/                 Text conversation interface
├── voice/                Voice conversation and OpenLine handling
├── middleware.py         Correlation-ID middleware (X-Corr-Id)
├── correlation_id.py     Structured-logging filter
├── settings.py           Django settings
└── urls.py               Root routes and health endpoint
templates/                Dashboard, guest, chat, voice, and booking pages
django-openline/          OpenLine integration package (editable install)
playwright_tests/         Human-mimicking end-to-end browser flow
docs/logo/                App logo, alternates, and favicon source
docs/screenshots/         Live-tested application screenshots
static/logo/              Favicon and logo served with the app
nginx/                    Production Nginx configuration
```

## Project Map

The map below is generated from the repository's knowledge graph (via [graphify](https://github.com/Graphify-Labs/graphify), parsed locally with tree-sitter — no LLM, nothing leaves the machine).

**Graph stats:** 143 code files · 1,725 nodes · 4,130 edges · **0 circular import dependencies**

```mermaid
graph LR
  subgraph Django project — hotel_ai/
    core["settings.py · urls.py · middleware.py"]
    bookings["bookings\ninventory · pricing · reservations · REST API"]
    agent["ai_providers\nreservation agent · provider failover"]
    chat["chat\ntext interface"]
    voice["voice\nvoice interface"]
    accounts["accounts\nguest portal · profiles"]
    payments["payments\nStripe PaymentIntents"]
    calendar["calendar_integration\nGoogle Calendar sync"]
  end
  ui["templates\nEN/PL guest & staff pages"]
  openline["django-openline\nOpenLine integration"]

  chat -->|agent turns| agent
  voice -->|agent turns| agent
  chat -->|bookings| bookings
  voice -->|bookings| bookings
  agent -->|availability · create booking| bookings
  accounts <-->|booking linking| bookings
  calendar -->|sync bookings| bookings
  voice -->|webhooks| openline
  core -->|routing| bookings
  ui -.->|renders| bookings
```

### Architectural hubs (god nodes)

The most connected nodes — where a change ripples widest:

| Node | Edges | Role |
|---|---|---|
| `Booking` | 112 | Central domain model — every app touches it |
| `ReservationAgent` | 106 | The tool-using AI agent |
| `Client` | 93 | Guest identity across bookings, accounts, chat, voice |
| `RoomType` | 68 | Inventory anchor for pricing and availability |
| `create_booking()` | 60 | The one service function all booking paths funnel through |
| `Room` | 59 | Physical inventory |
| `Conversation` | 51 | Chat/voice session state |
| `BookingStatus` | 44 | Lifecycle state machine |
| `AIProvider` | 41 | Provider configuration model |
| `BaseAIProvider` | 40 | Provider client contract |

### Interactive map

`graphify-out/GRAPH_TREE.html` is a self-contained, collapsible D3 tree of the whole codebase — open it in a browser to explore every module, class, and function and what connects to it.

### Regenerating the map

```sh
pip install graphifyy
cd <repository root>            # outputs land in ./graphify-out/
graphify extract . --code-only --no-cluster   # rebuild graph.json from AST (no API key needed)
graphify tree --label "Hotel AI"              # rebuild the interactive GRAPH_TREE.html
graphify god-nodes --top 10                   # architectural hubs
graphify cycles                               # circular import check
```

## Key Routes

| Route | Purpose |
|---|---|
| `/` | Landing page with room showcase |
| `/booking/`, `/booking/confirm` | Public booking engine and confirmation |
| `/chat/`, `/voice/` | AI receptionist (text and voice) |
| `/dashboard/` | Staff operations dashboard |
| `/accounts/profile/` | Guest account portal |
| `/login/`, `/signup/`, `/google/login/` | Authentication (email + Google SSO) |
| `/admin/` | Django administration |
| `/api/` | Bookings, inventory, pricing, availability, invoices, loyalty (~45 endpoints) |
| `/api/payments/` | Stripe payment intents, status, and webhooks |
| `/api/ai/`, `/api/calendar/` | AI provider config, calendar sync |
| `/reports/flash/` | Daily operations flash report |
| `/integrations/openline/` | OpenLine voice/webhook integration |
| `/health/` | Health probe with database connectivity status |

## Documentation

- **[DOCUMENTATION.md](DOCUMENTATION.md)** — detailed technical documentation: architecture, domain models, REST API reference, AI provider system, voice/chat, calendar integration, email/templates, testing, deployment, and security notes (Appendix A: data-flow diagram; Appendix B: booking lifecycle state machine).
- **[USER_GUIDE.md](USER_GUIDE.md)** — step-by-step guide for guests and staff (also summarized below).
- **[ROADMAP.md](ROADMAP.md)** — current state and prioritized future work.

## User Guide

A full walkthrough lives in [USER_GUIDE.md](USER_GUIDE.md). Quick reference:

### Getting started as a guest
1. Open the site and switch language (English/Polski) or theme from the header.
2. **Book a Room** to search dates and guests; pick a room type and confirm with your details — you receive a booking reference instantly.
3. Or **chat with the AI receptionist**: ask *"Do you have a double room available this weekend?"* and it will search, quote, and can create the booking for you. Prefer talking? Use **Voice Call** and speak naturally.

### Managing your stay
- **Sign up / Sign in** (email or Google) to access `/accounts/profile/`: view and manage bookings, update your profile, and track loyalty points.
- Loyalty points are earned automatically on completed stays (redemption for discounts is planned, not yet active).
- Booking confirmations, reminders, and invoices (PDF) arrive by email; SMS/WhatsApp notifications when configured.

### For staff
- Sign in with a staff account and open **`/dashboard/`**: occupancy KPIs, the room grid, and today's arrivals/departures.
- From the dashboard (or REST API / admin) perform lifecycle actions: **confirm, check in, check out, cancel, no-show, modify**. Cancellation policies are calculated automatically, and Stripe payment intents can be attached to bookings (capture/refund automation is on the roadmap).
- Use **`/reports/flash/`** for the daily operations summary and **`/admin/`** for inventory, pricing rules, rate plans, and promo-code management.

### Troubleshooting
- **Chat/voice replies fail** — no AI provider is reachable; configure OpenAI/Anthropic credentials or start Ollama (see [AI Provider Setup](#ai-provider-setup)). Guests see a polite unavailable message meanwhile.
- **Voice page doesn't listen** — browser microphone permission is required; use Chrome/Edge over `localhost` or HTTPS.
- **Resetting demo data** — `python manage.py seed_data` (destructive; dev only).

## Known Limitations

- **Alpha quality**: the AI agent's tool loop parses model JSON output rather than native function calling (native function calling is used for summarization on OpenAI only).
- **Redis** is defined in Compose but not yet consumed by Django (no cache/session backend configured).
- **PostgreSQL driver** is not in `requirements.txt`; SQLite is the default, so Compose Postgres needs a driver added before use.
- **Payments tests** are not yet written for the `payments` app.
- Google Calendar, Google SSO, Twilio, and OpenLine require external credentials and are best-effort by design.

## License

Internal prototype; no license has been assigned yet.
