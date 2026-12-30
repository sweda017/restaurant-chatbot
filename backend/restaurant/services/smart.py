"""Rule-based concierge for Hues Restaurant.

Answers menu / price / recommendation / restaurant-info / booking / cart questions straight from the
PostgreSQL data, so it works with or without Groq. It remembers the last answer (stored in the bot
message metadata as "ctx") to understand follow-ups like "which one is the cheapest?".

answer(conversation, text) -> dict(reply, cards, quick, ctx)  or  None when it does not understand
(the caller then tries Groq, then the simple fallback).
"""
import re
from datetime import timedelta

from django.utils import timezone

from core.utils import validate_phone
from restaurant.models import BusinessFAQ, ChatMessage
from restaurant.services import booking as booking_svc
from restaurant.services import handoff as handoff_svc
from restaurant.services import info as info_svc
from restaurant.services import menu as menu_svc
from restaurant.services import ordering as order_svc

MAX_CARDS = 6
NUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
       "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "couple": 2, "double": 2}
NUMRE = r"\d+|" + "|".join(NUM)
FLUFF = {"crispy", "smoked", "wood", "fired", "herb", "crusted", "seared", "harvest", "spiced", "harissa", "saffron",
         "pistachio", "roasted", "iced", "coastal", "dum", "malai", "ka", "south", "indian", "with", "and", "pita",
         "platter", "fresh", "mint"}
ALIASES = {
    "paneer-butter-masala": ["pbm", "butter paneer"], "herb-crusted-salmon": ["salmon"],
    "harvest-spiced-bowl": ["cauliflower bowl"], "saffron-mango-lassi": ["mango lassi", "lassi"],
    "smoked-chicken-flatbread": ["chicken flatbread"], "gobi-manchurian": ["gobi", "gobi manchurian"],
    "dal-makhani": ["dal makhani", "dal"], "butter-chicken": ["butter chicken"], "virgin-mojito": ["mojito"],
    "crispy-paneer-65": ["paneer 65"], "honey-chilli-potato": ["chilli potato"], "veg-spring-rolls": ["spring rolls", "spring roll"],
    "tandoori-chicken-tikka": ["chicken tikka", "tandoori chicken"], "hummus-platter": ["hummus"],
    "ghee-podi-idli": ["podi idli"], "plain-idli-sambar": ["idli sambar", "idli with sambar"],
    "onion-uttapam": ["uttapam", "uthappam"], "medu-vada": ["vada", "vadai"], "veg-dum-biryani": ["veg biryani", "veg dum biryani", "vegetable biryani"],
    "tomato-basil-soup": ["tomato soup", "tomato basil soup"], "gajar-halwa": ["gajar halwa", "carrot halwa", "halwa"],
    "paneer-tikka-masala": ["paneer tikka"], "chicken-chettinad": ["chettinad"], "garlic-naan": ["naan", "garlic naan"],
    "tandoori-roti": ["roti"], "lachha-paratha": ["paratha"], "cheese-kulcha": ["kulcha"],
    "brownie-sundae": ["brownie", "sundae"], "masala-chai": ["chai"], "watermelon-cooler": ["watermelon cooler"],
    "fresh-lime-soda": ["lime soda"], "filter-coffee": ["filter coffee", "south indian coffee"], "cold-coffee": ["cold coffee"],
    "kulfi": ["kulfi"], "rasmalai": ["ras malai"], "gulab-jamun": ["jamun"],
}
CHINESE = {"gobi-manchurian", "veg-fried-rice", "egg-fried-rice", "honey-chilli-potato", "veg-spring-rolls"}
SOUTH_EXTRA = {"chicken-65", "crispy-paneer-65", "chicken-chettinad", "fish-curry", "filter-coffee"}
HEALTHY = ["tomato-basil-soup", "harvest-spiced-bowl", "chana-masala", "tandoori-roti", "watermelon-cooler"]
HEALTHY_MORE = {"hummus-platter", "palak-paneer", "plain-idli-sambar", "fresh-lime-soda", "herb-crusted-salmon"}

# keyword -> (label, predicate(item))
CATS = {
    "starters": (r"\b(?:starter|appetizer|appetiser|snack|small plate|soup)", "starters", lambda i: i.category.slug == "starters"),
    "curries": (r"\b(?:curry|curries|gravy|gravies)", "curries", lambda i: i.category.slug == "curries"),
    "south": (r"\b(?:south[\s-]?indian|dosa|idli|uttapam|vada|tiffin)", "South Indian dishes", lambda i: i.category.slug == "south-indian" or i.slug in SOUTH_EXTRA),
    "chinese": (r"\b(?:chinese|indo[\s-]?chinese|manchurian|noodle)", "Indo-Chinese dishes", lambda i: i.slug in CHINESE),
    "rice": (r"\b(?:biryani|rice|pulao)", "rice & biryani", lambda i: i.category.slug == "rice-biryani"),
    "breads": (r"\b(?:bread|naan|roti|paratha|kulcha|flatbread)", "breads", lambda i: i.category.slug == "flatbreads"),
    "desserts": (r"\b(?:dessert|sweet|ice[\s-]?cream|pudding)", "desserts", lambda i: i.category.slug == "desserts"),
    "drinks": (r"\b(?:drink|beverage|mocktail|juice|shake|coffee|\btea\b|lassi|soda|cooler|refreshment)", "drinks & beverages", lambda i: i.category.slug == "drinks"),
    "bowls": (r"\bbowls?\b|main course|mains\b", "bowls & mains", lambda i: i.category.slug in ("bowls", "curries", "rice-biryani")),
}
PROTEINS = {
    "chicken": r"chicken", "mutton": r"mutton|lamb", "fish": r"\bfish|salmon|seafood", "prawn": r"prawn|shrimp|seafood",
    "egg": r"\beggs?\b", "paneer": r"paneer|cottage cheese",
}
INGREDIENT_STOP = {"any", "some", "a", "the", "it", "this", "that", "dish", "in", "of", "or", "and", "anything", "else",
                   "ingredients", "ingredient", "inside", "with", "paneer?"}
GREET = re.compile(r"^(hi+|hello+|hey+|hola|good (morning|afternoon|evening|night)|vanakkam|namaste|yo|hii+|greetings)\b")
SLOT_NAMES = [("starter", "starters"), ("main", "curries"), ("rice", "rice-biryani"), ("bread", "flatbreads"),
              ("dessert", "desserts"), ("drink", "drinks")]
BOOK_CODE = re.compile(r"\bHUE[-\s]?(\d{3,6})\b", re.I)
ORDER_CODE = re.compile(r"\bORD[-\s]?(\d{3,6})\b", re.I)
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
QUICK_MENU = ["Show me the complete menu", "Cheapest dish", "Veg dishes", "Suggest a meal for two"]
QUICK_MAIN = ["Show me menu", "Book a table", "Track order", "Hours & FAQs"]


# --------------------------------------------------------------------------- small helpers
def inr(v):
    v = float(v)
    return f"₹{v:,.0f}" if v == int(v) else f"₹{v:,.2f}"


def _num(tok):
    return int(tok) if tok.isdigit() else NUM.get(tok)


def _norm(text):
    low = text.lower().strip()
    low = re.sub(r"\bchilly\b|\bchili\b", "chilli", low)
    low = re.sub(r"\bbiriyani\b|\bbriyani\b", "biryani", low)
    low = re.sub(r"\bpanner\b|\bpaner\b", "paneer", low)
    return low


def _has(low, pat):
    return re.search(pat, low) is not None


def _all_items():
    items = list(menu_svc._base_qs())
    for i in items:
        i.slug = _slug_of(i)
    return items


def _slug_of(item):
    # image_url is "/media/menu/<slug>.jpg" (set by seed_restaurant); fall back to a slugified name
    m = re.search(r"/menu/([a-z0-9-]+)\.", item.image_url or "")
    return m.group(1) if m else re.sub(r"[^a-z0-9]+", "-", item.name.lower()).strip("-")


def _singular(phrase):
    last = {"dishes": "dish", "desserts": "dessert", "curries": "curry", "starters": "starter", "breads": "bread",
            "beverages": "beverage", "mains": "main", "bowls": "bowl"}
    head, _, tail = phrase.rpartition(" ")
    return (head + " " if head else "") + last.get(tail, tail)


