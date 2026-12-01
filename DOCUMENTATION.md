# Hotel-AI-Claude — Detailed Application Documentation

**Version:** Alpha (Django 6.1.3 / Python 3.11)  
**Last Updated:** 2026-12-01

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Project Structure](#2-project-structure)
3. [Configuration](#3-configuration)
4. [Domain Models](#4-domain-models)
5. [REST API Reference](#5-rest-api-reference)
6. [AI Provider System](#6-ai-provider-system)
7. [Voice & Chat System](#7-voice--chat-system)
8. [Calendar Integration](#8-calendar-integration)
9. [Email & Notifications](#9-email--notifications)
10. [Frontend Templates](#10-frontend-templates)
11. [Testing](#11-testing)
12. [Deployment](#12-deployment)
13. [Security Considerations](#13-security-considerations)
14. [Known Issues & Workarounds](#14-known-issues--workarounds)

---

## 1. Architecture Overview

Hotel-AI-Claude is a Django-based hotel reception and operations application with an AI-powered reservation agent accessible via chat and voice. The architecture follows these principles:

- **Service Layer Pattern**: Business logic lives in `services.py` files, not views
- **Multi-Language Support**: English and Polish with template localization
- **Extensible AI Providers**: OpenAI, Anthropic, and Ollama with runtime switching
- **Event-Driven Comms**: Email, SMS, WhatsApp notifications on booking lifecycle events
- **Progressive Enhancement**: Core features work without external services; integrations are best-effort

### Technology Stack

| Component | Technology |
|-----------|------------|
| Backend | Django 6.1.3 + Django REST Framework 3.15.2 |
| Database | SQLite (dev) / PostgreSQL 16 (production) |
| Cache | Redis 7 (optional) |
| WSGI | Gunicorn 23.0.0 with WhiteNoise |
| Auth | django-allauth 65.22.1 (Google OAuth SSO) |
| CORS | django-cors-headers 4.3.1 |
| API Docs | DRF browsable API (production uses plain JSON) |
| Tests | pytest + pytest-django + Playwright |
| CI | Manual (no GitHub Actions yet) |

---

## 2. Project Structure

```
hotel-ai-claude/
├── hotel_ai/                    # Main Django app
│   ├── __init__.py
│   ├── settings.py              # All configuration
│   ├── urls.py                  # Root URL configuration
│   ├── wsgi.py                  # WSGI application entry point
│   │
│   ├── bookings/                # Core business domain
│   │   ├── models.py            # Room, Booking, Client, DigitalKey, etc.
│   │   ├── serializers.py       # DRF serializers for all endpoints
│   │   ├── views.py             # API views (APIViews + function views)
│   │   ├── services.py          # Business logic layer
│   │   ├── emails.py            # Email templates and sending
│   │   ├── sms.py               # Twilio SMS/WhatsApp integration
│   │   ├── invoices.py          # PDF invoice generation
│   │   ├── urls.py              # API routes
│   │   ├── admin.py             # Django admin customizations
│   │   └── migrations/          # 20 migration files
│   │
│   ├── accounts/                # Guest accounts portal
│   │   ├── models.py            # UserProfile extension
│   │   ├── views.py             # Profile, password change
│   │   ├── urls.py              # Account routes
│   │   └── context_processors.py # Language/context helpers
│   │
│   ├── ai_providers/            # AI agent backend
│   │   ├── models.py            # AIProvider, AgentSettings, Conversation
│   │   ├── base.py              # BaseAIProvider abstract class
│   │   ├── openai_provider.py   # OpenAI API implementation
│   │   ├── anthropic_provider.py # Anthropic API implementation
│   │   ├── ollama_provider.py    # Ollama self-hosted implementation
│   │   ├── factory.py           # Provider factory pattern
│   │   ├── agent.py             # Reservation agent tool loop
│   │   ├── serializers.py       # Provider/settings serializers
│   │   └── urls.py              # AI config API routes
│   │
│   ├── calendar_integration/    # Google Calendar sync
│   │   ├── models.py            # RoomCalendar
│   │   ├── services.py          # sync_booking()
│   │   └── urls.py              # Calendar API routes
│   │
│   ├── chat/                    # Text conversation UI
│   │   ├── views.py             # Chat page rendering
│   │   └── urls.py
│   │
│   ├── voice/                   # Voice conversation + OpenLine
│   │   ├── views.py             # Voice call page, SSE stream
│   │   ├── conversation.py      # Voice session management
│   │   ├── services.py          # STT/TTS orchestration
│   │   └── openline_handlers.py # Webhook processing
│   │
│   ├── bookings/urls.py         # Bookings API routes
│   └── ai_providers/urls.py     # AI config routes
│
├── templates/                   # HTML templates
│   ├── index.html               # Landing page
│   ├── dashboard/index.html     # Staff dashboard
│   ├── bookings/booking.html    # Booking form
│   ├── bookings/confirm.html    # Booking confirmation
│   ├── bookings/admin.html      # Admin booking management
│   ├── chat/index.html          # Chat interface
│   ├── voice/call.html          # Voice call interface
│   ├── accounts/profile.html    # Guest profile
│   ├── accounts/password_change.html
│   ├── accounts/debug_logs.html
│   └── accounts/base.html       # Auth layout
│
├── static/                      # Static assets
│   ├── css/flatpickr.css        # Date picker styles
│   └── js/flatpickr*.js         # Flatpickr date picker
│
├── locale/                      # i18n translation files
│   └── pl/LC_MESSAGES/django.po # Polish translations
│
├── playwright_tests/            # Playwright e2e tests
│   └── mimic_human_booking_flow.py
│
├── nginx/                       # Nginx config (production)
├── ssl/                         # Self-signed certs (local HTTPS)
│
├── Dockerfile                   # Multi-stage build
├── docker-compose.yml           # Development stack
├── docker-compose.prod.yml      # Production stack
├── entrypoint.sh                # Container entrypoint
│
├── requirements.txt             # Python dependencies
├── conftest.py                  # pytest fixtures
├── pytest.ini                   # Test configuration
└── README.md                    # Quick start guide
```

---

## 3. Configuration

### Environment Variables

All secrets come from `.env` (see `.env.example`). Critical variables:

| Variable | Required | Description |
|----------|----------|-------------|
| `DJANGO_SECRET_KEY` | Yes* | Django secret key (*uses insecure default for dev) |
| `DJANGO_DEBUG` | No | "1" = debug mode (default: 1) |
| `DATABASE_URL` | No | PostgreSQL connection string; falls back to SQLite |
| `OPENAI_API_KEY` | Optional | OpenAI API key for AI agent |
| `ANTHROPIC_API_KEY` | Optional | Anthropic API key for AI agent |
| `OLLAMA_BASE_URL` | No | Self-hosted Ollama endpoint (default: http://localhost:11434) |
| `GOOGLE_OAUTH_CLIENT_ID` | Optional | Google OAuth for social login |
| `GOOGLE_OAUTH_CLIENT_SECRET` | Optional | Google OAuth secret |
| `TWILIO_ACCOUNT_SID` | Optional | Twilio SID for SMS/WhatsApp |
| `TWILIO_AUTH_TOKEN` | Optional | Twilio auth token |
| `OPENLINE_BASE_URL` | Optional | OpenLine telephony service URL |
| `OPENLINE_API_KEY` | Optional | OpenLine API key |

### Django Settings Highlights (`hotel_ai/settings.py`)

```python
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Europe/Warsaw"
USE_I18N = True
USE_TZ = True

# Default database: SQLite with 600s connection max age
DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
    )
}

# REST Framework defaults
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticatedOrReadOnly"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
}
```

### Key Settings Decisions

- **CORS wide-open**: `CORS_ALLOW_ALL_ORIGINS = True` (acceptable for internal tool)
- **CSRF trusted origins**: Only localhost:8000, localhost:3000, and 127.0.0.1:8000
- **Allauth password change**: `ACCOUNT_LOGOUT_ON_PASSWORD_CHANGE = False` (prevents session invalidation issues)
- **iCal timezone**: Europe/Warsaw; all dates are timezone-aware but stored as naive dates

---

## 4. Domain Models

### Room Management

```
RoomType → has many → Room
├── RoomType: name, description, base_price_per_night, capacity, amenities
└── Room: room_number (unique), room_type FK, floor, is_active
```

### Pricing Engine

```
RoomType → has many → PricingRule
PricingRule: room_type FK, name, starts_at, ends_at, price_per_night, priority
├── Rules evaluated by priority (lower number = higher priority)
└── First matching rule wins; falls back to base_price_per_night
```

### Booking Lifecycle

```
Client ←→ Booking ←→ Room
           ←→ RatePlan (optional)
           ←→ PricingRule (snapshot at booking time)
           ←→ GroupBooking (parent group, optional)
           ←→ SplitStay (parent split stay, optional)

BookingStatus: pending → confirmed → checked_in → checked_out
                             ↓
                        cancelled / no_show
```

**Key Booking fields:**
- `check_in`, `check_out`: Stay dates
- `guests`: Number of guests (validated against room capacity)
- `total_price`: Computed at creation using pricing rules
- `early_check_in`, `late_check_out`: Optional time fields for surcharge calculation
- `source`: "chat" | "voice" | "web" | "admin"
- `id_document_filename`: Stored filename of uploaded ID document
- `promo_codes`: ManyToMany to PromoCode
- `promo_code`: CharField for display/re-application after modification

### Notification Types

```
Notification.Type:
├── CONFIRMED
├── REMINDER
├── CHECKED_IN
├── CANCELLED
├── MODIFIED
├── SPLIT_STAY_CREATED
├── SPLIT_STAY_SEGMENT_ADDED
└── GROUP_SPLIT_NOTIFICATION
```

### Loyalty Points

```
LoyaltyPoint: client FK, booking FK (nullable), points (+/-), action (earned/redeemed)
├── Earned on check-out: min(nights × LOYALTY_POINTS_PER_NIGHT, LOYALTY_MAX_POINTS)
├── Configurable: LOYALTY_POINTS_PER_NIGHT (default 50), LOYALTY_MAX_POINTS (default 1000)
└── Client.loyalty_balance property: earned - redeemed
```

### Digital Keys

```
DigitalKey: OneToOneField → Booking
├── code: random 8-char URL-safe token (generated on save if empty)
├── Status: active → invalidated | expired
└── invalidate(): marks key as invalidated with timestamp
```

### Group Bookings & Split Stays

```
GroupBooking:
├── client FK, name, total_rooms, total_price, notes
├── bookings FK (ManyToMany via Booking.group_booking)
└── split_stay FK (partial stay within group)

SplitStay:
├── client FK, name, total_nights, total_price, notes
├── segments FK (via Booking.split_stay)
└── update_totals(): recalculates from associated bookings
```

### Early/Late Surcharge Rules

```
EarlyLateSurcharge: room_type FK, surcharge_type, time_threshold, amount, currency
├── EARLY_CHECK_IN: guest arrives before threshold → charge applies
├── LATE_CHECK_OUT: guest leaves after threshold → charge applies
└── Applied at booking creation or via POST /api/bookings/<id>/surcharges/
```

---

## 5. REST API Reference

Base URL: `http://127.0.0.1:8000/api`

### Health Check

```
GET /health/
Response: {"status": "ok", "service": "hotel-ai-claude", "database": "ok"}
```

### Room Types & Rooms

```
GET  /api/room-types/                          # List all room types
GET  /api/rooms/                               # List active rooms
PATCH /api/rooms/bulk-update/                  # Bulk update rooms (requires auth)
```

### Availability & Pricing

```
GET  /api/availability/?check_in=YYYY-MM-DD&check_out=YYYY-MM-DD&guests=2
POST /api/availability/                        # JSON body with same params
GET  /api/pricing/?room_type=double&check_in=...&check_out=...
POST /api/pricing/                             # JSON body with same params
GET  /api/availability/stream/                 # SSE stream of availability changes
```

### Bookings CRUD

```
GET    /api/bookings/                          # List all bookings
GET    /api/bookings/<pk>/                     # Retrieve booking
POST   /api/bookings/create/                   # Create new booking
POST   /api/bookings/<pk>/cancel/              # Cancel booking
POST   /api/bookings/<pk>/check-in/            # Check in
POST   /api/bookings/<pk>/check-out/           # Check out
POST   /api/bookings/<pk>/no-show/             # Mark no-show
POST   /api/bookings/<pk>/modify/              # Modify dates/guests
PATCH  /api/bookings/<pk>/pre-arrival/         # Update estimated arrival/special requests
POST   /api/bookings/<pk>/pre-arrival/         # Upload ID document
GET    /api/bookings/<pk>/invoice/             # Download PDF invoice
GET    /api/bookings/<pk>/activity/            # Activity log (status timeline)
GET    /api/bookings/<pk>/cancel-estimate/     # Refund estimate before cancellation
POST   /api/bookings/<pk>/apply-promo/         # Apply promo code
POST   /api/bookings/<pk>/key/                 # Issue digital key
POST   /api/bookings/<pk>/surcharges/          # Apply early/late times
```

### Promotional Codes

```
GET  /api/promo-codes/<code>/check/?check_in=YYYY-MM-DD  # Validate code
```

### Rate Plans

```
GET  /api/rate-plans/                            # List all rate plans
GET  /api/rate-plans/by-room-type/?room_type=<name>&check_in=...&nights=3
```

### Notifications

```
GET  /api/notifications/?client=<id>&unread=1    # List notifications (filter unread)
POST /api/notifications/<pk>/read/               # Mark as read (body: {"all": true})
```

### Loyalty Points

```
GET  /api/loyalty/balance/?client=<id>           # Balance + recent history
```

### Group Bookings

```
GET    /api/group-bookings/?client=<id>          # List for client
GET    /api/group-bookings/<pk>/                 # Detail with segments
POST   /api/group-bookings/create/               # Create group booking
```

### Waitlist

```
GET    /api/waitlist/list/?client=<id>           # List entries for client
GET    /api/waitlist/<pk>/                       # Get entry detail
POST   /api/waitlist/                            # Add to waitlist
POST   /api/waitlist/<pk>/                       # Cancel or mark as booked (action: cancel|book)
POST   /api/waitlist/check/                      # Trigger availability check
```

### Digital Keys

```
GET  /api/digital-keys/<pk>/                     # Get key detail
POST /api/digital-keys/<pk>/                     # Invalidate key
```

### Surcharges

```
GET  /api/surcharges/estimate/?room_type=<id>&check_in_time=HH:MM&check_out_time=HH:MM
```

### Split Stays

```
GET    /api/split-stays/list/?client=<id>        # List splits for client
GET    /api/split-stays/<pk>/                    # Detail with segments
POST   /api/split-stays/                         # Create split stay
```

### Reports (Staff Dashboard)

```
GET  /api/reports/flash/?date=YYYY-MM-DD         # Daily flash report
GET  /api/calendar/export/                       # iCal .ics export (download)
GET  /calendar/calendars/                        # List configured calendars
POST /api/calendar/sync/<booking_id>/            # Re-sync booking to calendar
```

### Admin Pages (Non-API)

```
GET  /dashboard/                 # Staff dashboard with room grid
GET  /booking/                   # Booking form (guest-facing)
GET  /booking/confirm            # Booking confirmation page
GET  /api/admin/                 # Booking admin interface
GET  /api/admin/export/          # CSV export of bookings
GET  /api/feed/                  # iCal feed endpoint
```

### Authentication

- Session authentication via allauth (standard Django login)
- Token authentication available for API clients
- Most endpoints use `AllowAny`; protected endpoints require `IsAuthenticated`

---

## 6. AI Provider System

### Architecture

```
AgentSettings (per language)
├── provider → AIProvider        # Main chat/voice provider
├── stt_provider → AIProvider   # Speech-to-text provider
└── tts_provider → AIProvider   # Text-to-speech provider

AIProvider
├── provider_type: openai | anthropic | ollama
├── model: "gpt-4o-mini" | "claude-3-haiku" | "llama3.1:8b"
├── api_key: (empty = use env var)
├── base_url: (override, mainly for Ollama)
├── timeout_seconds: (raised to 120s for local models)
└── extra_config: JSON field for provider-specific options
```

### Provider Implementations

**OpenAI Provider** (`openai_provider.py`):
- Uses official `openai` SDK
- Supports gpt-4o, gpt-4o-mini, whisper-1
- Function calling via native tool definitions

**Anthropic Provider** (`anthropic_provider.py`):
- Uses official `anthropic` SDK
- Supports claude-3-haiku, claude-3-sonnet
- Tool use via NativeToolUseBlock format

**Ollama Provider** (`ollama_provider.py`):
- HTTP calls to local Ollama API at `/api/chat`
- Important: pin `localhost` to `127.0.0.1` to avoid IPv6 resolution hang
- Default timeout 120s (longer than cloud providers due to local inference)

### Agent Conversation Loop (`agent.py`)

The reservation agent uses a tool-calling loop:
1. Build system prompt with hotel context (room types, pricing, policies)
2. Call LLM with current conversation history
3. If LLM returns a tool call, execute it via registered handlers
4. Append tool result and continue until LLM responds with final text
5. Save all messages to `Conversation` + `Message` models

### API Endpoints

```
GET    /api/ai/providers/                    # List providers
POST   /api/ai/providers/                    # Create provider
GET    /api/ai/providers/<pk>/               # Get provider
PUT    /api/ai/providers/<pk>/               # Update provider
DELETE /api/ai/providers/<pk>/               # Delete provider
GET    /api/ai/agent-settings/               # List agent settings
POST   /api/ai/agent-settings/               # Create agent settings
GET    /api/ai/agent-settings/<pk>/          # Get/update/delete agent settings
```

---

## 7. Voice & Chat System

### Chat Interface (`/chat/`)

- WebSocket-like polling via SSE (Server-Sent Events)
- Messages saved to `Conversation` + `Message` models
- Auto-selects language from `AgentSettings`
- Renders transcript with user/assistant bubbles

### Voice Interface (`/voice/`)

Two modes:

**Browser-native (primary)**:
- WebRTC microphone capture
- Browser speech recognition (Chrome/Edge only)
- Browser text-to-speech playback
- Falls back to server-side STT/TTS if browser APIs unavailable

**Twilio/OpenLine (telephony)**:
- HTTP webhook-driven call handling
- Media streams via `voice/stream/` SSE endpoint
- Outbound call initiation via OpenLine API

### Voice Endpoints

```
GET  /voice/call/              # Voice call page
WS   /voice/stream/            # Bi-directional audio stream (Twilio media)
POST /voice/hangup/            # Hang up handler (webhook)
GET  /voice/history/<session>/  # Previous conversations
```

---

## 8. Calendar Integration

### Google Calendar Sync

```python
from hotel_ai.calendar_integration.services import sync_booking
sync_booking(booking)  # Creates/deletes Google Calendar event for the room
```

### How It Works

1. On booking creation: creates event on room's Google Calendar
2. On cancellation/no-show: removes the event
3. `RoomCalendar` model stores per-room Google Calendar IDs
4. Credentials loaded from `google-credentials.json` (or env var path)
5. All sync failures are caught and logged — never block booking flow

### API

```
GET  /api/calendar/calendars/      # List room calendars
POST /api/calendar/sync/<booking_id>/  # Re-push booking to calendar
GET  /api/calendar/export/         # iCal export (.ics download)
GET  /api/calendar/feed/           # iCal feed URL
```

### iCal Export Format

RFC 5545 compliant .ics with:
- VCALENDAR wrapper
- VEVENT per booking (confirmed + checked-in only)
- UID: `{booking_id}@hotel-aurora.local`
- DTSTART/DTEND in UTC
- SUMMARY includes guest name and room number

---

## 9. Email & Notifications

### Email Templates

Location: `hotel_ai/bookings/templates/bookings/email/`

| Template | Trigger | Purpose |
|----------|---------|---------|
| `confirmation.html` | Booking created | Confirmation details |
| `reminder.html` | 24h before check-in | Pre-arrival reminder |
| `checkin_instructions.html` | Check-in event | Access instructions, digital key |
| `post_stay_survey.html` | After checkout | Guest satisfaction survey |

All templates support Polish (`pl`) and English (`en`) locales via Django's i18n framework.

### SMS / WhatsApp (Twilio)

```python
from hotel_ai.bookings.sms import send_sms_confirmation, send_sms_checkin
```

Enabled when `TWILIO_ACCOUNT_SID` and `TWILIO_AUTH_TOKEN` are set. All calls wrapped in try/except — SMS delivery never blocks booking flow.

### In-App Notifications

Stored in `Notification` model with auto-expiring read timestamps. Displayed in dashboard bell icon and guest portal notification center.

---

## 10. Frontend Templates

### Dashboard (`templates/dashboard/index.html`)

The staff Operations Center. Features:
- **Occupancy summary**: Total/occupied/available rooms
- **Arrivals/Departures lists**: Today's check-ins and check-outs
- **Room grid**: Visual tile-based view showing room status (colored by occupancy)
- **Activity timeline**: Recent booking status changes
- **Room type stats**: Per-type breakdown with occupancy %
- **Date selector**: Query by any date (defaults to today)
- **Language toggle**: Switch between EN/PL

### Booking Flow (`templates/bookings/booking.html`, `confirm.html`)

Guest-facing booking funnel:
1. **booking.html**: Select room type, dates, guest count, enter details
2. **confirm.html**: Review booking summary, apply promo code, confirm

### Account Portal (`templates/accounts/profile.html`)

Guest self-service:
- View own bookings (past, present, future)
- Manage loyalty points balance
- View and manage notifications
- Change password (with session retention fix)

### Chat Interface (`templates/chat/index.html`)

AI conversation UI:
- Message bubble layout
- Streaming response display
- Language detection and switching
- Conversation history per session

### Voice Interface (`templates/voice/call.html`)

Real-time voice call UI:
- WebRTC mic visualization
- Live transcription display
- Barge-in support (interrupt TTS playback)
- Call controls (mute, hang up)

---

## 11. Testing

### Unit Tests (`pytest hotel_ai/bookings/tests.py`)

40 tests covering:
- Booking creation with availability validation
- Price calculation with pricing rules
- Promo code validation and application
- Cancellation refund estimation
- Group booking creation
- Waitlist add/check/convert flow
- Digital key issuance and invalidation
- Early/late surcharge calculation
- Split stay segment validation
- Email template rendering (EN/PL)
- SMS sending (with Twilio mock)
- Loyalty point earning on checkout

### Playwright E2E Tests

Located in `playwright_tests/mimic_human_booking_flow.py`.

14-step end-to-end flow:
1. Homepage health check
2. Room types listing
3. Available rooms query
4. Housekeeping dashboard
5. Booking list
6. Booking creation via POST API
7. Digital key generation
8. Revenue metrics
9. VAT report
10. Monthly P&L
11. Audit log
12. Shift notes (latest + full list)
13. iCal export (download verification)
14. Calendars listing

Run with video capture:
```bash
python playwright_tests/mimic_human_booking_flow.py
```

Artifacts saved to `artifacts/video/` and `artifacts/screenshots/` (gitignored).

### Running Tests

```bash
# All tests
python -m pytest

# Bookings module only
python -m pytest hotel_ai/bookings/tests.py -v

# With coverage
python -m pytest --cov=hotel_ai --cov-report=term-missing
```

---

## 12. Deployment

### Local Development

```bash
# 1. Setup environment
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows PowerShell
pip install -r requirements.txt
Copy-Item .env.example .env

# 2. Seed providers and data
python manage.py migrate
python manage.py seed_providers
python manage.py seed_data         # Sample rooms and bookings

# 3. Run server
python manage.py runserver
```

**Important Windows gotchas** (see [Known Issues](#known-issues)):
- Always `taskkill //F //IM python.exe` before restart
- Clear `__pycache__` directories
- Use `127.0.0.1` not `localhost` for Ollama connections

### Docker Compose (Development)

```bash
docker compose up --build
# App at http://localhost:8888/
```

Services:
- `web`: Django + Gunicorn on port 8000 (mapped to 8888)
- `db`: PostgreSQL 16
- `redis`: Cache broker

### Production Deployment

```bash
# Using the production compose file
docker compose -f docker-compose.prod.yml up -d
```

This adds Nginx reverse proxy and Certbot for HTTPS.

### Docker Image Details

Multi-stage build produces ~400MB image (vs ~1.2GB single-stage):
- **Build stage**: Install deps, collect static, keep build tools
- **Runtime stage**: Slim Python image + installed packages + app code
- Runs as non-root user (`appuser`, uid 1000)
- HEALTHCHECK probes `/health/` every 30s

### Entry Point Script (`entrypoint.sh`)

On container startup:
1. Run migrations
2. Collect static files
3. Seed AI providers
4. Exec into gunicorn command

---

## 13. Security Considerations

### Current State

- ✅ Non-root Docker user
- ✅ CSRF protection enabled
- ✅ CORS restricted to trusted origins
- ✅ Password strength validators enforced
- ✅ ID document upload path (stored outside web root via MEDIA_ROOT)
- ✅ Session fixation protection via allauth
- ✅ Input validation via DRF serializers

### Known Gaps

- ❌ No Content-Security-Policy headers
- ❌ No rate limiting on auth endpoints
- ❌ No request logging / correlation IDs
- ⚠️ `ALLOWED_HOSTS = ["*"]` — fine for internal tool, problematic for public exposure
- ⚠️ API endpoints mostly `AllowAny` — suitable for embedded use, need auth for multi-tenant

### Recommendations Before Production

1. Add `django-ratelimit` for auth endpoints
2. Configure CSP headers via `django-csp`
3. Move secrets to 1Password/Doppler/AWS Secrets Manager
4. Enable HTTPS everywhere (self-signed certs in `ssl/` for testing)
5. Add request logging middleware

---

## 14. Known Issues & Workarounds

### Windows Dev Server Restart

Always kill all Python processes before restart:

```powershell
taskkill //F //IM python.exe
Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force
```

Then clear stale bytecode:

```powershell
Get-ChildItem -Recurse -Directory __pycache__ | Remove-Item -Recurse -Force
Get-ChildItem -Recurse -Filter *.pyc | Remove-Item -Force
```

### Ollama Localhost IPv6 Resolution

`requests.get("http://localhost:11434/...")` hangs because `localhost` resolves to `::1` (IPv6) but Ollama binds to `127.0.0.1` (IPv4).

**Fix**: Pin `localhost` to `127.0.0.1` in `OllamaProvider._url`. Verify in production builds.

### allauth Password Change Session Invalidation

even with `ACCOUNT_LOGOUT_ON_PASSWORD_CHANGE = False`, the session may be invalidated during testing.

**Test workaround**: Check `resp["Location"]` header directly instead of using `follow=True`. Set `enforce_csrf_checks=False` in test client.

### iCal Export Download Handling

The `/api/calendar/export/` endpoint triggers a browser download. When using Playwright's `page.goto()`, this causes a `Download is starting` error.

**Fix**: Use `page.evaluate()` with `fetch().then(r => r.blob())` to handle downloads in automation scripts. See `playwright_tests/mimic_human_booking_flow.py` for the pattern.

### Django 2028 Deprecation Warning

The `EMAIL_BACKEND` setting emits a `RemovedInDjango2028Warning`. Migrate to `MAILERS` configuration before upgrading.

```python
# Current (deprecated)
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Future (Django 6+ preferred)
MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.locmem.EmailBackend",
    }
}
EMAIL_BACKEND = "django.core.mail.backends.mailers.EmailBackend"
```

### pytest-django Fixture Scope Conflicts

Session-scoped fixtures cannot depend on function-scoped `db` fixture. Avoid mixing scopes in conftest.py.

---

## Appendix A: Data Flow Diagram

```
Guest                    AI Agent               Staff
  │                        │                      │
  ├─ Chat/Voice ─────────►│──── Prompt ────────► │
  │                        │    ◄── Response ────│
  │◄──── Answer ───────────┤                      │
  │                        │                      │
  ├─ Create Booking ──────►│── Service Layer ────►│
  │                        │   (pricing, validate)│
  │◄──── Confirmation ─────┤   (emails, SMS, cal)│
  │                        │                      │
  │                        │               ┌──────┴─────┐
  │                        │               │  Dashboard │
  │                        │               │  (real-time│
  │                        │               │   availability)│
  │                        │               └────────────┘
  │                        │
  ▼                        ▼                      ▼
 Client DB            Provider DB           Reports/Logs
```

## Appendix B: Booking Lifecycle State Machine

```
                    ┌──────────┐
                    │  PENDING │
                    └────┬─────┘
                         │ confirm
                    ┌────▼─────┐
                ┌───│ CONFIRMED │───┐
                │   └────┬─────┘   │
                │        │         │
          cancel │   check-in    modify
                │        │         │
                │   ┌────▼─────┐   │
                │   │CHECKED_IN │   │
                │   └────┬─────┘   │
                │        │         │
                │   check-out     invalidate
                │        │   digital key
                │   ┌────▼─────┐   │
                ▼   │CHECKED_OUT│   │
                   └──────────┘   │
                                  │
                                 no_show
                                  │
                            ┌─────▼──────┐
                            │ NO_SHOW    │
                            └────────────┘
                            │
                        ┌───▼──────────┐
                        │ CANCELLED    │
                        └──────────────┘
```

## Appendix C: Pricing Calculation Formula

```
nightly_price = resolve_pricing_rule(room_type, check_in).price_per_night
               OR room_type.base_price_per_night

total_base = sum(nightly_price for each night in stay)

if rate_plan.stay_x_pay_nights:
    total_base = sum(nightly_price for first stay_x_pay_nights nights)

if rate_plan.corporate_discount_pct:
    total_base -= total_base * (corporate_discount_pct / 100)

surcharge = calculate_early_late_surcharge(
    room_type,
    booking.early_check_in,
    booking.late_check_out
)

grand_total = total_base + surcharge
```

---

*Documentation generated from codebase analysis on 2026-12-01.*
