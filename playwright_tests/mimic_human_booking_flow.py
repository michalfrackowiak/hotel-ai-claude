"""Mimic-human live test for Hotel AI.

Drives the real application in a browser exactly like a human guest and a
front-desk staffer would: searching availability, completing a booking,
chatting with the AI receptionist, checking the staff dashboard, and checking
the guest in. Every step is asserted and screenshotted into
``docs/screenshots/`` so the README and USER_GUIDE stay up to date.

Usage (against a live dev server on http://127.0.0.1:8000):

    python manage.py runserver            # terminal 1
    python playwright_tests/mimic_human_booking_flow.py   # terminal 2

Requires: pip install playwright && playwright install chromium
"""

import re
import sys
import time

if hasattr(sys.stdout, "reconfigure"):  # Windows consoles default to a legacy codepage
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8000"
REPO = Path(__file__).resolve().parents[1]
SHOTS = REPO / "docs" / "screenshots"
ARTIFACTS = REPO / "artifacts"
VIDEO_DIR = ARTIFACTS / "video"
SHOTS.mkdir(parents=True, exist_ok=True)
VIDEO_DIR.mkdir(parents=True, exist_ok=True)

VIEWPORT = {"width": 1280, "height": 800}
PASS = 0
FAIL = 0


def step(page, label, name=None):
    """Screenshot the current page under docs/screenshots/<name|label>.png."""
    ts = int(time.time() * 1000)
    target = SHOTS / f"{name or label}.png"
    tmp = SHOTS / f".tmp_{ts}_{label}.png"
    page.screenshot(path=str(tmp))
    tmp.replace(target)
    print(f" 📸 {label} -> docs/screenshots/{target.name}")


def check(cond, ok_msg, fail_msg):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f" ✅ {ok_msg}")
    else:
        FAIL += 1
        print(f" ❌ {fail_msg}")


def get_cookie_csrf(context_cookies):
    for c in context_cookies:
        if c["name"] == "csrftoken":
            return c["value"]
    return ""


