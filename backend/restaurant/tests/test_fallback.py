"""Built-in answers used when Groq is unavailable."""
import uuid

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from core.groq_client import GroqUnavailable
from restaurant.models import Conversation
from restaurant.services import fallback


@pytest.fixture
def conv(seeded):
    return Conversation.objects.create(session_id=uuid.uuid4())


def names(cards):
    return [c["name"] for c in cards]


def test_veg_and_non_veg(conv):
    _, cards, _ = fallback.answer(conv, "show me veg dishes")
    assert cards and all(c["is_veg"] for c in cards)
    _, cards, _ = fallback.answer(conv, "any non veg?")
    assert cards and not any(c["is_veg"] for c in cards)


def test_category_and_price_in_rupees(conv):
    _, cards, _ = fallback.answer(conv, "curries under 300")
    assert set(names(cards)) == {"Paneer Butter Masala", "Smoked Dal Makhani"}
    assert all(c["price"] <= 300 for c in cards)


def test_popular_and_unavailable_note(conv):
    _, cards, _ = fallback.answer(conv, "what's popular?")
    assert cards and all(c["is_available"] for c in cards)
    reply, cards, _ = fallback.answer(conv, "gobi manchurian")
    assert "sold out" in reply and cards[0]["is_available"] is False


def test_order_tracking_hours_delivery_booking(conv):
    reply, cards, _ = fallback.answer(conv, "track order ORD-4912")
    assert "Out for Delivery" in reply and cards[0]["type"] == "order"
    assert "ORD-4912" in fallback.answer(conv, "track my order")[0]
    assert "Mon – Thu" in fallback.answer(conv, "what are your opening hours")[0]
    assert "₹500" in fallback.answer(conv, "do you deliver?")[0]
    assert "Reserve a Table" in fallback.answer(conv, "I want to book a table")[0]


def test_staff_handoff(conv):
    reply, cards, _ = fallback.answer(conv, "I want to talk to a person")
    conv.refresh_from_db()
    assert conv.status == "handoff" and cards[0]["type"] == "handoff"


def test_unknown_gets_help(conv):
    assert "menu" in fallback.answer(conv, "asdf qwerty zzz")[0].lower()


@override_settings(DEBUG=True)
def test_chat_endpoint_uses_fallback_and_shows_dev_note(seeded, monkeypatch):
    def boom(*a, **k):
        raise GroqUnavailable("Groq rejected the API key.")
    monkeypatch.setattr("restaurant.views.run_chat", boom)
    monkeypatch.setattr("restaurant.views.smart_svc.answer", lambda *a, **k: None)  # force Groq, then fallback
    r = APIClient().post("/api/restaurant/chat/", {"session_id": str(uuid.uuid4()), "message": "veg dishes"}, format="json").json()
    assert r["cards"] and "Developer note" in r["reply"] and "rejected the API key" in r["reply"]