def _spice(i):
    return "no" if i.spice_level == "none" else i.get_spice_level_display().lower()


def _cards(items):
    return [menu_svc.item_to_card(i) for i in items[:MAX_CARDS]]


def _line(i):
    return f"• **{i.name}** – {inr(i.price)} ({'Veg' if i.is_veg else 'Non-Veg'})"


def _ctx(items, shown=None, budget=None, veg=None, focus=None, **extra):
    shown = items[:MAX_CARDS] if shown is None else shown
    return {"items": [i.name for i in items], "shown": [i.name for i in shown], "budget": budget, "veg": veg,
            "focus": focus, **extra}


def R(text, cards=None, quick=None, ctx=None):
    return {"reply": text, "cards": cards or [], "quick": quick or QUICK_MENU, "ctx": ctx or {}}


def _by_names(items, names):
    lookup = {i.name: i for i in items}
    return [lookup[n] for n in names if n in lookup]


# --------------------------------------------------------------------------- dish name matching
def _variants(item):
    toks = re.findall(r"[a-z0-9]+", item.name.lower())
    out = {" ".join(toks), " ".join(t for t in toks if t not in FLUFF)}
    out |= set(ALIASES.get(item.slug, []))
    return {v for v in out if v}


def find_dishes(low, items):
    """[(item, qty, start, end)] for every dish named in the text (longest phrase first, no overlaps)."""
    cands = sorted(((v, i) for i in items for v in _variants(i)), key=lambda x: -len(x[0]))
    taken, found = [], {}
    for phrase, item in cands:
        for m in re.finditer(rf"(?<![a-z0-9]){re.escape(phrase)}s?(?![a-z0-9])", low):
            if any(m.start() < e and m.end() > s for s, e in taken):
                continue
            taken.append((m.start(), m.end()))
            qty = 1
            before = low[max(0, m.start() - 24): m.start()]
            q = re.search(rf"(\d+|{'|'.join(NUM)})\s*(?:x|×|orders?\s+of|plates?\s+of|portions?\s+of|servings?\s+of|nos?\.?\s+of)?\s*$", before)
            if q and _num(q.group(1)):
                qty = max(1, min(_num(q.group(1)), 20))
            after = low[m.end(): m.end() + 14]
            q2 = re.match(r"\s*(?:x|×)\s*(\d+)", after)
            if q2:
                qty = max(1, min(int(q2.group(1)), 20))
            found.setdefault(item.id, (item, qty, m.start(), m.end()))
    return sorted(found.values(), key=lambda t: t[2])


def _blank(low, spans):
    chars = list(low)
    for _, _, s, e in spans:
        for k in range(s, e):
            chars[k] = " "
    return "".join(chars)


# --------------------------------------------------------------------------- filter parsing
def parse_filters(low):
    f = {"veg": None, "cats": [], "proteins": [], "max": None, "min": None, "spicy": False, "mild": False,
         "popular": False, "healthy": False}
    t = low
    if _has(t, r"non[\s-]?veg|nonveg|non vegetarian"):
        f["veg"] = False
        t = re.sub(r"non[\s-]?veg(etarian)?|nonveg", " ", t)
    if _has(t, r"\bveg\b|vegetarian|vegan|pure veg"):
        f["veg"] = True if f["veg"] is None else f["veg"]
    for key, (pat, _, _) in CATS.items():
        if _has(t, pat):
            f["cats"].append(key)
    for key, pat in PROTEINS.items():
        if _has(t, pat):
            f["proteins"].append(key)
    cur = r"(?:₹|rs\.?|inr)?\s*"
    m = (re.search(rf"between\s*{cur}(\d+)\s*(?:and|to|-|&)\s*{cur}(\d+)", t)
         or re.search(rf"(?:₹|rs\.?)\s*(\d+)\s*(?:to|-|and)\s*{cur}(\d+)", t))
    if m:
        f["min"], f["max"] = sorted((float(m.group(1)), float(m.group(2))))
    else:
        m = re.search(rf"(?:under|below|within|less than|lesser than|upto|up to|at most|not more than|cheaper than|max(?:imum)?|budget (?:of|is|:)?|with (?:a )?budget (?:of)?)\s*{cur}(\d+)", t)
        if not m:
            m = re.search(r"(?:₹|rs\.?|inr)\s*(\d+)", t) or re.search(r"(\d+)\s*(?:rupees|rs\b|inr)", t)
        if m:
            f["max"] = float(m.group(1))
        m2 = re.search(rf"(?:above|over|more than|greater than|at least|minimum|starting from|costlier than)\s*{cur}(\d+)", t)
        if m2:
            f["min"] = float(m2.group(1))
            if f["max"] == f["min"]:
                f["max"] = None
    f["spicy"] = _has(t, r"\bspicy|\bspicier|\bhot\b|fiery|\bkick\b") and not _has(t, r"not spicy|non[\s-]?spicy")
    f["mild"] = _has(t, r"\bmild\b|not spicy|non[\s-]?spicy|less spicy|kids?\b")
    f["popular"] = _has(t, r"popular|best[\s-]?seller|famous|signature|favou?rite|special|top rated")
    f["healthy"] = _has(t, r"health|light\b|low[\s-]?cal|diet|protein[\s-]rich|nutritious")
    return f


def _apply(items, f):
    out = list(items)
    if f["veg"] is True:
        out = [i for i in out if i.is_veg]
    elif f["veg"] is False:
        out = [i for i in out if not i.is_veg]
    if f["cats"]:
        out = [i for i in out if any(CATS[c][2](i) for c in f["cats"])]
    for p in f["proteins"]:
        pat = PROTEINS[p]
        out = [i for i in out if re.search(pat, (i.name + " " + " ".join(x.ingredient for x in i.ingredients.all())).lower())]
    if f["max"] is not None:
        out = [i for i in out if float(i.price) <= f["max"]]
    if f["min"] is not None:
        out = [i for i in out if float(i.price) >= f["min"]]
    if f["spicy"]:
        out = [i for i in out if i.spice_level == "hot"] or [i for i in out if i.spice_level in ("hot", "medium")]
    if f["mild"]:
        out = [i for i in out if i.spice_level in ("none", "mild")]
    if f["healthy"]:
        out = [i for i in out if i.slug in HEALTHY or i.slug in HEALTHY_MORE]
    return out


def _filter_phrase(f):
    parts = []
    if f["veg"] is True:
        parts.append("vegetarian")
    elif f["veg"] is False:
        parts.append("non-vegetarian")
    if f["spicy"]:
        parts.append("spicy")
    for p in f["proteins"]:
        parts.append(p)
    parts += [CATS[c][1] for c in f["cats"]] or ["dishes"]
    s = " ".join(parts)
    if f["min"] is not None and f["max"] is not None:
        s += f" between {inr(f['min'])} and {inr(f['max'])}"
    elif f["max"] is not None:
        s += f" up to {inr(f['max'])}"
    elif f["min"] is not None:
        s += f" from {inr(f['min'])}"
    return s


def _has_filters(f):
    return bool(f["veg"] is not None or f["cats"] or f["proteins"] or f["max"] is not None or f["min"] is not None
                or f["spicy"] or f["mild"] or f["healthy"])


# --------------------------------------------------------------------------- meal builder
def _slot_pool(items, slug, veg, spicy=False, healthy=False, exclude=()):
    pool = [i for i in items if i.category.slug == slug and i.is_available and i.name not in exclude]
    if slug == "starters":
        pool = [i for i in pool if "soup" not in i.name.lower()] or pool
    if veg is True:
        pool = [i for i in pool if i.is_veg]
    elif veg is False and slug in ("starters", "curries", "bowls", "rice-biryani"):
        pool = [i for i in pool if not i.is_veg]
    if healthy:
        pool = [i for i in pool if i.slug in HEALTHY or i.slug in HEALTHY_MORE] or pool
    if spicy:
        pool = sorted(pool, key=lambda i: i.spice_level != "hot")
    return sorted(pool, key=lambda i: (not i.is_popular, -float(i.price) if i.is_popular else float(i.price)))


