import csv

from django.contrib import admin
from django.http import HttpResponse

from restaurant import models


def export_csv(modeladmin, request, queryset):
    """Generic CSV export action."""
    meta = modeladmin.model._meta
    fields = [f.name for f in meta.fields]
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f"attachment; filename={meta.model_name}.csv"
    writer = csv.writer(response)
    writer.writerow(fields)
    for obj in queryset:
        writer.writerow([getattr(obj, f) for f in fields])
    return response


export_csv.short_description = "Export selected to CSV"


def status_action(field, value, label):
    def action(modeladmin, request, queryset):
        updated = queryset.update(**{field: value})
        modeladmin.message_user(request, f"{updated} record(s) marked {label}.")

    action.__name__ = f"mark_{value}"
    action.short_description = f"Mark as {label}"
    return action


@admin.register(models.Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "is_active")


@admin.register(models.FoodCategory)
class FoodCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_order")
    prepopulated_fields = {"slug": ("name",)}


class MenuIngredientInline(admin.TabularInline):
    model = models.MenuIngredient
    extra = 1


@admin.register(models.MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "is_veg", "spice_level", "is_available", "is_popular")
    list_filter = ("category", "is_veg", "is_available", "is_popular", "spice_level")
    list_editable = ("price", "is_available", "is_popular")
    search_fields = ("name", "description", "ingredients__ingredient")
    inlines = [MenuIngredientInline]
    actions = [
        export_csv,
        status_action("is_available", True, "available"),
        status_action("is_available", False, "sold out"),
    ]


@admin.register(models.Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "email", "created_at")
    search_fields = ("name", "phone", "email")


@admin.register(models.TableBooking)
class TableBookingAdmin(admin.ModelAdmin):
    list_display = ("reference_code", "customer", "booking_date", "booking_time", "guests", "status")
    list_filter = ("status", "booking_date")
    search_fields = ("reference_code", "customer__name", "customer__phone")
    date_hierarchy = "booking_date"
    actions = [
        export_csv,
        status_action("status", "confirmed", "confirmed"),
        status_action("status", "cancelled", "cancelled"),
    ]


class FoodOrderItemInline(admin.TabularInline):
    model = models.FoodOrderItem
    extra = 0
    readonly_fields = ("unit_price",)


@admin.register(models.FoodOrder)
class FoodOrderAdmin(admin.ModelAdmin):
    list_display = ("reference_code", "customer", "order_type", "total_amount", "order_status", "eta_minutes", "created_at")
    list_filter = ("order_status", "order_type")
    search_fields = ("reference_code", "customer__name", "customer__phone")
    inlines = [FoodOrderItemInline]
    actions = [
        export_csv,
        status_action("order_status", "preparing", "preparing"),
        status_action("order_status", "out_for_delivery", "out for delivery"),
        status_action("order_status", "delivered", "delivered"),
        status_action("order_status", "cancelled", "cancelled"),
    ]


class ChatMessageInline(admin.TabularInline):
    """Read-only transcript."""
    model = models.ChatMessage
    extra = 0
    can_delete = False
    fields = ("created_at", "sender", "message")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(models.Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("session_id", "customer", "status", "created_at")
    list_filter = ("status",)
    readonly_fields = ("session_id", "customer", "draft_order", "created_at")
    inlines = [ChatMessageInline]
    actions = [
        status_action("status", "bot", "back to bot"),
        status_action("status", "closed", "closed"),
    ]


@admin.register(models.ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    """Staff replies: add a message here with sender = Staff (shown live in the customer's chat)."""
    list_display = ("conversation", "sender", "short", "created_at")
    list_filter = ("sender",)
    search_fields = ("message",)

    def short(self, obj):
        return obj.message[:60]


@admin.register(models.HandoffRequest)
class HandoffRequestAdmin(admin.ModelAdmin):
    list_display = ("__str__", "reason", "status", "conversation", "created_at")
    list_filter = ("status",)
    actions = [
        status_action("status", "in_progress", "in progress"),
        status_action("status", "resolved", "resolved"),
    ]


@admin.register(models.BusinessFAQ)
class BusinessFAQAdmin(admin.ModelAdmin):
    list_display = ("question", "is_active")
