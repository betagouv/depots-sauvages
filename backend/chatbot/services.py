import json
import logging
import time
import uuid

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import status

from backend.chatbot.context import scrub_pii
from backend.chatbot.models import MAX_LLM_TIMEOUT, ChatbotConversation
from backend.chatbot.security import is_safe_external_url

MAX_USER_MESSAGE_CHARS = 2000

PROVIDER_DEFAULTS = {
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "deepseek/deepseek-v4-flash-latest",
    },
    "openrouter-api": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "deepseek/deepseek-v4-flash-latest",
    },
    "mistral": {
        "base_url": "https://api.mistral.ai/v1",
        "model": "mistral-large-latest",
    },
    "albert": {
        "base_url": "https://albert.api.etalab.gouv.fr/v1",
        "model": "mistral-small-3-2-24b-instruct-2506",
    },
    "albert-api": {
        "base_url": "https://albert.api.etalab.gouv.fr/v1",
        "model": "mistral-small-3-2-24b-instruct-2506",
    },
}

logger = logging.getLogger(__name__)


def parse_uuid(raw_id):
    """Safely parse a string into a UUID object, returning None on invalid input."""
    if not raw_id:
        return None
    try:
        return uuid.UUID(str(raw_id))
    except (ValueError, TypeError):
        return None


def extract_raw_message_text(msg) -> str:
    """Extract plain text from a message dict supporting string content or AI SDK parts lists."""
    if not isinstance(msg, dict):
        return ""
    content = msg.get("content", "")
    if isinstance(content, str) and content:
        return content
    if isinstance(parts := msg.get("parts"), list):
        return "".join(
            str(p.get("text", "")) for p in parts if isinstance(p, dict) and p.get("type") == "text"
        )
    if isinstance(content, list):
        return "".join(
            str(p.get("text", ""))
            for p in content
            if isinstance(p, dict) and p.get("type") == "text"
        )
    return str(content or "")


def get_last_user_message_text(messages) -> str:
    """Return the extracted text of the most recent user message in the list."""
    if not isinstance(messages, list):
        return ""
    for msg in reversed(messages):
        if isinstance(msg, dict) and msg.get("role") == "user":
            return extract_raw_message_text(msg)
    return ""


def _scrub_tool_value(value):
    if isinstance(value, str):
        return scrub_pii(value)
    if isinstance(value, list):
        return [_scrub_tool_value(item) for item in value]
    if isinstance(value, dict):
        return {k: _scrub_tool_value(v) for k, v in value.items()}
    return value


def sanitize_client_messages_for_storage(raw_messages, existing_messages) -> list:
    """
    Transform and sanitize client-submitted messages by applying scrub_pii
    to all persisted messages while preserving existing timestamps and feedback.
    """
    existing_by_index = {idx: m for idx, m in enumerate(existing_messages) if isinstance(m, dict)}
    now_iso = timezone.now().isoformat()
    sanitized = []

    for idx, msg in enumerate(raw_messages):
        if not isinstance(msg, dict):
            continue
        role = msg.get("role", "user")
        if role not in ("user", "assistant"):
            continue

        raw_text = extract_raw_message_text(msg).strip()
        clean_text = scrub_pii(raw_text)

        prev = existing_by_index.get(idx, {})
        tool_calls = list(prev.get("tool_calls") or [])
        if not tool_calls and isinstance(msg.get("parts"), list):
            for part in msg.get("parts", []):
                if not isinstance(part, dict):
                    continue
                part_type = part.get("type") or ""
                if not isinstance(part_type, str) or not part_type.startswith("tool-"):
                    continue
                tool_name = part.get("toolName") or part.get("name") or ""
                if not tool_name and part_type not in ("tool-input-available", "tool-call"):
                    tool_name = part_type[len("tool-") :]
                if not tool_name:
                    continue
                tool_calls.append(
                    {
                        "toolCallId": part.get("toolCallId") or part.get("id") or "",
                        "toolName": tool_name,
                        "input": _scrub_tool_value(part.get("input") or part.get("args") or {}),
                    }
                )

        if not clean_text and not tool_calls:
            continue

        entry = {
            "id": msg.get("id") or prev.get("id") or f"msg_{idx}",
            "role": role,
            "content": clean_text,
            "timestamp": prev.get("timestamp") or now_iso,
        }
        if tool_calls:
            entry["tool_calls"] = tool_calls
        if prev.get("feedback"):
            entry["feedback"] = prev["feedback"]

        sanitized.append(entry)

    return sanitized