def build_meal(items, slots, people=1, veg=None, budget=None, spicy=False, healthy=False):
    """slots: list of slot keys from SLOT_NAMES. Returns (rows[(label, item, qty)], total)."""
    cat_of = dict(SLOT_NAMES)
    rows = []
    for slot in slots:
        pool = _slot_pool(items, cat_of[slot] if slot != "main" else "curries", veg, spicy, healthy)
        if slot == "main" and not pool:
            pool = _slot_pool(items, "bowls", veg, spicy, healthy)
        if not pool:
            continue
        qty = people if slot in ("drink", "bread") else 1
        if slot == "main" and people >= 2:
            if veg is None:  # one veg + one non-veg main for two
                nv = [i for i in pool if not i.is_veg]
                vg = [i for i in pool if i.is_veg]
                if nv and vg:
                    rows += [("Main (veg)", vg[0], 1), ("Main (non-veg)", nv[0], 1)]
                    continue
            elif len(pool) >= 2:
                rows += [("Main", pool[0], 1), ("Main", pool[1], 1)]
                continue
        rows.append((slot.capitalize(), pool[0], qty))
    total = lambda: sum(float(i.price) * q for _, i, q in rows)  # noqa: E731
    if budget is not None:
        guard = 0
        while total() > budget and guard < 40 and rows:
            guard += 1
            # 1) swap the most expensive row for the cheapest available dish in its category
            order = sorted(range(len(rows)), key=lambda k: -float(rows[k][1].price) * rows[k][2])
            swapped = False
            for k in order:
                label, it, q = rows[k]
                cheaper = sorted((c for c in items if c.category_id == it.category_id and c.is_available
                                  and c.is_veg == it.is_veg and float(c.price) < float(it.price)),
                                 key=lambda c: float(c.price))
                if cheaper:
                    rows[k] = (label, cheaper[0], q)
                    swapped = True
                    break
            if swapped:
                continue
            # 2) otherwise drop optional rows in this order
            for drop in ("Dessert", "Rice", "Drink", "Bread", "Starter"):
                idx = next((k for k, r in enumerate(rows) if r[0] == drop), None)
                if idx is not None:
                    rows.pop(idx)
                    break
            else:
                break
    return rows, total()


def _meal_text(title, rows, total):
    lines = [title] + [f"• {label}: **{i.name}**{f' × {q}' if q > 1 else ''} – {inr(float(i.price) * q)}" for label, i, q in rows]
    lines.append(f"**Total: {inr(total)}**")
    return "\n".join(lines)


# --------------------------------------------------------------------------- booking flow
def _parse_phone(text):
    for m in re.finditer(r"\+?\d[\d\s-]{8,16}\d", text):
        digits = re.sub(r"\D", "", m.group(0))
        if 10 <= len(digits) <= 13:
            return m.group(0).strip(), m.span()
    return None, None


def _parse_guests(low):
    m = (re.search(rf"\b({NUMRE})\s*(?:people|persons|person|pax|guests?|members|adults|of us|seats?)\b", low)
         or re.search(rf"\b(?:for|party of|table of|group of|we are|we're)\s*({NUMRE})\b(?!\s*(?::|am|pm|a\.m|p\.m|o'clock))", low))
    return _num(m.group(1)) if m and _num(m.group(1)) else None


def _parse_time(low):
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)", low)
    if m:
        h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)[0]
    else:
        m = re.search(r"\b(\d{1,2}):(\d{2})\b", low)
        if m:
            h, mi, ap = int(m.group(1)), int(m.group(2)), None
        else:
            m = re.search(r"\b(?:at|around|by|@)\s*(\d{1,2})\b(?!\s*(?:people|persons|pax|guests|of us|th|st|nd|rd))", low)
            if m:
                h, mi, ap = int(m.group(1)), 0, None
            elif "noon" in low:
                return "12:00 PM"
            else:
                return None
    if not (0 <= h <= 23 and 0 <= mi <= 59):
        return None
    if ap is None and h <= 10:
        ap = "p"
    if ap == "p" and h < 12:
        h += 12
    if ap == "a" and h == 12:
        h = 0
    h12 = h % 12 or 12
    return f"{h12}:{mi:02d} {'PM' if h >= 12 else 'AM'}"


def _parse_date(low, today):
    if re.search(r"day after tomorrow", low):
        return today + timedelta(days=2)
    if re.search(r"tomorrow|tmrw|tmr\b", low):
        return today + timedelta(days=1)
    if re.search(r"\b(today|tonight)\b", low):
        return today
    m = re.search(r"\b(20\d\d)-(\d{1,2})-(\d{1,2})\b", low)
    try:
        if m:
            return today.replace(year=int(m.group(1)), month=int(m.group(2)), day=int(m.group(3)))
        m = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b", low)
        if m:
            y = int(m.group(3)) if m.group(3) else today.year
            y += 2000 if y < 100 else 0
            d = today.replace(year=y, month=int(m.group(2)), day=int(m.group(1)))
            return d if m.group(3) or d >= today else d.replace(year=d.year + 1)
        mon = "|".join(MONTHS)
        m = re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:of\s+)?({mon})[a-z]*\b", low) or None
        if m:
            d = today.replace(month=MONTHS[m.group(2)], day=int(m.group(1)))
        else:
            m = re.search(rf"\b({mon})[a-z]*\s+(\d{{1,2}})(?:st|nd|rd|th)?\b", low)
            d = today.replace(month=MONTHS[m.group(1)], day=int(m.group(2))) if m else None
        if d:
            return d if d >= today else d.replace(year=d.year + 1)
    except ValueError:
        return None
    for k, name in enumerate(DAYS):
        if re.search(rf"\b{name}s?\b|\b(?:on|this|next)\s+{name[:3]}\b", low):
            delta = (k - today.weekday()) % 7
            if delta == 0 and "next" in low:
                delta = 7
            return today + timedelta(days=delta)
    return None


def _parse_name(text, expecting):
    m = re.search(r"(?:my name is|name is|i am|i'm|this is|name[:\-]|under the name|booking for|for mr\.?|for ms\.?|for mrs\.?)\s+([A-Za-z][A-Za-z .'-]{1,30}?)(?=$|[,.;]|\s+(?:and|phone|number|mobile|contact|at|on|for|my)\b|\d)", text, re.I)
    if m:
        return m.group(1).strip().title()
    if expecting == "name":
        bare = re.sub(r"[^A-Za-z .'-]", "", text).strip()
        if 1 <= len(bare.split()) <= 4 and bare.lower() not in ("yes", "no", "ok", "okay", "cancel", "stop") and len(bare) >= 2:
            return bare.title()
    return None


def _booking_prompt(b, today):
    missing = [k for k in ("guests", "date", "time", "name", "phone") if not b.get(k)]
    known = []
    if b.get("guests"):
        known.append(f"{b['guests']} guest{'s' if b['guests'] != 1 else ''}")
    if b.get("date"):
        known.append(_pretty_date(b["date"], today))
    if b.get("time"):
        known.append(f"at {b['time']}")
    lead = f"Got it: {', '.join(known)}. " if known else ""
    asks = {"guests": "How many guests will be dining?", "date": "Which date would you like (e.g. tomorrow, Friday or 2026-12-20)?",
            "time": "What time would you prefer (e.g. 7:30 PM)?", "name": "May I have the name for the booking?",
            "phone": "And a contact phone number?"}
    return lead + asks[missing[0]], missing[0]


def _pretty_date(iso, today):
    d = iso if hasattr(iso, "isoformat") else timezone.datetime.strptime(iso, "%Y-%m-%d").date()
    label = "today" if d == today else "tomorrow" if d == today + timedelta(days=1) else d.strftime("%a, %d %b")
    return label


