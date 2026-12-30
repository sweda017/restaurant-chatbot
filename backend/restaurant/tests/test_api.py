import datetime
import uuid

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from core.groq_client import ChatResult, GroqUnavailable
from restaurant.models import ChatMessage, Conversation
from restaurant.tools import build_toolset

BASE = "/api/restaurant"


@pytest.fixture
def client():
    return APIClient()


def future_friday():
    d = timezone.localdate() + datetime.timedelta(days=1)
    while d.weekday() != 4:
        d += datetime.timedelta(days=1)
    return d.isoformat()


def test_menu_filters(seeded, client):
    veg = client.get(f"{BASE}/menu/?veg=true").json()
    assert veg and all(i["is_veg"] for i in veg)
    non_veg = client.get(f"{BASE}/menu/?veg=false&category=bowls").json()
    assert [i["name"] for i in non_veg] == ["Herb-Crusted Seared Salmon"]
    assert client.get(f"{BASE}/menu/?q=cauliflower").json()
    detail = client.get(f"{BASE}/menu/{veg[0]['id']}/").json()
    assert "ingredients" in detail


def test_info_and_recommendations(seeded, client):
    info = client.get(f"{BASE}/info/").json()
    assert info["name"] == "Hues Restaurant"
    assert [g["label"] for g in info["hours_summary"]] == ["Mon – Thu", "Fri – Sat", "Sun"]
    recs = client.get(f"{BASE}/menu/recommendations/").json()
    assert recs and all(r["is_available"] for r in recs)


def test_booking_endpoints(seeded, client):
    payload = {"name": "Maya", "phone": "5552348910", "date": future_friday(), "time": "7:30 PM", "guests": 4}
    r = client.post(f"{BASE}/bookings/", payload, format="json")
    assert r.status_code == 201
    code = r.json()["reference_code"]
    assert client.get(f"{BASE}/bookings/{code}/").json()["guests"] == 4
    assert client.patch(f"{BASE}/bookings/{code}/cancel/").json()["status"] == "cancelled"
    bad = client.post(f"{BASE}/bookings/", {**payload, "phone": "x"}, format="json")
    assert bad.status_code == 400


def test_order_endpoints(seeded, client):
    menu = client.get(f"{BASE}/menu/?q=paneer").json()
    r = client.post(f"{BASE}/orders/", {
        "items": [{"menu_item_id": menu[0]["id"], "quantity": 2}], "order_type": "pickup",
        "name": "Maya", "phone": "5552348910"}, format="json")
    assert r.status_code == 201 and r.json()["total"] == 560.0
    assert client.get(f"{BASE}/orders/ORD-4912/").json()["status"] == "out_for_delivery"
    assert client.get(f"{BASE}/orders/ORD-0000/").status_code == 404
    assert client.post(f"{BASE}/orders/", {"items": [], "name": "A", "phone": "5551234567"}, format="json").status_code == 400


def test_chat_uses_groq_result_and_stores_messages(seeded, client, monkeypatch):
    def fake(system_prompt, history, user_msg, decls, impls):
        assert "Hues Restaurant" in system_prompt and {d["name"] for d in decls} == set(impls)
        return ChatResult("We have veg dishes!", [{"type": "menu_item", "name": "X"}], ["Book a table"], ["search_menu"])
    monkeypatch.setattr("restaurant.views.run_chat", fake)
    monkeypatch.setattr("restaurant.views.smart_svc.answer", lambda *a, **k: None)  # force the Groq path
    sid = str(uuid.uuid4())
    r = client.post(f"{BASE}/chat/", {"session_id": sid, "message": "veg dishes?"}, format="json").json()
    assert r["reply"] == "We have veg dishes!" and r["cards"][0]["type"] == "menu_item"
    hist = client.get(f"{BASE}/chat/history/?session_id={sid}").json()
    assert [m["sender"] for m in hist["messages"]] == ["user", "bot"]
    assert hist["messages"][1]["cards"]


def test_chat_falls_back_when_groq_fails(seeded, client, monkeypatch):
    def boom(*a, **k):
        raise GroqUnavailable("timeout")
    monkeypatch.setattr("restaurant.views.run_chat", boom)
    r = client.post(f"{BASE}/chat/", {"session_id": str(uuid.uuid4()), "message": "show me veg dishes"}, format="json")
    body = r.json()
    assert r.status_code == 200 and body["cards"] and all(c["is_veg"] for c in body["cards"])  # answered from the DB, not an error


def test_chat_validation_and_rate_limit(seeded, client, monkeypatch, settings):
    monkeypatch.setattr("restaurant.views.run_chat", lambda *a, **k: ChatResult("ok"))
    sid = str(uuid.uuid4())
    too_long = "x" * (settings.CHAT_MAX_MESSAGE_LENGTH + 1)
    assert client.post(f"{BASE}/chat/", {"session_id": sid, "message": too_long}, format="json").status_code == 400
    assert client.post(f"{BASE}/chat/", {"session_id": "nope", "message": "hi"}, format="json").status_code == 400
    settings.CHAT_RATE_LIMIT = 2
    codes = [client.post(f"{BASE}/chat/", {"session_id": sid, "message": "hi"}, format="json").status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_handoff_blocks_bot_until_staff_returns_it(seeded, client, monkeypatch):
    monkeypatch.setattr("restaurant.views.run_chat", lambda *a, **k: pytest.fail("bot must not answer"))
    sid = str(uuid.uuid4())
    assert client.post(f"{BASE}/handoff/", {"session_id": sid, "reason": "help"}, format="json").status_code == 201
    r = client.post(f"{BASE}/chat/", {"session_id": sid, "message": "hello?"}, format="json").json()
    assert r["status"] == "handoff"


# ---- Groq tools (called directly, no network) -------------------------------------------
def test_tools_end_to_end(seeded):
    conv = Conversation.objects.create(session_id=uuid.uuid4())
    _, t = build_toolset(conv)
    res = t["search_menu"](query="gobi")
    assert res["unavailable"] == ["Crispy Gobi Manchurian"] and res["alternatives"] and res["_cards"]
    assert t["add_to_order"](items=[{"name": "Veg Fried Rice", "qty": 2}])["draft_order"]["total"] == 400.0
    from core.groq_client import ToolError
    with pytest.raises(ToolError):
        t["place_order"](order_type="delivery", name="A", phone="5551234567")
    ok = t["place_order"](order_type="pickup", name="A", phone="5551234567")
    assert ok["success"] and ok["order"]["reference_code"].startswith("ORD-")
    conv.refresh_from_db()
    assert conv.draft_order == [] and conv.customer_id
    assert t["get_order_status"](reference_code="ORD-0000")["success"] is False
    handoff = t["request_staff"](reason="refund")
    conv.refresh_from_db()
    assert conv.status == "handoff" and handoff["reference"].startswith("HANDOFF-")
