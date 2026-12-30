"""Built-in answers used when Groq is unavailable (bad key, retired model, no internet...).

It uses the same database services as the Groq tools, so everything it says is real data. It is
deliberately simple (keyword rules): the full conversational experience needs Groq.
"""
import re

from restaurant.models import BusinessFAQ
from restaurant.services import handoff as handoff_svc
from restaurant.services import info as info_svc
from restaurant.services import menu as menu_svc
from restaurant.services import ordering as order_svc

ORDER_RE = re.compile(r"\bORD[-\s]?(\d{3,6})\b", re.I)
PRICE_RE = re.compile(r"(?:under|below|within|less than|upto|up to|max)\s*(?:₹|rs\.?|inr)?\s*(\d+)", re.I)
NON_VEG_RE = re.compile(r"non[\s-]?veg|nonveg|chicken|fish|salmon|meat|egg", re.I)
CATEGORIES = {
    "curries": ("curry", "curries", "gravy"),
    "bowls": ("bowl", "bowls", "main", "mains", "rice"),
    "flatbreads": ("flatbread", "flatbreads", "bread", "pizza"),
    "drinks": ("drink", "drinks", "mocktail", "mocktails", "lassi", "beverage", "beverages", "juice"),
}
HELP = ("I can help with the **menu** (try “veg dishes” or “curries under 300”), **opening hours**, **delivery info**, "
        "**tracking an order** (share your code, e.g. ORD-4912), **table bookings**, or **connecting you to our staff**.")


def inr(value):
    value = float(value)
    return f"₹{value:,.0f}" if value.is_integer() else f"₹{value:,.2f}"


def _has(low, *words):
    return any(re.search(rf"\b{re.escape(w)}", low) for w in words)


def _present(items, intro, allergens=False):
    items = items[:6]
    lines = [intro]
    if allergens:
        lines += [f"• **{i.name}** ({inr(i.price)}): " + (", ".join(menu_svc.allergens_of(i)) or "no major allergens listed") for i in items]
    sold_out = [i.name for i in items if not i.is_available]
    if sold_out:
        lines.append(f"Note: {', '.join(sold_out)} {'is' if len(sold_out) == 1 else 'are'} currently sold out.")
    return "\n".join(lines), [menu_svc.item_to_card(i) for i in items]


def _menu_answer(text, low):
    non_veg = bool(NON_VEG_RE.search(low))
    veg = ("veg" in low or "vegetarian" in low) and not non_veg
    category = next((c for c, words in CATEGORIES.items() if _has(low, *words)), "")
    price = PRICE_RE.search(low)
    popular = _has(low, "popular", "recommend", "best", "special", "famous", "suggest")

    query = low
    for noise in [r"non[\s-]?veg(etarian)?", r"veg(etarian)?", PRICE_RE.pattern, *(w for ws in CATEGORIES.values() for w in ws)]:
        query = re.sub(noise, " ", query)
    items = []
    if popular and not (veg or non_veg or category or price):
        items = menu_svc.recommendations()
        intro = "Here are our most popular dishes right now:"
    else:
        items = menu_svc.search_menu(query=query, veg_only=veg, non_veg_only=non_veg and not NON_VEG_RE.search(query),
                                     category=category, max_price=price.group(1) if price else None)
        intro = "Here's what I found:" if items else ""
    if not items:
        return ("I couldn't find a dish matching that. Here are some popular picks instead:",
                [menu_svc.item_to_card(i) for i in menu_svc.recommendations(4)])
    return _present(items, intro, allergens=_has(low, "allerg", "contain", "gluten", "nut", "dairy"))


def answer(conversation, text):
    """Returns (reply, cards, quick_replies)."""
    low = text.lower().strip()
    quick = []

    if _has(low, "staff", "human", "manager", "agent", "someone", "real person", "talk to"):
        handoff = handoff_svc.create_handoff(conversation, text[:200])
        return (f"I've notified our team (ref **HANDOFF-{handoff.pk}**). A staff member will reply right here shortly.",
                [handoff_svc.handoff_card(handoff)], quick)

    code = ORDER_RE.search(text)
    if code:
        try:
            order = order_svc.get_order(f"ORD-{code.group(1)}")
        except order_svc.OrderError:
            return f"I couldn't find an order with code **ORD-{code.group(1)}**. Please check the code and try again.", [], quick
        data = order_svc.order_to_dict(order)
        eta = f" Estimated {data['eta_minutes']} mins." if data["eta_minutes"] else ""
        return f"Order **{data['reference_code']}** is **{data['status_label']}**.{eta}", [order_svc.order_to_card(order)], quick
    if _has(low, "track", "status", "where is my"):
        return "Sure! Please share your order reference code (it looks like **ORD-4912**) and I'll check it.", [], quick

    if _has(low, "book", "reserve", "reservation", "table"):
        return ("I'd love to get you a table! The quickest way is the **Reserve a Table** form on this page. "
                "It checks availability instantly and gives you a reference code. Choose the date, time and guests, then confirm.", [], quick)

    if _has(low, "hour", "open", "close", "timing", "timings", "what time"):
        restaurant = info_svc.get_restaurant()
        today = info_svc.format_hours(info_svc.hours_for(restaurant, info_svc.resolve_day("today")))
        week = "\n".join(f"• {g['label']}: {g['hours']}" for g in info_svc.hours_summary(restaurant))
        return f"Today we're open **{today}**.\n{week}", [], quick

    if _has(low, "deliver", "delivery", "faq", "radius", "charge", "charges"):
        restaurant = info_svc.get_restaurant()
        facts = "\n".join(f"• {line.strip()}" for line in restaurant.delivery_info.splitlines() if line.strip())
        faqs = "\n".join(f"• **{f.question}** {f.answer}" for f in BusinessFAQ.objects.filter(is_active=True)[:4])
        return f"Delivery details:\n{facts}\n\n{faqs}".strip(), [], quick

    if _has(low, "order", "buy", "add to"):
        return ("You can add dishes with the **Add** button on any menu card, then tap **Order** at the top of the page to review "
                "and place your order (delivery or pickup). You'll get a code like ORD-1234 to track it.", [], quick)

    if _has(low, "hi", "hello", "hey", "good morning", "good evening", "vanakkam") and len(low.split()) <= 4:
        return "Hello! Welcome to Hues Restaurant, Anna Nagar. " + HELP, [], quick

    if _has(low, "menu", "dish", "dishes", "food", "veg", "vegetarian", "non-veg", "recommend", "popular", "price", "cost", "cheap",
            "curry", "curries", "bowl", "flatbread", "drink", "mocktail", "lassi", "paneer", "chicken", "salmon", "allerg") or PRICE_RE.search(low):
        reply, cards = _menu_answer(text, low)
        return reply, cards, quick

    matches = menu_svc.search_menu(query=text)
    if matches:
        reply, cards = _present(matches, "I found this on our menu:")
        return reply, cards, quick
    return HELP, [], quick
