import logging
import re
from datetime import datetime

import requests
from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from backend.laposte.constants import (
    ERROR_INVALID_FORMAT,
    ERROR_NOT_FOUND,
    ERROR_UNAVAILABLE,
)
from backend.procedures.constants import FINAL_DECISIONS

logger = logging.getLogger(__name__)

LAPOSTE_API_URL = "https://api.laposte.fr/suivi/v2/idships/{tracking_number}"
LAPOSTE_DEFAULT_TIMEOUT = 5
LAPOSTE_REPAIR_REGEX = re.compile(r"([0-9][A-Z0-9]{14})$")
LAPOSTE_VALID_REGEX = re.compile(r"^[A-Z0-9]{11,15}$")


def parse_datetime_value(value):
    if not value or not isinstance(value, str):
        return None
    dt = parse_datetime(value.strip())
    if dt is None:
        parsed_date = parse_date(value.strip())
        if parsed_date is None:
            return None
        dt = datetime(parsed_date.year, parsed_date.month, parsed_date.day)
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_current_timezone())
    return dt


def parse_date_value(value):
    if not value or not isinstance(value, str):
        return None
    dt = parse_datetime_value(value)
    if dt is not None:
        return dt.date()
    return parse_date(value.strip())


def normalize_tracking_number(tracking_number):
    if not tracking_number or not isinstance(tracking_number, str):
        return None
    cleaned = re.sub(r"[^A-Za-z0-9]", "", tracking_number).upper()
    if len(cleaned) > 15:
        match = LAPOSTE_REPAIR_REGEX.search(cleaned)
        if match:
            cleaned = match.group(1)
    if LAPOSTE_VALID_REGEX.match(cleaned):
        return cleaned
    return None


def fetch_laposte_tracking(tracking_number, api_key=None, timeout=LAPOSTE_DEFAULT_TIMEOUT):
    key = api_key if api_key is not None else getattr(settings, "LAPOSTE_API_KEY", "")
    if not key:
        return None, ""
    normalized_number = normalize_tracking_number(tracking_number)
    if not normalized_number:
        return None, ERROR_INVALID_FORMAT
    url = LAPOSTE_API_URL.format(tracking_number=normalized_number)
    headers = {
        "X-Okapi-Key": key,
        "Accept": "application/json",
    }
    try:
        response = requests.get(
            url,
            params={"lang": "fr_FR"},
            headers=headers,
            timeout=timeout,
        )
    except requests.RequestException as exc:
        logger.warning("Network error while calling La Poste API (%s): %s", normalized_number, exc)
        return None, ERROR_UNAVAILABLE
    if response.status_code == 200:
        try:
            payload = response.json()
        except ValueError:
            logger.warning("Invalid JSON response from La Poste API (%s)", normalized_number)
            return None, ERROR_UNAVAILABLE
        if payload.get("returnCode") == 104:
            return None, ERROR_NOT_FOUND
        return payload, ""
    if response.status_code == 400:
        return None, ERROR_INVALID_FORMAT
    if response.status_code == 404:
        return None, ERROR_NOT_FOUND
    logger.warning(
        "Unexpected HTTP status %s from La Poste API (%s)",
        response.status_code,
        normalized_number,
    )
    return None, ERROR_UNAVAILABLE


