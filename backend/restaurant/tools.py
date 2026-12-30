"""Groq tool functions for the restaurant bot.

Every tool reads/writes through the service layer, validates its own arguments and returns plain
JSON-serialisable data. Keys starting with "_" (_cards, _quick_replies) are consumed by the chat
loop and never sent to the model.
"""
from core.groq_client import ToolError
from restaurant.services import booking as booking_svc
from restaurant.services import handoff as handoff_svc
from restaurant.services import info as info_svc
from restaurant.services import menu as menu_svc
from restaurant.services import ordering as order_svc

DECLARATIONS = [
    {
        "name": "search_menu",
        "description": "Search the Hues Restaurant menu. Prices are in Indian rupees (INR). Returns dishes with price, veg/non-veg, spice, allergens and availability. "
        "Unavailable dishes are included and marked is_available=false.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Dish name or ingredient, e.g. 'paneer'. Empty for everything."},
                "veg_only": {"type": "boolean", "description": "Only vegetarian dishes"},
                "non_veg_only": {"type": "boolean", "description": "Only non-vegetarian dishes"},
                "category": {"type": "string", "description": "Optional category slug: starters, curries, south-indian, rice-biryani, bowls, flatbreads, desserts or drinks."},
                "max_price": {"type": ["number", "null"], "description": "Optional maximum price in Indian rupees; use null when the customer gives no budget."},
            },
        },
    },
    {
        "name": "get_opening_hours",
        "description": "Opening hours for a day, or the full week when no day is given.",
        "parameters": {
            "type": "object",
            "properties": {"day": {"type": "string", "description": "today, tomorrow, a weekday name or YYYY-MM-DD"}},
        },
    },
    {
        "name": "check_table_availability",
        "description": "Check whether a table for N guests is free at a date and time.",
        "parameters": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "time": {"type": "string", "description": "e.g. 7:30 PM"},
                "guests": {"type": "integer"},
            },
            "required": ["date", "time", "guests"],
        },
    },
    {
        "name": "create_booking",
        "description": "Create a table reservation. Only call after the customer confirmed every detail.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "phone": {"type": "string"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "time": {"type": "string", "description": "e.g. 7:30 PM"},
                "guests": {"type": "integer"},
                "special_request": {"type": "string"},
            },
            "required": ["name", "phone", "date", "time", "guests"],
        },
    },
    {
        "name": "add_to_order",
        "description": "Add dishes to the customer's current draft order (does not place it).",
        "parameters": {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"name": {"type": "string"}, "qty": {"type": "integer"}},
                        "required": ["name"],
                    },
                }
            },
            "required": ["items"],
        },
    },
    {
        "name": "place_order",
        "description": "Place the order (uses the draft order unless items are given). Only call after the customer "
        "confirmed items, delivery/pickup, address (delivery) and contact details.",
        "parameters": {
            "type": "object",
            "properties": {
                "order_type": {"type": "string", "description": "delivery or pickup"},
                "address": {"type": "string", "description": "Required for delivery"},
                "name": {"type": "string"},
                "phone": {"type": "string"},
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"name": {"type": "string"}, "qty": {"type": "integer"}},
                        "required": ["name"],
                    },
                },
            },
            "required": ["order_type", "name", "phone"],
        },
    },
    {
        "name": "get_order_status",
        "description": "Look up an order by reference code such as ORD-4912.",
        "parameters": {
            "type": "object",
            "properties": {"reference_code": {"type": "string"}},
            "required": ["reference_code"],
        },
    },
    {
        "name": "get_delivery_info",
        "description": "Delivery radius, prep time and delivery FAQs.",
    },
    {
        "name": "request_staff",
        "description": "Hand the conversation to a human staff member.",
        "parameters": {
            "type": "object",
            "properties": {"reason": {"type": "string"}},
            "required": ["reason"],
        },
    },
]

DEFAULT_QUICK = ["Show me menu", "Veg dishes", "Book a table", "Track order", "Hours & FAQs"]


