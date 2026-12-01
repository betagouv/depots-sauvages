from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAdminUser, IsAuthenticated

from backend.chatbot.monitoring import record_chatbot_sentry_event, track_chatbot_activity
from backend.chatbot.permissions import CanAccessChatbot


class ChatbotTrackingMixin:
    """
    Shared tracking mixin for chatbot views (ActivityLog + optional Sentry event).
    Mirrors the `track_activity()` convention from `TrackActivityMixin`.
    """

    tracking_target = "chatbot"

    def track_activity(self, action, object_id=None, target=None, **data):
        session_key = getattr(self.request.session, "session_key", None)
        track_chatbot_activity(
            action=action,
            user=self.request.user,
            session_id=session_key,
            target=target or self.tracking_target,
            object_id=object_id,
            data=data or None,
        )

    def record_sentry(self, event_type, provider="", model="", level="info", **extra):
        record_chatbot_sentry_event(
            event_type=event_type,
            provider=provider,
            model=model,
            level=level,
            extra=extra or None,
        )


class ChatbotAuthMixin(ChatbotTrackingMixin):
    """
    Shared mixin for chatbot endpoints reserved for authenticated and authorized users
    (CHATBOT_ENABLED / CHATBOT_STAFF_ONLY).
    """

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated, CanAccessChatbot]
    tracking_target = "chatbot"


class ChatbotBackofficeMixin(ChatbotTrackingMixin):
    """
    Shared mixin for chatbot backoffice endpoints (staff only).
    """

    permission_classes = [IsAdminUser]
    tracking_target = "admin"
