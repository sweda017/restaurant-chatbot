"""Menu search, filtering and serialisation (used by REST views and Groq tools)."""
import re

from restaurant.models import MenuItem

STOPWORDS = {
    "show", "me", "the", "a", "an", "some", "any", "dish", "dishes", "food", "foods", "menu", "item", "items",
    "popular", "recommend", "recommendation", "recommendations", "veg", "vegetarian", "non", "nonveg",
    "what", "do", "you", "have", "with", "and", "for", "please", "want", "like", "i", "to", "of", "in", "options",
    "under", "below", "within", "less", "than", "price", "prices", "cheap", "rupees", "inr", "need", "tell", "about", "any",
    "are", "there", "available", "list", "all", "give", "get", "can", "could", "your", "which", "that", "this", "today",
}


def _base_qs():
    return MenuItem.objects.select_related("category").prefetch_related("ingredients")


def allergens_of(item):
    return [i.ingredient for i in item.ingredients.all() if i.allergen]


def item_to_dict(item, detail=False):
    data = {
        "id": item.id,
        "name": item.name,
        "description": item.description,
        "price": float(item.price),
        "category": item.category.slug,
        "category_name": item.category.name,
        "is_veg": item.is_veg,
        "spice_level": item.get_spice_level_display(),
        "allergens": allergens_of(item),
        "image": item.image_src,
        "is_available": item.is_available,
        "is_popular": item.is_popular,
    }
    if detail:
        data["ingredients"] = [
            {"ingredient": i.ingredient, "allergen": i.allergen} for i in item.ingredients.all()
        ]
    return data


def item_to_card(item):
    return {"type": "menu_item", **item_to_dict(item)}


def search_menu(query="", veg_only=False, non_veg_only=False, category="", max_price=None, only_available=False):
    items = _base_qs()
    if veg_only:
        items = items.filter(is_veg=True)
    if non_veg_only:
        items = items.filter(is_veg=False)
    if category:
        slug = category.strip().lower()
        items = [i for i in items if slug in (i.category.slug, i.category.name.lower()) or slug in i.category.name.lower()]
    else:
        items = list(items)
    if max_price not in (None, ""):
        items = [i for i in items if float(i.price) <= float(max_price)]
    if only_available:
        items = [i for i in items if i.is_available]

    tokens = [t for t in re.findall(r"[a-z]+", (query or "").lower()) if len(t) >= 3 and t not in STOPWORDS]
    if tokens:
        def haystack(i):
            parts = [i.name, i.description, i.category.name] + [x.ingredient for x in i.ingredients.all()]
            return " ".join(parts).lower()

        items = [i for i in items if any(t in haystack(i) for t in tokens)]
    return items


def recommendations(limit=6):
    qs = _base_qs().filter(is_available=True, is_popular=True)[:limit]
    return list(qs)


def alternatives_for(unavailable_items, limit=3):
    """Available dishes in the same category / diet as the unavailable ones."""
    if not unavailable_items:
        return []
    cats = {i.category_id for i in unavailable_items}
    veg = {i.is_veg for i in unavailable_items}
    ids = {i.id for i in unavailable_items}
    pool = [i for i in _base_qs().filter(is_available=True) if i.id not in ids]
    pool.sort(key=lambda i: (i.category_id not in cats, i.is_veg not in veg, not i.is_popular))
    return pool[:limit]
