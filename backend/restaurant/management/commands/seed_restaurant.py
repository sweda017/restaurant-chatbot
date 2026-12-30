"""python manage.py seed_restaurant  -> demo restaurant, menu, FAQs, sample order, staff groups."""
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

from restaurant.models import (
    BusinessFAQ, Customer, FoodCategory, FoodOrder, FoodOrderItem, MenuIngredient, MenuItem, Restaurant,
)

IMG_PANEER = "https://lh3.googleusercontent.com/aida/ALJJyrDYFQqwYJsA6628VJ5MQxnvlY8-R9x_WcYo8pkR0b7HYHcp8uNqYeNlvQvj3bJRGihPk4zDqAPN7QoOGtgBFFqqRkwu0XewdDCCR5l0fskPBBrsMxq_PvSxdR43L5nMS5EqCjuIZdCm4ITQwWbkog_AZ30Isg9oXnvanaqQLzFBaIohnKaXLJMlJiuMLSQP-TOvvum3N2hKl6BW0E1klRTXa5O1lL_IsDrIvp8zdDzE7n71I0sDY4UnRAqkOHE"
IMG_SALMON = "https://lh3.googleusercontent.com/aida/ALJJyrCDm9IfX6k9soSXSfR0XpIbgBdpM5JMWZ6gJhsSmrs62pBuuMVb4ggGiCKJl05lWoobsoRWwadJdRL7GEvNbJVVrVwR15ObofBb-PuE3gad-WE8nPoylv6L_DxMem8Oz0_0p_pL-yBfHMq2IPLlstw6ASST5l27tGQ6ZdhcuoThdGPk_2hI2ZLupE11SZWvymt5P9ZKbQVasThf90Seo0B4uYwpbr8SmqBwZKGsN9_QScAuPPu-N33DCt4q"
IMG_BOWL = "https://lh3.googleusercontent.com/aida/ALJJyrD5cVc_wuGaM7DSF_ni95wD1nsOSRkjEh4ORRJdYMyoCV7Oi2zoWlF00mTu9W3Ovhh0jDvvl5jTN91AGoRWc5umejPf_GIOpUX4r4ukdMrO7csTr5h4POMCCXDGgpsflsJiejQpLuAwRrm-tSx4rFFJUG-TxsIxLfP_YnObM2XlJLbXqsfr_CS-z2nBqWMANRUko1SbUCYBIJuYlGapAwItFc_yVck5ovcWR96IOq8TTAAjAC9ns8VBHCo"
IMG_LASSI = "https://lh3.googleusercontent.com/aida/ALJJyrCGe0w2DqK0p7bM_JxPcgSXvLNDcMRFUd649llMTdc_WMRiBkylLTkSJChnbbe1eArWQuC7DG_e9eD3SZCMUzwDhwNgf0zXxP9f8WGUQSvyVTELz0ZmYqhvaAIXcPKkXF22StEpTV1h5wiNrB0s9V-kpeGs89zy0u2i4yh1TdgEyTLJYZ97n0LZRJJ0syCI7JuzDayWRrGEeq_Ht2orpTKGH_VPQF0f-HHCSDE_CGejuKOagIx8runIOrKa"
IMG_FLATBREAD = "https://lh3.googleusercontent.com/aida/ALJJyrCQdD3OFIPfzuhYRpCADc72zXJNmVR9lT6pk2CuKHaTnuy1D7MKvkOYvqICIvGrKE3GzlzlmWIGsjH0-FG4GmEJPxtU8L8if8LCxpbQJ39RZkOKyHj1Djv2lt_mowWLe51ilok1nJwtV8xZWQe8L5PcxSAvwPjqpsL8CaAgra8N-0n4iIOaF91iHpxdXNjzu3I_lbOajhpNgDcqLmDEInToz5oDSEu2-E2z4VuDT3FmMm_p6tkpIi496nU"

CATEGORIES = [
    ("starters", "Small Plates & Starters", "Crispy bites and sharing plates"),
    ("curries", "Artisanal Curries", "Slow-simmered Indian gravies"),
    ("south-indian", "South Indian Favourites", "Classic dosa, idli and uttapam"),
    ("rice-biryani", "Rice & Biryani", "Fragrant rice and dum biryani"),
    ("bowls", "Spiced Bowls & Mains", "Hearty bowls and plated mains"),
    ("flatbreads", "Breads & Flatbreads", "Freshly baked Indian breads"),
    ("desserts", "Desserts", "Sweet finishes and traditional treats"),
    ("drinks", "Drinks & Mocktails", "Chilled drinks, lassis and coolers"),
]

