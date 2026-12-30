import logging

from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.groq_client import GroqUnavailable, history_to_contents, run_chat
from core.prompts import build_system_prompt
from core.utils import rate_limited
from restaurant.models import BusinessFAQ, ChatMessage, Conversation, FoodCategory, MenuItem
from restaurant.serializers import (
    BookingCreateSerializer, CategorySerializer, ChatRequestSerializer, FAQSerializer,
    HandoffSerializer, OrderCreateSerializer,
)
from restaurant.services import booking as booking_svc
from restaurant.services import fallback as fallback_svc
from restaurant.services import handoff as handoff_svc
from restaurant.services import info as info_svc
from restaurant.services import menu as menu_svc
from restaurant.services import smart as smart_svc
from restaurant.services import ordering as order_svc
from restaurant.tools import DEFAULT_QUICK, build_toolset

logger = logging.getLogger(__name__)

HANDOFF_REPLY = "Thanks! Our team has your request and will reply right here shortly."
ERROR_REPLY = (
    "I'm having trouble reaching the kitchen assistant right now. "
    "I can connect you to our team, or you can call us directly."
)


def _message_payload(m):
    meta = m.metadata or {}
    return {
        "id": m.id,
        "sender": m.sender,
        "message": m.message,
        "cards": meta.get("cards", []),
        "quick_replies": meta.get("quick_replies", []),
        "created_at": m.created_at.isoformat(),
    }


class ChatView(APIView):
    """POST /chat/  {session_id, message} -> {reply, cards, quick_replies}"""

    def post(self, request):
        ser = ChatRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        session_id, text = ser.validated_data["session_id"], ser.validated_data["message"]

        if rate_limited(f"chat:{session_id}"):
            return Response({"detail": "You're sending messages too quickly. Please wait a moment."},
                            status=status.HTTP_429_TOO_MANY_REQUESTS)

        conversation, _ = Conversation.objects.get_or_create(session_id=session_id)
        if conversation.status == "closed":
            conversation.status = "bot"
            conversation.save(update_fields=["status"])

        recent = list(conversation.messages.order_by("-id")[: settings.CHAT_HISTORY_LIMIT])[::-1]
        history = history_to_contents((m.sender, m.message) for m in recent)
        ChatMessage.objects.create(conversation=conversation, sender="user", message=text)

        if conversation.status == "handoff":
            bot = ChatMessage.objects.create(conversation=conversation, sender="bot", message=HANDOFF_REPLY)
            return Response({"reply": bot.message, "cards": [], "quick_replies": [], "status": "handoff"})

        ctx = {}
        smart = None
        try:
            smart = smart_svc.answer(conversation, text)
        except Exception:  # noqa: BLE001
            logger.exception("Built-in concierge failed; trying Groq")
        if smart:
            reply, cards, quick, ctx = smart["reply"], smart["cards"], smart["quick"], smart["ctx"]
        else:
            try:
                restaurant = info_svc.get_restaurant()
                today = timezone.localdate()
                system_prompt = build_system_prompt(
                    "restaurant", name=restaurant.name, address=restaurant.address or "Anna Nagar, Chennai",
                    today=today.isoformat(), weekday=today.strftime("%A"))
                decls, impls = build_toolset(conversation)
                result = run_chat(system_prompt, history, text, decls, impls)
                reply, cards = result.reply, result.cards
                quick = result.quick_replies or DEFAULT_QUICK
                if result.fallback:
                    quick = ["Connect me to staff"] + DEFAULT_QUICK[:3]
            except (GroqUnavailable, LookupError) as exc:
                # Groq is down / not configured: answer from the database with simple rules instead of failing.
                logger.warning("Groq unavailable, using built-in answers: %s", exc)
                try:
                    reply, cards, quick = fallback_svc.answer(conversation, text)
                except Exception:  # noqa: BLE001
                    logger.exception("Built-in fallback failed")
                    reply, cards, quick = ERROR_REPLY, [], []

        conversation.refresh_from_db()
        ChatMessage.objects.create(
            conversation=conversation, sender="bot", message=reply,
            metadata={"cards": cards, "quick_replies": quick, "ctx": ctx},
        )
        return Response({"reply": reply, "cards": cards, "quick_replies": quick, "status": conversation.status})


