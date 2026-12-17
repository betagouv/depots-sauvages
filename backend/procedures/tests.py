import datetime
from unittest.mock import patch

import pytest
from django.contrib.admin.sites import site
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from backend.constatations.models import Constatation
from backend.procedures.admin import SuiviProcedureAdmin
from backend.procedures.models import SuiviProcedure
from backend.teams.models import Team
from backend.unit_tests.factories import UserFactory


@pytest.mark.django_db
def test_suivi_procedure_owner_access(client):
    owner = UserFactory()
    client.force_login(owner)
    constatation = Constatation.objects.create(
        user=owner,
        commune="Paris",
    )
    url = reverse("suivi-procedure-detail", args=[constatation.id])
    # 1. Owner GET (should succeed and auto-create the suivi)
    response = client.get(url)
    assert response.status_code == status.HTTP_200_OK
    assert response.data["etape_en_cours"] == 1
    suivi = SuiviProcedure.objects.filter(constatation=constatation).first()
    assert suivi is not None
    # 2. Owner PUT (should succeed)
    data = {
        "etape_en_cours": 2,
        "preuves_fournies": True,
        "numero_suivi_lettre": "1A00915820380",
    }
    response = client.put(url, data, content_type="application/json")
    assert response.status_code == status.HTTP_200_OK
    suivi.refresh_from_db()
    assert suivi.etape_en_cours == 2
    assert suivi.preuves_fournies is True
    assert suivi.numero_suivi_lettre == "1A00915820380"


@pytest.mark.django_db
def test_suivi_procedure_non_owner_access_denied(client):
    owner = UserFactory()
    other_user = UserFactory()
    client.force_login(other_user)
    constatation = Constatation.objects.create(
        user=owner,
        commune="Paris",
    )
    url = reverse("suivi-procedure-detail", args=[constatation.id])
    # Non-owner GET (should return 404)
    response = client.get(url)
    assert response.status_code == status.HTTP_404_NOT_FOUND
    # Non-owner PUT (should return 404)
    data = {
        "etape_en_cours": 3,
    }
    response = client.put(url, data, content_type="application/json")
    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_suivi_procedure_anonymous_access_denied(client):
    owner = UserFactory()
    constatation = Constatation.objects.create(
        user=owner,
        commune="Paris",
    )
    url = reverse("suivi-procedure-detail", args=[constatation.id])
    # Anonymous GET (should return 401/403)
    response = client.get(url)
    assert response.status_code in [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN]


@pytest.mark.django_db
def test_suivi_procedure_staff_access(client):
    owner = UserFactory()
    staff_user = UserFactory(is_staff=True)
    client.force_login(staff_user)
    constatation = Constatation.objects.create(
        user=owner,
        commune="Paris",
    )
    url = reverse("suivi-procedure-detail", args=[constatation.id])
    # 1. Staff GET (should succeed and see staff fields like notes_traitement)
    response = client.get(url)
    assert response.status_code == status.HTTP_200_OK
    assert "notes_traitement" in response.data
    # 2. Staff PUT (should succeed in updating staff fields)
    data = {
        "etape_en_cours": 3,
        "notes_traitement": "Staff note",
    }
    response = client.put(url, data, content_type="application/json")
    assert response.status_code == status.HTTP_200_OK
    suivi = SuiviProcedure.objects.get(constatation=constatation)
    assert suivi.etape_en_cours == 3
    assert suivi.notes_traitement == "Staff note"


def test_suivi_procedure_admin_queryset_optimizations(db):
    owner = UserFactory()
    staff_user = UserFactory(is_staff=True)
    constatation = Constatation.objects.create(
        user=owner,
        commune="Marseille",
        photos=["data:image/jpeg;base64,samplephoto" * 50],
        doc_constat=b"sample_doc",
        lettre_info=b"sample_lettre",
    )
    suivi = constatation.suivi_procedure
    suivi.personne_assignee = staff_user
    suivi.save()
    admin_instance = SuiviProcedureAdmin(SuiviProcedure, site)
    request = RequestFactory().get("/admin/procedures/suiviprocedure/")
    request.user = staff_user
    qs = admin_instance.get_queryset(request)
    fetched_suivi = qs.get(id=suivi.id)
    assert fetched_suivi.constatation.commune == "Marseille"
    assert fetched_suivi.personne_assignee.id == staff_user.id
    deferred = fetched_suivi.constatation.get_deferred_fields()
    assert "doc_constat" in deferred
    assert "lettre_info" in deferred
    assert "photos" in deferred