# slug, name, category, veg, popular, available, spice, price, image, description, ingredients, allergens
# Each item receives its own dish-specific image URL in the seed loop below.
MENU = [
    ("paneer-butter-masala", "Paneer Butter Masala", "curries", True, True, True, "medium", "280", "",
     "Soft paneer cubes simmered in a rich tomato, butter and cashew gravy.", ["Paneer", "Tomato", "Butter", "Cashew", "Fenugreek"], ["Dairy", "Cashews"]),
    ("herb-crusted-salmon", "Herb-Crusted Seared Salmon", "bowls", False, True, True, "mild", "750", "",
     "Pan-seared salmon served with saffron basmati rice, charred lemon and greens.", ["Salmon", "Basmati rice", "Lemon", "Herbs"], ["Fish"]),
    ("harvest-spiced-bowl", "Harvest Spiced Cauliflower Bowl", "bowls", True, True, True, "medium", "260", "",
     "Roasted cauliflower, quinoa, avocado, pickled onion and pomegranate with tahini.", ["Cauliflower", "Quinoa", "Avocado", "Pomegranate", "Tahini"], ["Sesame"]),
    ("saffron-mango-lassi", "Saffron Pistachio Mango Lassi", "drinks", True, True, True, "none", "120", "",
     "Chilled mango and yogurt lassi finished with saffron and pistachio.", ["Mango", "Yogurt", "Saffron", "Pistachio"], ["Dairy", "Tree Nuts"]),
    ("smoked-chicken-flatbread", "Smoked Harissa Chicken Flatbread", "flatbreads", False, False, True, "hot", "340", "",
     "Freshly baked flatbread topped with smoky chicken, herbs and creamy sauce.", ["Chicken", "Flatbread", "Herbs", "Cream"], ["Wheat", "Dairy"]),
    ("gobi-manchurian", "Crispy Gobi Manchurian", "starters", True, True, True, "hot", "220", "",
     "Crispy cauliflower florets tossed in a tangy Indo-Chinese sauce.", ["Cauliflower", "Corn flour", "Soy", "Spring onion"], ["Soy", "Wheat"]),
    ("veg-fried-rice", "Veg Fried Rice", "rice-biryani", True, False, True, "mild", "200", "",
     "Wok-tossed rice with seasonal vegetables, garlic and spring onion.", ["Rice", "Carrot", "Beans", "Garlic"], ["Soy"]),
    ("dal-makhani", "Smoked Dal Makhani", "curries", True, True, True, "mild", "260", "",
     "Black lentils slow-cooked with butter, cream and a gentle smoky finish.", ["Black lentils", "Kidney beans", "Cream", "Butter"], ["Dairy"]),
    ("butter-chicken", "Wood-Fired Butter Chicken", "curries", False, True, True, "medium", "360", "",
     "Tandoor chicken in a velvety tomato, butter and fenugreek gravy.", ["Chicken", "Tomato", "Butter", "Fenugreek"], ["Dairy", "Cashews"]),
    ("virgin-mojito", "Mint Lime Mojito", "drinks", True, False, True, "none", "140", "",
     "Fresh mint, lime and sparkling water served over crushed ice.", ["Mint", "Lime", "Sparkling water"], []),
    ("crispy-paneer-65", "Crispy Paneer 65", "starters", True, True, True, "hot", "250", "",
     "Golden paneer bites tossed with curry leaves, chilli and South Indian spices.", ["Paneer", "Yogurt", "Curry leaves", "Chilli"], ["Dairy"]),
    ("honey-chilli-potato", "Honey Chilli Potato", "starters", True, False, True, "medium", "210", "",
     "Crisp potato fingers coated in a sweet and spicy chilli glaze.", ["Potato", "Honey", "Chilli", "Sesame"], ["Sesame"]),
    ("veg-spring-rolls", "Vegetable Spring Rolls", "starters", True, False, True, "mild", "190", "",
     "Crunchy pastry rolls filled with cabbage, carrot and seasoned vegetables.", ["Cabbage", "Carrot", "Wheat", "Garlic"], ["Wheat"]),
    ("chicken-65", "Chicken 65", "starters", False, True, True, "hot", "290", "",
     "Spicy fried chicken bites with curry leaves, ginger and green chilli.", ["Chicken", "Yogurt", "Ginger", "Curry leaves"], ["Dairy"]),
    ("tandoori-chicken-tikka", "Tandoori Chicken Tikka", "starters", False, True, True, "medium", "320", "",
     "Boneless chicken marinated in yogurt and spices, roasted in the tandoor.", ["Chicken", "Yogurt", "Garam masala", "Lemon"], ["Dairy"]),
    ("hummus-platter", "Hummus & Pita Platter", "starters", True, False, True, "mild", "240", "",
     "Creamy chickpea hummus served with warm pita and fresh vegetables.", ["Chickpeas", "Tahini", "Pita", "Olive oil"], ["Sesame", "Wheat"]),
    ("masala-dosa", "Masala Dosa", "south-indian", True, True, True, "mild", "150", "",
     "Crisp fermented rice crepe filled with spiced potato masala, served with chutneys.", ["Rice", "Urad dal", "Potato", "Mustard"], []),
    ("ghee-podi-idli", "Ghee Podi Idli", "south-indian", True, True, True, "medium", "130", "",
     "Soft mini idlis tossed in aromatic podi spice and warm ghee.", ["Rice", "Urad dal", "Ghee", "Lentils"], ["Dairy"]),
    ("plain-idli-sambar", "Idli with Sambar", "south-indian", True, False, True, "mild", "110", "",
     "Steamed rice cakes served with lentil-vegetable sambar and coconut chutney.", ["Rice", "Urad dal", "Toor dal", "Coconut"], []),
    ("onion-uttapam", "Onion Uttapam", "south-indian", True, False, True, "mild", "145", "",
     "Thick fermented rice pancake topped with onion, tomato and coriander.", ["Rice", "Urad dal", "Onion", "Tomato"], []),
    ("rava-dosa", "Crispy Rava Dosa", "south-indian", True, False, True, "mild", "160", "",
     "Lacy semolina dosa with pepper, cumin and green chilli, served with chutney.", ["Semolina", "Rice flour", "Cumin", "Pepper"], ["Wheat"]),
    ("medu-vada", "Medu Vada", "south-indian", True, False, True, "medium", "100", "",
     "Golden savoury lentil doughnuts with pepper and curry leaves.", ["Urad dal", "Pepper", "Curry leaves"], []),
    ("chicken-biryani", "Chicken Dum Biryani", "rice-biryani", False, True, True, "medium", "330", "",
     "Fragrant basmati rice layered with spiced chicken and slow-cooked dum aromatics.", ["Chicken", "Basmati rice", "Yogurt", "Mint"], ["Dairy"]),
    ("mutton-biryani", "Mutton Dum Biryani", "rice-biryani", False, True, True, "medium", "420", "",
     "Tender mutton and long-grain basmati cooked together with whole spices.", ["Mutton", "Basmati rice", "Yogurt", "Whole spices"], ["Dairy"]),
    ("veg-dum-biryani", "Vegetable Dum Biryani", "rice-biryani", True, True, True, "medium", "260", "",
     "Basmati rice dum-cooked with seasonal vegetables, mint and fragrant spices.", ["Basmati rice", "Carrot", "Beans", "Mint"], []),
    ("jeera-rice", "Jeera Rice", "rice-biryani", True, False, True, "mild", "150", "",
     "Fluffy basmati rice tempered with cumin and fresh coriander.", ["Basmati rice", "Cumin", "Ghee", "Coriander"], ["Dairy"]),
    ("egg-fried-rice", "Egg Fried Rice", "rice-biryani", False, False, True, "mild", "230", "",
     "Wok-fried rice with scrambled egg, vegetables and spring onion.", ["Rice", "Egg", "Carrot", "Spring onion"], ["Egg", "Soy"]),
    ("prawn-biryani", "Prawn Biryani", "rice-biryani", False, False, True, "hot", "390", "",
     "Spiced prawns layered with aromatic basmati rice and fresh herbs.", ["Prawns", "Basmati rice", "Mint", "Chilli"], ["Shellfish"]),
    ("palak-paneer", "Palak Paneer", "curries", True, True, True, "mild", "270", "",
     "Paneer cubes simmered in a creamy spinach gravy with warming spices.", ["Paneer", "Spinach", "Cream", "Garlic"], ["Dairy"]),
    ("kadai-paneer", "Kadai Paneer", "curries", True, False, True, "hot", "290", "",
     "Paneer and bell peppers tossed in freshly ground kadai masala.", ["Paneer", "Capsicum", "Tomato", "Coriander"], ["Dairy"]),
    ("chana-masala", "Chana Masala", "curries", True, False, True, "medium", "220", "",
     "Chickpeas simmered in a tangy onion-tomato masala.", ["Chickpeas", "Tomato", "Onion", "Ginger"], []),
    ("paneer-tikka-masala", "Paneer Tikka Masala", "curries", True, False, True, "medium", "310", "",
     "Chargrilled paneer tikka finished in a creamy spiced tomato gravy.", ["Paneer", "Yogurt", "Tomato", "Cream"], ["Dairy"]),
    ("fish-curry", "Coastal Fish Curry", "curries", False, False, True, "hot", "350", "",
     "Fish simmered in a coastal coconut, tamarind and curry-leaf sauce.", ["Fish", "Coconut", "Tamarind", "Curry leaves"], ["Fish"]),
    ("chicken-chettinad", "Chicken Chettinad", "curries", False, True, True, "hot", "370", "",
     "Chicken cooked with roasted pepper, fennel, coconut and Chettinad spices.", ["Chicken", "Pepper", "Fennel", "Coconut"], []),
    ("garlic-naan", "Butter Garlic Naan", "flatbreads", True, False, True, "none", "65", "",
     "Soft tandoor-baked naan brushed with butter and fresh garlic.", ["Wheat flour", "Butter", "Garlic", "Yogurt"], ["Wheat", "Dairy"]),
    ("tandoori-roti", "Tandoori Roti", "flatbreads", True, False, True, "none", "40", "",
     "Whole-wheat flatbread baked in the clay oven.", ["Whole wheat flour", "Water"], ["Wheat"]),
    ("lachha-paratha", "Lachha Paratha", "flatbreads", True, False, True, "none", "75", "",
     "Flaky layered paratha cooked on the griddle with a touch of ghee.", ["Wheat flour", "Ghee"], ["Wheat", "Dairy"]),
    ("cheese-kulcha", "Cheese Kulcha", "flatbreads", True, False, True, "mild", "110", "",
     "Leavened kulcha stuffed with cheese and coriander, baked until golden.", ["Wheat flour", "Cheese", "Coriander"], ["Wheat", "Dairy"]),
    ("brownie-sundae", "Chocolate Brownie Sundae", "desserts", True, True, True, "none", "190", "",
     "Warm chocolate brownie served with vanilla ice cream and chocolate sauce.", ["Chocolate", "Flour", "Egg", "Ice cream"], ["Wheat", "Egg", "Dairy"]),
    ("gulab-jamun", "Gulab Jamun", "desserts", True, False, True, "none", "100", "",
     "Soft milk-solid dumplings soaked in cardamom and rose-scented syrup.", ["Milk solids", "Flour", "Sugar", "Cardamom"], ["Dairy", "Wheat"]),
    ("rasmalai", "Rasmalai", "desserts", True, False, True, "none", "130", "",
     "Delicate chenna patties soaked in chilled saffron and cardamom milk.", ["Milk", "Saffron", "Cardamom", "Pistachio"], ["Dairy", "Tree Nuts"]),
    ("kulfi", "Malai Kulfi", "desserts", True, False, True, "none", "110", "",
     "Traditional slow-reduced milk kulfi with cardamom and chopped nuts.", ["Milk", "Cardamom", "Almond", "Pistachio"], ["Dairy", "Tree Nuts"]),
    ("gajar-halwa", "Gajar Ka Halwa", "desserts", True, False, True, "none", "140", "",
     "Warm carrot pudding simmered with milk, ghee, raisins and nuts.", ["Carrot", "Milk", "Ghee", "Raisins"], ["Dairy", "Tree Nuts"]),
    ("fresh-lime-soda", "Fresh Lime Soda", "drinks", True, False, True, "none", "90", "",
     "Fresh lime juice topped with chilled soda, served sweet or salted.", ["Lime", "Soda", "Sugar"], []),
    ("rose-milk", "Rose Milk", "drinks", True, False, True, "none", "100", "",
     "Chilled milk delicately flavoured with rose syrup.", ["Milk", "Rose syrup"], ["Dairy"]),
    ("filter-coffee", "South Indian Filter Coffee", "drinks", True, True, True, "none", "70", "",
     "Strong filter coffee blended with hot milk and a little sweetness.", ["Coffee", "Milk", "Sugar"], ["Dairy"]),
    ("masala-chai", "Masala Chai", "drinks", True, False, True, "none", "60", "",
     "Indian tea brewed with milk, ginger, cardamom and warming spices.", ["Tea", "Milk", "Ginger", "Cardamom"], ["Dairy"]),
    ("watermelon-cooler", "Watermelon Mint Cooler", "drinks", True, False, True, "none", "130", "",
     "Fresh watermelon blended with lime and mint, served chilled.", ["Watermelon", "Mint", "Lime"], []),
    ("cold-coffee", "Iced Cold Coffee", "drinks", True, False, True, "none", "150", "",
     "Chilled coffee blended with milk and finished with a light foam.", ["Coffee", "Milk", "Sugar"], ["Dairy"]),
    ("tomato-basil-soup", "Roasted Tomato Basil Soup", "starters", True, False, True, "mild", "160", "",
     "A comforting soup of slow-roasted tomatoes, basil and cracked pepper.", ["Tomato", "Basil", "Garlic", "Pepper"], []),
]


