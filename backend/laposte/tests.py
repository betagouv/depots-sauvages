import datetime
from unittest.mock import MagicMock, patch

import pytest
import requests

from backend.constatations.models import Constatation
from backend.laposte.client import (
    ERROR_INVALID_FORMAT,
    ERROR_NOT_FOUND,
    ERROR_UNAVAILABLE,
    analyze_laposte_tracking,
    fetch_laposte_tracking,
    normalize_tracking_number,
    sync_laposte_tracking,
)
from backend.unit_tests.factories import UserFactory


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("1A00915820380", "1A00915820380"),
        ("  1a 009 158 203 80  ", "1A00915820380"),
        ("1A-009-158-203-80", "1A00915820380"),
        ("AR 1A0091582038012", "1A0091582038012"),
        ("LR 2C1234567890123", "2C1234567890123"),
        ("RAR : 1A 123 456 789 012 3", "1A1234567890123"),
        ("12345678901", "12345678901"),
        ("1234567890", None),
        ("ABCDEFGHIJKLMNOP", None),
        ("", None),
        ("   ", None),
        (None, None),
    ],
)
def test_normalize_tracking_number(raw, expected):
    assert normalize_tracking_number(raw) == expected


def test_analyze_laposte_tracking_di1_direct():
    payload = {
        "shipment": {
            "entryDate": "2026-03-01T09:00:00+01:00",
            "deliveryDate": "2026-03-04T11:30:00+01:00",
            "event": [
                {
                    "code": "PC1",
                    "label": "Votre courrier a été pris en charge par La Poste.",
                    "date": "2026-03-01T09:00:00+01:00",
                },
                {
                    "code": "DI1",
                    "label": "Votre courrier a été distribué.",
                    "date": "2026-03-04T11:30:00+01:00",
                },
            ],
        }
    }
    res = analyze_laposte_tracking(payload)
    assert res["lettre_envoyee_date"] == datetime.date(2026, 3, 1)
    assert res["ar_presentation_date"] == datetime.date(2026, 3, 4)
    assert res["ar_statut"] == "distribue"
    assert res["ar_recu"] is True
    assert res["is_final"] is True
    assert res["status_code"] == "DI1"
    assert res["status_label"] == "Votre courrier a été distribué."
    assert res["status_date"] is not None


def test_analyze_laposte_tracking_md3_ag1_di1():
    payload = {
        "shipment": {
            "entryDate": "2026-03-01T09:00:00+01:00",
            "deliveryDate": "2026-03-08T14:20:00+01:00",
            "event": [
                {
                    "code": "MD3",
                    "label": "Un avis de passage a été déposé.",
                    "date": "2026-03-03T10:15:00+01:00",
                },
                {
                    "code": "AG1",
                    "label": "Votre courrier est disponible en bureau de poste.",
                    "date": "2026-03-04T08:00:00+01:00",
                },
                {
                    "code": "DI1",
                    "label": "Votre courrier a été distribué au guichet.",
                    "date": "2026-03-08T14:20:00+01:00",
                },
            ],
        }
    }
    res = analyze_laposte_tracking(payload)
    assert res["ar_statut"] == "distribue"
    assert res["ar_recu"] is True
    assert res["is_final"] is True
    assert res["ar_presentation_date"] == datetime.date(2026, 3, 8)
    assert res["status_code"] == "DI1"


def test_analyze_laposte_tracking_md3_ag1_re1_di2_unclaimed():
    payload = {
        "shipment": {
            "entryDate": "2026-03-01T09:00:00+01:00",
            "event": [
                {
                    "code": "MD3",
                    "label": "Avisé le 03/03.",
                    "date": "2026-03-03T10:15:00+01:00",
                },
                {
                    "code": "AG1",
                    "label": "Disponible en bureau de poste.",
                    "date": "2026-03-04T08:00:00+01:00",
                },
                {
                    "code": "RE1",
                    "label": "Votre courrier n'a pas été retiré dans le délai imparti, il est retourné à l'expéditeur.",
                    "date": "2026-03-20T09:00:00+01:00",
                },
                {
                    "code": "DI2",
                    "label": "Votre courrier a été distribué à l'expéditeur.",
                    "date": "2026-03-24T11:00:00+01:00",
                },
            ],
        }
    }
    res = analyze_laposte_tracking(payload)
    assert res["ar_statut"] == "non_reclame"
    assert res["ar_recu"] is True
    assert res["is_final"] is True
    assert res["ar_presentation_date"] == datetime.date(2026, 3, 3)
    assert res["status_code"] == "DI2"


