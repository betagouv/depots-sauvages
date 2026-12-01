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
    ChatbotTestConnectionSerializer,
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
        return self.partial_update(request, *args, **kwargs)

    def perform_update(self, serializer):
        config = serializer.save()
        logger.info(
            "Chatbot configuration updated by user %s (%s). Provider: %s, Model: %s",
            self.request.user.pk,
            self.request.user.username,
            config.provider,
            config.model,
        )
        self.track_activity(
            "chatbot_config_modifiee",
            provider=config.provider,
            model=config.model,
            timeout=config.timeout,
        )
        self.record_sentry(
            "chatbot_config_modifiee",
            provider=config.provider,
            model=config.model,
            timeout=config.timeout,
        )


class BackofficeChatbotTestConnectionView(ChatbotBackofficeMixin, APIView):
    """
    API endpoint to test LLM provider connectivity and credentials.
    Can test with either existing config or temporary parameters passed in the request body.
    """

    serializer_class = ChatbotTestConnectionSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        config = ChatbotConfig.get_solo()
        payload, http_status = test_llm_connection(config, serializer.validated_data)
        provider = serializer.validated_data.get("provider") or config.provider
        model = serializer.validated_data.get("model") or config.model
        success = http_status == status.HTTP_200_OK
        self.track_activity(
            "chatbot_connexion_testee", provider=provider, model=model, success=success
        )
        if not success:
            self.record_sentry(
                "chatbot_connexion_echouee",
                provider=provider,
                model=model,
                level="warning",
                status_code=http_status,
            )
        return Response(payload, status=http_status)


class BackofficeChatbotConversationListView(ChatbotBackofficeMixin, generics.ListAPIView):
    """
    Paginated and filterable list of chatbot conversations for backoffice monitoring.
    Restricted to staff members (IsAdminUser).
    """

    serializer_class = ChatbotConversationListSerializer

    def get_base_queryset(self):
        return ChatbotConversation.objects.select_related("user").all()

    def get_queryset(self):
        qs = self.get_base_queryset()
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
        stats = self.get_base_queryset().aggregate(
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
    Detailed view or deletion of a chatbot conversation in the backoffice.
    """

    queryset = ChatbotConversation.objects.select_related("user").all()
    serializer_class = ChatbotConversationDetailSerializer

    def perform_destroy(self, instance):
        conv_id = str(instance.id)
        instance.delete()
        self.track_activity("chatbot_conversation_supprimee", object_id=conv_id)
