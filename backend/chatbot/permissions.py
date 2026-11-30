from django.conf import settings
from rest_framework.permissions import BasePermission


def is_chatbot_available_for_user(user) -> bool:
    """
    Vérifie si le chatbot est accessible pour l'utilisateur donné selon les settings
    CHATBOT_ENABLED et CHATBOT_STAFF_ONLY.
    """
    if not getattr(settings, "CHATBOT_ENABLED", False):
        return False
    if getattr(settings, "CHATBOT_STAFF_ONLY", False):
        return bool(user and user.is_authenticated and user.is_staff)
    return True


class CanAccessChatbot(BasePermission):
    """
    Permission DRF vérifiant que le chatbot est activé (CHATBOT_ENABLED) et,
    si CHATBOT_STAFF_ONLY est actif, réservé aux utilisateurs staff.
    """

    message = "Le chatbot n'est pas disponible."

    def has_permission(self, request, view):
        return is_chatbot_available_for_user(request.user)
