import logging

from django.conf import settings
from django.core.mail import send_mail

from restaurant.models import HandoffRequest

logger = logging.getLogger(__name__)


def create_handoff(conversation, reason):
    reason = (reason or "Customer asked for staff").strip()[:300]
    handoff = HandoffRequest.objects.create(conversation=conversation, reason=reason)
    conversation.status = "handoff"
    conversation.save(update_fields=["status"])
    logger.warning("STAFF HANDOFF HANDOFF-%s session=%s reason=%s", handoff.pk, conversation.session_id, reason)
    if settings.STAFF_NOTIFY_EMAIL:
        try:
            send_mail(
                f"Chat handoff HANDOFF-{handoff.pk}",
                f"A customer needs help.\nReason: {reason}\nOpen the conversation in the admin to reply.",
                None,
                [settings.STAFF_NOTIFY_EMAIL],
                fail_silently=True,
            )
        except Exception:  # noqa: BLE001
            logger.exception("Could not send handoff email")
    return handoff


def handoff_card(handoff):
    return {"type": "handoff", "reference": f"HANDOFF-{handoff.pk}", "reason": handoff.reason}