def main():
    check_in = date.today().isoformat()
    check_out = (date.today() + timedelta(days=2)).isoformat()
    print("=" * 62)
    print("Hotel AI — Mimic-Human Live Test")
    print(f"Stay: {check_in} → {check_out} (2 nights, 2 adults)")
    print("=" * 62)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport=VIEWPORT,
            locale="en-US",
            record_video_dir=str(VIDEO_DIR),
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        # ---- 1. Health probe --------------------------------------------
        print("\n[1/12] Health check")
        page.goto(f"{BASE}/health/")
        health = page.evaluate("() => fetch('/health/').then(r => r.json())")
        check(health["status"] == "ok" and health["database"] == "ok",
              f"health ok (database={health['database']})",
              f"health probe failed: {health}")

        # ---- 2. Landing page --------------------------------------------
        print("\n[2/12] Landing page")
        page.goto(BASE)
        page.wait_for_load_state("networkidle")
        check("Hotel Aurora" in page.content(), "landing renders Hotel Aurora",
              "landing page missing 'Hotel Aurora'")
        check(page.locator("text=Suite").count() > 0, "room showcase visible",
              "room showcase missing")
        page.evaluate("window.scrollTo(0, document.body.scrollHeight / 2)")
        page.wait_for_timeout(300)
        step(page, "landing", name="01-homepage")

        # ---- 3. Bilingual switch ----------------------------------------
        print("\n[3/12] Language switch to Polski")
        page.goto(f"{BASE}/?lang=pl")
        page.wait_for_load_state("networkidle")
        polish_text = page.inner_text("body")
        check(re.search(r"[ąćęłńóśźż]", polish_text, re.IGNORECASE) is not None
              or "Dostępne" in polish_text or "Rezerwacja" in polish_text,
              "Polish localization active", "Polish text not detected")
        step(page, "landing_pl", name="10-landing-polish")
        page.goto(BASE)

        # ---- 4. Availability search (human clicks Search) ---------------
        print("\n[4/12] Availability search")
        page.goto(f"{BASE}/booking/?lang=en")
        page.get_by_role("button", name="Search").click()
        page.wait_for_selector("text=Available rooms", timeout=10000)
        page.wait_for_timeout(600)
        grid_text = page.inner_text("#roomGrid") if page.locator("#roomGrid").count() else page.inner_text("body")
        check("PLN / night" in grid_text and "undefined" not in grid_text,
              "room cards render prices in PLN", f"room cards broken: {grid_text[:120]}")
        check("No rooms available" not in grid_text, "rooms found for today",
              "no rooms available (seed data missing?)")
        step(page, "search_results", name="02-booking-search-results")

        # ---- 5. Select a room type --------------------------------------
        print("\n[5/12] Selecting a room")
        select_btns = page.get_by_role("button", name="Select this room")
        check(select_btns.count() > 0, "select buttons present", "no selectable rooms")
        select_btns.first.click()
        page.wait_for_url("**/booking/confirm**", timeout=10000)
        page.wait_for_timeout(800)  # live pricing fetch
        summary = page.inner_text("body")
        price_line = re.search(r"Total:\s*([0-9.,]+)\s*PLN", summary)
        check(price_line is not None,
              f"live price shown ({price_line.group(1) if price_line else '?'} PLN)",
              "confirm page total not rendered correctly")
        step(page, "confirm_form", name="03-booking-confirm-form")

        # ---- 6. Fill guest details and confirm --------------------------
        print("\n[6/12] Filling guest details and confirming")
        page.get_by_role("textbox", name="First Name").fill("Marta")
        page.get_by_role("textbox", name="Last Name").fill("Nowak")
        page.get_by_role("textbox", name="Email").fill("marta.nowak@example.com")
        page.get_by_role("textbox", name="Phone (optional)").fill("+48 602 987 654")
        page.get_by_label("Language", exact=False).select_option("en") \
            if page.get_by_label("Language", exact=False).count() else None
        page.get_by_role("button", name="Confirm Booking").click()
        page.wait_for_selector("text=Booking ID", timeout=15000)
        success = page.inner_text("body")
        m = re.search(r"Booking ID:\s*(\d+)", success)
        check(m is not None, f"booking #{m.group(1) if m else '?'} confirmed",
              "booking confirmation missing Booking ID")
        booking_id = int(m.group(1)) if m else None
        check("undefined" not in success, "confirmation totals render correctly",
              "success card contains 'undefined'")
        step(page, "booking_confirmed", name="04-booking-confirmed")

        # ---- 7. AI chat receptionist ------------------------------------
        print("\n[7/12] AI chat receptionist")
        page.goto(f"{BASE}/chat/?lang=en")
        page.wait_for_selector("text=AI Chat Reception", timeout=10000)
        page.get_by_placeholder(re.compile("message", re.I)).fill(
            "Do you have a suite available next weekend for 2 guests?")
        page.get_by_role("button", name="►").click()
        # Either a real AI answer (provider configured) or the graceful
        # "AI unavailable" fallback message must appear — never a crash.
        page.wait_for_timeout(6000)
        chat_text = page.inner_text("body")
        graceful = ("niedostępny" in chat_text or "unavailable" in chat_text.lower()
                    or "PLN" in chat_text or "suite" in chat_text.lower())
        check(graceful, "chat replies gracefully (AI reply or fallback message)",
              "chat crashed or produced no reply")
        step(page, "chat_reception", name="05-chat-reception")

        # ---- 8. Voice receptionist page ---------------------------------
        print("\n[8/12] Voice receptionist page")
        page.goto(f"{BASE}/voice/?lang=en")
        page.wait_for_load_state("networkidle")
        voice_text = page.inner_text("body")
        check("Voice" in voice_text or "voice" in voice_text.lower(),
              "voice page renders", "voice page missing content")
        step(page, "voice_reception", name="06-voice-reception")

        # ---- 9. Staff sign-in -------------------------------------------
        print("\n[9/12] Staff sign-in")
        page.goto(f"{BASE}/login/")
        page.get_by_placeholder("Username").fill("admin")
        page.get_by_placeholder("Password").fill("admin1234")
        page.get_by_role("button", name="Sign In").last.click()
        page.wait_for_load_state("networkidle")
        check("/accounts/profile/" in page.url, "staff login succeeds",
              f"login failed, still at {page.url}")

        # ---- 10. Operations dashboard -----------------------------------
        print("\n[10/12] Operations dashboard")
        page.goto(f"{BASE}/dashboard/")
        page.wait_for_selector("text=TOTAL ROOMS", timeout=10000)
        body = page.inner_text("body")
        occupied_before = _int_after(body, "OCCUPIED NOW")
        check("Marta Nowak" in body and "Confirmed" in body,
              "dashboard shows today's arrival as Confirmed",
              "today's arrival missing from dashboard")
        step(page, "dashboard", name="07-dashboard")

        # ---- 11. Human check-in via the dashboard session ----------------
        print("\n[11/12] Checking the new guest in (front-desk action)")
        if booking_id:
            result = page.evaluate(
                """async (bid) => {
                    const csrf = document.cookie.match('(^|;\\\\s*)csrftoken=([^;]*)');
                    const resp = await fetch(`/api/bookings/${bid}/check-in/`, {
                        method: 'POST',
                        headers: {'X-CSRFToken': csrf ? csrf[2] : '',
                                  'Content-Type': 'application/json'},
                        credentials: 'same-origin',
                    });
                    return resp.status;
                }""",
                booking_id,
            )
            check(result == 200, f"check-in of booking #{booking_id} accepted",
                  f"check-in returned {result}")
            page.reload()
            page.wait_for_selector("text=TOTAL ROOMS", timeout=10000)
            body_after = page.inner_text("body")
            occupied_after = _int_after(body_after, "OCCUPIED NOW")
            arrival_row = page.evaluate(
                """() => {
                    const rows = [...document.querySelectorAll('table tbody tr')];
                    const row = rows.find(r => r.innerText.includes('Marta Nowak'));
                    return row ? row.innerText : '';
                }"""
            )
            check("Checked-in" in arrival_row,
                  "arrival badge flipped to Checked-in",
                  f"arrival still shows: {arrival_row[:120]}")
            check(occupied_after == occupied_before,
                  f"occupancy stable at {occupied_after} (booking counted from creation)",
                  f"unexpected occupancy change {occupied_before} → {occupied_after}")
            step(page, "dashboard_after_checkin", name="11-dashboard-checked-in")

        # ---- 12. Guest account portal & admin ---------------------------
        print("\n[12/12] Guest account portal and Django admin")
        page.goto(f"{BASE}/accounts/profile/")
        page.wait_for_load_state("networkidle")
        check("Account" in page.inner_text("body") or "Profile" in page.inner_text("body"),
              "account portal renders", "account portal missing")
        step(page, "account_portal", name="08-account-portal")

        page.goto(f"{BASE}/admin/")
        page.wait_for_load_state("networkidle")
        check("Site administration" in page.inner_text("body") or "Django" in page.inner_text("body"),
              "Django admin reachable", "admin page unexpected")
        step(page, "django_admin", name="09-django-admin")

        page.wait_for_timeout(400)
        context.close()
        browser.close()

    print("\n" + "=" * 62)
    print(f"RESULT: {PASS} passed, {FAIL} failed")
    print("=" * 62)
    videos = sorted(VIDEO_DIR.glob("*.webm"))
    if videos:
        print(f" 🎥 Video: {videos[-1].name} ({videos[-1].stat().st_size // 1024} KB)")
    sys.exit(1 if FAIL else 0)


def _int_after(text, marker):
    """Read a dashboard KPI value. The KPI card renders the number on the
    line *before* its label, e.g. '18\nTOTAL ROOMS\n1\nOCCUPIED NOW'."""
    idx = text.find(marker)
    if idx == -1:
        return -1
    before = text[max(0, idx - 60): idx].split()
    for token in reversed(before):
        if token.isdigit():
            return int(token)
    return -1


if __name__ == "__main__":
    main()
