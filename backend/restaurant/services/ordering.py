"""Ordering: item resolution, in-conversation draft cart, order creation and status."""
from decimal import Decimal

from django.db import transaction

from core.utils import generate_reference, validate_phone
from restaurant.models import FoodOrder, FoodOrderItem, MenuItem
from restaurant.services.customers import get_or_create_customer

MAX_QTY = 20
STATUS_LABELS = {
    "placed": "Order Placed",
    "preparing": "Preparing in Kitchen",
    "out_for_delivery": "Out for Delivery",
    "delivered": "Delivered",
    "cancelled": "Cancelled",
}
ACTIVE_STATUSES = ("placed", "preparing", "out_for_delivery")


class OrderError(Exception):
    pass


def _qty(value):
    try:
        qty = int(value if value is not None else 1)
    except (TypeError, ValueError):
        raise OrderError("Quantity must be a whole number.")
    if not 1 <= qty <= MAX_QTY:
        raise OrderError(f"Quantity must be between 1 and {MAX_QTY}.")
    return qty


def find_menu_item(name=None, item_id=None):
    if item_id not in (None, ""):
        try:
            return MenuItem.objects.get(pk=int(item_id))
        except (ValueError, TypeError, MenuItem.DoesNotExist):
            raise OrderError(f"Menu item #{item_id} does not exist.")
    name = (name or "").strip()
    if not name:
        raise OrderError("Item name is required.")
    exact = MenuItem.objects.filter(name__iexact=name).first()
    if exact:
        return exact
    matches = list(MenuItem.objects.filter(name__icontains=name))
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise OrderError(f"'{name}' matches several dishes ({', '.join(m.name for m in matches)}). Which one?")
    qs = MenuItem.objects.all()
    for token in name.lower().split():
        qs = qs.filter(name__icontains=token)
    matches = list(qs[:2])
    if len(matches) == 1:
        return matches[0]
    raise OrderError(f"I couldn't find '{name}' on the menu.")


def normalize_lines(items):
    """[{menu_item_id|id|name, qty|quantity}] -> [(MenuItem, qty)] merged and validated."""
    merged = {}
    for raw in items or []:
        if not isinstance(raw, dict):
            raise OrderError("Each order item must be an object.")
        item = find_menu_item(raw.get("name"), raw.get("menu_item_id", raw.get("id")))
        if not item.is_available:
            raise OrderError(f"{item.name} is currently unavailable.")
        qty = _qty(raw.get("qty", raw.get("quantity")))
        merged.setdefault(item.id, [item, 0])[1] += qty
    lines = [(item, qty) for item, qty in merged.values()]
    if any(q > MAX_QTY for _, q in lines):
        raise OrderError(f"You can order at most {MAX_QTY} of one dish.")
    return lines


def total_of(lines):
    return sum((item.price * qty for item, qty in lines), Decimal("0.00"))


# --- cart-in-conversation ---------------------------------------------------
def draft_add(conversation, items):
    lines = normalize_lines(items)
    draft = {row["menu_item_id"]: row["qty"] for row in (conversation.draft_order or [])}
    for item, qty in lines:
        draft[item.id] = min(draft.get(item.id, 0) + qty, MAX_QTY)
    conversation.draft_order = [{"menu_item_id": k, "qty": v} for k, v in draft.items()]
    conversation.save(update_fields=["draft_order"])
    return draft_summary(conversation)


def draft_clear(conversation):
    conversation.draft_order = []
    conversation.save(update_fields=["draft_order"])


def draft_summary(conversation):
    lines = []
    for row in conversation.draft_order or []:
        item = MenuItem.objects.filter(pk=row["menu_item_id"]).first()
        if item:
            lines.append((item, row["qty"]))
    return {
        "items": [
            {"name": i.name, "qty": q, "unit_price": float(i.price), "subtotal": float(i.price * q)} for i, q in lines
        ],
        "total": float(total_of(lines)),
    }


# --- orders -----------------------------------------------------------------
@transaction.atomic
def place_order(items, order_type, address, name, phone):
    if order_type not in ("delivery", "pickup"):
        raise OrderError("Order type must be 'delivery' or 'pickup'.")
    lines = normalize_lines(items)
    if not lines:
        raise OrderError("Your order is empty.")
    name = (name or "").strip()
    if not name:
        raise OrderError("Your name is required.")
    try:
        phone = validate_phone(phone)
    except ValueError as exc:
        raise OrderError(str(exc))
    address = (address or "").strip()
    if order_type == "delivery" and len(address) < 5:
        raise OrderError("A delivery address is required for delivery orders.")

    order = FoodOrder.objects.create(
        customer=get_or_create_customer(name, phone),
        order_type=order_type,
        delivery_address=address if order_type == "delivery" else "",
        total_amount=total_of(lines),  # always calculated server-side
        order_status="placed",
        reference_code=generate_reference("ORD", FoodOrder),
    )
    FoodOrderItem.objects.bulk_create(
        [FoodOrderItem(order=order, menu_item=i, quantity=q, unit_price=i.price) for i, q in lines]
    )
    return order


def get_order(reference_code):
    try:
        return FoodOrder.objects.prefetch_related("items__menu_item").get(
            reference_code=(reference_code or "").strip().upper()
        )
    except FoodOrder.DoesNotExist:
        raise OrderError("No order found with that reference code.")


def order_to_dict(order):
    items = [
        {"name": i.menu_item.name, "qty": i.quantity, "unit_price": float(i.unit_price)} for i in order.items.all()
    ]
    return {
        "reference_code": order.reference_code,
        "status": order.order_status,
        "status_label": STATUS_LABELS.get(order.order_status, order.order_status),
        "order_type": order.order_type,
        "delivery_address": order.delivery_address,
        "items": items,
        "total": float(order.total_amount),
        "eta_minutes": order.eta_minutes if order.order_status in ACTIVE_STATUSES else None,
        "created_at": order.created_at.isoformat(),
    }


def order_to_card(order):
    return {"type": "order", **order_to_dict(order)}


def draft_to_card(conversation):
    return {"type": "order_draft", **draft_summary(conversation)}
