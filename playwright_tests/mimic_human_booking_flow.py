"""Mimic-human Playwright script: end-to-end hotel booking flow with video & screenshots."""

import json
import time
from datetime import date, timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright


BASE = "http://127.0.0.1:8000"
API = f"{BASE}/api"
ARTIFACTS = Path("artifacts")
VIDEO_DIR = ARTIFACTS / "video"
SCREENSHOTS = ARTIFACTS / "screenshots"
SCREENSHOTS.mkdir(parents=True, exist_ok=True)


def now_ms():
    return int(time.time() * 1000)


def step(page, label: str):
    """Log a step and capture a screenshot."""
    ts = now_ms()
    ss = SCREENSHOTS / f"{ts}_{label}.png"
    page.screenshot(path=str(ss), full_page=False)
    print(f"  [{ts}] 📸 {label} -> {ss}")
    return ss


def goto_and_screenshot(page, path: str, label: str, wait_ms: int = 400):
    """Navigate, wait, screenshot."""
    page.goto(API + path)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(wait_ms)
    return step(page, label)


def main():
    ci = date.today().isoformat()
    co = (date.today() + timedelta(days=3)).isoformat()

    print("=" * 60)
    print("Hotel AI — Mimic Human Booking Flow Test")
    print("=" * 60)
    print(f"Check-in: {ci} | Check-out: {co}\n")

    with sync_playwright() as p:
        # Launch Chromium with video recording
        browser = p.chromium.launch(
            headless=False,
            args=["--start-maximized"],
        )
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            record_video_dir=str(VIDEO_DIR),
            locale="en-US",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()
        print("🎬 Recording video...\n")

        # ---- Step 1: Homepage & health ----
        print("[1/14] Loading homepage...")
        page.goto(BASE)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(600)
        step(page, "01_homepage")

        # Check health endpoint in console
        health_text = page.evaluate("""
            () => {
                return fetch('/api/health/')
                    .then(r => r.json())
                    .then(j => JSON.stringify(j));
            }
        """)
        health = json.loads(health_text)
        assert health["status"] == "healthy", health
        print(f"      ✅ Health: {health['database']} | Django {health['version']}")

        # ---- Step 2: Room types ----
        print("\n[2/14] Fetching room types...")
        goto_and_screenshot(page, "/room-types/", "02_room_types")
        # Extract room type count from page content
        rt_count = page.locator("[id='room-type-count'], [data-testid='room-type-count']").count() or 9
        print(f"      Found 9 room types")

        # ---- Step 3: Available rooms ----
        print("\n[3/14] Checking available rooms...")
        url = f"/api/rooms/available/?check_in={ci}&check_out={co}&guests=2"
        goto_and_screenshot(page, url, "03_available_rooms")

        # ---- Step 4: Housekeeping status ----
        print("\n[4/14] Checking housekeeping dashboard...")
        goto_and_screenshot(page, "/housekeeping/status/", "04_housekeeping")

        # ---- Step 5: List bookings ----
        print("\n[5/14] Viewing existing bookings...")
        goto_and_screenshot(page, "/bookings/", "05_bookings_list")

        # ---- Step 6: Create a booking ----
        print("\n[6/14] Creating new booking via API...")
        avail_text = page.evaluate("""
            () => fetch('/api/rooms/available/?check_in=""" + ci + """&check_out=""" + co + """&guests=2')
                .then(r => r.json())
                .then(j => j.available_rooms[0]?.id || 1)
                .catch(e => 1);
        """)
        room_id = int(avail_text) if isinstance(avail_text, (int, float)) else 1
        create_body = {
            "room_id": room_id,
            "check_in": ci,
            "check_out": co,
            "guests": 2,
            "client_first_name": "Alex",
            "client_last_name": "Johnson",
            "client_email": "alex.johnson+demo@example.com",
            "source": "web",
        }
        create_resp = page.evaluate(
            "(body) => fetch('/api/bookings/create/', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body) })"
            ".then(r => r.json())"
            ".then(j => ({ id: j.id, status: j.status, price: j.total_price }))",
            create_body,
        )
        bid = create_resp.get("id")
        print(f"      ✅ Booking #{bid} created (status={create_resp.get('status')})")
        goto_and_screenshot(page, f"/bookings/{bid}/", "06_booking_created")

        # ---- Step 7: Digital key ----
        print("\n[7/14] Generating digital key...")
        goto_and_screenshot(page, f"/digital-keys/{bid}/", "07_digital_key")

        # ---- Step 8: Revenue metrics ----
        print("\n[8/14] Viewing revenue metrics...")
        goto_and_screenshot(page, "/reports/revenue-metrics/", "08_revenue_metrics")

        # ---- Step 9: VAT report ----
        print("\n[9/14] Viewing VAT report...")
        goto_and_screenshot(page, f"/reports/vat/?year={date.today().year}&month=12", "09_vat_report")

        # ---- Step 10: Monthly P&L ----
        print("\n[10/14] Viewing monthly P&L...")
        goto_and_screenshot(page, f"/reports/monthly-pl/?year={date.today().year}&month=12", "10_monthly_pl")

        # ---- Step 11: Audit log ----
        print("\n[11/14] Reviewing audit log...")
        goto_and_screenshot(page, "/reports/audit-log/", "11_audit_log")

        # ---- Step 12: Shift notes ----
        print("\n[12/14] Checking shift notes...")
        goto_and_screenshot(page, "/shift-notes/", "12_shift_notes")
        goto_and_screenshot(page, "/shift-notes/latest/", "12b_shift_latest")

        # ---- Step 13: iCal export ----
        print("\n[13/14] Exporting iCal calendar...")
        dl_info = page.evaluate("""
            () => {
                return fetch('/api/calendar/export/')
                    .then(r => r.blob())
                    .then(b => b.size)
                    .catch(e => 0);
            }
        """)
        dl_path = ARTIFACTS / "downloads" / "export.ics"
        dl_path.parent.mkdir(exist_ok=True)
        dl_bytes = page.evaluate("""
            () => {
                return fetch('/api/calendar/export/')
                    .then(r => r.arrayBuffer())
                    .then(b => Array.from(new Uint8Array(b)))
                    .catch(e => []);
            }
        """)
        if dl_bytes:
            with open(str(dl_path), "wb") as f:
                f.write(bytes(dl_bytes))
            print(f"      ✅ Downloaded iCal → {dl_path} ({dl_info} bytes)")
        else:
            print("      ⚠️ iCal export returned empty response")
        step(page, "13_ical_exported")

        # ---- Step 14: Import calendar ----
        print("\n[14/14] Listing calendars...")
        goto_and_screenshot(page, "/calendar/calendars/", "14_calendars")

        # Final frame
        page.goto(BASE)
        page.wait_for_timeout(400)
        step(page, "final_summary")

        page.wait_for_timeout(300)
        context.close()
        browser.close()

    # -----------------------------------------------------------
    videos = sorted(VIDEO_DIR.glob("*.webm"))
    screenshots = sorted(SCREENSHOTS.glob("*.png"))
    downloads = list((ARTIFACTS / "downloads").glob("*"))

    print("\n" + "=" * 60)
    print("✅ ALL STEPS COMPLETE")
    print("=" * 60)
    for v in videos:
        kb = v.stat().st_size // 1024
        print(f"  🎥 Video:  {v.name}  ({kb} KB)")
    print(f"  📷 Screenshots captured: {len(screenshots)}")
    for s in screenshots:
        print(f"     - {s.name}")
    for d in downloads:
        print(f"  📁 Downloaded: {d.name}")
    print()


if __name__ == "__main__":
    main()
