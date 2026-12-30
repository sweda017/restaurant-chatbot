"""Rate limiting, phone validation, parsing and reference-code helpers."""
import random
import re
from datetime import date, datetime

from django.conf import settings
from django.core.cache import cache

PHONE_RE = re.compile(r"^\+?[\d\s().-]{7,20}$")
TIME_FORMATS = ("%I:%M %p", "%I:%M%p", "%I %p", "%I%p", "%H:%M", "%H:%M:%S")


def validate_phone(phone):
    phone = (phone or "").strip()
    if not PHONE_RE.match(phone) or len(re.sub(r"\D", "", phone)) < 7:
        raise ValueError("Please provide a valid phone number.")
    return phone


def parse_time(value):
    if hasattr(value, "hour"):
        return value
    text = str(value or "").strip().upper().replace(".", "")
    for fmt in TIME_FORMATS:
        try:
            return datetime.strptime(text, fmt).time()
        except ValueError:
            continue
    raise ValueError(f"Could not understand the time '{value}'. Use a format like 7:30 PM.")


def parse_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"Could not understand the date '{value}'. Use YYYY-MM-DD.")


def rate_limited(key, limit=None, window=None):
    """True when `key` has exceeded `limit` hits in `window` seconds (cache based)."""
    limit = limit or settings.CHAT_RATE_LIMIT
    window = window or settings.CHAT_RATE_WINDOW
    cache_key = f"ratelimit:{key}"
    cache.add(cache_key, 0, window)
    try:
        count = cache.incr(cache_key)
    except ValueError:  # key expired between add() and incr()
        cache.set(cache_key, 1, window)
        count = 1
    return count > limit


def generate_reference(prefix, model, field="reference_code"):
    for _ in range(25):
        code = f"{prefix}-{random.randint(1000, 9999)}"
        if not model.objects.filter(**{field: code}).exists():
            return code
    return f"{prefix}-{random.randint(100000, 999999)}"