def _booking_flow(conversation, text, low, ctx, starting=False):
    today = timezone.localdate()
    b = dict(ctx.get("b") or {})
    expecting = ctx.get("expect") if not starting else None
    changed = False

    phone, span = _parse_phone(text)
    rest = text if span is None else text[:span[0]] + " " + text[span[1]:]
    rest_low = rest.lower()
    if phone:
        try:
            b["phone"] = validate_phone(phone)
            changed = True
        except ValueError:
            pass
    elif expecting == "phone" and re.fullmatch(r"[\d\s+().-]{7,20}", text.strip()):
        try:
            b["phone"] = validate_phone(text.strip())
            changed = True
        except ValueError:
            return R("That doesn't look like a valid phone number. Please share a 10-digit mobile number.", [], QUICK_MAIN,
                     {"flow": "booking", "b": b, "expect": "phone"})
    g = _parse_guests(rest_low)
    if g:
        b["guests"] = g
        changed = True
    d = _parse_date(rest_low, today)
    if d:
        b["date"] = d.isoformat()
        changed = True
    t = _parse_time(rest_low)
    if t:
        b["time"] = t
        changed = True
    n = _parse_name(rest, expecting)
    if n:
        b["name"] = n
        changed = True
    if expecting == "guests" and re.fullmatch(r"\s*\d+\s*", text):
        b["guests"] = int(text)
        changed = True
    if not changed and not starting:
        return None

    # confirm step
    if ctx.get("confirm") and not changed:
        return None

    if b.get("guests") and b.get("date") and b.get("time"):
        try:
            slot = booking_svc.check_availability(b["date"], b["time"], b["guests"])
        except booking_svc.BookingError as exc:
            for k in ("time", "date") if "closed" in str(exc).lower() else ("time",):
                b.pop(k, None)
            if "past" in str(exc).lower():
                b.pop("date", None)
            return R(f"{exc} Please choose another {'date' if 'date' not in b else 'time'}.", [], QUICK_MAIN,
                     {"flow": "booking", "b": b, "expect": "date" if "date" not in b else "time"})
        if not slot["available"]:
            b.pop("time", None)
            return R(f"Sorry, only {slot['seats_left']} seats are left at that time. Would a different time work?", [], QUICK_MAIN,
                     {"flow": "booking", "b": b, "expect": "time"})
    if all(b.get(k) for k in ("guests", "date", "time", "name", "phone")):
        summary = (f"Please confirm your table booking:\n• **{b['name']}** · {b['phone']}\n• {b['guests']} guest(s)\n"
                   f"• {_pretty_date(b['date'], today)} ({b['date']}) at {b['time']}\nReply **yes** to confirm or **no** to change something.")
        return R(summary, [], ["Yes, confirm", "No, change it"], {"flow": "booking", "b": b, "confirm": True})
    reply, expect = _booking_prompt(b, today)
    return R(reply, [], QUICK_MAIN, {"flow": "booking", "b": b, "expect": expect})


def _booking_confirm(ctx):
    b = ctx["b"]
    try:
        booking = booking_svc.create_booking(b["name"], b["phone"], b["date"], b["time"], b["guests"], "")
    except booking_svc.BookingError as exc:
        return R(f"I couldn't complete the booking: {exc}", [], QUICK_MAIN, {})
    return R(f"You're all set, {b['name']}! Your table is confirmed. Your reference code is **{booking.reference_code}**; "
             "keep it to cancel or check your booking.", [booking_svc.booking_to_card(booking)], QUICK_MAIN, {})


# --------------------------------------------------------------------------- answers by topic
def _greeting(low):
    if _has(low, r"how are you|how r u|how's it going|how are things|how do you do"):
        return R("Hello! I'm doing great, thank you for asking. I'm the Hues AI Concierge. How can I help you today: menu, prices, "
                 "a table booking or an order?", [], QUICK_MAIN)
    return R("Hello! Welcome to **Hues Restaurant**. I can show you the menu, compare prices, suggest meals, share our timings, "
             "book a table or help you order. What would you like to know?", [], QUICK_MAIN)


def _capabilities(items):
    return R("I can help you with:\n• **Menu**: veg / non-veg, categories, ingredients and allergens\n• **Prices**: cheapest, most expensive, "
             "budget picks, sorting and comparisons\n• **Recommendations**: meals for two, spicy or healthy picks, starter + main + dessert combos\n"
             "• **Restaurant info**: location, opening hours, delivery and contact\n• **Table reservations**: book, change or cancel\n"
             "• **Ordering**: add dishes to your cart, totals and order tracking\n\nJust ask in your own words!", [], QUICK_MENU)


def _about(items):
    r = info_svc.get_restaurant()
    cats = {i.category.slug for i in items}
    today = info_svc.format_hours(info_svc.hours_for(r, timezone.localdate()))
    return R(f"**{r.name}** is a wood-fired bistro in {r.address or 'Anna Nagar, Chennai'} serving Indian favourites, South Indian classics, "
             f"Indo-Chinese starters and a few global plates: **{len(items)} dishes** across {len(cats)} categories.\n"
             f"Today we're open **{today}**. Dine in, take away or get it delivered, and you can book a table right here.",
             _cards([i for i in items if i.is_popular]), QUICK_MAIN)


def _services():
    r = info_svc.get_restaurant()
    delivery = "; ".join(l.split(":", 1)[-1].strip() for l in r.delivery_info.splitlines() if l.strip())
    return R("Here's what we offer:\n• **Dine-in** with table reservations (up to 12 guests online)\n• **Home delivery**: " + delivery +
             "\n• **Pickup / takeaway**\n• **Online ordering** from this page\n• **AI concierge** for menu, prices, bookings and order tracking",
             [], QUICK_MAIN)


def _info_answer(low, items):
    r = info_svc.get_restaurant()
    today = timezone.localdate()
    if _has(low, r"where|location|address|located|find you|directions|how to reach|how do i get|area|branch|near"):
        return R(f"We're at **{r.address}**. Call us on {r.phone} if you need help finding us.", [], QUICK_MAIN)
    if _has(low, r"contact|phone|call|number|email|mail|reach|whatsapp|get in touch"):
        return R(f"You can reach {r.name} at:\n• Phone: **{r.phone}**\n• Email: **{r.email}**\n• Address: {r.address}\n"
                 "Or tell me **talk to staff** and I'll connect you to our team here in the chat.", [], QUICK_MAIN)
    if _has(low, r"deliver|delivery|home delivery|takeaway|take away|pickup|pick up|radius|charges|free delivery|how long|prep"):
        facts = "\n".join(f"• {l.strip()}" for l in r.delivery_info.splitlines() if l.strip())
        return R(f"Yes, we deliver to your home and also offer pickup.\n{facts}", [], QUICK_MAIN)
    # hours
    day = None
    for k, name in enumerate(DAYS):
        if re.search(rf"\b{name}s?\b", low):
            day = today + timedelta(days=(k - today.weekday()) % 7)
            label = name.capitalize() + "s"
    if day is None and _has(low, r"tomorrow"):
        day, label = today + timedelta(days=1), "Tomorrow"
    if day is not None:
        window = info_svc.hours_for(r, day)
        if window is None:
            return R(f"{label}: we're **closed**.", [], QUICK_MAIN)
        return R(f"Yes, we're open on {label}: **{info_svc.format_hours(window)}**.", [], QUICK_MAIN)
    week = "\n".join(f"• {g['label']}: {g['hours']}" for g in info_svc.hours_summary(r))
    now_open = "We're open right now. " if info_svc.is_open_now(r) else "We're closed at the moment. "
    return R(f"{now_open}Today's hours: **{info_svc.format_hours(info_svc.hours_for(r, today))}**\n{week}", [], QUICK_MAIN)


def _menu_overview(items, low):
    groups = {}
    for i in items:
        groups.setdefault((i.category.display_order, i.category.name), []).append(i)
    lines = [f"Here is our complete menu ({len(items)} dishes):"]
    for (_, name), its in sorted(groups.items()):
        lines.append(f"\n**{name}**")
        lines += [f"• {i.name} – {inr(i.price)} {'🟢' if i.is_veg else '🔴'}" for i in its]
    lines.append("\n🟢 Veg · 🔴 Non-veg")
    pop = [i for i in items if i.is_popular and i.is_available]
    return R("\n".join(lines), _cards(pop), QUICK_MENU, _ctx(items, pop))


def _count_answer(items):
    veg = sum(i.is_veg for i in items)
    cats = {}
    for i in items:
        cats[i.category.name] = cats.get(i.category.name, 0) + 1
    lines = "\n".join(f"• {n}: {c}" for n, c in cats.items())
    return R(f"We have **{len(items)} dishes** on the menu: **{veg} vegetarian** and **{len(items) - veg} non-vegetarian**.\n{lines}",
             [], QUICK_MENU, _ctx(items, []))


def _list_answer(items, intro, f=None, show_all=False, limit=12):
    if not items:
        return None
    shown = items if show_all else items[:limit]
    lines = [intro] + [_line(i) for i in shown]
    if len(items) > len(shown):
        lines.append(f"…and {len(items) - len(shown)} more. Tell me a budget or a category to narrow it down.")
    sold = [i.name for i in shown if not i.is_available]
    if sold:
        lines.append(f"Note: {', '.join(sold)} currently sold out.")
    f = f or {}
    return R("\n".join(lines), _cards(items), QUICK_MENU, _ctx(items, budget=f.get("max"), veg=f.get("veg")))