def test_analyze_laposte_tracking_re1_npai():
    payload = {
        "shipment": {
            "event": [
                {
                    "code": "PC1",
                    "label": "Pris en charge.",
                    "date": "2026-03-01T09:00:00+01:00",
                },
                {
                    "code": "RE1",
                    "label": "L'adresse indiquée était incorrecte ou incomplète. Retour à l'expéditeur.",
                    "date": "2026-03-05T10:00:00+01:00",
                },
            ],
        }
    }
    res = analyze_laposte_tracking(payload)
    assert res["lettre_envoyee_date"] == datetime.date(2026, 3, 1)
    assert res["ar_statut"] == "npai"
    assert res["ar_recu"] is True
    assert res["is_final"] is True
    assert res["status_code"] == "RE1"


def test_analyze_laposte_tracking_re1_refused():
    payload = {
        "shipment": {
            "event": [
                {
                    "code": "MD3",
                    "label": "Avisé.",
                    "date": "2026-03-03T10:00:00+01:00",
                },
                {
                    "code": "RE1",
                    "label": "Retour à l'expéditeur suite à un refus du destinataire.",
                    "date": "2026-03-05T14:00:00+01:00",
                },
            ],
        }
    }
    res = analyze_laposte_tracking(payload)
    assert res["ar_statut"] == "refuse"
    assert res["ar_recu"] is True
    assert res["is_final"] is True
    assert res["ar_presentation_date"] == datetime.date(2026, 3, 5)
    assert res["status_code"] == "RE1"


def test_analyze_laposte_tracking_md3_ag1_in_progress():
    payload = {
        "shipment": {
            "event": [
                {
                    "code": "MD3",
                    "label": "Premier passage avisé.",
                    "date": "2026-03-03T10:00:00+01:00",
                },
                {
                    "code": "AG1",
                    "label": "En attente au bureau de poste.",
                    "date": "2026-03-04T09:00:00+01:00",
                },
            ],
        }
    }
    res = analyze_laposte_tracking(payload)
    assert res["ar_statut"] == ""
    assert res["ar_recu"] is False
    assert res["is_final"] is False
    assert res["ar_presentation_date"] is None
    assert res["status_code"] == "AG1"


def test_analyze_laposte_tracking_pb1_di1_and_unknown_code():
    payload_pb1 = {
        "shipment": {
            "event": [
                {
                    "code": "PB1",
                    "label": "Un problème est survenu lors de l'acheminement.",
                    "date": "2026-03-02T12:00:00+01:00",
                },
                {
                    "code": "DI1",
                    "label": "Distribué.",
                    "date": "2026-03-05T10:00:00+01:00",
                },
            ],
        }
    }
    res_pb1 = analyze_laposte_tracking(payload_pb1)
    assert res_pb1["ar_statut"] == "distribue"
    assert res_pb1["ar_recu"] is True
    assert res_pb1["is_final"] is True
    assert res_pb1["ar_presentation_date"] == datetime.date(2026, 3, 5)
    payload_unknown = {
        "shipment": {
            "event": [
                {
                    "code": "ZZ9",
                    "label": "Événement interne informatif.",
                    "date": "2026-03-02T12:00:00+01:00",
                },
            ],
        }
    }
    res_unknown = analyze_laposte_tracking(payload_unknown)
    assert res_unknown["ar_statut"] == ""
    assert res_unknown["ar_recu"] is False
    assert res_unknown["is_final"] is False
    assert res_unknown["status_code"] == "ZZ9"
    assert res_unknown["status_label"] == "Événement interne informatif."


@patch("backend.laposte.client.requests.get")
def test_fetch_laposte_tracking_200_ok(mock_get):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"returnCode": 200, "shipment": {"idShip": "1A00915820380"}}
    mock_get.return_value = mock_resp
    payload, error = fetch_laposte_tracking("1A00915820380", api_key="secret-key")
    assert error == ""
    assert payload == {"returnCode": 200, "shipment": {"idShip": "1A00915820380"}}
    mock_get.assert_called_once()


@patch("backend.laposte.client.requests.get")
def test_fetch_laposte_tracking_200_return_code_104(mock_get):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"returnCode": 104, "returnMessage": "Not found"}
    mock_get.return_value = mock_resp
    payload, error = fetch_laposte_tracking("1A00915820380", api_key="secret-key")
    assert payload is None
    assert error == ERROR_NOT_FOUND


