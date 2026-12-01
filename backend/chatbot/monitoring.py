import logging

from backend.activity_logs.tracking import IdempotentTrackingHandler
from backend.stats.anonymizer import anonymize_user_hash
from backend.teams.models import get_user_team_id

logger = logging.getLogger(__name__)


def track_chatbot_activity(
    action,
    user,
    session_id=None,
    target="chatbot",
    object_id=None,
    data=None,
):
    try:
        log_data = {
            "est_staff": bool(getattr(user, "is_staff", False)),
            **(data or {}),
        }
        team_id = get_user_team_id(user)
        if team_id is not None:
            log_data["team_id"] = team_id

        action_details = {
            "action": action,
            "actor": anonymize_user_hash(user.id),
            "target": target,
            "session_id": str(session_id) if session_id else None,
            "data": log_data,
        }
        if object_id is not None:
            action_details["object"] = str(object_id)

        IdempotentTrackingHandler().track_action(
            action_details,
            model_alias="activity_log",
        )
    except Exception as exc:
        logger.debug("Failed to record chatbot activity log (%s): %s", action, exc)


def record_chatbot_sentry_event(
    event_type,
    provider="",
    model="",
    level="info",
    extra=None,
):
    try:
        import sentry_sdk

        with sentry_sdk.isolation_scope() as scope:
            scope.set_tag("chatbot.event", event_type)
            if provider:
                scope.set_tag("chatbot.provider", provider)
            if model:
                scope.set_tag("chatbot.model", model)

            scope.add_breadcrumb(
                category="chatbot",
                message=f"Chatbot {event_type}: provider={provider or 'N/A'}, model={model or 'N/A'}",
                level=level,
            )

            sentry_data = {
                "provider": provider,
                "model": model,
                **(extra or {}),
            }
            for key, value in sentry_data.items():
                if value is not None and value != "":
                    scope.set_extra(key, value)

            status_code = (extra or {}).get("status_code")
            fingerprint = ["chatbot", event_type, str(provider or "N/A")]
            if status_code is not None:
                fingerprint.append(str(status_code))
            scope.fingerprint = fingerprint

            sentry_sdk.capture_message(
                f"Chatbot event: {event_type} (provider={provider or 'N/A'})",
                level=level,
            )
    except Exception as exc:
        logger.debug("Failed to record chatbot Sentry event (%s): %s", event_type, exc)
