import logging
import re
from datetime import date, datetime
from typing import Any

import requests
from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

logger = logging.getLogger(__name__)

LAPOSTE_API_URL = "https://api.laposte.fr/suivi/v2/idships/{numero}"
LAPOSTE_DEFAULT_TIMEOUT = 5
LAPOSTE_REPAIR_REGEX = re.compile(r"([0-9][A-Z0-9]{14})$")
LAPOSTE_VALID_REGEX = re.compile(r"^[A-Z0-9]{11,15}$")

ERREUR_FORMAT_INVALIDE = "format_invalide"
ERREUR_INTROUVABLE = "introuvable"
ERREUR_INDISPONIBLE = "indisponible"


def _parser_datetime(valeur: str | None) -> datetime | None:
    if not valeur or not isinstance(valeur, str):
        return None
    dt = parse_datetime(valeur.strip())
    if dt is None:
        parsed_date = parse_date(valeur.strip())
        if parsed_date is None:
            return None
        dt = datetime(parsed_date.year, parsed_date.month, parsed_date.day)
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_current_timezone())
    return dt


def _parser_date(valeur: str | None) -> date | None:
    if not valeur or not isinstance(valeur, str):
        return None
    dt = _parser_datetime(valeur)
    if dt is not None:
        return dt.date()
    return parse_date(valeur.strip())


def normaliser_numero_suivi(numero: str) -> str | None:
    if not numero or not isinstance(numero, str):
        return None
    nettoye = re.sub(r"[^A-Za-z0-9]", "", numero).upper()
    if len(nettoye) > 15:
        correspondance = LAPOSTE_REPAIR_REGEX.search(nettoye)
        if correspondance:
            nettoye = correspondance.group(1)
    if LAPOSTE_VALID_REGEX.match(nettoye):
        return nettoye
    return None


def interroger_api_laposte(
    numero: str,
    api_key: str | None = None,
    timeout: int = LAPOSTE_DEFAULT_TIMEOUT,
) -> tuple[dict[str, Any] | None, str]:
    cle = api_key if api_key is not None else getattr(settings, "LAPOSTE_API_KEY", "")
    if not cle:
        return None, ""
    numero_normalise = normaliser_numero_suivi(numero)
    if not numero_normalise:
        return None, ERREUR_FORMAT_INVALIDE
    url = LAPOSTE_API_URL.format(numero=numero_normalise)
    headers = {
        "X-Okapi-Key": cle,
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
        logger.warning(
            "Erreur réseau lors de l'appel API La Poste (%s) : %s", numero_normalise, exc
        )
        return None, ERREUR_INDISPONIBLE
    if response.status_code == 200:
        try:
            payload = response.json()
        except ValueError:
            logger.warning("Réponse JSON invalide de l'API La Poste (%s)", numero_normalise)
            return None, ERREUR_INDISPONIBLE
        if payload.get("returnCode") == 104:
            return None, ERREUR_INTROUVABLE
        return payload, ""
    if response.status_code == 400:
        return None, ERREUR_FORMAT_INVALIDE
    if response.status_code == 404:
        return None, ERREUR_INTROUVABLE
    logger.warning(
        "Statut HTTP inattendu %s de l'API La Poste (%s)",
        response.status_code,
        numero_normalise,
    )
    return None, ERREUR_INDISPONIBLE


def analyser_suivi_laposte(payload: dict[str, Any]) -> dict[str, Any]:
    shipment = payload.get("shipment") or {}
    events = list(shipment.get("event") or [])
    events_indexes = [
        (idx, _parser_datetime(ev.get("date")), ev)
        for idx, ev in enumerate(events)
        if isinstance(ev, dict)
    ]
    min_dt = timezone.make_aware(datetime.min.replace(year=1900), timezone.get_current_timezone())
    events_tries = sorted(
        events_indexes,
        key=lambda item: (item[1] or min_dt, item[0]),
    )
    lettre_envoyee_date = _parser_date(shipment.get("entryDate"))
    delivery_date = _parser_date(shipment.get("deliveryDate"))
    ar_statut = ""
    ar_recu = False
    ar_presentation_date = None
    est_final = False
    premiere_date_md3 = None
    statut_code = ""
    statut_libelle = ""
    statut_date = None
    for _, event_dt, event in events_tries:
        code = (event.get("code") or "").strip().upper()
        libelle = (event.get("label") or "").strip()
        event_date = event_dt.date() if event_dt else _parser_date(event.get("date"))
        if code:
            statut_code = code
        if libelle:
            statut_libelle = libelle
        if event_dt is not None:
            statut_date = event_dt
        if code == "PC1" and lettre_envoyee_date is None and event_date is not None:
            lettre_envoyee_date = event_date
        elif code == "MD3" and premiere_date_md3 is None and event_date is not None:
            premiere_date_md3 = event_date
        elif code == "DI1":
            ar_statut = "distribue"
            ar_recu = True
            ar_presentation_date = delivery_date or event_date
            est_final = True
        elif code == "RE1":
            libelle_lower = libelle.lower()
            if "pas été retiré" in libelle_lower:
                ar_statut = "non_reclame"
                ar_presentation_date = premiere_date_md3 or ar_presentation_date
            elif "adresse indiquée était incorrecte ou incomplète" in libelle_lower:
                ar_statut = "npai"
            elif "refus du destinataire" in libelle_lower:
                ar_statut = "refuse"
                ar_presentation_date = event_date or premiere_date_md3
            ar_recu = True
            est_final = True
        elif code == "DI2":
            ar_recu = True
            est_final = True
    if not est_final and premiere_date_md3 is not None and ar_presentation_date is None:
        ar_presentation_date = premiere_date_md3
    return {
        "lettre_envoyee_date": lettre_envoyee_date,
        "ar_presentation_date": ar_presentation_date,
        "ar_statut": ar_statut,
        "ar_recu": ar_recu,
        "est_final": est_final,
        "statut_code": statut_code,
        "statut_libelle": statut_libelle,
        "statut_date": statut_date,
    }


def synchroniser_suivi_laposte(suivi, force: bool = False) -> bool:
    api_key = getattr(settings, "LAPOSTE_API_KEY", "")
    if not api_key:
        return False
    numero = (getattr(suivi, "numero_suivi_lettre", "") or "").strip()
    if not numero:
        return False
    if not force and suivi.laposte_est_final:
        return False
    payload, erreur = interroger_api_laposte(numero, api_key=api_key)
    suivi.laposte_derniere_synchro = timezone.now()
    suivi.laposte_erreur = erreur
    if payload and not erreur:
        resultat = analyser_suivi_laposte(payload)
        suivi.laposte_statut_code = resultat["statut_code"]
        suivi.laposte_statut_libelle = resultat["statut_libelle"]
        suivi.laposte_statut_date = resultat["statut_date"]
        suivi.laposte_est_final = resultat["est_final"]
        if not suivi.lettre_envoyee_date and resultat["lettre_envoyee_date"]:
            suivi.lettre_envoyee_date = resultat["lettre_envoyee_date"]
        if not suivi.ar_presentation_date and resultat["ar_presentation_date"]:
            suivi.ar_presentation_date = resultat["ar_presentation_date"]
        if not suivi.ar_statut and resultat["ar_statut"]:
            suivi.ar_statut = resultat["ar_statut"]
        if not suivi.ar_recu and resultat["ar_recu"]:
            suivi.ar_recu = True
    suivi.save()
    return not bool(erreur)
