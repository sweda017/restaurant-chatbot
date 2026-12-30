from rest_framework import serializers

from core.serializers import BaseChatRequestSerializer, BaseHandoffSerializer
from restaurant.models import BusinessFAQ, FoodCategory


class ChatRequestSerializer(BaseChatRequestSerializer):
    pass


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodCategory
        fields = ["id", "name", "slug", "description", "display_order"]


class FAQSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessFAQ
        fields = ["id", "question", "answer"]


class BookingCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    phone = serializers.CharField(max_length=30)
    date = serializers.CharField(max_length=20)
    time = serializers.CharField(max_length=20)
    guests = serializers.IntegerField(min_value=1)
    special_request = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


class OrderItemInputSerializer(serializers.Serializer):
    menu_item_id = serializers.IntegerField(required=False)
    name = serializers.CharField(required=False)
    quantity = serializers.IntegerField(min_value=1, max_value=20, default=1)

    def validate(self, attrs):
        if "menu_item_id" not in attrs and "name" not in attrs:
            raise serializers.ValidationError("Provide menu_item_id or name.")
        return attrs


class OrderCreateSerializer(serializers.Serializer):
    items = OrderItemInputSerializer(many=True, allow_empty=False)
    order_type = serializers.ChoiceField(choices=["delivery", "pickup"], default="delivery")
    delivery_address = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    name = serializers.CharField(max_length=120)
    phone = serializers.CharField(max_length=30)


class HandoffSerializer(BaseHandoffSerializer):
    pass
