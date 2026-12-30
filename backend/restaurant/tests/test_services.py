import datetime

import pytest
from django.test import override_settings
from django.utils import timezone

from restaurant.models import MenuItem
from restaurant.services import booking as bk
from restaurant.services import ordering as od
from restaurant.services import menu as mn


def next_friday():
    d = timezone.localdate() + datetime.timedelta(days=1)
    while d.weekday() != 4:
        d += datetime.timedelta(days=1)
    return d.isoformat()


def test_menu_veg_filter_and_unavailable_alternatives(seeded):
    veg = mn.search_menu(veg_only=True)
    assert veg and all(i.is_veg for i in veg)
    gobi = mn.search_menu(query="gobi")
    assert gobi[0].is_available is False
    assert mn.alternatives_for(gobi)  # suggests other dishes


def test_menu_query_ignores_filler_words(seeded):
    assert len(mn.search_menu(query="show me veg dishes", veg_only=True)) == len(mn.search_menu(veg_only=True))


def test_booking_created_with_reference(seeded):
    b = bk.create_booking("Maya", "555 234 8910", next_friday(), "7:30 PM", 4)
    assert b.reference_code.startswith("HUE-") and b.status == "confirmed"


@override_settings(RESTAURANT_SLOT_CAPACITY=6)
def test_booking_capacity_conflict(seeded):
    bk.create_booking("A", "5551234567", next_friday(), "7:30 PM", 4)
    with pytest.raises(bk.SlotUnavailable):
        bk.create_booking("B", "5557654321", next_friday(), "7:30 PM", 4)
    assert bk.check_availability(next_friday(), "7:30 PM", 2)["available"] is True


def test_booking_rejects_past_and_outside_hours(seeded):
    with pytest.raises(bk.BookingError):
        bk.create_booking("A", "5551234567", "2020-01-01", "7:30 PM", 2)
    with pytest.raises(bk.BookingError):
        bk.create_booking("A", "5551234567", next_friday(), "3:00 AM", 2)
    with pytest.raises(bk.BookingError):
        bk.create_booking("A", "abc", next_friday(), "7:30 PM", 2)


def test_cancel_booking(seeded):
    b = bk.create_booking("A", "5551234567", next_friday(), "7:30 PM", 2)
    assert bk.cancel_booking(b.reference_code).status == "cancelled"
    with pytest.raises(bk.BookingError):
        bk.cancel_booking(b.reference_code)


def test_order_total_is_calculated_server_side_and_price_snapshot(seeded):
    order = od.place_order([{"name": "paneer butter", "qty": 2}, {"name": "Mango Lassi", "qty": 1}],
                           "delivery", "742 Evergreen Terrace", "Maya", "5552348910")
    assert float(order.total_amount) == 680
    paneer = MenuItem.objects.get(name="Paneer Butter Masala")
    paneer.price = 99
    paneer.save()
    order.refresh_from_db()
    assert float(order.items.get(menu_item=paneer).unit_price) == 280


def test_order_rejects_unavailable_and_unknown(seeded):
    with pytest.raises(od.OrderError, match="unavailable"):
        od.place_order([{"name": "Crispy Gobi Manchurian"}], "pickup", "", "A", "5551234567")
    with pytest.raises(od.OrderError, match="couldn't find"):
        od.place_order([{"name": "Pizza Margherita"}], "pickup", "", "A", "5551234567")
    with pytest.raises(od.OrderError, match="address"):
        od.place_order([{"name": "Veg Fried Rice"}], "delivery", "", "A", "5551234567")


def test_status_lookup(seeded):
    data = od.order_to_dict(od.get_order("ord-4912"))
    assert data["status"] == "out_for_delivery" and data["eta_minutes"] == 12
    with pytest.raises(od.OrderError):
        od.get_order("ORD-0000")
