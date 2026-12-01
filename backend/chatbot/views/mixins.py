from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAdminUser, IsAuthenticated

from backend.chatbot.permissions import CanAccessChatbot


class ChatbotAuthMixin:
    """
    Shared mixin for chatbot endpoints reserved for authenticated and authorized users
    (CHATBOT_ENABLED / CHATBOT_STAFF_ONLY).
    """

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated, CanAccessChatbot]


class ChatbotBackofficeMixin:
    """
    Shared mixin for chatbot backoffice endpoints (staff only).
    """

    permission_classes = [IsAdminUser]