def _extreme(items, f, desc, plural, low, all_items, n=None):
    pool = _apply(items, f)
    if not pool:
        return R("I couldn't find a dish with those filters. Try a different category or budget.", [], QUICK_MENU)
    pool = [i for i in pool if i.is_available] or pool
    ordered = sorted(pool, key=lambda i: (-float(i.price) if desc else float(i.price), i.name))
    scope = _singular(_filter_phrase(f)) if _has_filters(f) else "dish on our menu"
    word = "most expensive" if desc else "cheapest"
    if plural or n:
        top = ordered[: (n or 5)]
        plural_scope = _filter_phrase(f) if _has_filters(f) else "dishes on our menu"
        return R(f"The {len(top)} {word} {plural_scope}:\n" + "\n".join(_line(i) for i in top), _cards(top), QUICK_MENU,
                 _ctx(top, veg=f.get("veg")))
    top = ordered[0]
    ties = [i for i in ordered if float(i.price) == float(top.price)]
    text = f"The {word} {scope if _has_filters(f) else 'dish'} is **{top.name}** at **{inr(top.price)}** ({'Veg' if top.is_veg else 'Non-Veg'}). {top.description}"
    if len(ties) > 1:
        text += f"\nAlso at the same price: {', '.join(i.name for i in ties[1:])}."
    nxt = [i for i in ordered if i not in ties][:2]
    if nxt:
        text += f"\nNext {word}: " + ", ".join(f"{i.name} ({inr(i.price)})" for i in nxt) + "."
    if not desc and top.category.slug in ("flatbreads", "drinks", "desserts"):
        mains = sorted((i for i in pool if i.category.slug in ("curries", "bowls") or "biryani" in i.name.lower()), key=lambda i: float(i.price))
        if mains:
            text += f"\nCheapest main dish: **{mains[0].name}** ({inr(mains[0].price)})."
    return R(text, _cards([top]), QUICK_MENU, _ctx([top], veg=f.get("veg"), focus=top.name))


def _dish_detail(item):
    allergens = ", ".join(menu_svc.allergens_of(item)) or "none listed"
    ing = ", ".join(x.ingredient for x in item.ingredients.all() if not x.allergen) or "see description"
    avail = "" if item.is_available else " (currently sold out)"
    return (f"**{item.name}** is **{inr(item.price)}**{avail}: {item.description}\n• {'Vegetarian' if item.is_veg else 'Non-vegetarian'} · "
            f"{_spice(item)} spice · {item.category.name}\n• Main ingredients: {ing}\n• Allergens: {allergens}")


def _compare(a, b):
    def row(i):
        return (f"**{i.name}**: {inr(i.price)} · {'Veg' if i.is_veg else 'Non-veg'} · {_spice(i)} spice · {i.category.name}"
                f" · allergens: {', '.join(menu_svc.allergens_of(i)) or 'none'}")
    spice_rank = {"none": 0, "mild": 1, "medium": 2, "hot": 3}
    out = [f"Here's how they compare:", f"• {row(a)}", f"• {row(b)}"]
    diff = float(a.price) - float(b.price)
    if diff:
        cheap, dear = (b, a) if diff > 0 else (a, b)
        out.append(f"**{cheap.name}** is {inr(abs(diff))} cheaper than **{dear.name}**.")
    else:
        out.append("Both cost the same.")
    if spice_rank[a.spice_level] != spice_rank[b.spice_level]:
        sp = a if spice_rank[a.spice_level] > spice_rank[b.spice_level] else b
        out.append(f"**{sp.name}** is the spicier one.")
    if a.is_veg != b.is_veg:
        out.append(f"**{(a if a.is_veg else b).name}** is vegetarian; **{(b if a.is_veg else a).name}** is not.")
    out.append(f"Together they come to **{inr(float(a.price) + float(b.price))}**.")
    return R("\n".join(out), _cards([a, b]), QUICK_MENU, _ctx([a, b], budget=None))


def _recommend(low, items, f, people):
    veg = f["veg"]
    budget = f["max"]
    if _has(low, r"healthy|health|light|diet|low[\s-]?cal"):
        veg_h = True if veg is not False else None
        if veg is False:
            pool = [i for i in items if i.slug in HEALTHY or i.slug in HEALTHY_MORE]
            pool = [i for i in pool if not i.is_veg] or pool
            rows = [("Pick", i, 1) for i in pool[:3]]
            total = sum(float(i.price) for _, i, _ in rows)
        else:
            order = ["tomato-basil-soup", "harvest-spiced-bowl", "chana-masala", "tandoori-roti", "watermelon-cooler"]
            labels = ["Soup", "Main bowl", "Curry", "Bread", "Drink"]
            by = {i.slug: i for i in items}
            rows = [(l, by[s], 1) for l, s in zip(labels, order) if s in by]
            total = sum(float(i.price) for _, i, _ in rows)
        text = _meal_text("A light, healthy vegetarian meal:" if veg is not False else "A light, healthy meal:", rows, total)
        text += "\nThese are lighter picks built on vegetables, lentils, chickpeas and quinoa, with no deep-frying."
        its = [i for _, i, _ in rows]
        return R(text, _cards(its), QUICK_MENU, _ctx(its, budget=budget, veg=veg))
    if _has(low, r"spicy|hot|fiery"):
        pool = sorted((i for i in _apply(items, {**f, "spicy": True}) if i.is_available),
                      key=lambda i: (i.spice_level != "hot", not i.is_popular, float(i.price)))
        if pool:
            return _list_answer(pool[:6], "If you like it spicy, try these (hottest first):", f)
    if _has(low, r"two people|for 2\b|for two|couple|\b2 people|us two|both of us|2 persons|duo"):
        people = 2
    slots = ["starter", "main", "bread", "dessert", "drink"] if people == 1 else ["starter", "main", "rice", "bread", "dessert", "drink"]
    if _has(low, r"starter.*main.*dessert|combination|combo"):
        slots = ["starter", "main", "dessert"]
        if people == 1 and not _has(low, r"drink"):
            pass
    out_items, texts = [], []
    options = [veg] if veg is not None else [True, False]
    for v in options:
        rows, total = build_meal(items, slots, people=people, veg=v, budget=budget, spicy=_has(low, "spicy"))
        if not rows:
            continue
        title = ("Suggested meal" + (f" for {people}" if people > 1 else "") + (" (vegetarian)" if v else " (non-vegetarian)" if v is False else "")
                 + (f" within {inr(budget)}" if budget else "") + ":")
        texts.append(_meal_text(title, rows, total))
        out_items += [i for _, i, _ in rows]
    if not texts:
        return None
    uniq = list({i.id: i for i in out_items}.values())
    return R("\n\n".join(texts), _cards(uniq), QUICK_MENU, _ctx(uniq, budget=budget, veg=veg))


def _budget_answer(items, f):
    b = f["max"]
    pool = [i for i in _apply(items, {**f, "max": b}) if i.is_available]
    rows, total = build_meal(items, ["starter", "main", "bread", "dessert", "drink"], people=1, veg=f["veg"], budget=b)
    text = f"With **{inr(b)}** you can choose from **{len(pool)} dishes**"
    if pool:
        text += f" (from {inr(min(float(i.price) for i in pool))} to {inr(max(float(i.price) for i in pool))})"
    text += ".\n"
    if rows:
        text += _meal_text("A complete meal for one within your budget:", rows, total)
    its = [i for _, i, _ in rows]
    return R(text, _cards(its), QUICK_MENU, _ctx(pool if pool else its, shown=its, budget=b, veg=f["veg"]))