@pytest.mark.django_db
def test_suivi_procedure_team_sharing_and_traceability(client):
    team_a = Team.objects.create(name="Team Alpha", siret="11111111111111", siren="111111111")
    team_b = Team.objects.create(name="Team Beta", siret="22222222222222", siren="222222222")
    alice = UserFactory(team=team_a)
    bob = UserFactory(team=team_a)
    charlie = UserFactory(team=team_b)

    c_a = Constatation.objects.create(
        user=alice,
        created_by=alice,
        updated_by=alice,
        team=team_a,
        commune="Alpha City",
        is_draft=False,
    )
    url_a = reverse("suivi-procedure-detail", args=[c_a.id])

    # 1. Bob (same team) can access the SuiviProcedure
    client.force_login(bob)
    res_get = client.get(url_a)
    assert res_get.status_code == status.HTTP_200_OK

    # 2. Bob updates the SuiviProcedure:
    # updated_by should be Bob
    res_update = client.patch(
        url_a,
        {"preuves_fournies": True},
        content_type="application/json",
    )
    assert res_update.status_code == status.HTTP_200_OK
    suivi = SuiviProcedure.objects.get(constatation=c_a)
    assert suivi.preuves_fournies is True
    assert suivi.updated_by == bob

    # 3. Charlie (team B) cannot access SuiviProcedure of team A -> 404
    client.force_login(charlie)
    res_denied = client.get(url_a)
    assert res_denied.status_code == status.HTTP_404_NOT_FOUND

    res_patch_denied = client.patch(
        url_a,
        {"preuves_fournies": False},
        content_type="application/json",
    )
    assert res_patch_denied.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_cannot_reassign_suivi_procedure_constatation(client):
    user = UserFactory()
    client.force_login(user)

    c1 = Constatation.objects.create(user=user, commune="City 1")
    c2 = Constatation.objects.create(user=user, commune="City 2")

    url = reverse("suivi-procedure-detail", args=[c1.id])
    res = client.patch(
        url,
        {"constatation": c2.id, "preuves_fournies": True},
        content_type="application/json",
    )
    assert res.status_code == status.HTTP_200_OK
    suivi_c1 = SuiviProcedure.objects.get(constatation=c1)
    assert suivi_c1.constatation == c1
    assert suivi_c1.constatation != c2


