from django.conf import settings
from rest_framework import serializers

from backend.chatbot.models import (
    MAX_LLM_TIMEOUT,
    MIN_LLM_TIMEOUT,
    ChatbotConfig,
    ChatbotConversation,
    get_default_system_prompt,
)
from backend.chatbot.security import is_safe_external_url
from backend.teams.models import get_user_display_name


class ChatbotStatusResponseSerializer(serializers.Serializer):
    available = serializers.BooleanField()


class ChatbotChatContextSerializer(serializers.Serializer):
    conversationId = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default="", max_length=128
    )
    currentPath = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default="", max_length=255
    )
    formContext = serializers.DictField(required=False, allow_null=True, default=None)

    def validate_currentPath(self, value):
        if not value:
            return ""
        cleaned = value.strip().splitlines()[0].split("?")[0].strip()
        if not cleaned.startswith("/") or cleaned.startswith("//"):
            return ""
        return cleaned[:255]


class ChatbotChatRequestSerializer(serializers.Serializer):
    messages = serializers.ListField(
        child=serializers.DictField(),
        allow_empty=False,
        max_length=50,
    )
    conversationId = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default="", max_length=128
    )
    id = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default="", max_length=128
    )
    context = ChatbotChatContextSerializer(required=False, allow_null=True, default=None)


class ChatbotFeedbackRequestSerializer(serializers.Serializer):
    conversationId = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )
    messageId = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=None
    )
    messageIndex = serializers.IntegerField(
        required=False, allow_null=True, min_value=0, default=None
    )
    feedback = serializers.ChoiceField(
        choices=["up", "down", ""],
        required=False,
        allow_blank=True,
        default="",
    )


class ChatbotTestConnectionSerializer(serializers.Serializer):
    provider = serializers.CharField(required=False, allow_blank=True, allow_null=True, default="")
    model = serializers.CharField(required=False, allow_blank=True, allow_null=True, default="")
    api_key = serializers.CharField(required=False, allow_blank=True, allow_null=True, default="")
    base_url = serializers.CharField(required=False, allow_blank=True, allow_null=True, default="")
    timeout = serializers.IntegerField(
        required=False, allow_null=True, min_value=1, max_value=60, default=None
    )


class ChatbotConfigSerializer(serializers.ModelSerializer):
    # Computed boolean indicating whether an API key is configured without exposing it
    has_api_key = serializers.SerializerMethodField()
    api_key_masked = serializers.SerializerMethodField()
    default_system_prompt = serializers.SerializerMethodField()
    clear_api_key = serializers.BooleanField(write_only=True, required=False, default=False)
    timeout = serializers.IntegerField(
        required=False,
        min_value=MIN_LLM_TIMEOUT,
        max_value=MAX_LLM_TIMEOUT,
        error_messages={
            "min_value": f"Le timeout doit être d'au moins {MIN_LLM_TIMEOUT} secondes.",
            "max_value": (
                f"Le timeout ne peut pas dépasser {MAX_LLM_TIMEOUT} secondes "
                "(pour rester sous le timeout Gunicorn)."
            ),
        },
    )

    class Meta:
        model = ChatbotConfig
        fields = [
            "id",
            "provider",
            "model",
            "api_key",
            "clear_api_key",
            "base_url",
            "timeout",
            "system_prompt",
            "has_api_key",
            "api_key_masked",
            "default_system_prompt",
        ]
        extra_kwargs = {
            "api_key": {
                "write_only": True,
                "required": False,
                "allow_blank": True,
                "allow_null": True,
            },
        }

    def get_has_api_key(self, obj) -> bool:
        return bool(obj.api_key and obj.api_key.strip())

    def get_api_key_masked(self, obj) -> str:
        key = (obj.api_key or "").strip()
        if not key:
            return ""
        if len(key) <= 8:
            return "••••••••"
        return f"{key[:4]}••••••••{key[-4:]}"

    def get_default_system_prompt(self, obj) -> str:
        return get_default_system_prompt()

    def validate_base_url(self, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            return ""
        allow_private_network = bool(getattr(settings, "DEBUG", False))
        if not is_safe_external_url(cleaned, allow_private=allow_private_network):
            raise serializers.ValidationError(
                "URL de base invalide ou non autorisée (les adresses locales et privées "
                "sont interdites pour des raisons de sécurité)."
            )
        return cleaned

    def update(self, instance, validated_data):
        clear_api_key = validated_data.pop("clear_api_key", False)
        raw_api_key = validated_data.pop("api_key", None)
        if clear_api_key:
            validated_data["api_key"] = ""
        elif isinstance(raw_api_key, str) and raw_api_key.strip():
            validated_data["api_key"] = raw_api_key.strip()
        return super().update(instance, validated_data)


class ChatbotConversationListSerializer(serializers.ModelSerializer):
    user_email = serializers.SerializerMethodField()
    user_name = serializers.SerializerMethodField()
    messages_count = serializers.SerializerMethodField()
    first_user_message = serializers.SerializerMethodField()
    last_user_message = serializers.SerializerMethodField()
    has_annotation = serializers.ReadOnlyField()

    class Meta:
        model = ChatbotConversation
        fields = [
            "id",
            "user_email",
            "user_name",
            "current_path",
            "messages_count",
            "first_user_message",
            "last_user_message",
            "has_draft_proposed",
            "feedback",
            "has_annotation",
            "annotation_reviewed",
            "created",
            "modified",
        ]

    def get_user_email(self, obj) -> str:
        if obj.user and getattr(obj.user, "email", None):
            return obj.user.email
        return "Utilisateur supprimé"

    def get_user_name(self, obj) -> str:
        return get_user_display_name(obj.user, fallback="")

    def get_messages_count(self, obj) -> int:
        if isinstance(obj.messages, list):
            return len(obj.messages)
        return 0

    def get_first_user_message(self, obj) -> str:
        if not isinstance(obj.messages, list):
            return ""
        for msg in obj.messages:
            if isinstance(msg, dict) and msg.get("role") == "user" and msg.get("content"):
                return str(msg.get("content"))[:200]
        return ""

    def get_last_user_message(self, obj) -> str:
        if not isinstance(obj.messages, list):
            return ""
        for msg in reversed(obj.messages):
            if isinstance(msg, dict) and msg.get("role") == "user" and msg.get("content"):
                return str(msg.get("content"))[:200]
        return ""


class ChatbotConversationDetailSerializer(ChatbotConversationListSerializer):
    class Meta(ChatbotConversationListSerializer.Meta):
        fields = ChatbotConversationListSerializer.Meta.fields + ["messages", "admin_annotation"]


class ChatbotConversationAnnotationSerializer(serializers.ModelSerializer):
    admin_annotation = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=5000,
    )
    annotation_reviewed = serializers.BooleanField(required=False)

    class Meta:
        model = ChatbotConversation
        fields = ["admin_annotation", "annotation_reviewed"]
