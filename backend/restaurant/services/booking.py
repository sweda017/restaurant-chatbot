"""Table booking rules: validation, capacity check, creation, cancellation."""
from datetime import datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from core.utils import generate_reference, parse_date, parse_time, validate_phone
from restaurant.models import TableBooking
from restaurant.services.customers import get_or_create_customer
from restaurant.services.info import fmt_time, get_restaurant, hours_for

ACTIVE_STATUSES = ("pending", "confirmed")


class BookingError(Exception):
    status_code = 400


class SlotUnavailable(BookingError):
    status_code = 409


def _validate_slot(date_value, time_value, guests):
    try:
        d, t = parse_date(date_value), parse_time(time_value)
    except ValueError as exc:
        raise BookingError(str(exc))
    try:
        guests = int(guests)
    except (TypeError, ValueError):
        raise BookingError("Number of guests must be a whole number.")
    if not 1 <= guests <= settings.RESTAURANT_MAX_PARTY:
        raise BookingError(f"We can book 1 to {settings.RESTAURANT_MAX_PARTY} guests online. For larger groups please contact staff.")
    now = timezone.localtime()
    if d < now.date() or (d == now.date() and t <= now.time()):
        raise BookingError("That date and time is in the past.")
    window = hours_for(get_restaurant(), d)
    if window is None:
        raise SlotUnavailable("We are closed on that day.")
    last = (datetime.combine(d, window[1]) - timedelta(minutes=settings.RESTAURANT_LAST_SEATING_BUFFER_MIN)).time()
    if not (window[0] <= t <= last):
        raise SlotUnavailable(
            f"We take reservations between {fmt_time(window[0])} and {fmt_time(last)} on that day."
        )
    return d, t, guests


def seats_taken(d, t):
    rows = TableBooking.objects.filter(booking_date=d, booking_time=t, status__in=ACTIVE_STATUSES)
    return sum(b.guests for b in rows)


def check_availability(date_value, time_value, guests):
    """Simple capacity rule: total guests per exact time slot <= RESTAURANT_SLOT_CAPACITY."""
    d, t, guests = _validate_slot(date_value, time_value, guests)
    left = settings.RESTAURANT_SLOT_CAPACITY - seats_taken(d, t)
    return {
        "available": left >= guests,
        "date": d.isoformat(),
        "time": fmt_time(t),
        "guests": guests,
        "seats_left": max(left, 0),
    }


def booking_to_dict(b):
    return {
        "reference_code": b.reference_code,
        "status": b.status,
        "name": b.customer.name,
        "phone": b.customer.phone,
        "date": b.booking_date.isoformat(),
        "time": fmt_time(b.booking_time),
        "guests": b.guests,
        "special_request": b.special_request,
    }


def booking_to_card(b):
    return {"type": "booking", **booking_to_dict(b)}


@transaction.atomic
def create_booking(name, phone, date_value, time_value, guests, special_request=""):
    name = (name or "").strip()
    if not name:
        raise BookingError("Guest name is required.")
    try:
        phone = validate_phone(phone)
    except ValueError as exc:
        raise BookingError(str(exc))
    d, t, guests = _validate_slot(date_value, time_value, guests)
    # lock the slot's rows while counting so two requests cannot both take the last seats
    taken = sum(b.guests for b in TableBooking.objects.select_for_update().filter(
        booking_date=d, booking_time=t, status__in=ACTIVE_STATUSES))
    if settings.RESTAURANT_SLOT_CAPACITY - taken < guests:
        raise SlotUnavailable("Sorry, that time slot is fully booked. Please try another time.")
    customer = get_or_create_customer(name, phone)
    return TableBooking.objects.create(
        customer=customer,
        booking_date=d,
        booking_time=t,
        guests=guests,
        special_request=(special_request or "")[:300],
        status="confirmed",
        reference_code=generate_reference("HUE", TableBooking),
    )


def get_booking(reference_code):
    try:
        return TableBooking.objects.select_related("customer").get(reference_code=(reference_code or "").strip().upper())
    except TableBooking.DoesNotExist:
        raise BookingError("No booking found with that reference code.")


def cancel_booking(reference_code):
    booking = get_booking(reference_code)
    if booking.status == "cancelled":
        raise BookingError("That booking is already cancelled.")
    booking.status = "cancelled"
    booking.save(update_fields=["status"])
    return booking