@pytest.mark.django_db
def test_suivi_procedure_optimistic_locking(client):
    team = Team.objects.create(name="Equipe Proc", siret="99999999900011", siren="999999999")
    alice = UserFactory(first_name="Alice", last_name="Dubois", team=team)
    bob = UserFactory(first_name="Bob", last_name="Martin", team=team)

    c = Constatation.objects.create(
        user=alice,
        created_by=alice,
        updated_by=alice,
        team=team,
        commune="Rennes",
        is_draft=False,
    )
    url = reverse("suivi-procedure-detail", args=[c.id])

    # Initialize SuiviProcedure
    client.force_login(alice)
    res_init = client.get(url)
    assert res_init.status_code == status.HTTP_200_OK
    suivi = SuiviProcedure.objects.get(constatation=c)

    # 1. Update without last_synced_modified -> HTTP 200
    res = client.patch(url, {"preuves_fournies": True}, content_type="application/json")
    assert res.status_code == status.HTTP_200_OK
    suivi.refresh_from_db()
    assert suivi.preuves_fournies is True
    assert suivi.updated_by == alice

    current_modified = suivi.modified

    # 2. Update with last_synced_modified synchronised -> HTTP 200
    res_sync = client.patch(
        url,
        {
            "identification_reussie": True,
            "last_synced_modified": current_modified.isoformat(),
        },
        content_type="application/json",
    )
    assert res_sync.status_code == status.HTTP_200_OK
    suivi.refresh_from_db()
    assert suivi.identification_reussie is True

    # Bob has an older timestamp (> 1 sec behind server_modified)
    past_timestamp = (suivi.modified - datetime.timedelta(seconds=5)).isoformat()

    # 3. Bob attempts update with older timestamp -> HTTP 409 Conflict
    client.force_login(bob)
    res_conflict = client.patch(
        url,
        {
            "lettre_signe": True,
            "last_synced_modified": past_timestamp,
        },
        content_type="application/json",
    )
    assert res_conflict.status_code == status.HTTP_409_CONFLICT
    data = res_conflict.json()
    assert data["error"] == "CONCURRENT_MODIFICATION"
    assert "Alice Dubois" in data["message"]
    assert data["updated_by"] == "Alice Dubois"
    assert data["server_modified"] == suivi.modified.isoformat()

    suivi.refresh_from_db()
    assert suivi.lettre_signe is False

    # 4. Bob sends update with force=True -> HTTP 200
    res_force = client.patch(
        url,
        {
            "lettre_signe": True,
            "last_synced_modified": past_timestamp,
            "force": True,
        },
        content_type="application/json",
    )
    assert res_force.status_code == status.HTTP_200_OK
    suivi.refresh_from_db()
    assert suivi.lettre_signe is True
    assert suivi.updated_by == bob


@pytest.mark.django_db
@patch("backend.procedures.views.sync_laposte_tracking")
def test_refresh_laposte_tracking_permissions(mock_sync, client):
    team_a = Team.objects.create(name="Team LP A", siret="33333333333333", siren="333333333")
    team_b = Team.objects.create(name="Team LP B", siret="44444444444444", siren="444444444")
    owner = UserFactory(team=team_a)
    teammate = UserFactory(team=team_a)
    outsider = UserFactory(team=team_b)
    staff_user = UserFactory(is_staff=True)
    constatation = Constatation.objects.create(
        user=owner, team=team_a, commune="Nantes", is_draft=False
    )
    url = reverse("suivi-procedure-refresh-laposte-tracking", args=[constatation.id])
    res_anon = client.post(url)
    assert res_anon.status_code in [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN]
    client.force_login(outsider)
    res_outsider = client.post(url)
    assert res_outsider.status_code == status.HTTP_404_NOT_FOUND
    mock_sync.assert_not_called()
    client.force_login(owner)
    res_owner = client.post(url)
    assert res_owner.status_code == status.HTTP_200_OK
    client.force_login(teammate)
    res_teammate = client.post(url)
    assert res_teammate.status_code == status.HTTP_200_OK
    client.force_login(staff_user)
    res_staff = client.post(url)
    assert res_staff.status_code == status.HTTP_200_OK
    assert mock_sync.call_count == 3


@pytest.mark.django_db
@patch("backend.laposte.client.fetch_laposte_tracking")
def test_refresh_laposte_tracking_update_and_serialization(mock_api, client, settings):
    settings.LAPOSTE_API_KEY = "test-key"
    owner = UserFactory()
    client.force_login(owner)
    constatation = Constatation.objects.create(user=owner, commune="Bordeaux")
    suivi = constatation.suivi_procedure
    suivi.numero_suivi_lettre = "1A00915820380"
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
    url = reverse("suivi-procedure-refresh-laposte-tracking", args=[constatation.id])
    res = client.post(url)
    assert res.status_code == status.HTTP_200_OK
    assert res.data["laposte_statut_code"] == "DI1"
    assert res.data["laposte_statut_libelle"] == "Votre courrier a été distribué."
    assert res.data["laposte_est_final"] is True
    assert res.data["laposte_erreur"] == ""
    assert res.data["laposte_derniere_synchro"] is not None
    assert res.data["ar_statut"] == "distribue"
    assert res.data["ar_recu"] is False
    assert res.data["ar_presentation_date"] == "2026-03-04"
    assert res.data["lettre_envoyee_date"] == "2026-03-01"
    suivi.refresh_from_db()
    assert suivi.laposte_statut_code == "DI1"
    detail_url = reverse("suivi-procedure-detail", args=[constatation.id])
    res_patch = client.patch(
        detail_url,
        {"laposte_statut_code": "HACK", "laposte_erreur": "fake"},
        content_type="application/json",
    )
    assert res_patch.status_code == status.HTTP_200_OK
    suivi.refresh_from_db()
    assert suivi.laposte_statut_code == "DI1"
    assert suivi.laposte_erreur == ""