@patch("backend.laposte.client.requests.get")
def test_fetch_laposte_tracking_400_404_504(mock_get):
    mock_resp = MagicMock()
    mock_resp.status_code = 400
    mock_get.return_value = mock_resp
    assert fetch_laposte_tracking("1A00915820380", api_key="secret-key") == (
        None,
        ERROR_INVALID_FORMAT,
    )
    mock_resp.status_code = 404
    assert fetch_laposte_tracking("1A00915820380", api_key="secret-key") == (
        None,
        ERROR_NOT_FOUND,
    )
    mock_resp.status_code = 504
    assert fetch_laposte_tracking("1A00915820380", api_key="secret-key") == (
        None,
        ERROR_UNAVAILABLE,
    )


@patch("backend.laposte.client.requests.get")
def test_fetch_laposte_tracking_timeout_and_request_exception(mock_get):
    mock_get.side_effect = requests.Timeout("timeout")
    assert fetch_laposte_tracking("1A00915820380", api_key="secret-key") == (
        None,
        ERROR_UNAVAILABLE,
    )
    mock_get.side_effect = requests.RequestException("network error")
    assert fetch_laposte_tracking("1A00915820380", api_key="secret-key") == (
        None,
        ERROR_UNAVAILABLE,
    )


@patch("backend.laposte.client.requests.get")
def test_fetch_laposte_tracking_without_api_key_makes_no_http_call(mock_get, settings):
    settings.LAPOSTE_API_KEY = ""
    payload, error = fetch_laposte_tracking("1A00915820380")
    assert payload is None
    assert error == ""
    mock_get.assert_not_called()


@pytest.mark.django_db
@patch("backend.laposte.client.fetch_laposte_tracking")
def test_sync_laposte_tracking_replaces_contradictory_manual_input(mock_api, settings):
    settings.LAPOSTE_API_KEY = "test-key"
    user = UserFactory()
    constatation = Constatation.objects.create(user=user, commune="Lyon")
    suivi = constatation.suivi_procedure
    suivi.numero_suivi_lettre = "1A00915820380"
    suivi.lettre_envoyee_date = datetime.date(2026, 2, 15)
    suivi.ar_statut = "refuse"
    suivi.save()
    mock_api.return_value = (
        {
            "shipment": {
                "entryDate": "2026-03-01T09:00:00+01:00",
                "deliveryDate": "2026-03-04T11:30:00+01:00",
                "event": [
                    {
                        "code": "DI1",
                        "label": "Votre courrier a été distribué.",
                        "date": "2026-03-04T11:30:00+01:00",
                    }
                ],
            }
        },
        "",
    )
    ok = sync_laposte_tracking(suivi)
    assert ok is True
    suivi.refresh_from_db()
    assert suivi.lettre_envoyee_date == datetime.date(2026, 3, 1)
    assert suivi.ar_statut == "distribue"
    assert suivi.ar_presentation_date == datetime.date(2026, 3, 4)
    assert suivi.ar_recu is False
    assert suivi.laposte_statut_code == "DI1"
    assert suivi.laposte_statut_libelle == "Votre courrier a été distribué."
    assert suivi.laposte_est_final is True
    assert suivi.laposte_derniere_synchro is not None
    assert suivi.laposte_erreur == ""


@pytest.mark.django_db
@patch("backend.laposte.client.fetch_laposte_tracking")
def test_sync_laposte_tracking_force_overwrites_existing_fields(mock_api, settings):
    settings.LAPOSTE_API_KEY = "test-key"
    user = UserFactory()
    constatation = Constatation.objects.create(user=user, commune="Lyon")
    suivi = constatation.suivi_procedure
    suivi.numero_suivi_lettre = "1A00915820380"
    suivi.lettre_envoyee_date = datetime.date(2026, 2, 15)
    suivi.ar_statut = "refuse"
    suivi.ar_presentation_date = datetime.date(2026, 2, 20)
    suivi.save()
    mock_api.return_value = (
        {
            "shipment": {
                "entryDate": "2026-03-01T09:00:00+01:00",
                "deliveryDate": "2026-03-04T11:30:00+01:00",
                "event": [
                    {
                        "code": "DI1",
                        "label": "Votre courrier a été distribué.",
                        "date": "2026-03-04T11:30:00+01:00",
                    }
                ],
            }
        },
        "",
    )
    ok = sync_laposte_tracking(suivi, force=True)
    assert ok is True
    suivi.refresh_from_db()
    assert suivi.lettre_envoyee_date == datetime.date(2026, 3, 1)
    assert suivi.ar_statut == "distribue"
    assert suivi.ar_presentation_date == datetime.date(2026, 3, 4)
    assert suivi.ar_recu is False