class ChatHistoryView(APIView):
    def get(self, request):
        sid = request.query_params.get("session_id", "")
        try:
            conversation = Conversation.objects.get(session_id=sid)
        except (Conversation.DoesNotExist, ValueError, ValidationError):  # missing/invalid UUID -> empty history
            return Response({"status": "bot", "messages": []})
        messages = [_message_payload(m) for m in conversation.messages.all()]
        return Response({"status": conversation.status, "messages": messages})


class InfoView(APIView):
    def get(self, request):
        try:
            return Response(info_svc.info_payload(info_svc.get_restaurant()))
        except LookupError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)


class CategoryListView(APIView):
    def get(self, request):
        return Response(CategorySerializer(FoodCategory.objects.all(), many=True).data)


def _bool_param(value):
    if value is None or value == "":
        return None
    return str(value).lower() in ("1", "true", "yes")


class MenuListView(APIView):
    """GET /menu/?category=&veg=true|false&max_price=&q="""

    def get(self, request):
        p = request.query_params
        veg = _bool_param(p.get("veg"))
        max_price = p.get("max_price") or None
        try:
            float(max_price) if max_price else None
        except ValueError:
            return Response({"detail": "max_price must be a number."}, status=400)
        items = menu_svc.search_menu(
            query=p.get("q", ""), veg_only=veg is True, non_veg_only=veg is False,
            category=p.get("category", "") if p.get("category") != "all" else "", max_price=max_price,
        )
        return Response([menu_svc.item_to_dict(i) for i in items])


class MenuDetailView(APIView):
    def get(self, request, pk):
        item = get_object_or_404(MenuItem.objects.select_related("category").prefetch_related("ingredients"), pk=pk)
        return Response(menu_svc.item_to_dict(item, detail=True))


class RecommendationsView(APIView):
    def get(self, request):
        return Response([menu_svc.item_to_dict(i) for i in menu_svc.recommendations()])


class BookingCreateView(APIView):
    def post(self, request):
        ser = BookingCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        try:
            booking = booking_svc.create_booking(d["name"], d["phone"], d["date"], d["time"], d["guests"], d["special_request"])
        except booking_svc.BookingError as exc:
            return Response({"detail": str(exc)}, status=exc.status_code)
        return Response(booking_svc.booking_to_dict(booking), status=status.HTTP_201_CREATED)


class BookingDetailView(APIView):
    def get(self, request, reference_code):
        try:
            return Response(booking_svc.booking_to_dict(booking_svc.get_booking(reference_code)))
        except booking_svc.BookingError as exc:
            raise Http404(str(exc))


class BookingCancelView(APIView):
    def patch(self, request, reference_code):
        try:
            return Response(booking_svc.booking_to_dict(booking_svc.cancel_booking(reference_code)))
        except booking_svc.BookingError as exc:
            return Response({"detail": str(exc)}, status=400)


class OrderCreateView(APIView):
    def post(self, request):
        ser = OrderCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        try:
            order = order_svc.place_order(d["items"], d["order_type"], d["delivery_address"], d["name"], d["phone"])
        except order_svc.OrderError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(order_svc.order_to_dict(order), status=status.HTTP_201_CREATED)


class OrderDetailView(APIView):
    def get(self, request, reference_code):
        try:
            return Response(order_svc.order_to_dict(order_svc.get_order(reference_code)))
        except order_svc.OrderError as exc:
            return Response({"detail": str(exc)}, status=404)


class FAQListView(APIView):
    def get(self, request):
        return Response(FAQSerializer(BusinessFAQ.objects.filter(is_active=True), many=True).data)


class HandoffView(APIView):
    def post(self, request):
        ser = HandoffSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        conversation, _ = Conversation.objects.get_or_create(session_id=ser.validated_data["session_id"])
        handoff = handoff_svc.create_handoff(conversation, ser.validated_data["reason"])
        return Response({"reference": f"HANDOFF-{handoff.pk}", "status": handoff.status}, status=201)
