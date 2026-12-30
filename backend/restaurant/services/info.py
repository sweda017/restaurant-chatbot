"""Restaurant details and opening hours."""
from datetime import timedelta

from django.utils import timezone

from core.utils import parse_date, parse_time
from restaurant.models import Restaurant

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
SHORT = {"mon": "Mon", "tue": "Tue", "wed": "Wed", "thu": "Thu", "fri": "Fri", "sat": "Sat", "sun": "Sun"}


def get_restaurant():
    restaurant = Restaurant.objects.filter(is_active=True).first()
    if restaurant is None:
        raise LookupError("The restaurant has not been configured yet.")
    return restaurant


def fmt_time(t):
    return t.strftime("%I:%M %p").lstrip("0")


def day_key(d):
    return DAYS[d.weekday()]


def hours_for(restaurant, d):
    """(open_time, close_time) for date `d`, or None when closed."""
    h = (restaurant.opening_hours or {}).get(day_key(d))
    if not h or not h.get("open") or not h.get("close"):
        return None
    return parse_time(h["open"]), parse_time(h["close"])


def format_hours(window):
    return "Closed" if window is None else f"{fmt_time(window[0])} – {fmt_time(window[1])}"


def hours_summary(restaurant):
    """Group consecutive days with identical hours: Mon – Thu / Fri – Sat / Sun."""
    entries = []
    for key in DAYS:
        h = (restaurant.opening_hours or {}).get(key)
        window = (parse_time(h["open"]), parse_time(h["close"])) if h and h.get("open") and h.get("close") else None
        entries.append((key, format_hours(window)))
    groups = []
    for key, text in entries:
        if groups and groups[-1]["hours"] == text:
            groups[-1]["days"].append(key)
        else:
            groups.append({"hours": text, "days": [key]})
    for g in groups:
        first, last = g["days"][0], g["days"][-1]
        g["label"] = SHORT[first] if first == last else f"{SHORT[first]} – {SHORT[last]}"
    return groups


def resolve_day(value, today=None):
    """'today', 'tomorrow', 'friday', '2026-12-18' -> date."""
    today = today or timezone.localdate()
    v = (value or "today").strip().lower()
    if v in ("today", "tonight", "now"):
        return today
    if v == "tomorrow":
        return today + timedelta(days=1)
    for i, key in enumerate(DAYS):
        if v[:3] == key:
            return today + timedelta(days=(i - today.weekday()) % 7)
    return parse_date(v)


def is_open_now(restaurant):
    now = timezone.localtime()
    window = hours_for(restaurant, now.date())
    return bool(window and window[0] <= now.time() <= window[1])


def info_payload(restaurant):
    today = timezone.localdate()
    window = hours_for(restaurant, today)
    return {
        "name": restaurant.name,
        "address": restaurant.address,
        "phone": restaurant.phone,
        "email": restaurant.email,
        "delivery_info": restaurant.delivery_info,
        "opening_hours": restaurant.opening_hours,
        "hours_summary": hours_summary(restaurant),
        "today": {"key": day_key(today), "date": today.isoformat(), "hours": format_hours(window), "is_open_now": is_open_now(restaurant)},
    }