@pytest.mark.django_db
@patch("backend.procedures.views.sync_laposte_tracking")
def test_refresh_laposte_tracking_throttling_and_force(mock_sync, client):
    owner = UserFactory()
    client.force_login(owner)
    constatation = Constatation.objects.create(user=owner, commune="Toulouse")
    suivi = constatation.suivi_procedure
    suivi.numero_suivi_lettre = "1A00915820380"
    suivi.laposte_derniere_synchro = timezone.now() - datetime.timedelta(seconds=10)
    suivi.save()
    url = reverse("suivi-procedure-refresh-laposte-tracking", args=[constatation.id])
    res_throttled = client.post(url)
    assert res_throttled.status_code == status.HTTP_200_OK
    mock_sync.assert_not_called()
    res_force_body = client.post(url, {"force": True}, content_type="application/json")
    assert res_force_body.status_code == status.HTTP_200_OK
    mock_sync.assert_called_once_with(suivi, force=True)
    mock_sync.reset_mock()
    res_force_query = client.post(f"{url}?force=true")
    assert res_force_query.status_code == status.HTTP_200_OK
    mock_sync.assert_called_once_with(suivi, force=True)


@pytest.mark.django_db
def test_changing_tracking_number_resets_laposte_fields(client):
    owner = UserFactory()
    client.force_login(owner)
    constatation = Constatation.objects.create(user=owner, commune="Lille")
    suivi = constatation.suivi_procedure
    suivi.numero_suivi_lettre = "1A21112188080"
    suivi.laposte_statut_code = "DI1"
    suivi.laposte_statut_libelle = "Votre envoi a été distribué."
    suivi.laposte_statut_date = timezone.now()
    suivi.laposte_est_final = True
    suivi.laposte_derniere_synchro = timezone.now()
    suivi.laposte_erreur = ""
    suivi.save()
    detail_url = reverse("suivi-procedure-detail", args=[constatation.id])
    res = client.patch(
        detail_url,
        {"numero_suivi_lettre": "12345"},
        content_type="application/json",
    )
    assert res.status_code == status.HTTP_200_OK
    assert res.data["laposte_statut_code"] == ""
    assert res.data["laposte_statut_libelle"] == ""
    assert res.data["laposte_statut_date"] is None
    assert res.data["laposte_est_final"] is False
    assert res.data["laposte_derniere_synchro"] is None
    assert res.data["laposte_erreur"] == ""


@pytest.mark.django_db
def test_removing_tracking_number_keeps_manual_input_sent_with_it(client):
    user = UserFactory()
    client.force_login(user)
    suivi = Constatation.objects.create(user=user, commune="Lyon").suivi_procedure
    suivi.numero_suivi_lettre = "1A00915820380"
    suivi.laposte_statut_code = "DI1"
    suivi.laposte_est_final = True
    suivi.ar_statut = "distribue"
    suivi.ar_presentation_date = datetime.date(2026, 3, 4)
    suivi.lettre_envoyee_date = datetime.date(2026, 3, 1)
    suivi.ar_recu = True
    suivi.save()
    url = reverse("suivi-procedure-detail", args=[suivi.constatation_id])
    res = client.patch(
        url,
        data={"numero_suivi_lettre": "", "ar_statut": "refuse", "lettre_envoyee_date": None},
        content_type="application/json",
    )
    assert res.status_code == 200
    suivi.refresh_from_db()
    assert suivi.ar_statut == "refuse"
    assert suivi.ar_presentation_date is None
    assert suivi.lettre_envoyee_date is None
    assert suivi.ar_recu is True
