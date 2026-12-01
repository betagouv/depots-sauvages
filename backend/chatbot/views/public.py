import logging

from django.http import StreamingHttpResponse
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from backend.chatbot.adapters import get_ai_adapter
from backend.chatbot.context import build_safe_user_context
from backend.chatbot.permissions import is_chatbot_available_for_user
from backend.chatbot.serializers import (
    ChatbotChatRequestSerializer,
    ChatbotFeedbackRequestSerializer,
    ChatbotStatusResponseSerializer,
)
from backend.chatbot.services import (
    MAX_USER_MESSAGE_CHARS,
    apply_conversation_feedback,
    find_user_conversation,
    get_last_user_message_text,
    persist_sse_stream,
    resolve_or_create_conversation,
    sanitize_client_messages_for_storage,
)
from backend.chatbot.views.mixins import ChatbotAuthMixin
from backend.throttling.throttles import ChatbotDailyRateThrottle, ChatbotRateThrottle

logger = logging.getLogger(__name__)


class ChatbotStatusView(APIView):
    """
    Indicate to the frontend whether the chatbot is available for the current user.
    Does not expose the internal state of CHATBOT_STAFF_ONLY.
    """

    authentication_classes = [SessionAuthentication]
    permission_classes = [AllowAny]
    serializer_class = ChatbotStatusResponseSerializer

    def get(self, request):
        return Response(
            {"available": is_chatbot_available_for_user(request.user)},
            status=status.HTTP_200_OK,
        )


class ChatbotChatView(ChatbotAuthMixin, APIView):
    """
    Streaming conversation endpoint for the chatbot.
    Reserved for authenticated users (IsAuthenticated) with Server-Sent Events (SSE).
    Builds a strictly anonymized (Zero-PII) context and persists sanitized conversations.
    """

    serializer_class = ChatbotChatRequestSerializer
    throttle_classes = [ChatbotRateThrottle, ChatbotDailyRateThrottle]

    def post(self, request, *args, **kwargs):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        messages = data["messages"]

        # Guardrail: require a non-empty user message and reject oversized ones before LLM call
        last_user_text = get_last_user_message_text(messages).strip()
        if not last_user_text:
            return Response(
                {"detail": "Votre message ne peut pas être vide."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(last_user_text) > MAX_USER_MESSAGE_CHARS:
            return Response(
                {
                    "detail": (
                        f"Votre message est trop long "
                        f"(maximum {MAX_USER_MESSAGE_CHARS} caractères)."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        raw_client_context = data.get("context") or {}
        current_path = raw_client_context.get("currentPath") or ""
        form_context = raw_client_context.get("formContext")
        raw_conv_id = (
            raw_client_context.get("conversationId") or data.get("conversationId") or data.get("id")
        )

        # Resolve and persist initial client messages (Zero-PII scrubbed)
        conversation = None
        try:
            conversation = resolve_or_create_conversation(request.user, raw_conv_id, current_path)
            conversation.messages = sanitize_client_messages_for_storage(
                messages, conversation.messages or []
            )
            conversation.save(update_fields=["messages", "current_path", "updated_at"])
        except Exception as e:
            logger.warning("Could not initialize ChatbotConversation: %s", e)

        safe_context = build_safe_user_context(
            user=request.user, current_path=current_path, form_context=form_context
        )

        adapter = get_ai_adapter()

        try:
            raw_stream_gen = adapter.stream_chat(messages=messages, context=safe_context)
            response = StreamingHttpResponse(
                persist_sse_stream(raw_stream_gen, conversation),
                content_type="text/event-stream; charset=utf-8",
            )
            response["Cache-Control"] = "no-cache, no-transform"
            response["X-Accel-Buffering"] = "no"
            if conversation:
                response["X-Conversation-Id"] = str(conversation.id)
            self.track_activity(
                "chatbot_message_envoye",
                object_id=str(conversation.id) if conversation else None,
                current_path=current_path,
            )
            return response
        except Exception as e:
            logger.exception("Error executing chatbot stream: %s", e)
            return Response(
                {"error": "An error occurred while communicating with the chatbot."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class ChatbotFeedbackView(ChatbotAuthMixin, APIView):
    """
    Allow an authenticated user to submit feedback (up / down)
    on an assistant message in their active conversation.
    """

    serializer_class = ChatbotFeedbackRequestSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        conv = find_user_conversation(request.user, data.get("conversationId"))
        if not conv:
            return Response(
                {"error": "Conversation introuvable."},
                status=status.HTTP_404_NOT_FOUND,
            )

        updated_conv = apply_conversation_feedback(
            conv,
            feedback_val=data.get("feedback", ""),
            message_id=data.get("messageId"),
            message_index=data.get("messageIndex"),
        )
        if updated_conv is None:
            return Response(
                {"error": "Message introuvable."},
                status=status.HTTP_404_NOT_FOUND,
            )

        self.track_activity(
            "chatbot_feedback_envoye",
            object_id=str(updated_conv.id),
            feedback=updated_conv.feedback,
        )

        return Response(
            {
                "success": True,
                "conversationId": str(updated_conv.id),
                "feedback": updated_conv.feedback,
            },
            status=status.HTTP_200_OK,
        )