def resolve_or_create_conversation(user, raw_conv_id, current_path="") -> ChatbotConversation:
    """
    Fetch the user's conversation matching raw_conv_id, or create a new one.
    Prevents IDOR by never returning a conversation owned by another user.
    """
    conv_uuid = parse_uuid(raw_conv_id)
    safe_path = (current_path or "")[:500]

    if conv_uuid:
        existing = ChatbotConversation.objects.filter(id=conv_uuid, user=user).first()
        if existing:
            if safe_path and not existing.current_path:
                existing.current_path = safe_path
            return existing
        if not ChatbotConversation.objects.filter(id=conv_uuid).exists():
            return ChatbotConversation.objects.create(
                id=conv_uuid,
                user=user,
                current_path=safe_path,
            )

    return ChatbotConversation.objects.create(
        user=user,
        current_path=safe_path,
    )


def find_user_conversation(user, raw_conv_id=None):
    """
    Return the requested conversation for the user.
    If an explicit ID is provided but invalid or not found for this user,
    return None (without falling back to the latest conversation).
    """
    if raw_conv_id is not None and str(raw_conv_id).strip() != "":
        conv_uuid = parse_uuid(raw_conv_id)
        if not conv_uuid:
            return None
        return ChatbotConversation.objects.filter(id=conv_uuid, user=user).first()

    return ChatbotConversation.objects.filter(user=user).order_by("-updated_at").first()


def _find_target_message(msgs, message_id=None, message_index=None):
    if message_id:
        for m in msgs:
            if isinstance(m, dict) and m.get("id") == message_id:
                return m
        return None

    if isinstance(message_index, int) and 0 <= message_index < len(msgs):
        if isinstance(msgs[message_index], dict):
            return msgs[message_index]
        return None

    for m in reversed(msgs):
        if isinstance(m, dict) and m.get("role") == "assistant":
            return m

    return None


def apply_conversation_feedback(conv, feedback_val: str, message_id=None, message_index=None):
    """
    Record or clear feedback ('up', 'down', or '') on a target assistant message
    and recompute the conversation-level aggregate feedback ('down' takes precedence over 'up').
    """
    msgs = list(conv.messages or [])
    target = _find_target_message(msgs, message_id=message_id, message_index=message_index)
    if target is None:
        return None

    if feedback_val:
        target["feedback"] = feedback_val
    else:
        target.pop("feedback", None)

    all_feedbacks = [m.get("feedback") for m in msgs if isinstance(m, dict) and m.get("feedback")]
    if "down" in all_feedbacks:
        conv.feedback = "down"
    elif "up" in all_feedbacks:
        conv.feedback = "up"
    else:
        conv.feedback = ""

    conv.messages = msgs
    conv.save(update_fields=["messages", "feedback", "updated_at"])
    return conv


def persist_sse_stream(raw_stream_gen, conversation):
    """
    Wrap an SSE generator to persist the assistant reply (Zero-PII scrubbed)
    and its tool calls at the end of the stream without blocking real-time delivery.
    """
    assistant_msg_id = f"txt_{uuid.uuid4().hex[:8]}"
    assistant_text_chunks = []
    assistant_tool_calls = []

    try:
        for chunk_str in raw_stream_gen:
            if isinstance(chunk_str, str) and chunk_str.startswith("data: "):
                try:
                    payload_obj = json.loads(chunk_str[6:].strip())
                    ev_type = payload_obj.get("type")
                    if ev_type == "start" and payload_obj.get("messageId"):
                        assistant_msg_id = payload_obj["messageId"]
                    elif ev_type == "text-start" and payload_obj.get("id"):
                        assistant_msg_id = payload_obj["id"]
                    elif ev_type == "text-delta":
                        assistant_text_chunks.append(payload_obj.get("delta", ""))
                    elif ev_type == "tool-input-available":
                        assistant_tool_calls.append(
                            {
                                "toolCallId": payload_obj.get("toolCallId", ""),
                                "toolName": payload_obj.get("toolName", ""),
                                "input": _scrub_tool_value(payload_obj.get("input", {})),
                            }
                        )
                except Exception:
                    pass
            yield chunk_str
    finally:
        if conversation and (assistant_text_chunks or assistant_tool_calls):
            try:
                full_reply = scrub_pii("".join(assistant_text_chunks).strip())
                assistant_entry = {
                    "id": assistant_msg_id,
                    "role": "assistant",
                    "content": full_reply,
                    "timestamp": timezone.now().isoformat(),
                }
                if assistant_tool_calls:
                    assistant_entry["tool_calls"] = assistant_tool_calls

                with transaction.atomic():
                    locked_conv = (
                        ChatbotConversation.objects.select_for_update()
                        .filter(pk=conversation.pk)
                        .first()
                    )
                    target_conv = locked_conv or conversation
                    updated_msgs = list(target_conv.messages or [])
                    updated_msgs.append(assistant_entry)
                    target_conv.messages = updated_msgs
                    if any(
                        tc.get("toolName") == "propose_constatation_draft"
                        for tc in assistant_tool_calls
                    ):
                        target_conv.has_draft_proposed = True
                    target_conv.save(update_fields=["messages", "has_draft_proposed", "updated_at"])
            except Exception as save_err:
                logger.warning("Failed to persist assistant reply: %s", save_err)


