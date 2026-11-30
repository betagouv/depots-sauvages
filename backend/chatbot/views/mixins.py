from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAdminUser, IsAuthenticated

from backend.chatbot.permissions import CanAccessChatbot


class ChatbotAuthMixin:
    """
    Mixin commun pour les endpoints chatbot réservés aux utilisateurs connectés
    et autorisés (CHATBOT_ENABLED / CHATBOT_STAFF_ONLY).
    """

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated, CanAccessChatbot]


class ChatbotBackofficeMixin:
    """
    Mixin commun pour les endpoints backoffice du chatbot (staff uniquement).
    """

    permission_classes = [IsAdminUser]