def build_toolset(conversation):
    """Returns (declarations, implementations) bound to one conversation."""

    def search_menu(query="", veg_only=False, non_veg_only=False, category="", max_price=None):
        items = menu_svc.search_menu(query, bool(veg_only), bool(non_veg_only), category or "", max_price)
        items = items[:6]
        result = {
            "success": True,
            "count": len(items),
            "items": [menu_svc.item_to_dict(i) for i in items],
            "_cards": [menu_svc.item_to_card(i) for i in items],
            "_quick_replies": ["Add to my order", "Book a table", "Show me menu"],
        }
        unavailable = [i for i in items if not i.is_available]
        if unavailable:
            result["unavailable"] = [i.name for i in unavailable]
            result["alternatives"] = [menu_svc.item_to_dict(i) for i in menu_svc.alternatives_for(unavailable)]
        if not items:
            result["message"] = "No dishes matched that search."
            result["_quick_replies"] = ["Show me menu", "Veg dishes"]
        return result

    def get_opening_hours(day=""):
        restaurant = info_svc.get_restaurant()
        if not day:
            return {
                "success": True,
                "week": [{"days": g["label"], "hours": g["hours"]} for g in info_svc.hours_summary(restaurant)],
                "today": info_svc.format_hours(info_svc.hours_for(restaurant, info_svc.resolve_day("today"))),
            }
        try:
            d = info_svc.resolve_day(day)
        except ValueError as exc:
            raise ToolError(str(exc))
        return {
            "success": True,
            "date": d.isoformat(),
            "weekday": d.strftime("%A"),
            "hours": info_svc.format_hours(info_svc.hours_for(restaurant, d)),
        }

    def check_table_availability(date, time, guests):
        try:
            return {"success": True, **booking_svc.check_availability(date, time, guests)}
        except booking_svc.BookingError as exc:
            return {"success": True, "available": False, "reason": str(exc)}

    def create_booking(name, phone, date, time, guests, special_request=""):
        try:
            booking = booking_svc.create_booking(name, phone, date, time, guests, special_request)
        except booking_svc.BookingError as exc:
            raise ToolError(str(exc))
        if conversation.customer_id != booking.customer_id:
            conversation.customer = booking.customer
            conversation.save(update_fields=["customer"])
        return {
            "success": True,
            "booking": booking_svc.booking_to_dict(booking),
            "_cards": [booking_svc.booking_to_card(booking)],
            "_quick_replies": ["Show me menu", "Hours & FAQs"],
        }

    def add_to_order(items):
        try:
            summary = order_svc.draft_add(conversation, items)
        except order_svc.OrderError as exc:
            raise ToolError(str(exc))
        return {
            "success": True,
            "draft_order": summary,
            "_cards": [order_svc.draft_to_card(conversation)],
            "_quick_replies": ["Place my order", "Show me menu"],
        }

    def place_order(order_type, name, phone, address="", items=None):
        lines = items or [
            {"menu_item_id": r["menu_item_id"], "qty": r["qty"]} for r in (conversation.draft_order or [])
        ]
        if not lines:
            raise ToolError("The order is empty. Ask the customer which dishes they want first.")
        try:
            order = order_svc.place_order(lines, order_type, address, name, phone)
        except order_svc.OrderError as exc:
            raise ToolError(str(exc))
        order_svc.draft_clear(conversation)
        if conversation.customer_id != order.customer_id:
            conversation.customer = order.customer
            conversation.save(update_fields=["customer"])
        return {
            "success": True,
            "order": order_svc.order_to_dict(order),
            "_cards": [order_svc.order_to_card(order)],
            "_quick_replies": [f"Track order {order.reference_code}", "Show me menu"],
        }

    def get_order_status(reference_code):
        try:
            order = order_svc.get_order(reference_code)
        except order_svc.OrderError as exc:
            return {"success": False, "error": str(exc)}
        return {"success": True, "order": order_svc.order_to_dict(order), "_cards": [order_svc.order_to_card(order)]}

    def get_delivery_info():
        from restaurant.models import BusinessFAQ

        restaurant = info_svc.get_restaurant()
        faqs = list(BusinessFAQ.objects.filter(is_active=True).values("question", "answer"))
        return {"success": True, "delivery_info": restaurant.delivery_info, "faqs": faqs}

    def request_staff(reason):
        handoff = handoff_svc.create_handoff(conversation, reason)
        return {
            "success": True,
            "reference": f"HANDOFF-{handoff.pk}",
            "_cards": [handoff_svc.handoff_card(handoff)],
        }

    impls = {f.__name__: f for f in (
        search_menu, get_opening_hours, check_table_availability, create_booking, add_to_order,
        place_order, get_order_status, get_delivery_info, request_staff,
    )}
    return DECLARATIONS, impls