def test_llm_connection(config, data: dict) -> tuple[dict, int]:
    """
    Test connectivity and credentials for an LLM provider.
    Returns a (payload_dict, http_status_code) tuple.
    """
    provider = (data.get("provider") or config.provider or "mock").lower()

    if provider == "mock":
        return (
            {
                "success": True,
                "message": "Le fournisseur Mock est actif. Aucune connexion externe requise.",
                "provider": "mock",
                "latency_ms": 1,
            },
            status.HTTP_200_OK,
        )

    defaults = PROVIDER_DEFAULTS.get(provider, {})
    raw_base_url = (data.get("base_url") or config.base_url or "").strip()
    can_use_stored_key = (
        provider == (config.provider or "").lower()
        and raw_base_url == (config.base_url or "").strip()
    )
    api_key = data.get("api_key") or (config.api_key if can_use_stored_key else "") or ""
    if not api_key:
        return (
            {
                "success": False,
                "error": "Aucune clé d'API fournie ou configurée pour tester la connexion.",
            },
            status.HTTP_400_BAD_REQUEST,
        )

    base_url = raw_base_url or defaults.get("base_url", "")
    if not base_url:
        return (
            {
                "success": False,
                "error": "URL de base (base_url) requise pour ce fournisseur.",
            },
            status.HTTP_400_BAD_REQUEST,
        )

    allow_private_network = bool(getattr(settings, "DEBUG", False))
    if not is_safe_external_url(base_url, allow_private=allow_private_network):
        return (
            {
                "success": False,
                "error": (
                    "URL de base invalide ou non autorisée (les adresses locales et privées "
                    "sont interdites pour des raisons de sécurité)."
                ),
            },
            status.HTTP_400_BAD_REQUEST,
        )

    model = data.get("model") or config.model or defaults.get("model", "gpt-3.5-turbo")
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    test_payload = {
        "model": model,
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 5,
    }

    raw_timeout = data.get("timeout") or config.timeout or 15
    timeout = min(max(int(raw_timeout), 1), min(20, MAX_LLM_TIMEOUT))
    start_time = time.time()

    logger.debug(
        "Testing LLM connection provider=%s model=%s url=%s timeout=%ss",
        provider,
        model,
        url,
        timeout,
    )

    resp = None
    try:
        resp = requests.post(
            url,
            headers=headers,
            json=test_payload,
            timeout=timeout,
            allow_redirects=False,
        )
        latency_ms = int((time.time() - start_time) * 1000)

        logger.debug(
            "LLM test connection response status=%s latency=%sms",
            getattr(resp, "status_code", None),
            latency_ms,
        )

        if resp.status_code == 200:
            sample_reply = ""
            try:
                sample_reply = resp.json()["choices"][0]["message"]["content"].strip()
            except Exception:
                pass
            return (
                {
                    "success": True,
                    "message": (
                        f"Connexion réussie avec succès au modèle '{model}' " f"({latency_ms} ms)."
                    ),
                    "provider": provider,
                    "model": model,
                    "latency_ms": latency_ms,
                    "sample_reply": sample_reply,
                },
                status.HTTP_200_OK,
            )

        return (
            {
                "success": False,
                "error": (
                    f"L'API a répondu avec le statut HTTP {resp.status_code} : "
                    f"{getattr(resp, 'text', '')[:300]}"
                ),
                "status_code": resp.status_code,
            },
            status.HTTP_400_BAD_REQUEST,
        )
    except requests.exceptions.Timeout:
        return (
            {
                "success": False,
                "error": f"Délai d'attente dépassé lors de la tentative de connexion à {url}.",
            },
            status.HTTP_504_GATEWAY_TIMEOUT,
        )
    except Exception:
        logger.exception("Error testing LLM API connection")
        return (
            {
                "success": False,
                "error": "Erreur interne lors du test de connexion à l'API.",
            },
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    finally:
        if resp is not None and hasattr(resp, "close"):
            resp.close()