HELD_LETTER = {
    "shipment": {
        "event": [
            {"code": "PC1", "label": "Pris en charge", "date": "2026-03-01T09:00:00+01:00"},
            {"code": "MD3", "label": "Avis de passage", "date": "2026-03-03T10:00:00+01:00"},
            {"code": "AG1", "label": "En point de retrait", "date": "2026-03-04T10:00:00+01:00"},
        ]
    }
}
DELIVERED_LETTER = {
    "shipment": {
        "event": [
            {"code": "PC1", "label": "Pris en charge", "date": "2026-03-01T09:00:00+01:00"},
            {"code": "DI1", "label": "Distribué", "date": "2026-03-04T10:00:00+01:00"},
        ]
    }
}


@pytest.mark.django_db
@patch("backend.laposte.client.fetch_laposte_tracking")
def test_sync_laposte_tracking_never_starts_the_period_while_held(mock_api, settings):
    settings.LAPOSTE_API_KEY = "test-key"
    mock_api.return_value = (HELD_LETTER, "")
    constatation = Constatation.objects.create(user=UserFactory(), commune="Lyon")
    suivi = constatation.suivi_procedure
    suivi.numero_suivi_lettre = "1A00915820380"
    suivi.ar_statut = "distribue"
    suivi.ar_presentation_date = datetime.date(2026, 2, 20)
    sync_laposte_tracking(suivi)
    assert suivi.laposte_statut_code == "AG1"
    assert suivi.ar_statut == ""
    assert suivi.ar_presentation_date is None


@pytest.mark.django_db
@patch("backend.laposte.client.fetch_laposte_tracking")
def test_sync_laposte_tracking_keeps_dates_once_decision_is_made(mock_api, settings):
    settings.LAPOSTE_API_KEY = "test-key"
    mock_api.return_value = (HELD_LETTER, "")
    constatation = Constatation.objects.create(user=UserFactory(), commune="Lyon")
    suivi = constatation.suivi_procedure
    suivi.numero_suivi_lettre = "1A00915820380"
    suivi.ar_statut = "distribue"
    suivi.ar_presentation_date = datetime.date(2026, 2, 20)
    suivi.decision_poursuite = "sanction"
    sync_laposte_tracking(suivi)
    assert suivi.ar_statut == "distribue"
    assert suivi.ar_presentation_date == datetime.date(2026, 2, 20)


def make_suivi(**fields):
    suivi = Constatation.objects.create(user=UserFactory(), commune="Lyon").suivi_procedure
    for field, value in fields.items():
        setattr(suivi, field, value)
    return suivi


@pytest.mark.django_db
@patch("backend.laposte.client.fetch_laposte_tracking")
def test_sync_laposte_tracking_waits_for_laposte_even_with_paper_receipt(mock_api, settings):
    settings.LAPOSTE_API_KEY = "test-key"
    mock_api.return_value = (HELD_LETTER, "")
    suivi = make_suivi(
        numero_suivi_lettre="1A00915820380",
        ar_recu=True,
        ar_statut="distribue",
        ar_presentation_date=datetime.date(2026, 2, 20),
    )
    sync_laposte_tracking(suivi)
    assert suivi.laposte_statut_code == "AG1"
    assert suivi.ar_recu is True
    assert suivi.ar_statut == ""
    assert suivi.ar_presentation_date is None


@pytest.mark.django_db
@patch("backend.laposte.client.fetch_laposte_tracking")
def test_sync_laposte_tracking_fills_second_letter_after_address_search(mock_api, settings):
    settings.LAPOSTE_API_KEY = "test-key"
    mock_api.return_value = (DELIVERED_LETTER, "")
    suivi = make_suivi(numero_suivi_lettre="1A00915820380", decision_poursuite="recherche_adresse")
    sync_laposte_tracking(suivi)
    assert suivi.ar_statut == "distribue"
    assert suivi.ar_presentation_date == datetime.date(2026, 3, 4)


@pytest.mark.django_db
@patch("backend.laposte.client.fetch_laposte_tracking")
def test_sync_laposte_tracking_keeps_known_information_when_laposte_is_down(mock_api, settings):
    settings.LAPOSTE_API_KEY = "test-key"
    mock_api.return_value = (None, ERROR_UNAVAILABLE)
    suivi = make_suivi(
        numero_suivi_lettre="1A00915820380",
        laposte_statut_code="DI1",
        laposte_est_final=True,
        ar_statut="distribue",
        ar_presentation_date=datetime.date(2026, 2, 20),
    )
    assert sync_laposte_tracking(suivi, force=True) is False
    assert suivi.laposte_erreur == ERROR_UNAVAILABLE
    assert suivi.laposte_statut_code == "DI1"
    assert suivi.ar_statut == "distribue"
    assert suivi.ar_presentation_date == datetime.date(2026, 2, 20)