def analyze_laposte_tracking(payload):
    shipment = payload.get("shipment") or {}
    events = list(shipment.get("event") or [])
    events_indexed = [
        (idx, parse_datetime_value(ev.get("date")), ev)
        for idx, ev in enumerate(events)
        if isinstance(ev, dict)
    ]
    min_dt = timezone.make_aware(datetime.min.replace(year=1900), timezone.get_current_timezone())
    sorted_events = sorted(
        events_indexed,
        key=lambda item: (item[1] or min_dt, item[0]),
    )
    lettre_envoyee_date = parse_date_value(shipment.get("entryDate"))
    delivery_date = parse_date_value(shipment.get("deliveryDate"))
    ar_statut = ""
    ar_recu = False
    ar_presentation_date = None
    is_final = False
    first_md3_date = None
    status_code = ""
    status_label = ""
    status_date = None
    for _, event_dt, event in sorted_events:
        code = (event.get("code") or "").strip().upper()
        label = (event.get("label") or "").strip()
        event_date = event_dt.date() if event_dt else parse_date_value(event.get("date"))
        if code:
            status_code = code
        if label:
            status_label = label
        if event_dt is not None:
            status_date = event_dt
        if code == "PC1" and lettre_envoyee_date is None and event_date is not None:
            lettre_envoyee_date = event_date
        elif code == "MD3" and first_md3_date is None and event_date is not None:
            first_md3_date = event_date
        elif code == "DI1":
            ar_statut = "distribue"
            ar_recu = True
            ar_presentation_date = delivery_date or event_date
            is_final = True
        elif code == "RE1":
            label_lower = label.lower()
            if "pas été retiré" in label_lower:
                ar_statut = "non_reclame"
                ar_presentation_date = first_md3_date or ar_presentation_date
            elif "adresse indiquée était incorrecte ou incomplète" in label_lower:
                ar_statut = "npai"
            elif "refus du destinataire" in label_lower:
                ar_statut = "refuse"
                ar_presentation_date = event_date or first_md3_date
            ar_recu = True
            is_final = True
        elif code == "DI2":
            ar_recu = True
            is_final = True
    return {
        "lettre_envoyee_date": lettre_envoyee_date,
        "ar_presentation_date": ar_presentation_date,
        "ar_statut": ar_statut,
        "ar_recu": ar_recu,
        "is_final": is_final,
        "status_code": status_code,
        "status_label": status_label,
        "status_date": status_date,
    }


def sync_laposte_tracking(suivi, force=False):
    api_key = getattr(settings, "LAPOSTE_API_KEY", "")
    if not api_key:
        return False
    tracking_number = (getattr(suivi, "numero_suivi_lettre", "") or "").strip()
    if not tracking_number:
        return False
    if not force and suivi.laposte_est_final:
        return False
    payload, error = fetch_laposte_tracking(tracking_number, api_key=api_key)
    suivi.laposte_erreur = error[:50]
    update_fields = ["laposte_erreur", "modified"]
    if payload and not error:
        result = analyze_laposte_tracking(payload)
        suivi.laposte_derniere_synchro = timezone.now()
        suivi.laposte_statut_code = result["status_code"][:20]
        suivi.laposte_statut_libelle = result["status_label"]
        suivi.laposte_statut_date = result["status_date"]
        suivi.laposte_est_final = result["is_final"]
        update_fields.extend(
            [
                "laposte_derniere_synchro",
                "laposte_statut_code",
                "laposte_statut_libelle",
                "laposte_statut_date",
                "laposte_est_final",
            ]
        )
        # A decision already relies on the recorded dates: never change them afterwards
        if suivi.decision_poursuite not in FINAL_DECISIONS:
            update_fields.extend(apply_laposte_result(suivi, result))
    elif not suivi.laposte_statut_code:
        suivi.laposte_derniere_synchro = timezone.now()
        update_fields.append("laposte_derniere_synchro")
    suivi.save(update_fields=update_fields)
    return not bool(error)


def apply_laposte_result(suivi, result):
    updated = []
    if result["lettre_envoyee_date"]:
        suivi.lettre_envoyee_date = result["lettre_envoyee_date"]
        updated.append("lettre_envoyee_date")
    # Final event without a readable reason: the agent's input is the only information available
    if result["is_final"] and not result["ar_statut"]:
        return updated
    suivi.ar_statut = result["ar_statut"]
    updated.append("ar_statut")
    if result["ar_presentation_date"] or not result["is_final"] or result["ar_statut"] == "npai":
        suivi.ar_presentation_date = result["ar_presentation_date"]
        updated.append("ar_presentation_date")
    return updated
