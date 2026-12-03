# Hotel AI — User Guide

**Version:** Alpha (Django 4.2.16)
**Last Updated:** 2026-12-03

This guide helps guests and staff use the Hotel AI application. For administrator and developer documentation, see `DOCUMENTATION.md`.

All screenshots below are captured automatically by the live mimic-human test (`playwright_tests/mimic_human_booking_flow.py`) — see the README for how to regenerate them.

---

## Table of Contents

1. [Getting Started as a Guest](#1-getting-started-as-a-guest)
2. [Making a Booking](#2-making-a-booking)
3. [Account Management](#3-account-management)
4. [Using the AI Receptionist](#4-using-the-ai-receptionist)
5. [Dashboard for Staff](#5-dashboard-for-staff)
6. [Voice Calls](#6-voice-calls)
7. [Loyalty Points](#7-loyalty-points)
8. [Support & Feedback](#8-support--feedback)

---

## 1. Getting Started as a Guest

### Accessing the Application

| Channel | URL | Purpose |
|---------|-----|---------|
| Landing page | `http://localhost:8000/` | View overview and start chat/voice |
| Chat interface | `http://localhost:8000/chat/` | Text conversation with AI receptionist |
| Voice interface | `http://localhost:8000/voice/` | Browser-based voice call |
| Admin dashboard | `http://localhost:8000/dashboard/` | Staff operations (password-protected) |
| Guest profile | `http://localhost:8000/accounts/profile/` | View and manage your bookings |

### First-Time Visitors

1. The landing page (`/`) shows available room types and a brief overview.
2. To start a conversation, click **Chat** or **Voice** — no login required for basic queries.
3. To make a booking, you'll need to [create an account](#3-account-management) or log in.

![Landing page](docs/screenshots/01-homepage.png)

The interface is bilingual — switch between English and Polski from the header ([landing page in Polish](docs/screenshots/10-landing-polish.png)).

---

## 2. Making a Booking

### Booking Flow

1. **Select room type**: Browse room types or ask the AI receptionist for recommendations.
2. **Enter dates**: Check-in and check-out dates (must be future dates).
3. **Guest count**: Number of guests (validated against room capacity).
4. **Provide details**: First name, last name, email (optional but recommended).
5. **Confirm**: Review the booking summary, apply any promo code if you have one.

### Example: Creating a Booking via Chat

> **Guest:** "I'd like to book a room for November 15-18 for 2 guests."
>
> **AI:** "I found 3 available room types for those dates. Here are the options..."
>
> **Guest:** "Book the double room with the sea view."
>
> **AI:** "Perfect! I've created booking #123. Your confirmation number is 123. Check-in is November 15 at 3 PM, check-out is November 18 at 11 AM. A confirmation email will be sent to your address."
>
> **Guest:** "Can I add a late check-out?"
>
> **AI:** "Late check-out until 2 PM is available for $25. Would you like me to add that?"

### Example: Creating a Booking via the Web Form

1. Visit `/booking/` to see the guest-facing booking form.
2. Select your dates and guest count, then click **Search** — the page shows live availability with per-night and total pricing.

   ![Availability search](docs/screenshots/02-booking-search-results.png)

3. Click **Select this room** on a room type; the confirmation page shows the real total for your dates.

   ![Confirmation form](docs/screenshots/03-booking-confirm-form.png)

4. Fill in guest details.
5. Click **Confirm Booking**.
6. You'll be redirected to a confirmation page with your booking number.

   ![Booking confirmed](docs/screenshots/04-booking-confirmed.png)

### Booking Confirmation

- After booking, you receive a confirmation email (if email is provided).
- Your booking number is displayed on the confirmation page.
- Confirmation includes: room type, dates, guest count, total price, cancellation policy.
- Digital key is automatically generated and can be retrieved via `/api/digital-keys/<id>/`.

---

## 3. Account Management

### Creating an Account

1. Visit `/accounts/profile/` or click **Login** on the landing page.
2. Use the Django allauth login form.
3. First-time users can register with email and password, or use **Google Sign-in**.

### Guest Portal Features

Once logged in, the guest portal (`/accounts/profile/`) provides:

| Feature | Description |
|---------|-------------|
| **Booking history** | View all your past and future bookings |
| **Loyalty balance** | See your earned/redeemed points balance |
| **Notifications** | View and manage in-app notifications |
| **Password change** | Update your password (session is retained — see note below) |
| **Booking links** | Link or unlink bookings to your account |

![Guest account portal](docs/screenshots/08-account-portal.png)

### Password Change Note

When you change your password using the form at `/accounts/profile/`, **your current session is retained** and you remain logged in. This is the expected behavior — you do not need to log in again.

> **Important**: If you are testing with the demo setup, note that `ACCOUNT_LOGOUT_ON_PASSWORD_CHANGE = False` in the settings. In production with allauth's default settings, the session *would* be invalidated on password change.

### Logging Out

Click the **Logout** button in the top-right corner of the portal, or visit `/accounts/logout/`.

---

## 4. Using the AI Receptionist

### Chat Interface (`/chat/`)

The chat interface lets you converse with the AI hotel receptionist:

- **No login required** for general inquiries.
- The AI can help with: room availability, booking creation, rate plan questions, promo codes, loyalty points, and general hotel information.
- Conversation history is saved per session (cleared when the browser tab closes).
- Language can be switched between English and Polish using the language toggle.

![AI chat reception](docs/screenshots/05-chat-reception.png)

If no AI provider is configured or reachable, the receptionist replies with a polite "service temporarily unavailable" message instead of crashing — staff should check the provider configuration (see README → AI Provider Setup).

### Voice Interface (`/voice/`)

The voice interface supports two modes:

**Browser-native mode** (default):
- Click **Start Voice Call** to begin.
- Grant microphone permission when prompted.
- Use speech recognition to give commands (e.g., "book a room").
- Text-to-speech reads back AI responses.

**Twilio/OpenLine mode** (if configured):
- Requires external telephony credentials.
- Useful for real phone calls via Twilio or OpenLine webhooks.

### AI Capabilities

The receptionist can assist with:

| Topic | Example Questions |
|-------|-------------------|
| **Room availability** | "Do you have rooms available for November 20-22?" |
| **Booking creation** | "Book a double room for November 15-18, 2 guests." |
| **Rate plans** | "What rate plans are available for a deluxe room?" |
| **Promo codes** | "Do you have a promo code for 10% off?" |
| **Loyalty points** | "How many points will I earn from this stay?" |
| **Cancellation** | "How do I cancel my booking?" |
| **Special requests** | "I need a crib bed and hypoallergenic pillows." |

---

## 5. Dashboard for Staff

### Accessing the Dashboard

- URL: `/dashboard/`
- Requires staff login (Django admin credentials or allauth-authenticated user with staff status).
- The dashboard defaults to today's date but can query any date.

### Dashboard Features

| Section | What You See |
|---------|--------------|
| **Occupancy summary** | Total rooms, occupied rooms, availability count, occupancy % |
| **Arrivals & Departures** | Today's check-ins and check-outs with guest names and rooms |
| **Room grid** | Visual tile-based view — each tile is a room, colored by status (available, occupied, out-of-order, dirty) |
| **Room type breakdown** | Per-type occupancy, revenue, average rate |
| **Activity timeline** | Recent booking status changes (created, confirmed, checked-in, checked-out, etc.) |
| **Date selector** | Query the system for any date range (not just today) |
| **Language toggle** | Switch between English and Polish dashboard localization |

![Staff operations dashboard](docs/screenshots/07-dashboard.png)

### Key Dashboard Actions

- **Create booking**: Click **New Booking** to open the booking form.
- **Modify booking**: Select a booking from the list and click **Modify**.
- **Check in/out**: Select a PENDING or CONFIRMED booking and check in/out.
- **Cancel booking**: Select a booking and cancel (refund estimate shown).
- **View booking details**: Click any booking in the list for full details.

After a check-in, the room tile turns orange and the arrival badge flips to *Checked-in*:

![Dashboard after check-in](docs/screenshots/11-dashboard-checked-in.png)

---

## 6. Voice Calls

### Browser-Based Voice Calls

1. Go to `/voice/`.
2. Click **Start Voice Call**.
3. Grant microphone permission when the browser prompts.
4. The call interface appears with:
   - Microphone visualization (audio level meter)
   - Live transcription area
   - AI response area (text + optional TTS playback)
   - Call controls (mute, hang up)

### Making Requests via Voice

- Speak naturally: "I'd like to book a room for November 15-18."
- The AI recognizes common hotel booking commands.
- You can interrupt the AI's TTS playback (barge-in support).

### Troubleshooting Voice Calls

| Issue | Fix |
|-------|-----|
| "Microphone permission denied" | Grant permission in the browser prompt, or check your OS microphone settings. |
| No audio output | Ensure your speakers/headphones are connected and not muted. |
| Transcription not appearing | The browser's speech recognition may not support your language/accent. Try switching to chat mode. |
| Call disconnects | Refresh the page and try again. If persistent, check console for WebRTC errors. |

---

## 7. Loyalty Points

### Earning Points

- **50 points per night** stayed (configurable as `LOYALTY_POINTS_PER_NIGHT` in settings).
- Maximum of **1000 points** can be accumulated (configurable as `LOYALTY_MAX_POINTS`).
- Points are awarded automatically on check-out.

### Redeeming Points

- Points are primarily tracked for viewing; the application does not currently implement point redemption for discounts.
- Your loyalty balance is viewable in the guest portal under **Loyalty balance**.

### Viewing Your Balance

1. Log in to the guest portal (`/accounts/profile/`).
2. View the **Loyalty balance** section.
3. See a history of points earned and redeemed per booking.

---

## 8. Support & Feedback

### Common Issues

| Problem | Solution |
|---------|----------|
| "I can't log in" | Ensure you're using the correct email/password. Try **Google Sign-in** if set up. |
| "The AI doesn't understand me" | Rephrase your request. The AI handles common hotel queries but may need clarification on specific details. |
| "Booking confirmation didn't arrive" | Check your spam folder. Confirm the email was provided correctly during booking. |
| "Voice call won't start" | Check microphone permissions and try the chat interface instead. |
| "Dashboard appears empty" | Ensure you have staff privileges. The dashboard shows data based on existing bookings. |

### Providing Feedback

- If you encounter a bug or have a feature request, contact the development team.
- For immediate issues, check the console logs (F12 in browser) and note any error messages.

### Known Limitations

- **No multi-tenant isolation**: This is a single-property prototype application.
- **External integrations** (Google Calendar, OpenLine, Twilio) require separate setup and credentials.
- **Offline/Airport mode**: The application requires an internet connection for full functionality.

---

## Appendix A: Quick Reference — URL Shortcuts

| Purpose | URL |
|---------|-----|
| Landing page | `/` |
| Chat | `/chat/` |
| Voice | `/voice/` |
| Booking form | `/booking/` |
| Dashboard | `/dashboard/` |
| Guest profile | `/accounts/profile/` |
| Health check | `/health/` |
| API root | `/api/` |
| iCal export | `/api/calendar/export/` |
| Digital key | `/api/digital-keys/<id>/` |

---

## Appendix B: Booking Lifecycle — What Happens After I Book?

1. **Booking created** → Status: `PENDING` → AI sends confirmation email (best-effort).
2. **24 hours before check-in** → AI sends reminder (if email on file).
3. **Check-in day** → Guest checks in via the app or at the front desk. Status → `CHECKED_IN`.
4. **During stay** → Digital key available for room access.
5. **Check-out day** → Guest checks out. Status → `CHECKED_OUT`.
6. **After check-out** → Loyalty points awarded. Final invoice/PDF receipt generated.
7. **30 days after check-out** → Booking archived; still viewable in history.

---

## Appendix C: Promo Codes

Promo codes can be applied during booking creation or later via the **Apply Promo** action on a booking.

- Codes are validated against date ranges and usage limits.
- Valid codes reduce the total price accordingly.
- Expired or single-use codes that have been fully redeemed will be rejected.
- To check a promo code: visit `/api/promo-codes/<code>/check/` with check-in/out dates and guest count.

---

*User guide generated from codebase analysis on 2026-12-01.*
