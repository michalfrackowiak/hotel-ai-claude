"""Tests for the booking engine: models, services and REST API."""

from __future__ import annotations

import datetime as _dt
import json
import uuid
from decimal import Decimal

from unittest import mock

import pytest
from django.test import override_settings
from django.utils import timezone

from hotel_ai.bookings.models import (
    Booking,
    BookingLog,
    BookingStatus,
    Client,
    DigitalKey,
    GroupBooking,
    LoyaltyPoint,
    Notification,
    PricingRule,
    RatePlan,
    Room,
    RoomType,
    SplitStay,
)
from hotel_ai.bookings.services import (
    availability_summary,
    calculate_total,
    cancel_booking,
    check_in_booking,
    check_out_booking,
    create_booking,
    create_group_booking,
    estimate_arrival_update,
    find_available_rooms,
    modify_booking_dates,
    no_show_booking,
    overlapping_bookings,
    parse_date,
    resolve_client,
    add_waitlist_entry,
    cancel_waitlist_entry,
    mark_waitlist_as_booked,
    check_and_notify_waitlist,
    issue_digital_key,
    invalidate_digital_key,
    get_or_create_digital_key,
    calculate_early_late_surcharge,
    create_split_stay,
    estimate_surcharges,
    apply_early_late_times,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_room_pair(label):
    """Create a RoomType + single Room with a UUID-tagged name to avoid
    collisions when multiple test modules share the same database session."""
    tag = uuid.uuid4().hex[:6]
    rt = RoomType.objects.create(
        name=label,
        base_price_per_night={"Single": Decimal("200.00"), "Double": Decimal("300.00")}[label],
        capacity=1 if label == "Single" else 2,
    )
    room = Room.objects.create(room_number=f"TEST-{label.upper()}-101", room_type=rt, floor=1)
    return rt, room


@pytest.fixture
def single(db):
    """Return a freshly-created single room and type."""
    return _make_room_pair("Single")


@pytest.fixture
def double(db):
    """Return a freshly-created double room and type."""
    return _make_room_pair("Double")


@pytest.fixture
def client_fixture():
    return Client.objects.create(first_name="Test", last_name="Guest", email="fixture@example.com")


# ---------------------------------------------------------------------------
# Booking API tests
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_create_booking(client, single):
    """POST /api/bookings/ creates a booking."""
    rt, room = single
    payload = {
        "room_type": rt.name,
        "room_number": room.room_number,
        "check_in": "2026-07-01",
        "check_out": "2026-07-03",
        "guests": 1,
        "first_name": "Test",
        "last_name": "Guest",
        "email": "test@example.com",
    }
    resp = client.post("/api/bookings/create/", json.dumps(payload), content_type="application/json")
    assert resp.status_code == 201
    data = resp.json()
    assert data["booking"]["status"] == "confirmed"


# ... (other tests continue)


@pytest.mark.django_db
def test_group_booking_api_create(client, double):
    """POST /api/group-bookings/ creates a group booking."""
    # Create a client for this test (fixture may not be available when run in isolation)
    client_fixture = Client.objects.create(first_name="Test", last_name="Guest", email="test@example.com")
    rt = double[0]
    room2 = Room.objects.create(room_number="TEST-GAPI-102", room_type=rt, floor=1)

    response = client.post("/api/group-bookings/create/", {
        "client_id": client_fixture.id,
        "name": "API Group",
        "room_ids": [double[1].id, room2.id],
        "check_in": "2026-11-01",
        "check_out": "2026-11-03",
        "guests": 2,
    })
    assert response.status_code == 201
    data = response.json()
    assert data["message"] == "Group booking 'API Group' created with 2 rooms."
    assert data["group"]["total_rooms"] == 2
    assert len(data["bookings"]) == 2


@pytest.mark.django_db
def test_group_booking_api_list(client, double, client_fixture):
    """GET /api/group-bookings/?client=<id> lists groups."""
    rt = double[0]
    room2 = Room.objects.create(room_number="TEST-GLIST-102", room_type=rt, floor=1)
    group, _ = create_group_booking(
        client=client_fixture,
        name="List Test",
        rooms=[double[1], room2],
        check_in=_dt.date(2026, 10, 1),
        check_out=_dt.date(2026, 10, 3),
    )

    response = client.get(f"/api/group-bookings/?client={client_fixture.id}")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["id"] == group.id


@pytest.mark.django_db
def test_group_booking_detail_api(client, double, client_fixture):
    """GET /api/group-bookings/<pk>/ returns group detail."""
    group, _ = create_group_booking(
        client=client_fixture,
        name="Detail Test",
        rooms=[double[1]],
        check_in=_dt.date(2026, 10, 1),
        check_out=_dt.date(2026, 10, 2),
    )

    response = client.get(f"/api/group-bookings/{group.id}/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Detail Test"
    assert data["total_rooms"] == 1
    assert len(data["bookings"]) == 1


@pytest.mark.django_db
def test_group_booking_api_missing_client_param(client):
    response = client.get("/api/group-bookings/")
    assert response.status_code == 400
    assert "client parameter required" in response.json()["detail"]


@pytest.mark.django_db
def test_group_booking_api_not_found(client):
    response = client.get("/api/group-bookings/99999/")
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Waitlist API tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_waitlist_create(client, double):
    """POST /api/waitlist/ creates a waitlist entry."""
    rt = double[0]
    created_client = Client.objects.create(first_name="Wait", last_name="List", email="waitlist@test.com")
    response = client.post("/api/waitlist/", {
        "client_id": created_client.id,
        "room_type_id": rt.id,
        "check_in": "2026-12-01",
        "check_out": "2026-12-03",
        "guests": 1,
        "notes": "Want sea view",
    })
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "waiting"
    assert data["room_type_name"] == "Double"
    assert data["guests"] == 1


@pytest.mark.django_db
def test_waitlist_list(client, double, client_fixture):
    """GET /api/waitlist/list/?client=<id> lists entries."""
    rt = double[0]
    entry = add_waitlist_entry(
        client=client_fixture,
        room_type_id=rt.id,
        check_in=_dt.date(2026, 12, 1),
        check_out=_dt.date(2026, 12, 3),
    )
    response = client.get(f"/api/waitlist/list/?client={client_fixture.id}")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == entry.id


@pytest.mark.django_db
def test_waitlist_detail(client, double, client_fixture):
    """GET /api/waitlist/<pk>/ returns entry detail."""
    rt = double[0]
    entry = add_waitlist_entry(
        client=client_fixture,
        room_type_id=rt.id,
        check_in=_dt.date(2026, 12, 1),
        check_out=_dt.date(2026, 12, 2),
    )
    response = client.get(f"/api/waitlist/{entry.id}/")
    assert response.status_code == 200
    data = response.json()
    assert data["client_name"] == "Test Guest"
    assert data["notes"] == ""


@pytest.mark.django_db
def test_waitlist_cancel(client, double, client_fixture):
    """POST /api/waitlist/<pk>/ with action=cancel marks entry cancelled."""
    rt = double[0]
    entry = add_waitlist_entry(
        client=client_fixture,
        room_type_id=rt.id,
        check_in=_dt.date(2026, 12, 1),
        check_out=_dt.date(2026, 12, 2),
    )
    response = client.post(f"/api/waitlist/{entry.id}/", {"action": "cancel"})
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "Waitlist entry cancelled."
    entry.refresh_from_db()
    assert entry.status == "cancelled"


@pytest.mark.django_db
def test_waitlist_mark_booked(client, double, client_fixture):
    """POST /api/waitlist/<pk>/ with action=book on notified entry."""
    rt = double[0]
    entry = add_waitlist_entry(
        client=client_fixture,
        room_type_id=rt.id,
        check_in=_dt.date(2026, 12, 1),
        check_out=_dt.date(2026, 12, 2),
    )
    # Manually set status to notified first
    entry.status = "notified"
    entry.notified_at = _dt.datetime.now(_dt.timezone.utc).replace(tzinfo=None)
    entry.save(update_fields=["status", "notified_at"])

    response = client.post(f"/api/waitlist/{entry.id}/", {"action": "book"})
    assert response.status_code == 200
    entry.refresh_from_db()
    assert entry.status == "booked"


@pytest.mark.django_db
def test_waitlist_notify_check_double_available(client, double):
    """check_and_notify_waitlist sends notification when room becomes available."""
    rt, room = double
    created_client = Client.objects.create(first_name="Notify", last_name="Me", email="notify@test.com")
    entry = add_waitlist_entry(
        client=created_client,
        room_type_id=rt.id,
        check_in=_dt.date(2026, 12, 1),
        check_out=_dt.date(2026, 12, 2),
    )
    notified = check_and_notify_waitlist()
    assert entry.id in notified
    entry.refresh_from_db()
    assert entry.status == "notified"
    assert entry.notified_at is not None
    assert Notification.objects.filter(recipient=created_client, type="reminder").exists()


@pytest.mark.django_db
def test_waitlist_api_missing_client_param(client):
    response = client.get("/api/waitlist/list/")
    assert response.status_code == 400
    assert "client parameter required" in response.json()["detail"]


@pytest.mark.django_db
def test_waitlist_api_not_found(client):
    response = client.get("/api/waitlist/99999/")
    assert response.status_code == 404


@pytest.mark.django_db
def test_waitlist_invalid_dates(client):
    created_client = Client.objects.create(first_name="X", last_name="Y", email="xy@test.com")
    response = client.post("/api/waitlist/", {
        "client_id": created_client.id,
        "room_type_id": 999,
        "check_in": "2026-12-05",
        "check_out": "2026-12-01",
    })
    assert response.status_code == 400


# ---------------------------------------------------------------------------
# Digital Key API tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_digital_key_create(client, double):
    """POST /api/bookings/<pk>/key/ issues a key for a checked-in booking."""
    rt, room = double
    booking = Booking.objects.create(
        room=room,
        client=Client.objects.create(first_name="Key", last_name="Holder", email="key@example.com"),
        check_in=_dt.date(2026, 12, 1),
        check_out=_dt.date(2026, 12, 3),
        status=BookingStatus.CHECKED_IN,
        total_price=Decimal("600.00"),
    )
    response = client.post(f"/api/bookings/{booking.id}/key/")
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "active"
    assert len(data["code"]) == 8
    assert data["room_number"] == room.room_number


@pytest.mark.django_db
def test_digital_key_get(client, double):
    """GET /api/digital-keys/<pk>/ returns key detail."""
    rt, room = double
    booking = Booking.objects.create(
        room=room,
        client=Client.objects.create(first_name="Key", last_name="Get", email="keyget@example.com"),
        check_in=_dt.date(2026, 12, 1),
        check_out=_dt.date(2026, 12, 2),
        status=BookingStatus.CHECKED_IN,
        total_price=Decimal("300.00"),
    )
    key = issue_digital_key(booking)
    response = client.get(f"/api/digital-keys/{key.id}/")
    assert response.status_code == 200
    data = response.json()
    assert data["code"] == key.code
    assert data["booking_id"] == booking.id


@pytest.mark.django_db
def test_digital_key_invalidate(client, double):
    """POST /api/digital-keys/<pk>/ invalidates an active key."""
    rt, room = double
    booking = Booking.objects.create(
        room=room,
        client=Client.objects.create(first_name="Inv", last_name="Test", email="inv@example.com"),
        check_in=_dt.date(2026, 12, 1),
        check_out=_dt.date(2026, 12, 2),
        status=BookingStatus.CHECKED_IN,
        total_price=Decimal("300.00"),
    )
    key = issue_digital_key(booking)
    response = client.post(f"/api/digital-keys/{key.id}/")
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "Digital key invalidated."
    key.refresh_from_db()
    assert key.status == "invalidated"
    assert key.invalidated_at is not None


@pytest.mark.django_db
def test_digital_key_not_checked_in(client, double):
    """Issuing a key for a non-checked-in booking returns 400."""
    rt, room = double
    booking = Booking.objects.create(
        room=room,
        client=Client.objects.create(first_name="Not", last_name="In", email="notin@example.com"),
        check_in=_dt.date(2026, 12, 1),
        check_out=_dt.date(2026, 12, 2),
        status=BookingStatus.CONFIRMED,
        total_price=Decimal("300.00"),
    )
    response = client.post(f"/api/bookings/{booking.id}/key/")
    assert response.status_code == 400
    assert "checked-in" in response.json()["detail"].lower()


@pytest.mark.django_db
def test_digital_key_not_found(client):
    response = client.get("/api/digital-keys/99999/")
    assert response.status_code == 404


@pytest.mark.django_db
def test_digital_key_booking_not_found(client):
    response = client.post("/api/bookings/99999/key/")
    assert response.status_code == 404


@pytest.mark.django_db
def test_issue_digital_key_already_exists(client, double):
    """Service raises ValueError when key already exists for a booking."""
    rt, room = double
    booking = Booking.objects.create(
        room=room,
        client=Client.objects.create(first_name="Dup", last_name="Key", email="dup@example.com"),
        check_in=_dt.date(2026, 12, 1),
        check_out=_dt.date(2026, 12, 2),
        status=BookingStatus.CHECKED_IN,
        total_price=Decimal("300.00"),
    )
    issue_digital_key(booking)
    with pytest.raises(ValueError, match="already exists"):
        issue_digital_key(booking)

# ---------------------------------------------------------------------------
# Early/Late Surcharge tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_surcharge_estimate_no_rules(client, double):
    """No surcharges when no rules exist."""
    rt = double[0]
    resp = client.get(f"/api/surcharges/estimate/?room_type={rt.id}&check_in_time=08:00")
    assert resp.status_code == 200
    data = resp.json()
    assert data["surcharges"] == []
    assert data["total_surcharge"] == "0.00"


@pytest.mark.django_db
def test_surcharge_estimate_applies_early_check_in(client, double):
    """Surcharge triggered when check-in before threshold."""
    from hotel_ai.bookings.models import EarlyLateSurcharge
    rt = double[0]
    EarlyLateSurcharge.objects.create(
        room_type=rt,
        surcharge_type=EarlyLateSurcharge.SurchargeType.EARLY_CHECK_IN,
        time_threshold=_dt.time(9, 0),
        amount=Decimal("50.00"),
        currency="PLN",
        active=True,
    )
    resp = client.get(f"/api/surcharges/estimate/?room_type={rt.id}&check_in_time=08:00")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["surcharges"]) == 1
    assert data["surcharges"][0]["type"] == "early_check_in"
    assert data["total_surcharge"] == "50.00"


@pytest.mark.django_db
def test_surcharge_estimate_no_trigger_when_within(client, double):
    """No surcharge when check-in is after threshold."""
    from hotel_ai.bookings.models import EarlyLateSurcharge
    rt = double[0]
    EarlyLateSurcharge.objects.create(
        room_type=rt,
        surcharge_type=EarlyLateSurcharge.SurchargeType.EARLY_CHECK_IN,
        time_threshold=_dt.time(9, 0),
        amount=Decimal("50.00"),
        currency="PLN",
        active=True,
    )
    resp = client.get(f"/api/surcharges/estimate/?room_type={rt.id}&check_in_time=10:00")
    assert resp.status_code == 200
    data = resp.json()
    assert data["surcharges"] == []
    assert data["total_surcharge"] == "0.00"


@pytest.mark.django_db
def test_surcharge_apply_via_api(client, double):
    """POST /api/bookings/<pk>/surcharges/ adjusts total_price."""
    from hotel_ai.bookings.models import Booking, BookingStatus, EarlyLateSurcharge
    rt, room = double
    customer = Client.objects.create(first_name="Test", last_name="User", email="sur@test.com")
    EarlyLateSurcharge.objects.create(
        room_type=rt,
        surcharge_type=EarlyLateSurcharge.SurchargeType.EARLY_CHECK_IN,
        time_threshold=_dt.time(9, 0),
        amount=Decimal("50.00"),
        currency="PLN",
        active=True,
    )
    booking = Booking.objects.create(
        room=room,
        client=customer,
        check_in=_dt.date(2026, 12, 1),
        check_out=_dt.date(2026, 12, 2),
        status=BookingStatus.CONFIRMED,
        total_price=Decimal("300.00"),
    )
    resp = client.post(
        f"/api/bookings/{booking.id}/surcharges/",
        json.dumps({"early_check_in": "08:00"}),
        content_type="application/json",
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["new_total_price"] == "350.00"
    assert data["delta"] == "50.00"


@pytest.mark.django_db
def test_surcharge_estimate_missing_room_type(client):
    resp = client.get("/api/surcharges/estimate/")
    assert resp.status_code == 400


@pytest.mark.django_db
def test_service_calculate_early_late_surcharge_with_both(client, double):
    """Both early and late surcharges combine correctly."""
    from hotel_ai.bookings.models import EarlyLateSurcharge
    rt = double[0]
    EarlyLateSurcharge.objects.create(
        room_type=rt,
        surcharge_type=EarlyLateSurcharge.SurchargeType.EARLY_CHECK_IN,
        time_threshold=_dt.time(9, 0),
        amount=Decimal("50.00"),
        currency="PLN",
        active=True,
    )
    EarlyLateSurcharge.objects.create(
        room_type=rt,
        surcharge_type=EarlyLateSurcharge.SurchargeType.LATE_CHECK_OUT,
        time_threshold=_dt.time(11, 0),
        amount=Decimal("75.00"),
        currency="PLN",
        active=True,
    )
    total = calculate_early_late_surcharge(rt, _dt.time(8, 0), _dt.time(13, 0))
    assert total == Decimal("125.00")


@pytest.mark.django_db
def test_service_apply_clears_existing_surcharge(client, double):
    """Clearing a time removes its surcharge from price."""
    from hotel_ai.bookings.models import Booking, BookingStatus, EarlyLateSurcharge
    rt, room = double
    customer = Client.objects.create(first_name="Clr", last_name="X", email="clr@test.com")
    EarlyLateSurcharge.objects.create(
        room_type=rt,
        surcharge_type=EarlyLateSurcharge.SurchargeType.EARLY_CHECK_IN,
        time_threshold=_dt.time(9, 0),
        amount=Decimal("50.00"),
        currency="PLN",
        active=True,
    )
    booking = Booking.objects.create(
        room=room,
        client=customer,
        check_in=_dt.date(2026, 12, 1),
        check_out=_dt.date(2026, 12, 2),
        status=BookingStatus.CONFIRMED,
        total_price=Decimal("350.00"),
        early_check_in=_dt.time(8, 0),
    )
    updated, delta = apply_early_late_times(booking, check_in_time=None)
    assert delta == Decimal("-50.00")
    assert updated.total_price == Decimal("300.00")
    assert updated.early_check_in is None


@pytest.mark.django_db
def test_service_creates_log_on_apply(client, double):
    """A surcharges_applied log entry is created on each call."""
    from hotel_ai.bookings.models import Booking, BookingStatus, EarlyLateSurcharge
    rt, room = double
    customer = Client.objects.create(first_name="Log", last_name="X", email="log@test.com")
    EarlyLateSurcharge.objects.create(
        room_type=rt,
        surcharge_type=EarlyLateSurcharge.SurchargeType.EARLY_CHECK_IN,
        time_threshold=_dt.time(9, 0),
        amount=Decimal("50.00"),
        active=True,
    )
    booking = Booking.objects.create(
        room=room,
        client=customer,
        check_in=_dt.date(2026, 12, 1),
        check_out=_dt.date(2026, 12, 2),
        status=BookingStatus.CONFIRMED,
        total_price=Decimal("300.00"),
    )
    apply_early_late_times(booking, check_in_time=_dt.time(8, 0))
    assert BookingLog.objects.filter(
        booking=booking, action="surcharges_applied"
    ).exists()


# ---------------------------------------------------------------------------
# Task #33: Template localization tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_email_subject_translated_for_polish_client(django_db_blocker):
    """Email subjects are translated for Polish-language clients."""
    from django.core import mail
    from django.test import override_settings
    from hotel_ai.bookings.emails import send_booking_confirmation
    from hotel_ai.bookings.models import Client, Booking, Room, RoomType

    # Create Polish client
    pl_client = Client.objects.create(first_name="Jan", last_name="Kowalski", email="jan@test.com", language="pl")
    pl_rt = RoomType.objects.create(name="Single", base_price_per_night=Decimal("200.00"), capacity=1)
    pl_room = Room.objects.create(room_number="101", room_type=pl_rt, floor=1)
    booking = Booking.objects.create(room=pl_room, client=pl_client, check_in=_dt.date(2026, 12, 1), check_out=_dt.date(2026, 12, 2), status="confirmed", total_price=Decimal("200.00"))

    with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
        send_booking_confirmation(booking)
        # The Polish translation of "Your Booking is Confirmed!" is "Twoja Rezerwacja jest Potwierdzona!"
        assert "Twoja Rezerwacja jest Potwierdzona!" in mail.outbox[0].subject


@pytest.mark.django_db
def test_sms_message_translated_for_polish_client(django_db_blocker):
    """SMS messages are translated for Polish-language clients."""
    from unittest.mock import patch
    from hotel_ai.bookings.sms import format_booking_message
    from hotel_ai.bookings.models import Client, Booking, Room, RoomType

    # Create Polish client
    pl_client = Client.objects.create(first_name="Jan", last_name="Kowalski", email="jan@test.com", language="pl")
    pl_rt = RoomType.objects.create(name="PolishDouble", base_price_per_night=Decimal("300.00"), capacity=2)
    pl_room = Room.objects.create(room_number="201", room_type=pl_rt, floor=1)
    booking = Booking.objects.create(room=pl_room, client=pl_client, check_in=_dt.date(2026, 12, 1), check_out=_dt.date(2026, 12, 3), status="confirmed", total_price=Decimal("600.00"), rate_plan=None)

    # Polish labels: "Pokój", "Noce", "Razem"
    msg = format_booking_message(booking)
    assert "Pokój:" in msg, f"Expected 'Pokój:' in message but got: {msg}"
    assert "Noce:" in msg, f"Expected 'Noce:' in message but got: {msg}"
    assert "Razem:" in msg, f"Expected 'Razem:' in message but got: {msg}"

    # English client should get English labels
    en_client = Client.objects.create(first_name="John", last_name="Doe", email="john@test.com", language="en")
    en_rt = RoomType.objects.create(name="EnglishDouble", base_price_per_night=Decimal("300.00"), capacity=2)
    en_room = Room.objects.create(room_number="301", room_type=en_rt, floor=1)
    booking2 = Booking.objects.create(room=en_room, client=en_client, check_in=_dt.date(2026, 12, 1), check_out=_dt.date(2026, 12, 3), status="confirmed", total_price=Decimal("600.00"), rate_plan=None)
    msg_en = format_booking_message(booking2)
    assert "Room:" in msg_en, f"Expected 'Room:' in message but got: {msg_en}"
    assert "Nights:" in msg_en, f"Expected 'Nights:' in message but got: {msg_en}"
    assert "Total:" in msg_en, f"Expected 'Total:' in message but got: {msg_en}"


@pytest.mark.django_db
def test_notification_message_translated(django_db_blocker):
    """In-app notification messages are translated for Polish-language clients."""
    from hotel_ai.bookings.services import create_booking
    from hotel_ai.bookings.models import Client, Booking, Room, RoomType

    # Create Polish client
    pl_client = Client.objects.create(first_name="Jan", last_name="Kowalski", email="jan@test.com", language="pl")
    pl_rt = RoomType.objects.create(name="PolishSingle", base_price_per_night=Decimal("200.00"), capacity=1)
    pl_room = Room.objects.create(room_number="101", room_type=pl_rt, floor=1)
    # Create booking directly to avoid overlap issues
    booking = Booking.objects.create(
        room=pl_room,
        client=pl_client,
        check_in=_dt.date(2026, 12, 1),
        check_out=_dt.date(2026, 12, 2),
        status="confirmed",
        total_price=Decimal("200.00"),
    )

    # create_booking creates a CONFIRMED notification - check the message
    # Use the same room to avoid overlap, but create a new one
    with django_db_blocker.unblock():
        # Create another booking on the same room after the first one checks out
        booking2_room = Room.objects.create(room_number="102", room_type=pl_rt, floor=1)
        create_booking(room=booking2_room, client=pl_client, check_in=_dt.date(2026, 12, 3), check_out=_dt.date(2026, 12, 5), guests=1)

    # Check that a Polish notification was created
    pl_notif = Notification.objects.filter(recipient=pl_client, type="confirmed").first()
    assert pl_notif is not None, "Expected a confirmed notification for Polish client"
    # Polish translation uses "potwierdzona" (lowercase) in the middle of the sentence
    assert "potwierdzona" in pl_notif.message.lower(), f"Expected Polish 'potwierdzona' in notification but got: {pl_notif.message}"


@pytest.mark.django_db
def test_sms_confirmation_sent_to_polish_client(django_db_blocker):
    """SMS confirmation is sent with Polish labels for Polish clients."""
    from unittest.mock import patch
    from hotel_ai.bookings.sms import send_sms_confirmation
    from hotel_ai.bookings.models import Client, Booking, Room, RoomType

    pl_client = Client.objects.create(first_name="Jan", last_name="Kowalski", email="jan@test.com", language="pl")
    pl_rt = RoomType.objects.create(name="PolishRoom", base_price_per_night=Decimal("300.00"), capacity=2)
    pl_room = Room.objects.create(room_number="201", room_type=pl_rt, floor=1)
    booking = Booking.objects.create(room=pl_room, client=pl_client, check_in=_dt.date(2026, 12, 1), check_out=_dt.date(2026, 12, 3), status="confirmed", total_price=Decimal("600.00"), rate_plan=None)

    with patch("hotel_ai.bookings.sms._send_message") as mock_send:
        send_sms_confirmation(booking)
        mock_send.assert_called_once()
        # Check the call args - _send_message(first_arg, body_arg)
        call_args = mock_send.call_args
        body = call_args[0][1]  # second positional arg is body
        # Polish labels
        assert "Pokój:" in body, f"Expected 'Pokój:' in SMS body but got: {body}"
        assert "Noce:" in body, f"Expected 'Noce:' in SMS body but got: {body}"
        assert "Razem:" in body, f"Expected 'Razem:' in SMS body but got: {body}"


# ---------------------------------------------------------------------------
# Task #32: Split stay / partial booking tests
# ---------------------------------------------------------------------------


@pytest.fixture
def two_rooms(db):
    """Return a single and a double room (different types)."""
    rt1 = RoomType.objects.create(name="Single", base_price_per_night=Decimal("150.00"), capacity=1)
    r1 = Room.objects.create(room_number="101", room_type=rt1, floor=1)
    rt2 = RoomType.objects.create(name="Double", base_price_per_night=Decimal("250.00"), capacity=2)
    r2 = Room.objects.create(room_number="201", room_type=rt2, floor=2)
    return r1, r2


@pytest.mark.django_db
def test_create_split_stay_two_segments(client, two_rooms):
    """A valid split stay creates two bookings under one SplitStay."""
    from hotel_ai.bookings.serializers import SplitStayCreateSerializer
    r1, r2 = two_rooms
    customer = Client.objects.create(first_name="Split", last_name="Guest", email="split@test.com")
    payload = {
        "name": "Weekend + Conference",
        "client_id": customer.id,
        "segments": [
            {"room_id": r1.id, "check_in": "2026-12-01", "check_out": "2026-12-03"},
            {"room_id": r2.id, "check_in": "2026-12-03", "check_out": "2026-12-05"},
        ],
    }
    response = client.post("/api/split-stays/", json.dumps(payload), content_type="application/json")
    assert response.status_code == 201, response.content.decode()
    data = json.loads(response.content)
    assert data["split_stay"]["client"] == customer.id
    assert data["split_stay"]["total_nights"] == 4
    assert len(data["bookings"]) == 2
    bookings_ids = {b["id"] for b in data["bookings"]}
    assert SplitStay.objects.filter(id=data["split_stay"]["id"], client=customer).exists()
    assert Booking.objects.filter(split_stay_id=data["split_stay"]["id"]).count() == 2


@pytest.mark.django_db
def test_create_split_stay_overlapping_segments_rejected(client, double, client_fixture):
    """Overlapping segments raise a validation error (400)."""
    _, room = double
    payload = {
        "name": "Bad overlap",
        "client_id": client_fixture.id,
        "segments": [
            {"room_id": room.id, "check_in": "2026-12-01", "check_out": "2026-12-03"},
            {"room_id": room.id, "check_in": "2026-12-02", "check_out": "2026-12-04"},
        ],
    }
    response = client.post("/api/split-stays/", json.dumps(payload), content_type="application/json")
    assert response.status_code == 400


@pytest.mark.django_db
def test_split_stay_detail_api(client, two_rooms, client_fixture):
    """GET /api/split-stays/<pk>/ returns full detail including segments."""
    r1, r2 = two_rooms
    stay, bookings = create_split_stay(
        client=client_fixture,
        name="Test Split",
        segments=[
            {"room": r1, "check_in": _dt.date(2026, 12, 1), "check_out": _dt.date(2026, 12, 3)},
            {"room": r2, "check_in": _dt.date(2026, 12, 3), "check_out": _dt.date(2026, 12, 5)},
        ],
    )
    response = client.get(f"/api/split-stays/{stay.id}/")
    assert response.status_code == 200
    data = json.loads(response.content)
    assert data["id"] == stay.id
    assert data["total_nights"] == 4
    assert len(data["segments"]) == 2


@pytest.mark.django_db
def test_split_stay_list_by_client(client, two_rooms, client_fixture):
    """GET /api/split-stays/list/?client=<id> returns only this client's stays."""
    r1, r2 = two_rooms
    stay, _ = create_split_stay(
        client=client_fixture,
        name="My Split",
        segments=[
            {"room": r1, "check_in": _dt.date(2026, 12, 1), "check_out": _dt.date(2026, 12, 2)},
            {"room": r2, "check_in": _dt.date(2026, 12, 2), "check_out": _dt.date(2026, 12, 3)},
        ],
    )
    other = Client.objects.create(first_name="Other", last_name="Guest", email="other@test.com")
    another_rt = RoomType.objects.create(name="Suite", base_price_per_night=Decimal("500.00"), capacity=2)
    another_room = Room.objects.create(room_number="301", room_type=another_rt, floor=3)
    create_split_stay(
        client=other,
        name="Their Split",
        segments=[{"room": another_room, "check_in": _dt.date(2026, 12, 1), "check_out": _dt.date(2026, 12, 2)}],
    )
    response = client.get(f"/api/split-stays/list/?client={client_fixture.id}")
    assert response.status_code == 200
    data = json.loads(response.content)
    assert len(data) == 1
    assert data[0]["id"] == stay.id


@pytest.mark.django_db
def test_service_rejects_reverse_ordered_segments(client, two_rooms):
    """Segments given out of chronological order are auto-sorted but non-overlapping check still works."""
    r1, r2 = two_rooms
    with pytest.raises(ValueError, match="overlap"):
        create_split_stay(
            client=Client.objects.first() or Client.objects.create(first_name="X", last_name="Y", email="x@y.com"),
            name="Overlap",
            segments=[
                {"room": r1, "check_in": _dt.date(2026, 12, 2), "check_out": _dt.date(2026, 12, 4)},
                {"room": r2, "check_in": _dt.date(2026, 12, 1), "check_out": _dt.date(2026, 12, 3)},
            ],
        )


@pytest.mark.django_db
def test_service_single_segment_works(client, double):
    """A split stay with a single segment is valid and just creates one booking."""
    _, room = double
    customer = Client.objects.create(first_name="Solo", last_name="Traveler", email="solo@test.com")
    stay, bookings = create_split_stay(
        client=customer,
        name="Just One",
        segments=[{"room": room, "check_in": _dt.date(2026, 12, 1), "check_out": _dt.date(2026, 12, 3)}],
    )
    assert stay.total_nights == 2
    assert len(bookings) == 1
    assert bookings[0].split_stay == stay
