from django.conf import settings
from rest_framework.permissions import BasePermission


def is_chatbot_available_for_user(user) -> bool:
    """
    Check whether the chatbot is accessible to the given user based on
    CHATBOT_ENABLED and CHATBOT_STAFF_ONLY settings.
    """
    if not getattr(settings, "CHATBOT_ENABLED", False):
        return False
    if getattr(settings, "CHATBOT_STAFF_ONLY", False):
        return bool(user and user.is_authenticated and user.is_staff)
    return True


class CanAccessChatbot(BasePermission):
    """
    DRF permission checking that the chatbot is enabled (CHATBOT_ENABLED) and,
    when CHATBOT_STAFF_ONLY is active, restricted to staff users.
    """

    message = "Le chatbot n'est pas disponible."

    def has_permission(self, request, view):
        return is_chatbot_available_for_user(request.user)
