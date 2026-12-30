"""The built-in concierge answers menu / price / info / follow-up questions from the database."""
import uuid

import pytest
from rest_framework.test import APIClient

BASE = "/api/restaurant"


@pytest.fixture
def chat(seeded):
    client, sid = APIClient(), str(uuid.uuid4())

    def ask(text):
        return client.post(f"{BASE}/chat/", {"session_id": sid, "message": text}, format="json").json()
    return ask


def test_price_questions(chat):
    assert "₹40" in chat("Which dish is the cheapest overall?")["reply"]
    assert "Herb-Crusted Seared Salmon" in chat("Which dish is the most expensive?")["reply"]
    assert "₹290" in chat("What is the price of Chicken 65?")["reply"]
    assert "₹580" in chat("What is the total price of two Chicken 65 orders?")["reply"]
    r = chat("Show me dishes below ₹200")
    assert r["cards"] and all(c["price"] <= 200 for c in r["cards"])


def test_filters_and_info(chat):
    assert "Indo-Chinese" in chat("Do you have any Chinese dishes?")["reply"]
    assert "Sundays" in chat("Are you open on Sundays?")["reply"]
    assert "Anna Nagar" in chat("Where is Hues Restaurant located?")["reply"]
    assert "50 dishes" in chat("How many food items are available?")["reply"]


def test_follow_ups_use_previous_answer(chat):
    chat("Show me vegetarian dishes.")
    assert "cheapest" in chat("Which one is the cheapest?")["reply"]
    assert "does not contain paneer" in chat("Does it contain paneer?")["reply"]
    assert len(chat("Suggest another dish under the same budget.")["cards"]) >= 2
    assert "compare" in chat("Compare the two dishes you recommended earlier.")["reply"].lower()


def test_booking_flow_creates_booking(chat):
    for msg in ["Book a table", "2 guests", "tomorrow at 7 pm", "Asha", "9876501234"]:
        r = chat(msg)
    assert "confirm" in r["reply"].lower()
    r = chat("yes")
    assert "HUE-" in r["reply"] and r["cards"][0]["type"] == "booking"
