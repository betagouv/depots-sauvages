import logging
from django.db.models import Count, Q, TextField
from django.db.models.functions import Cast
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from backend.chatbot.models import ChatbotConfig, ChatbotConversation
from backend.chatbot.serializers import (
    ChatbotConfigSerializer,
    ChatbotConversationDetailSerializer,
    ChatbotConversationListSerializer,
)
from backend.chatbot.services import test_llm_connection
from backend.chatbot.views.mixins import ChatbotBackofficeMixin

logger = logging.getLogger(__name__)


class BackofficeChatbotConfigView(ChatbotBackofficeMixin, generics.RetrieveUpdateAPIView):
    """
    API endpoint for viewing and updating the Chatbot configuration in the backoffice.
    Restricted to staff users (IsAdminUser).
    """

    serializer_class = ChatbotConfigSerializer

    def get_object(self):
        return ChatbotConfig.get_solo()

    def put(self, request, *args, **kwargs):
        config = self.get_object()
        data = request.data.copy() if hasattr(request.data, "copy") else dict(request.data)
        # If api_key is not passed or empty when updating, keep existing key unless cleared
        if "api_key" in data and (data["api_key"] is None or data["api_key"] == ""):
            if data.get("clear_api_key"):
                data["api_key"] = ""
            else:
                data.pop("api_key", None)

        serializer = self.get_serializer(config, data=data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        logger.info(
            "Chatbot configuration updated by user %s (%s). Provider: %s, Model: %s",
            request.user.pk,
            request.user.username,
            config.provider,
            config.model,
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class BackofficeChatbotTestConnectionView(ChatbotBackofficeMixin, APIView):
    """
    API endpoint to test LLM provider connectivity and credentials.
    Can test with either existing config or temporary parameters passed in the request body.
    """

    def post(self, request):
        config = ChatbotConfig.get_solo()
        payload, http_status = test_llm_connection(config, request.data or {})
        return Response(payload, status=http_status)


class BackofficeChatbotConversationListView(ChatbotBackofficeMixin, generics.ListAPIView):
    """
    Liste paginée et filtrable des conversations du chatbot pour le suivi backoffice.
    Accessible aux membres de l'équipe (IsAdminUser).
    """

    serializer_class = ChatbotConversationListSerializer

    def _get_base_queryset(self):
        return ChatbotConversation.objects.select_related("user").all()

    def get_queryset(self):
        qs = self._get_base_queryset()
        params = self.request.query_params

        search = (params.get("search") or "").strip()
        if search:
            qs = qs.annotate(messages_text=Cast("messages", output_field=TextField())).filter(
                Q(user__email__icontains=search)
                | Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
                | Q(current_path__icontains=search)
                | Q(messages_text__icontains=search)
            )

        has_draft = (params.get("has_draft") or "").strip().lower()
        if has_draft == "true":
            qs = qs.filter(has_draft_proposed=True)
        elif has_draft == "false":
            qs = qs.filter(has_draft_proposed=False)

        feedback_filter = (params.get("feedback") or "").strip().lower()
        if feedback_filter in ("up", "down"):
            qs = qs.filter(feedback=feedback_filter)
        elif feedback_filter == "none":
            qs = qs.filter(feedback="")

        return qs

    def list(self, request, *args, **kwargs):
        # Single aggregate query for global summary KPIs
        stats = self._get_base_queryset().aggregate(
            total_conversations=Count("id"),
            drafts_count=Count("id", filter=Q(has_draft_proposed=True)),
            positive_count=Count("id", filter=Q(feedback="up")),
            negative_count=Count("id", filter=Q(feedback="down")),
        )

        qs = self.get_queryset()
        filtered_count = qs.count()

        try:
            page = max(1, int(request.query_params.get("page", 1)))
        except (ValueError, TypeError):
            page = 1

        try:
            page_size = min(100, max(1, int(request.query_params.get("page_size", 20))))
        except (ValueError, TypeError):
            page_size = 20

        offset = (page - 1) * page_size
        serializer = self.get_serializer(qs[offset : offset + page_size], many=True)
        return Response(
            {
                "count": filtered_count,
                "page": page,
                "page_size": page_size,
                "stats": stats,
                "results": serializer.data,
            },
            status=status.HTTP_200_OK,
        )


class BackofficeChatbotConversationDetailView(
    ChatbotBackofficeMixin, generics.RetrieveDestroyAPIView
):
    """
    Consultation détaillée ou suppression d'une conversation du chatbot dans le backoffice.
    """

    queryset = ChatbotConversation.objects.select_related("user").all()
    serializer_class = ChatbotConversationDetailSerializer