# --------------------------------------------------------------------------- main entry
def answer(conversation, text):
    text = (text or "").strip()
    low = _norm(text)
    if not text:
        return None
    items = _all_items()
    last = conversation.messages.filter(sender="bot").order_by("-id").first()
    ctx = (last.metadata or {}).get("ctx", {}) if last else {}
    ctx = ctx if isinstance(ctx, dict) else {}

    # ---- staff / order tracking / cancel by code (explicit, always first)
    if _has(low, r"\b(staff|human|manager|real person|talk to someone|speak to someone|customer care|agent)\b"):
        handoff = handoff_svc.create_handoff(conversation, text[:200])
        return R(f"I've notified our team (ref **HANDOFF-{handoff.pk}**). A staff member will reply right here shortly.",
                 [handoff_svc.handoff_card(handoff)], QUICK_MAIN)
    code = ORDER_CODE.search(text)
    if code:
        try:
            order = order_svc.get_order(f"ORD-{code.group(1)}")
        except order_svc.OrderError:
            return R(f"I couldn't find an order with code **ORD-{code.group(1)}**. Please check the code and try again.", [], QUICK_MAIN)
        data = order_svc.order_to_dict(order)
        eta = f" Estimated {data['eta_minutes']} mins." if data["eta_minutes"] else ""
        return R(f"Order **{data['reference_code']}** is **{data['status_label']}**.{eta}", [order_svc.order_to_card(order)], QUICK_MAIN)
    bcode = BOOK_CODE.search(text)
    if bcode and _has(low, r"cancel"):
        try:
            booking = booking_svc.cancel_booking(f"HUE-{bcode.group(1)}")
        except booking_svc.BookingError as exc:
            return R(f"I couldn't cancel that booking: {exc}", [], QUICK_MAIN)
        return R(f"Done. Booking **{booking.reference_code}** has been cancelled. Want to book another table?",
                 [booking_svc.booking_to_card(booking)], QUICK_MAIN)
    if bcode:
        try:
            booking = booking_svc.get_booking(f"HUE-{bcode.group(1)}")
        except booking_svc.BookingError as exc:
            return R(f"I couldn't find that booking: {exc}", [], QUICK_MAIN)
        return R("Here are the details of your booking. To change it, I can cancel it and book a new slot for you.",
                 [booking_svc.booking_to_card(booking)], QUICK_MAIN)

    # ---- booking flow in progress
    if ctx.get("flow") == "booking":
        if ctx.get("confirm"):
            if _has(low, r"^(yes|yeah|yep|confirm|ok|okay|sure|go ahead|book it|y)\b|yes,? confirm"):
                return _booking_confirm(ctx)
            if _has(low, r"^(no|nope|change|n)\b|no,? change"):
                return R("No problem. What would you like to change: the date, time, guests, name or phone? "
                         "Or say **cancel** to stop.", [], QUICK_MAIN, {"flow": "booking", "b": ctx["b"]})
        if _has(low, r"^(cancel|stop|never ?mind|forget it|skip)\b"):
            return R("Okay, I've stopped the booking. Anything else I can help with?", [], QUICK_MAIN)
        res = _booking_flow(conversation, text, low, ctx)
        if res:
            return res

    # ---- greetings / small talk
    words = low.split()
    if GREET.match(low) and len(words) <= 7 and not _has(low, r"menu|price|book|table|dish"):
        return _greeting(low)
    if _has(low, r"how are you|how r u"):
        return _greeting(low)
    if _has(low, r"^(thanks|thank you|thx|ty|thank u)\b|many thanks"):
        return R("You're most welcome! Is there anything else I can help you with?", [], QUICK_MAIN)
    if _has(low, r"^(bye|goodbye|see you|good night|take care)\b"):
        return R("Thank you for visiting Hues Restaurant. Have a lovely day, and see you soon!", [], QUICK_MAIN)
    if _has(low, r"what can you (help|do)|how can you help|what do you do|your features|help me with|can you help"):
        return _capabilities(items)
    if _has(low, r"what services|which services|services (do you|you)|what do you (provide|offer)|what you offer|facilities"):
        return _services()
    if _has(low, r"about (hues|the restaurant|your restaurant|you|this restaurant)|who are you|tell me about hues|about hues|introduce"):
        return _about(items)

    # ---- reservations
    if _has(low, r"\b(change|modify|reschedule|edit|update|postpone|shift)\b.*\b(reservation|booking|table)\b|\b(reservation|booking)\b.*\b(change|modify|reschedule)"):
        return R("Sure. The quickest way to change a reservation is to cancel it and book a new slot:\n"
                 "1. Send me your booking code, e.g. **cancel HUE-1234**\n2. Then tell me the new date, time and number of guests.\n"
                 "Or say **talk to staff** and our team will change it for you.", [], QUICK_MAIN)
    if _has(low, r"\bcancel\b.*\b(reservation|booking|table)\b|\b(reservation|booking)\b.*\bcancel"):
        return R("I can cancel it for you. Please send your booking code (like **HUE-1234**), for example: **cancel HUE-1234**. "
                 "You'll find the code in your booking confirmation.", [], QUICK_MAIN)
    wants_booking = _has(low, r"\b(book|reserve|booking|reservation|reserving)\b") and _has(low, r"table|seat|reserv|dine|dinner|lunch|booking")
    if wants_booking or _has(low, r"\btable for\b|\bseats? for\b"):
        howto = _has(low, r"^(how|where)\b|how (can|do|to|should)")
        res = _booking_flow(conversation, text, low, {}, starting=True)
        if howto and res and not res["ctx"].get("b"):
            res["reply"] = ("Reserving is easy. Tell me here in the chat, or use the **Reserve a Table** form on this page. "
                            "I just need the **number of guests, date, time, your name and phone number**, and you get an instant reference code. "
                            "We take bookings for 1 to 12 guests, with no deposit.\n\n" + res["reply"])
        elif res and _has(low, r"^(can|could|may|do you)\b") and res["ctx"].get("b") and not res["ctx"]["b"].get("date"):
            res["reply"] = "Yes, absolutely! " + res["reply"]
        return res

    # ---- dishes named in the message (used by price / cart / detail / compare)
    dishes = find_dishes(low, items)
    rest = _blank(low, dishes)
    f = parse_filters(rest)

    # ---- cart & ordering
    if _has(low, r"how (can|do|to|should) i (place|make|complete|finish|submit)\b.*order|place (my|an|the) order|checkout|check out|confirm (my )?order|how to order"):
        return R("To place an order:\n1. Tap **Add** on any dish card (in the menu or here in the chat).\n2. Open your cart with the **Order** button at the top of the page.\n"
                 "3. Choose **delivery or pickup**, enter your name, phone (and address for delivery) and confirm.\n"
                 "You'll get an order code like **ORD-1234** to track it.", [], QUICK_MAIN)
    if _has(low, r"how (can|do|to) i (track|check)|track (my|the) order|order status|where is my order|track order"):
        return R("Send me your order code (it looks like **ORD-4912**) and I'll show you its live status.", [], QUICK_MAIN)
    if _has(low, r"how (can|do|to) i (add|put)|add (food|dishes|items) to (my )?(cart|order)|how.*\bcart\b") and not dishes:
        return R("Adding food is simple: tap the **Add** button on any dish, on the menu or on the cards I show you here. "
                 "Your cart appears under the **Order** button at the top of the page, where you can change quantities and place the order. "
                 "Tell me a dish name like “add Chicken 65” and I'll show it with an Add button.", [], QUICK_MAIN)
    if dishes and _has(low, r"total|how much|cost|price|sum|bill|together|altogether|in all|add up|order|cart|add\b|want|get me|i'?ll have|i will have|take"):
        asks_total = _has(low, r"total|how much|bill|sum|together|altogether|in all|add up|cost")
        is_cart = _has(low, r"\badd\b|cart|order|want|get me|i'?ll have|i will have|\btake\b")
        if asks_total or is_cart or len(dishes) > 1:
            lines, total, its = [], 0.0, []
            for it, qty, _, _ in dishes:
                sub = float(it.price) * qty
                total += sub
                its.append(it)
                lines.append(f"• {qty} × **{it.name}** @ {inr(it.price)} = {inr(sub)}")
            if len(dishes) == 1 and not is_cart:
                it, qty, _, _ = dishes[0]
                return R(f"{qty} × **{it.name}** comes to **{inr(float(it.price) * qty)}** ({inr(it.price)} each).", _cards(its), QUICK_MENU,
                         _ctx(its, focus=it.name))
            head = "Yes, you can order them together." if (len(dishes) > 1 and _has(low, r"^(can|could|may|is it possible|will it be possible)")) else "Here's your order:"
            sold = [i.name for i in its if not i.is_available]
            tail = f"\nNote: {', '.join(sold)} currently sold out." if sold else ""
            return R(f"{head}\n" + "\n".join(lines) + f"\n**Total: {inr(total)}**{tail}\nTap **Add** on the cards to put them in your cart, then open **Order** to check out.",
                     _cards(its), ["Show me menu", "How can I place my order?", "Book a table"], _ctx(its, focus=its[0].name if len(its) == 1 else None))

    # ---- follow-ups using the previous answer
    prev = _by_names(items, ctx.get("items", []))
    shown = _by_names(items, ctx.get("shown", [])) or prev
    if _has(low, r"\bcompar(e|ison)|\bvs\b|versus|difference between|which is better"):
        if len(dishes) >= 2:
            return _compare(dishes[0][0], dishes[1][0])
        if len(shown) >= 2:
            return _compare(shown[0], shown[1])
        if len(prev) >= 2:
            return _compare(prev[0], prev[1])
        return R("Tell me which two dishes to compare, e.g. “compare Chicken 65 and Paneer Butter Masala”.", [], QUICK_MENU)
    if prev and not dishes and _has(low, r"\b(does|do|is|are|has|have)\s+(it|this|that|they|these|those)\b"):
        target = prev[:1] if len(prev) == 1 or ctx.get("focus") else prev
        if ctx.get("focus"):
            target = [i for i in prev if i.name == ctx["focus"]] or prev[:1]
        m = re.search(r"(?:contain|include|have|has|made with|made of|use|using|with|free)\s+(?:any\s+|some\s+)?([a-z ]+?)\s*\??$", rest.strip(" ?!."))
        what = " ".join(w for w in (m.group(1).split() if m else []) if w not in INGREDIENT_STOP) if m else ""
        if what and not _has(low, r"\bveg\b|vegetarian|spicy|allerg"):
            hits = []
            for it in target:
                hay = (it.name + " " + it.description + " " + " ".join(x.ingredient for x in it.ingredients.all())).lower()
                if re.search(rf"\b{re.escape(what.rstrip('s'))}", hay):
                    hits.append(it)
            if len(target) == 1:
                it = target[0]
                ans = f"Yes, **{it.name}** contains {what}." if hits else f"No, **{it.name}** does not contain {what}."
                return R(ans + f"\nIt's made with {', '.join(x.ingredient for x in it.ingredients.all() if not x.allergen)}.", _cards(target), QUICK_MENU,
                         _ctx(prev, focus=it.name, budget=ctx.get("budget"), veg=ctx.get("veg")))
            if hits:
                return R(f"These contain {what}:\n" + "\n".join(_line(i) for i in hits), _cards(hits), QUICK_MENU, _ctx(hits))
            return R(f"None of the dishes I just showed contain {what}.", [], QUICK_MENU, ctx)
        it = target[0]
        if _has(low, r"veg"):
            return R(f"**{it.name}** is {'vegetarian' if it.is_veg else 'non-vegetarian'}.", _cards([it]), QUICK_MENU, _ctx(prev, focus=it.name))
        if _has(low, r"spic"):
            return R(f"**{it.name}** has **{_spice(it)}** spice.", _cards([it]), QUICK_MENU, _ctx(prev, focus=it.name))
        return R(_dish_detail(it), _cards([it]), QUICK_MENU, _ctx(prev, focus=it.name))
    if prev and _has(low, r"another|something else|other (dish|option)|similar|alternative|else under|same budget|same price|more options"):
        base = [i for i in prev if i.name == ctx.get("focus")] or prev[:1]
        budget = ctx.get("budget") or (max(float(i.price) for i in base) if base else None)
        veg = ctx.get("veg") if ctx.get("veg") is not None else (base[0].is_veg if base else None)
        used = set(ctx.get("items", [])) | set(ctx.get("shown", []))
        pool = [i for i in items if i.is_available and i.name not in used and (veg is None or i.is_veg == veg)]
        near = sorted((i for i in pool if float(i.price) <= budget), key=lambda i: (not i.is_popular, -float(i.price)))[:3]
        txt = f"Here are other dishes within **{inr(budget)}**:" if near else ""
        if len(near) < 3:
            extra = sorted((i for i in pool if float(i.price) > budget), key=lambda i: float(i.price))[: 3 - len(near)]
            txt = txt or f"Nothing else is at or below {inr(budget)}. These are the closest in price:"
            if near and extra:
                txt += "\nAnd slightly above your budget:"
            near += extra
        if not near:
            return R("I couldn't find another matching dish. Want to see our popular picks instead?", [], QUICK_MENU)
        return R(txt + "\n" + "\n".join(_line(i) for i in near), _cards(near), QUICK_MENU, _ctx(near, budget=budget, veg=veg))
    superl = _has(rest, r"cheap|least expensive|lowest|affordable|inexpensive|economical|budget[\s-]friendly|expensive|costl|pric(ey|iest)|highest|premium")
    if prev and superl and not _has_filters(f) and not dishes and _has(rest, r"\b(which|what)\s+(one|of (these|them|those))|\bone is\b|among (these|them)|of (these|them|those)|\b(cheapest|costliest|priciest) one\b") \
            and not _has(rest, r"overall|on the menu|all dishes|in total|whole menu|entire|in your menu|restaurant"):
        desc = _has(rest, r"expensive|costl|pricey|priciest|highest|premium") and not _has(rest, r"least expensive|inexpensive")
        ordered = sorted(prev, key=lambda i: (-float(i.price) if desc else float(i.price), i.name))
        top = ordered[0]
        return R(f"Among those, the {'most expensive' if desc else 'cheapest'} is **{top.name}** at **{inr(top.price)}**.", _cards([top]), QUICK_MENU,
                 _ctx([top], focus=top.name, veg=ctx.get("veg")))

    # ---- allergen-free requests
    free = re.search(r"\b(gluten|wheat|dairy|lactose|nut|nuts|egg|soy|sesame|shellfish|seafood)[\s-]?free\b|\bwithout (gluten|wheat|dairy|nuts?|egg|soy|sesame)\b|\bno (gluten|dairy|nuts?|egg|soy|sesame)\b", low)
    if free and not dishes:
        key = next(g for g in free.groups() if g)
        allergen = {"gluten": "wheat", "wheat": "wheat", "dairy": "dairy", "lactose": "dairy", "nut": "nuts", "nuts": "nuts",
                    "egg": "egg", "soy": "soy", "sesame": "sesame", "shellfish": "shellfish", "seafood": "shellfish"}[key]
        safe = [i for i in items if not any(allergen in a.lower() for a in menu_svc.allergens_of(i))]
        safe = _apply(safe, f) if _has_filters(f) else safe
        safe.sort(key=lambda i: (not i.is_popular, float(i.price)))
        return _list_answer(safe, f"{len(safe)} dishes have no {allergen} listed in their allergens. Here are some (please tell our staff about any allergy when ordering):", f, limit=8)

    # ---- single-dish questions
    if len(dishes) == 1 and not f["cats"] and not f["proteins"] and _has(low, r"spic|\bveg\b|vegetarian|allerg|contain|ingredient|made (of|with|from)|what.?s in|gluten|dairy|nut"):
        it = dishes[0][0]
        ing = ", ".join(x.ingredient for x in it.ingredients.all() if not x.allergen)
        if _has(low, r"spic"):
            ans = f"**{it.name}** has **{_spice(it)}** spice."
        elif _has(low, r"\bveg\b|vegetarian"):
            ans = f"**{it.name}** is {'vegetarian' if it.is_veg else 'non-vegetarian'}."
        elif _has(low, r"allerg|gluten|dairy|nut"):
            ans = f"**{it.name}** allergens: {', '.join(menu_svc.allergens_of(it)) or 'none listed'}."
        else:
            ans = f"**{it.name}** is made with {ing}."
        return R(ans, _cards([it]), QUICK_MENU, _ctx([it], focus=it.name))
    if dishes and len(dishes) == 1 and not _has_filters(f):
        it = dishes[0][0]
        if _has(low, r"price|cost|how much|rate|₹|rs\b|rupee"):
            return R(f"**{it.name}** costs **{inr(it.price)}** ({'Veg' if it.is_veg else 'Non-Veg'}, {_spice(it)} spice).",
                     _cards([it]), QUICK_MENU, _ctx([it], focus=it.name))
        return R(_dish_detail(it), _cards([it]), QUICK_MENU, _ctx([it], focus=it.name))
    if len(dishes) >= 2 and not _has_filters(f):
        its = [d[0] for d in dishes]
        return R("Here are those dishes:\n" + "\n".join(_line(i) for i in its) + f"\nCombined: **{inr(sum(float(i.price) for i in its))}**",
                 _cards(its), QUICK_MENU, _ctx(its))

    # ---- restaurant information
    if _has(low, r"\b(open|close|closing|opening|timing|timings|hours|schedule|working hours|what time|when do you)\b|opened") \
            and not _has(low, r"\bopen (a|an) "):
        return _info_answer(low, items)
    if _has(low, r"where (is|are)|location|address|located|directions|how to reach|find you|contact|phone number|call you|email|reach you|get in touch|whatsapp"):
        return _info_answer(low, items)
    if _has(low, r"deliver|delivery|takeaway|take away|pickup|pick up|home delivery|parking|payment|pay by|upi|card|cash"):
        if _has(low, r"parking|payment|pay by|upi|card|cash"):
            faq = [fq for fq in BusinessFAQ.objects.filter(is_active=True) if _has(low, r"payment|pay|upi|card|cash") and _has(fq.question.lower(), r"pay|card|cash|upi")]
            if faq:
                return R(faq[0].answer, [], QUICK_MAIN)
            return R("I don't have payment or parking details on file. I can connect you to our staff to confirm. Just say **talk to staff**.", [], QUICK_MAIN)
        return _info_answer(low, items)

    # ---- menu: counts / complete menu / sorting
    if _has(low, r"how many (food |dishes|items|dish|menu|veg|non)|number of (dishes|items)|total (dishes|items)|count of"):
        if f["veg"] is not None or f["cats"]:
            pool = _apply(items, f)
            return R(f"We have **{len(pool)}** {_filter_phrase(f)} on the menu.", _cards(pool), QUICK_MENU, _ctx(pool, veg=f["veg"]))
        return _count_answer(items)
    sort_asc = _has(low, r"lowest to highest|low to high|ascending|cheapest first|increasing|least to most|from cheap")
    sort_desc = _has(low, r"highest to lowest|high to low|descending|costliest first|most expensive first|decreasing|from expensive")
    if _has(low, r"\bsort|\border (all|the|them|dishes)|arrange|rank") or sort_asc or sort_desc:
        pool = _apply(items, f)
        desc = sort_desc and not sort_asc
        pool = sorted(pool, key=lambda i: (-float(i.price) if desc else float(i.price), i.name))
        lines = [f"All {len(pool)} {_filter_phrase(f) if _has_filters(f) else 'dishes'} sorted from {'highest to lowest' if desc else 'lowest to highest'} price:"]
        lines += [f"{n}. {i.name} – {inr(i.price)} ({'Veg' if i.is_veg else 'Non-Veg'})" for n, i in enumerate(pool, 1)]
        return R("\n".join(lines), _cards(pool), QUICK_MENU, _ctx(pool, budget=f["max"], veg=f["veg"]))
    if _has(low, r"complete|full|entire|whole|all (the )?(food|dishes|items)|everything") and _has(low, r"menu|dishes|items|food") and not _has_filters(f):
        return _menu_overview(items, low)

    # ---- price superlatives
    cheap = _has(rest, r"cheap|least expensive|lowest|affordable|inexpensive|economical|budget[\s-]friendly|low[\s-]?cost|low price")
    pricey = _has(rest, r"most expensive|costliest|priciest|highest|expensive|costly|premium|pricey|luxur|high[\s-]?end") and not _has(rest, r"least expensive|inexpensive|not expensive")
    topn = re.search(rf"\btop\s*({NUMRE})\b", rest)
    if (cheap or pricey) and not (f["max"] is not None and not _has(rest, r"cheapest|costliest|most expensive|which|what is")):
        plural = bool(re.search(r"\b(dishes|items|foods|options|ones|meals)\b", rest)) and not _has(rest, r"which (dish|item)|what (dish|item)")
        n = _num(topn.group(1)) if topn else None
        f2 = {**f, "max": None if f["max"] is not None and not f["min"] else f["max"]}
        return _extreme(items, f2, pricey and not cheap, plural, low, items, n)

    # ---- budget / price range questions
    if f["max"] is not None and f["min"] is None and _has(low, r"budget|can i (eat|get|have|order)|what can|how much can|afford|spend|i have|with (₹|rs|rupees)|for (₹|rs)") \
            and not f["cats"] and not f["proteins"] and not _has(low, r"under|below|less than|within"):
        return _budget_answer(items, f)
    if f["max"] is not None and _has(low, r"budget") and not f["cats"] and not f["proteins"] and not _has(low, r"under|below|within|less than"):
        return _budget_answer(items, f)

    # ---- recommendations
    price_browse = (f["min"] is not None or f["max"] is not None) and not _has(low, r"meal|combo|combination|dinner|lunch|for two|people")
    if not price_browse and _has(low, r"recommend|suggest|what should i (eat|order|have|try)|what to (eat|order)|good (for|dish|meal)|combo|combination|meal for|dinner|lunch|breakfast|best (dish|food)|special|surprise me|chef|something (to|for)|what do you (suggest|recommend)|what('s| is) good"):
        people = 2 if _has(low, r"\btwo\b|\b2\b|couple|duo") else 3 if _has(low, r"\bthree\b|\b3\b") else 4 if _has(low, r"\bfour\b|\b4\b") else 1
        if people > 2:
            people = 2  # keep the combo realistic; mention scaling below
        res = _recommend(low, items, f, people)
        if res:
            if _has(low, r"\bthree\b|\b3\b|\bfour\b|\b4\b|family|group"):
                res["reply"] += "\nFor a bigger group, order one extra main and bread per two guests."
            return res
        if f["popular"] or not _has_filters(f):
            pop = menu_svc.recommendations(6)
            return _list_answer(pop, "Our most popular dishes right now:", f)

    # ---- menu browsing with filters
    if _has_filters(f) or f["popular"]:
        pool = _apply(items, f)
        if f["popular"]:
            pool = [i for i in pool if i.is_popular] or pool
        pool.sort(key=lambda i: (not i.is_popular, float(i.price)) if not (f["max"] is not None or f["min"] is not None) else float(i.price))
        if not pool:
            return R(f"I couldn't find any {_filter_phrase(f)}. Would you like to see popular dishes or change the budget?", _cards(menu_svc.recommendations(4)), QUICK_MENU)
        yes = "Yes! " if _has(low, r"^(do|does|have|is|are|any|can)\b|do you (have|serve)|available") else ""
        sort_price = f["max"] is not None or f["min"] is not None
        if sort_price:
            pool.sort(key=lambda i: float(i.price))
        full = len(pool) <= 14
        return _list_answer(pool, f"{yes}We have {len(pool)} {_filter_phrase(f)}:", f, show_all=full)
    if _has(low, r"popular|best[\s-]?seller|famous|signature"):
        return _list_answer(menu_svc.recommendations(6), "Our most popular dishes right now:", f)
    if _has(low, r"\bmenu\b|food list|what do you (have|serve)|what('s| is) available|items available|what food|dishes"):
        return _menu_overview(items, low)

    # ---- do you have <something>? / free-text ingredient search
    tokens = [t for t in re.findall(r"[a-z]{3,}", rest) if t not in menu_svc.STOPWORDS and t not in {"does", "serve", "its", "got", "yes", "tell", "price", "cost", "much", "dishes"}]
    if tokens:
        hits = [i for i in items if any(re.search(rf"\b{t[:-1] if t.endswith('s') else t}", (i.name + " " + i.description + " " + " ".join(x.ingredient for x in i.ingredients.all())).lower()) for t in tokens)]
        if hits:
            return _list_answer(hits, "Here's what I found:", f)
        if _has(low, r"do you (have|serve|make)|is there|any |available|have you got|got any"):
            pop = menu_svc.recommendations(4)
            return R(f"I don't see **{' '.join(tokens)}** on our menu. You might like these popular dishes instead:", _cards(pop), QUICK_MENU, _ctx(pop))

    # ---- FAQs
    best, score = None, 0
    qtok = set(re.findall(r"[a-z]{4,}", low))
    for fq in BusinessFAQ.objects.filter(is_active=True):
        s = len(qtok & set(re.findall(r"[a-z]{4,}", fq.question.lower())))
        if s > score:
            best, score = fq, s
    if best and score >= 2:
        return R(best.answer, [], QUICK_MAIN)
    return None
