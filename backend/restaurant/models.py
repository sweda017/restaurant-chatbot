from django.db import models

from core.models import CustomerBase, TimeStampedModel


class Restaurant(models.Model):
    name = models.CharField(max_length=150)
    address = models.CharField(max_length=255, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    opening_hours = models.JSONField(
        default=dict,
        blank=True,
        help_text='By weekday, e.g. {"mon": {"open": "11:00", "close": "22:00"}, ...}. '
        "Leave a day out to mark it closed.",
    )
    delivery_info = models.TextField(
        blank=True, help_text='One fact per line, e.g. "Radius: Free within 5 km on orders $25+"'
    )
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class FoodCategory(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "food categories"

    def __str__(self):
        return self.name


class MenuItem(models.Model):
    SPICE_CHOICES = [("none", "None"), ("mild", "Mild"), ("medium", "Medium"), ("hot", "Hot")]

    category = models.ForeignKey(FoodCategory, on_delete=models.PROTECT, related_name="items")
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    image = models.ImageField(upload_to="menu/", blank=True)
    image_url = models.URLField(max_length=1000, blank=True, help_text="Used when no file is uploaded")
    is_veg = models.BooleanField(default=True)
    spice_level = models.CharField(max_length=10, choices=SPICE_CHOICES, default="none")
    is_available = models.BooleanField(default=True)
    is_popular = models.BooleanField(default=False)

    class Meta:
        ordering = ["category__display_order", "name"]

    def __str__(self):
        return self.name

    @property
    def image_src(self):
        if self.image:
            return self.image.url
        return self.image_url


class MenuIngredient(models.Model):
    menu_item = models.ForeignKey(MenuItem, on_delete=models.CASCADE, related_name="ingredients")
    ingredient = models.CharField(max_length=100)
    allergen = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.ingredient}{' (allergen)' if self.allergen else ''}"


class Customer(CustomerBase, TimeStampedModel):
    pass


class Conversation(TimeStampedModel):
    STATUS_CHOICES = [("bot", "Bot"), ("handoff", "Handed off to staff"), ("closed", "Closed")]

    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL, related_name="conversations")
    session_id = models.UUIDField(unique=True, db_index=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="bot")
    # Cart-in-conversation state: [{"menu_item_id": 1, "qty": 2}, ...]
    draft_order = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"Conversation {str(self.session_id)[:8]} ({self.status})"


class ChatMessage(TimeStampedModel):
    SENDER_CHOICES = [("user", "Customer"), ("bot", "Bot"), ("staff", "Staff")]

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.CharField(max_length=5, choices=SENDER_CHOICES)
    message = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.sender}: {self.message[:40]}"


class TableBooking(TimeStampedModel):
    STATUS_CHOICES = [("pending", "Pending"), ("confirmed", "Confirmed"), ("cancelled", "Cancelled")]

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="bookings")
    booking_date = models.DateField()
    booking_time = models.TimeField()
    guests = models.PositiveSmallIntegerField()
    special_request = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="confirmed")
    reference_code = models.CharField(max_length=20, unique=True)

    class Meta:
        ordering = ["-booking_date", "-booking_time"]

    def __str__(self):
        return self.reference_code


class FoodOrder(TimeStampedModel):
    TYPE_CHOICES = [("delivery", "Delivery"), ("pickup", "Pickup")]
    STATUS_CHOICES = [
        ("placed", "Placed"),
        ("preparing", "Preparing"),
        ("out_for_delivery", "Out for delivery"),
        ("delivered", "Delivered"),
        ("cancelled", "Cancelled"),
    ]

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="orders")
    order_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default="delivery")
    delivery_address = models.CharField(max_length=255, blank=True)
    total_amount = models.DecimalField(max_digits=9, decimal_places=2)
    order_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="placed")
    reference_code = models.CharField(max_length=20, unique=True)
    eta_minutes = models.PositiveSmallIntegerField(default=25, help_text="Shown to the customer while active")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.reference_code


class FoodOrderItem(models.Model):
    order = models.ForeignKey(FoodOrder, on_delete=models.CASCADE, related_name="items")
    menu_item = models.ForeignKey(MenuItem, on_delete=models.PROTECT)
    quantity = models.PositiveSmallIntegerField()
    # Copied at purchase time so later menu price changes never alter old orders.
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)

    def __str__(self):
        return f"{self.quantity} x {self.menu_item.name}"


class BusinessFAQ(models.Model):
    question = models.CharField(max_length=255)
    answer = models.TextField()
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "FAQ"

    def __str__(self):
        return self.question


class HandoffRequest(TimeStampedModel):
    STATUS_CHOICES = [("pending", "Pending"), ("in_progress", "In progress"), ("resolved", "Resolved")]

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="handoffs")
    reason = models.CharField(max_length=300)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="pending")

    def __str__(self):
        return f"HANDOFF-{self.pk}"