FAQS = [
    ("Do you deliver?", "Yes. Delivery is free within 5 km of Anna Nagar on orders of ₹500 or more."),
    ("How long does an order take?", "Orders are made fresh and take about 20-30 minutes."),
    ("Do you have vegetarian and vegan options?", "Yes, many dishes are vegetarian. Ask for veg dishes and the allergen details of any item."),
    ("Do I need a deposit to reserve a table?", "No. Reservations are confirmed instantly with no deposit."),
]


class Command(BaseCommand):
    help = "Seed demo data for the Hues Restaurant chatbot"

    def handle(self, *args, **options):
        hours = {
            **{d: {"open": "11:00", "close": "22:00"} for d in ("mon", "tue", "wed", "thu")},
            **{d: {"open": "11:00", "close": "23:00"} for d in ("fri", "sat")},
            "sun": {"open": "11:30", "close": "21:30"},
        }
        Restaurant.objects.update_or_create(
            name="Hues Restaurant",
            defaults=dict(
                address="Anna Nagar, Chennai, Tamil Nadu 600040", phone="+91 98765 43210", email="hello@hues.example",
                opening_hours=hours, is_active=True,
                delivery_info="Radius: Free within 5 km on orders ₹500+\nPrep Time: 20–30 mins fresh to order",
            ),
        )

        cats = {}
        for order, (slug, name, desc) in enumerate(CATEGORIES):
            cats[slug], _ = FoodCategory.objects.update_or_create(
                slug=slug, defaults={"name": name, "description": desc, "display_order": order})

        items = {}
        for index, (slug, name, cat, veg, pop, avail, spice, price, img, desc, ingredients, allergens) in enumerate(MENU, start=1):
            item, _ = MenuItem.objects.update_or_create(
                name=name,
                defaults=dict(category=cats[cat], description=desc, price=price, image_url=f"/media/menu/{slug}.jpg", is_veg=veg,
                              spice_level=spice, is_available=avail, is_popular=pop),
            )
            item.ingredients.all().delete()
            MenuIngredient.objects.bulk_create(
                [MenuIngredient(menu_item=item, ingredient=i) for i in ingredients]
                + [MenuIngredient(menu_item=item, ingredient=a, allergen=True) for a in allergens]
            )
            items[slug] = item

        for q, a in FAQS:
            BusinessFAQ.objects.update_or_create(question=q, defaults={"answer": a})
        BusinessFAQ.objects.filter(answer__contains="$").delete()  # old dollar-priced FAQs

        # demo order used by the "Track order" box (ORD-4912); refreshed on every seed
        customer, _ = Customer.objects.get_or_create(phone="9876543210", defaults={"name": "Priya Raman"})
        FoodOrder.objects.filter(reference_code="ORD-4912").delete()
        order = FoodOrder.objects.create(
            reference_code="ORD-4912", customer=customer, order_type="delivery",
            delivery_address="12, 3rd Main Road, Anna Nagar, Chennai", total_amount="400",
            order_status="out_for_delivery", eta_minutes=12)
        FoodOrderItem.objects.create(order=order, menu_item=items["paneer-butter-masala"], quantity=1, unit_price="280")
        FoodOrderItem.objects.create(order=order, menu_item=items["saffron-mango-lassi"], quantity=1, unit_price="120")

        self._create_groups()
        self.stdout.write(self.style.SUCCESS(f"Seeded Hues Restaurant: {len(MENU)} menu items, FAQs, demo order ORD-4912, staff groups."))

    def _create_groups(self):
        perms = Permission.objects.filter(content_type__app_label="restaurant")
        owner, _ = Group.objects.get_or_create(name="Owner")
        owner.permissions.set(perms)
        staff, _ = Group.objects.get_or_create(name="Staff")
        staff.permissions.set(perms.filter(
            content_type__model__in=["tablebooking", "foodorder", "foodorderitem", "conversation", "chatmessage", "handoffrequest", "customer"],
        ).exclude(codename__startswith="delete"))
