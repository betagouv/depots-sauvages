import datetime
from unittest.mock import MagicMock, patch

import pytest
import requests

from backend.constatations.models import Constatation
from backend.laposte.client import (
    ERREUR_FORMAT_INVALIDE,
    ERREUR_INDISPONIBLE,
    ERREUR_INTROUVABLE,
    analyser_suivi_laposte,
    interroger_api_laposte,
    normaliser_numero_suivi,
    synchroniser_suivi_laposte,
)
from backend.unit_tests.factories import UserFactory


@pytest.mark.parametrize(
    "brut,attendu",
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
def test_normaliser_numero_suivi(brut, attendu):
    assert normaliser_numero_suivi(brut) == attendu


def test_analyser_suivi_laposte_di1_direct():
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
    res = analyser_suivi_laposte(payload)
    assert res["lettre_envoyee_date"] == datetime.date(2026, 3, 1)
    assert res["ar_presentation_date"] == datetime.date(2026, 3, 4)
    assert res["ar_statut"] == "distribue"
    assert res["ar_recu"] is True
    assert res["est_final"] is True
    assert res["statut_code"] == "DI1"
    assert res["statut_libelle"] == "Votre courrier a été distribué."
    assert res["statut_date"] is not None


def test_analyser_suivi_laposte_md3_ag1_di1():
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
    res = analyser_suivi_laposte(payload)
    assert res["ar_statut"] == "distribue"
    assert res["ar_recu"] is True
    assert res["est_final"] is True
    assert res["ar_presentation_date"] == datetime.date(2026, 3, 8)
    assert res["statut_code"] == "DI1"


def test_analyser_suivi_laposte_md3_ag1_re1_di2_non_reclame():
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
    res = analyser_suivi_laposte(payload)
    assert res["ar_statut"] == "non_reclame"
    assert res["ar_recu"] is True
    assert res["est_final"] is True
    assert res["ar_presentation_date"] == datetime.date(2026, 3, 3)
    assert res["statut_code"] == "DI2"


def test_analyser_suivi_laposte_re1_npai():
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
    res = analyser_suivi_laposte(payload)
    assert res["lettre_envoyee_date"] == datetime.date(2026, 3, 1)
    assert res["ar_statut"] == "npai"
    assert res["ar_recu"] is True
    assert res["est_final"] is True
    assert res["statut_code"] == "RE1"


def test_analyser_suivi_laposte_re1_refuse():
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
    res = analyser_suivi_laposte(payload)
    assert res["ar_statut"] == "refuse"
    assert res["ar_recu"] is True
    assert res["est_final"] is True
    assert res["ar_presentation_date"] == datetime.date(2026, 3, 5)
    assert res["statut_code"] == "RE1"


def test_analyser_suivi_laposte_md3_ag1_en_cours():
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
    res = analyser_suivi_laposte(payload)
    assert res["ar_statut"] == ""
    assert res["ar_recu"] is False
    assert res["est_final"] is False
    assert res["ar_presentation_date"] == datetime.date(2026, 3, 3)
    assert res["statut_code"] == "AG1"


def test_analyser_suivi_laposte_pb1_di1_et_code_inconnu():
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
    res_pb1 = analyser_suivi_laposte(payload_pb1)
    assert res_pb1["ar_statut"] == "distribue"
    assert res_pb1["ar_recu"] is True
    assert res_pb1["est_final"] is True
    assert res_pb1["ar_presentation_date"] == datetime.date(2026, 3, 5)
    payload_inconnu = {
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
    res_inconnu = analyser_suivi_laposte(payload_inconnu)
    assert res_inconnu["ar_statut"] == ""
    assert res_inconnu["ar_recu"] is False
    assert res_inconnu["est_final"] is False
    assert res_inconnu["statut_code"] == "ZZ9"
    assert res_inconnu["statut_libelle"] == "Événement interne informatif."


@patch("backend.laposte.client.requests.get")
def test_interroger_api_laposte_200_ok(mock_get):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"returnCode": 200, "shipment": {"idShip": "1A00915820380"}}
    mock_get.return_value = mock_resp
    payload, erreur = interroger_api_laposte("1A00915820380", api_key="secret-key")
    assert erreur == ""
    assert payload == {"returnCode": 200, "shipment": {"idShip": "1A00915820380"}}
    mock_get.assert_called_once()


@patch("backend.laposte.client.requests.get")
def test_interroger_api_laposte_200_return_code_104(mock_get):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"returnCode": 104, "returnMessage": "Not found"}
    mock_get.return_value = mock_resp
    payload, erreur = interroger_api_laposte("1A00915820380", api_key="secret-key")
    assert payload is None
    assert erreur == ERREUR_INTROUVABLE


@patch("backend.laposte.client.requests.get")
def test_interroger_api_laposte_400_et_404_et_504(mock_get):
    mock_resp = MagicMock()
    mock_resp.status_code = 400
    mock_get.return_value = mock_resp
    assert interroger_api_laposte("1A00915820380", api_key="secret-key") == (
        None,
        ERREUR_FORMAT_INVALIDE,
    )
    mock_resp.status_code = 404
    assert interroger_api_laposte("1A00915820380", api_key="secret-key") == (
        None,
        ERREUR_INTROUVABLE,
    )
    mock_resp.status_code = 504
    assert interroger_api_laposte("1A00915820380", api_key="secret-key") == (
        None,
        ERREUR_INDISPONIBLE,
    )


@patch("backend.laposte.client.requests.get")
def test_interroger_api_laposte_timeout_et_request_exception(mock_get):
    mock_get.side_effect = requests.Timeout("timeout")
    assert interroger_api_laposte("1A00915820380", api_key="secret-key") == (
        None,
        ERREUR_INDISPONIBLE,
    )
    mock_get.side_effect = requests.RequestException("network error")
    assert interroger_api_laposte("1A00915820380", api_key="secret-key") == (
        None,
        ERREUR_INDISPONIBLE,
    )


@patch("backend.laposte.client.requests.get")
def test_interroger_api_laposte_sans_cle_aucun_appel_http(mock_get, settings):
    settings.LAPOSTE_API_KEY = ""
    payload, erreur = interroger_api_laposte("1A00915820380")
    assert payload is None
    assert erreur == ""
    mock_get.assert_not_called()


@pytest.mark.django_db
@patch("backend.laposte.client.interroger_api_laposte")
def test_synchroniser_suivi_laposte_remplit_champs_vides_sans_ecraser_manuel(mock_api, settings):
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
    ok = synchroniser_suivi_laposte(suivi)
    assert ok is True
    suivi.refresh_from_db()
    assert suivi.lettre_envoyee_date == datetime.date(2026, 2, 15)
    assert suivi.ar_statut == "refuse"
    assert suivi.ar_presentation_date == datetime.date(2026, 3, 4)
    assert suivi.ar_recu is True
    assert suivi.laposte_statut_code == "DI1"
    assert suivi.laposte_statut_libelle == "Votre courrier a été distribué."
    assert suivi.laposte_est_final is True
    assert suivi.laposte_derniere_synchro is not None
    assert suivi.laposte_erreur == ""
