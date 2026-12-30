"""Serializer bases shared by every chatbot project."""
from django.conf import settings
from rest_framework import serializers


class BaseChatRequestSerializer(serializers.Serializer):
    session_id = serializers.UUIDField()
    message = serializers.CharField(max_length=settings.CHAT_MAX_MESSAGE_LENGTH, trim_whitespace=True)


class BaseHandoffSerializer(serializers.Serializer):
    session_id = serializers.UUIDField()
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True, default="Customer requested staff")
