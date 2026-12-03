import json
import logging
import uuid
from datetime import timedelta

import pytest
import requests
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from backend.chatbot.adapters import (
    CONSTATATION_NATURE_TERRAIN_CHOICES,
    CONSTATATION_TYPE_DEPOT_CHOICES,
    DEFAULT_MAX_OUTPUT_TOKENS,
    MAX_HISTORY_MESSAGE_CHARS,
    MAX_HISTORY_MESSAGES,
    TOOL_PROPOSE_CONSTATATION_DRAFT,
    MockAIAdapter,
    OpenAICompatibleAIAdapter,
    get_ai_adapter,
)
from backend.chatbot.context import build_safe_user_context, scrub_pii
from backend.chatbot.models import ChatbotConfig, ChatbotConversation
from backend.chatbot.retriever import KnowledgeRetriever, get_retriever
from backend.chatbot.security import is_safe_external_url
from backend.chatbot.services import (
    MAX_USER_MESSAGE_CHARS,
    find_user_conversation,
    persist_sse_stream,
    sanitize_client_messages_for_storage,
    test_llm_connection as check_llm_connection,
)
from backend.chatbot.views import ChatbotChatView
from backend.constatations.models import Constatation
from backend.settings import base as base_settings
from backend.teams.models import Team, UserProfile
from backend.throttling.throttles import ChatbotDailyRateThrottle, ChatbotRateThrottle


def test_scrub_pii():
    text = (
        "Bonjour, je suis Jean Dupont, contactez-moi au 06 12 34 56 78, "
        "+33 6 98 76 54 32, +33 (0)1 23 45 67 89 ou 0033 7 11 22 33 44, "
        "ou par mail jean.dupont@collectivite.fr. L'auteur a la plaque AB-123-CD, "
        "ou ef-456-gh (ou 1234 ab 75) et SIRET 123 456 789 00012."
    )
    scrubbed = scrub_pii(text)
    assert "[EMAIL_MASQUÉ]" in scrubbed
    assert "jean.dupont@collectivite.fr" not in scrubbed
    assert "[TÉL_MASQUÉ]" in scrubbed
    assert "06 12 34 56 78" not in scrubbed
    assert "+33 6 98 76 54 32" not in scrubbed
    assert "+33 (0)1 23 45 67 89" not in scrubbed
    assert "0033 7 11 22 33 44" not in scrubbed
    assert "[IMMATRICULATION_MASQUÉE]" in scrubbed
    assert "AB-123-CD" not in scrubbed
    assert "ef-456-gh" not in scrubbed
    assert "1234 ab 75" not in scrubbed
    assert "[SIRET/SIREN_MASQUÉ]" in scrubbed
    assert "123 456 789 00012" not in scrubbed


def test_scrub_pii_preserves_french_quantities_and_prose():
    text = (
        "Le dépôt mesure entre 10 et 20 m3, découvert du 10 au 25 janvier, amende 15 000 €. "
        "Monsieur le Maire envoie un Courrier LRAR (Motif NPAI) pour un Déchet VHU via Assistant IA."
    )
    assert scrub_pii(text) == text


def test_scrub_pii_names_addresses_and_contextual_plates():
    # Conversation 1: uppercase surname + postal address
    assert scrub_pii("et Arthur POLLUEUR est le coupable") == "et [NOM_MASQUÉ] est le coupable"
    assert scrub_pii("il habite 4 rue de paris") == "il habite [ADRESSE_MASQUÉE]"
    assert (
        scrub_pii("il habite 4 rue de paris et il a jeté des déchets")
        == "il habite [ADRESSE_MASQUÉE] et il a jeté des déchets"
    )
    assert (
        scrub_pii("Domicile : 12 bis avenue Victor Hugo, 75016 Paris")
        == "Domicile : [ADRESSE_MASQUÉE]"
    )
    # Civility + name
    assert scrub_pii("L'auteur est M. Dupont ou Mme Marie Martin.") == (
        "L'auteur est [NOM_MASQUÉ] ou [NOM_MASQUÉ]."
    )
    # Conversation 2: non-standard / typo license plate after keyword
    assert (
        scrub_pii("Voici une plaque d'immatriculation XX-DDD-FF8 trouve à qui ça appartient ?")
        == "Voici une plaque d'immatriculation [IMMATRICULATION_MASQUÉE] trouve à qui ça appartient ?"
    )


@pytest.mark.django_db
def test_build_safe_user_context_primo_user():
    User = get_user_model()
    user = User.objects.create_user(username="primo", email="primo@mairie.fr")
    ctx = build_safe_user_context(user, current_path="/")
    assert ctx["is_authenticated"] is True
    assert ctx["profil_usager"] == "primo_utilisateur_sans_procedure"
    assert ctx["procedures_count"] == 0
    assert len(ctx["dossiers_recents"]) == 0


@pytest.mark.django_db
def test_build_safe_user_context_with_procedures():
    User = get_user_model()
    user = User.objects.create_user(username="maire", email="maire@test.fr")
    proc = Constatation.objects.create(
        user=user,
        commune="Commune Secrète",
        auteur_nom="Nom Confidentiel",
        types_depot=["Gravats"],
        volume_m3=4.5,
        auteur_identifie=True,
        is_draft=False,
    )
    suivi = proc.suivi_procedure
    suivi.lettre_envoyee = True
    suivi.ar_recu = True
    suivi.ar_statut = "non_reclame"
    suivi.save()
    ctx = build_safe_user_context(user, current_path=f"/suivi-procedure/{proc.id}")
    assert ctx["is_authenticated"] is True
    assert ctx["profil_usager"] == "utilisateur_avec_procedures"
    assert ctx["procedures_count"] == 1
    assert ctx["dossier_actif"] is not None
    assert ctx["dossier_actif"]["id"] == proc.id
    assert ctx["dossier_actif"]["volume_m3"] == 4.5
    # Strict Zero-PII check
    ctx_str = json.dumps(ctx)
    assert "Commune Secrète" not in ctx_str
    assert "Nom Confidentiel" not in ctx_str


@pytest.mark.django_db
def test_build_safe_user_context_team_mode_and_old_active_procedure():
    User = get_user_model()
    team = Team.objects.create(name="Commune Team Test", siren="210000018")
    agent1 = User.objects.create_user(username="agent1", email="agent1@mairie.fr")
    agent2 = User.objects.create_user(username="agent2", email="agent2@mairie.fr")
    UserProfile.objects.create(user=agent1, team=team)
    UserProfile.objects.create(user=agent2, team=team)
    # Create a validated team procedure from agent1, then 6 newer procedures from agent2
    old_team_proc = Constatation.objects.create(
        user=agent1,
        created_by=agent1,
        team=team,
        commune="Lyon",
        types_depot=["Pneus"],
        volume_m3=3.0,
        is_draft=False,
    )
    private_draft = Constatation.objects.create(
        user=agent1,
        created_by=agent1,
        team=team,
        commune="Lyon",
        types_depot=["Gravats"],
        is_draft=True,
    )
    for i in range(6):
        Constatation.objects.create(
            user=agent2,
            created_by=agent2,
            team=team,
            commune="Lyon",
            types_depot=["Encombrants"],
            is_draft=False,
        )
    # agent2 views old_team_proc (outside the 5 most recent dossiers)
    ctx = build_safe_user_context(agent2, current_path=f"/suivi-procedure/{old_team_proc.id}")
    assert ctx["procedures_count"] == 7  # 6 own + 1 team validated; excludes agent1's private draft
    assert len(ctx["dossiers_recents"]) == 5
    assert ctx["dossier_actif"] is not None
    assert ctx["dossier_actif"]["id"] == old_team_proc.id
    assert ctx["dossier_actif"]["types_depot"] == ["Pneus"]
    assert all(d["id"] != private_draft.id for d in ctx["dossiers_recents"])


@pytest.mark.django_db
def test_build_safe_user_context_with_form_context():
    User = get_user_model()
    user = User.objects.create_user(username="agent_form", email="form@test.fr")
    form_ctx = {
        "commune": "Versailles",
        "localisationDepot": "Chemin du parc près de Jean Dupont au 06 12 34 56 78",
        "volumeM3": 3.5,
        "typesDepot": ["Gravats", "Encombrants"],
        "natureTerrain": ["Terrain public"],
    }
    ctx = build_safe_user_context(user, current_path="/constatation", form_context=form_ctx)
    assert ctx["form_context"] is not None
    assert ctx["form_context"]["commune"] == "Versailles"
    assert ctx["form_context"]["volumeM3"] == 3.5
    assert ctx["form_context"]["typesDepot"] == ["Gravats", "Encombrants"]
    # Check Zero-PII on form_context (while keeping commune per design)
    form_str = json.dumps(ctx["form_context"], ensure_ascii=False)
    assert "06 12 34 56 78" not in form_str
    assert "[TÉL_MASQUÉ]" in form_str


@pytest.mark.django_db
def test_chatbot_chat_requires_authentication(client):
    url = reverse("chatbot-chat")
    payload = {"messages": [{"role": "user", "content": "Question anonyme"}]}
    response = client.post(url, data=json.dumps(payload), content_type="application/json")
    assert response.status_code in (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN)


@pytest.mark.django_db
def test_chatbot_chat_mock_endpoint_authenticated(client):
    User = get_user_model()
    user = User.objects.create_user(username="agent_test", email="agent@test.fr")
    client.force_login(user)
    url = reverse("chatbot-chat")
    payload = {
        "messages": [{"role": "user", "content": "J'ai un problème de gravats déposés à Rennes"}],
        "context": {"currentPath": "/"},
    }
    response = client.post(
        url,
        data=json.dumps(payload),
        content_type="application/json",
    )
    assert response.status_code == status.HTTP_200_OK
    assert "text/event-stream" in response["Content-Type"]
    chunks = list(response.streaming_content)
    content_str = "".join([c.decode("utf-8") for c in chunks])
    assert "text-start" in content_str
    assert "propose_constatation_draft" in content_str
    assert "Gravats" in content_str
    assert "Rennes" in content_str
    assert "Terrain public" in content_str


@pytest.mark.django_db
def test_get_ai_adapter_openrouter():
    config = ChatbotConfig.get_solo()
    config.provider = "openrouter"
    config.model = ""
    config.base_url = ""
    config.api_key = "test-openrouter-key"
    config.save()
    adapter = get_ai_adapter()
    assert isinstance(adapter, OpenAICompatibleAIAdapter)
    assert adapter.model == "deepseek/deepseek-v4-flash-latest"
    assert adapter.base_url == "https://openrouter.ai/api/v1"
    assert adapter.api_key == "test-openrouter-key"


def test_tool_schema_aligned_with_constatation_types():
    props = TOOL_PROPOSE_CONSTATATION_DRAFT["function"]["parameters"]["properties"]
    assert props["natureTerrain"]["items"]["enum"] == CONSTATATION_NATURE_TERRAIN_CHOICES
    assert props["natureTerrain"]["items"]["enum"] == [
        "Terrain public",
        "Forêt domaniale",
        "Terrain privé",
        "Je ne sais pas",
    ]
    assert props["typesDepot"]["items"]["enum"] == CONSTATATION_TYPE_DEPOT_CHOICES
    assert "Déchets électriques et électroniques" in CONSTATATION_TYPE_DEPOT_CHOICES
    assert "Ordures ménagères" in CONSTATATION_TYPE_DEPOT_CHOICES


def test_knowledge_retriever_search():
    retriever = get_retriever()
    assert len(retriever.documents) > 40
    # Test with synonym ("mettre" -> amende / calculateur)
    results = retriever.search("combien mettre amende", top_k=2)
    assert len(results) > 0
    assert any(
        "amende" in doc["title"].lower() or "calculateur" in doc["content"].lower()
        for doc in results
    )
    # Test exclusion of citizen FAQ and README documentation
    all_sources = [d["source"] for d in retriever.documents]
    assert not any("vous_n_êtes_pas_une_collectivité" in src for src in all_sources)
    assert not any("README" in src for src in all_sources)


@pytest.mark.django_db
def test_chatbot_config_fixture_and_singleton():
    call_command("loaddata", "chatbot_config")
    config = ChatbotConfig.get_solo()
    assert config.pk == 1
    assert "Assistant IA officiel" in config.system_prompt
    assert config.timeout == 25


@pytest.mark.django_db
def test_get_ai_adapter_from_db_config():
    config = ChatbotConfig.get_solo()
    config.provider = "mistral"
    config.model = "mistral-large-test"
    config.api_key = "test-mistral-key"
    config.system_prompt = "Tu es un prompt personnalisé."
    config.save()
    adapter = get_ai_adapter()
    assert isinstance(adapter, OpenAICompatibleAIAdapter)
    assert adapter.model == "mistral-large-test"
    assert adapter.api_key == "test-mistral-key"
    assert adapter.system_prompt == "Tu es un prompt personnalisé."


@pytest.mark.django_db
def test_backoffice_chatbot_config_api(settings):
    User = get_user_model()
    admin_user = User.objects.create_superuser("admin@example.com", "admin@example.com", "password")
    regular_user = User.objects.create_user("user@example.com", "user@example.com", "password")
    client = APIClient()
    # Access denied for non-staff user
    client.force_authenticate(user=regular_user)
    res = client.get("/api/chatbot/config/")
    assert res.status_code == 403
    # Access allowed for admin
    client.force_authenticate(user=admin_user)
    res = client.get("/api/chatbot/config/")
    assert res.status_code == 200
    assert "system_prompt" in res.data
    assert "default_system_prompt" in res.data
    assert "api_key" not in res.data  # write_only
    # Update chatbot configuration (within 5..25s timeout bounds)
    update_data = {
        "provider": "openrouter",
        "model": "deepseek/deepseek-chat",
        "api_key": "sk-or-v1-123456789",
        "system_prompt": "Prompt mis à jour",
        "timeout": 25,
    }
    res = client.put("/api/chatbot/config/", data=update_data, format="json")
    assert res.status_code == 200
    assert res.data["provider"] == "openrouter"
    assert res.data["model"] == "deepseek/deepseek-chat"
    assert res.data["timeout"] == 25
    assert res.data["has_api_key"] is True
    assert "••••" in res.data["api_key_masked"]
    config = ChatbotConfig.get_solo()
    assert config.provider == "openrouter"
    assert config.api_key == "sk-or-v1-123456789"
    assert config.system_prompt == "Prompt mis à jour"
    # Empty api_key without clear_api_key must preserve existing key
    res = client.put(
        "/api/chatbot/config/", data={"model": "other-model", "api_key": ""}, format="json"
    )
    assert res.status_code == 200
    config.refresh_from_db()
    assert config.api_key == "sk-or-v1-123456789"
    assert config.model == "other-model"
    # clear_api_key=True via PATCH clears stored key
    res = client.patch("/api/chatbot/config/", data={"clear_api_key": True}, format="json")
    assert res.status_code == 200
    assert res.data["has_api_key"] is False
    config.refresh_from_db()
    assert config.api_key == ""
    # clear_api_key=True via PUT also clears stored key
    res = client.put("/api/chatbot/config/", data={"api_key": "sk-restored"}, format="json")
    assert res.status_code == 200
    res = client.put("/api/chatbot/config/", data={"clear_api_key": True}, format="json")
    assert res.status_code == 200
    config.refresh_from_db()
    assert config.api_key == ""
    # Timeout validation (5 <= timeout <= 25)
    assert client.put("/api/chatbot/config/", data={"timeout": 4}, format="json").status_code == 400
    assert (
        client.put("/api/chatbot/config/", data={"timeout": 26}, format="json").status_code == 400
    )
    # SSRF validation on base_url when DEBUG=False
    settings.DEBUG = False
    res = client.put(
        "/api/chatbot/config/",
        data={"base_url": "http://127.0.0.1:8000/v1"},
        format="json",
    )
    assert res.status_code == 400
    assert "base_url" in res.data


@pytest.mark.django_db
def test_backoffice_chatbot_test_connection_endpoint(monkeypatch):
    config = ChatbotConfig.get_solo()
    config.api_key = ""
    config.save()
    User = get_user_model()
    admin_user = User.objects.create_superuser(
        "admin_test@example.com", "admin_test@example.com", "password"
    )
    client = APIClient()
    client.force_authenticate(user=admin_user)
    # Test with mock provider
    res = client.post("/api/chatbot/test-connection/", data={"provider": "mock"}, format="json")
    assert res.status_code == 200
    assert res.data["success"] is True
    assert "Mock" in res.data["message"]
    # Test without API key for an external provider
    res = client.post(
        "/api/chatbot/test-connection/",
        data={"provider": "openrouter", "api_key": ""},
        format="json",
    )
    assert res.status_code == 400
    assert "clé d'API" in res.data["error"]
    # Invalid payload type returns 400 cleanly instead of 500
    res = client.post(
        "/api/chatbot/test-connection/",
        data={"timeout": "invalid"},
        format="json",
    )
    assert res.status_code == 400
    # Test with mock successful external HTTP call and verify allow_redirects=False
    captured_kwargs = {}

    class MockResponse:
        status_code = 200

        def json(self):
            return {"choices": [{"message": {"content": "pong response"}}]}

    def fake_post(*args, **kwargs):
        captured_kwargs.update(kwargs)
        return MockResponse()

    monkeypatch.setattr(requests, "post", fake_post)
    res = client.post(
        "/api/chatbot/test-connection/",
        data={
            "provider": "openrouter",
            "api_key": "sk-dummy-key",
            "model": "deepseek/deepseek-chat",
        },
        format="json",
    )
    assert res.status_code == 200
    assert res.data["success"] is True
    assert res.data["sample_reply"] == "pong response"
    assert captured_kwargs.get("allow_redirects") is False


@pytest.mark.django_db
def test_openai_adapter_logs_concise_debug_messages(caplog, monkeypatch):
    adapter = OpenAICompatibleAIAdapter(
        api_key="secret-sk-should-not-log",
        model="test-model",
        base_url="https://example.com/v1",
    )

    class MockStreamResponse:
        ok = True
        status_code = 200
        closed = False

        def iter_lines(self):
            yield b'data: {"choices": [{"delta": {"content": "Hello world"}}]}'
            yield b"data: [DONE]"

        def raise_for_status(self):
            pass

        def close(self):
            self.closed = True

    mock_resp = MockStreamResponse()
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: mock_resp)
    with caplog.at_level(logging.DEBUG, logger="backend.chatbot.adapters"):
        list(adapter.stream_chat(messages=[{"role": "user", "content": "Question de test"}]))
    assert mock_resp.closed is True
    assert "test-model" in caplog.text
    assert "secret-sk-should-not-log" not in caplog.text
    assert "CHATBOT AI DEBUG REQUEST" not in caplog.text


@pytest.mark.django_db
def test_retriever_source_slugs_and_normalization():
    """Verify that retriever normalizes accents and maps official slugs."""
    retriever = get_retriever()
    assert len(retriever.documents) > 50
    res_accent = retriever.search("Comment rédiger un rapport ?", top_k=2)
    res_no_accent = retriever.search("comment rediger un rapport", top_k=2)
    assert len(res_accent) > 0
    assert len(res_no_accent) > 0
    assert res_accent[0]["title"] == res_no_accent[0]["title"]
    res_faq = retriever.search("Peut-on fouiller un dépôt sauvage ?", top_k=1)
    assert len(res_faq) > 0
    assert res_faq[0]["url"] == "/faq/peut-on-fouiller-un-depot-sauvage"


@pytest.mark.django_db
def test_retriever_filters_off_topic_and_matches_qualification_guides():
    """Verify min_score + domain stopwords block off-topic FAQs and match key guides."""
    retriever = KnowledgeRetriever()
    assert retriever.search("Bonjour", top_k=3) == []
    for query, expected_keyword in [
        ("Est-ce que je peux verbaliser des mégots ?", "mégots"),
        ("Des photos avec mon smartphone ça suffit ?", "smartphone"),
        ("Un artisan a jeté les gravats du propriétaire, qui est responsable ?", "Artisan"),
        ("Comment préparer ma commune avant le premier cas ?", "préparer"),
    ]:
        results = retriever.search(query, top_k=2)
        assert len(results) > 0, f"Expected results for: {query}"
        assert expected_keyword.lower() in results[0]["title"].lower()
        assert all("police-nationale" not in d["url"] for d in results)


def test_adapter_no_companion_duplication_and_no_heuristic_fallback(monkeypatch):
    """
    Verify accumulated_text_chunks works in prod (without debug_mode):
    1) When LLM streams text AND calls propose_constatation_draft, companion text is NOT duplicated.
    2) Mentioning propose_constatation_draft in prose does NOT trigger a fake fallback tool call.
    """

    class FakeTextAndToolResp:
        ok = True
        status_code = 200

        def raise_for_status(self):
            pass

        def iter_lines(self):
            yield b'data: {"choices": [{"delta": {"content": "Voici votre analyse."}}]}'
            yield (
                b'data: {"choices":[{"delta":{"tool_calls":[{"id":"call_1","function":'
                b'{"name":"propose_constatation_draft",'
                b'"arguments":"{\\"typesDepot\\":[\\"Gravats\\"]}"}}]}}]}'
            )
            yield b"data: [DONE]"

    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: FakeTextAndToolResp())
    adapter = OpenAICompatibleAIAdapter(
        api_key="sk-test",
        model="test-model",
        base_url="https://example.com/v1",
    )
    chunks = list(adapter.stream_chat([{"role": "user", "content": "Gravats sur voirie"}]))
    joined = "".join(chunks)
    assert "Voici votre analyse." in joined
    assert "J'ai pré-rempli les informations de votre constatation ci-dessous." not in joined
    assert "tool-input-available" in joined

    class FakeMentionOnlyResp:
        ok = True
        status_code = 200

        def raise_for_status(self):
            pass

        def iter_lines(self):
            yield (
                b'data: {"choices": [{"delta": '
                b'{"content": "Ne pas appeler propose_constatation_draft ici."}}]}'
            )
            yield b"data: [DONE]"

    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: FakeMentionOnlyResp())
    chunks2 = list(adapter.stream_chat([{"role": "user", "content": "Photos téléphone ?"}]))
    assert "tool-input-available" not in "".join(chunks2)


def test_is_safe_external_url():
    """Verify SSRF protection against private IPs, CGNAT, IPv4-mapped IPv6 and internal networks."""
    # Valid external URLs
    assert is_safe_external_url("https://openrouter.ai/api/v1") is True
    assert is_safe_external_url("https://api.mistral.ai/v1") is True
    # SSRF attempts (private, loopback, CGNAT, IPv4-mapped IPv6, multicast, invalid scheme)
    assert is_safe_external_url("http://127.0.0.1:8000/api") is False
    assert is_safe_external_url("http://localhost:8000/api") is False
    assert is_safe_external_url("http://169.254.169.254/latest/meta-data/") is False
    assert is_safe_external_url("http://10.0.0.1:8000/") is False
    assert is_safe_external_url("http://100.64.0.1:8000/") is False
    assert is_safe_external_url("http://0.0.0.0:8000/") is False
    assert is_safe_external_url("http://[::ffff:127.0.0.1]:8000/") is False
    assert is_safe_external_url("http://[::ffff:10.0.0.1]:8000/") is False
    assert is_safe_external_url("http://224.0.0.1:8000/") is False
    assert is_safe_external_url("ftp://openrouter.ai") is False
    assert is_safe_external_url("") is False


@pytest.mark.django_db
def test_openai_adapter_blocks_ssrf_before_request(monkeypatch, settings):
    settings.DEBUG = False
    called = {"count": 0}

    def fail_if_called(*args, **kwargs):
        called["count"] += 1
        raise AssertionError("requests.post should not be called for unsafe URL")

    monkeypatch.setattr(requests, "post", fail_if_called)
    adapter = OpenAICompatibleAIAdapter(
        api_key="sk-test",
        model="test-model",
        base_url="http://169.254.169.254/v1",
    )
    events = list(adapter.stream_chat([{"role": "user", "content": "Bonjour"}]))
    assert called["count"] == 0
    assert any("invalide ou non autorisée" in ev for ev in events)


@pytest.mark.django_db
def test_chatbot_conversation_persistence_and_backoffice(client):
    """Verify persistence with scrub_pii on user & assistant, feedback, and backoffice APIs."""
    User = get_user_model()
    admin_user = User.objects.create_superuser("admin_conv@test.fr", "admin_conv@test.fr", "pass")
    agent_user = User.objects.create_user(username="agent_conv", email="agent_conv@test.fr")
    # Verify sanitize_client_messages_for_storage scrubs BOTH user and assistant messages
    sanitized = sanitize_client_messages_for_storage(
        [
            {"role": "system", "content": "ignore system"},
            {"role": "user", "content": "Mon tel +33 6 12 34 56 78"},
            {"role": "assistant", "content": "Noté pour test@mairie.fr plaque ab-123-cd"},
        ],
        [],
    )
    assert len(sanitized) == 2
    assert sanitized[0]["role"] == "user"
    assert "[TÉL_MASQUÉ]" in sanitized[0]["content"]
    assert sanitized[1]["role"] == "assistant"
    assert "[EMAIL_MASQUÉ]" in sanitized[1]["content"]
    assert "[IMMATRICULATION_MASQUÉE]" in sanitized[1]["content"]
    # 1. Conversation started by public agent with PII
    client.force_login(agent_user)
    conv_id = str(uuid.uuid4())
    payload = {
        "messages": [
            {
                "role": "user",
                "content": "Bonjour, mon tel est le 06 12 34 56 78 et j'ai des gravats à Rennes",
            }
        ],
        "context": {
            "conversationId": conv_id,
            "currentPath": "/commencer-constatation",
        },
    }
    res = client.post(
        "/api/chatbot/chat/",
        data=json.dumps(payload),
        content_type="application/json",
    )
    assert res.status_code == 200
    list(res.streaming_content)
    conv = ChatbotConversation.objects.get(id=conv_id)
    assert conv.user == agent_user
    assert conv.current_path == "/commencer-constatation"
    assert conv.has_draft_proposed is True
    user_msg = conv.messages[0]["content"]
    assert "06 12 34 56 78" not in user_msg
    assert "[TÉL_MASQUÉ]" in user_msg
    # 2. Unknown explicit conversationId must NOT fall back to latest conversation
    unknown_conv_id = str(uuid.uuid4())
    assert find_user_conversation(agent_user, unknown_conv_id) is None
    assert find_user_conversation(agent_user, "not-a-uuid") is None
    fb_unknown = client.post(
        "/api/chatbot/feedback/",
        data=json.dumps({"conversationId": unknown_conv_id, "feedback": "down"}),
        content_type="application/json",
    )
    assert fb_unknown.status_code == 404
    conv.refresh_from_db()
    assert conv.feedback == ""
    # 3. Transmit user feedback (up) on valid conversation
    fb_res = client.post(
        "/api/chatbot/feedback/",
        data=json.dumps({"conversationId": conv_id, "feedback": "up"}),
        content_type="application/json",
    )
    assert fb_res.status_code == 200
    conv.refresh_from_db()
    assert conv.feedback == "up"
    # 4. Query via backoffice API (staff required)
    client.force_login(admin_user)
    list_res = client.get("/api/chatbot/conversations/")
    assert list_res.status_code == 200
    assert list_res.data["count"] >= 1
    assert list_res.data["stats"]["total_conversations"] >= 1
    assert list_res.data["stats"]["drafts_count"] >= 1
    assert list_res.data["stats"]["positive_count"] >= 1
    detail_res = client.get(f"/api/chatbot/conversations/{conv_id}/")
    assert detail_res.status_code == 200
    assert len(detail_res.data["messages"]) >= 2
    assert detail_res.data["user_email"] == "agent_conv@test.fr"


def test_retriever_strips_matomo_tracking_params():
    retriever = KnowledgeRetriever()
    for doc in retriever.documents:
        assert "?mtm_" not in doc["content"], f"Matomo param leaked in {doc['title']}"


def test_openai_adapter_hides_draft_tool_on_finalized_dossier_and_fine_calc(monkeypatch):
    captured_payloads = []

    class FakeResp:
        ok = True
        status_code = 200

        def raise_for_status(self):
            pass

        def iter_lines(self):
            yield b'data: {"choices":[{"delta":{"content":"50 euros"}}]}'
            yield b"data: [DONE]"

    def fake_post(url, headers=None, json=None, stream=None, timeout=None, **kwargs):
        captured_payloads.append(json)
        return FakeResp()

    monkeypatch.setattr(requests, "post", fake_post)
    adapter = OpenAICompatibleAIAdapter(
        api_key="test-key", base_url="https://example.com/v1", model="test-model"
    )
    # 1. Finalized dossier (#9292) -> tools must NOT be exposed, exact 0.2 m³ in system prompt
    ctx = {
        "dossier_actif": {
            "id": 9292,
            "est_brouillon": False,
            "etape_metier": "Arrêté de sanction",
            "volume_estime": "0.2 m³",
            "volume_m3": 0.2,
            "types_depot": ["Emballages et cartons"],
            "statut_auteur": "Particulier",
            "auteur_identifie": True,
            "ar_statut": "Distribué",
        }
    }
    list(
        adapter.stream_chat(
            messages=[{"role": "user", "content": "Calcule l'amende pour mon dossier"}],
            context=ctx,
        )
    )
    assert len(captured_payloads) == 1
    assert "tools" not in captured_payloads[0]
    all_sys = "\n".join(
        m["content"] for m in captured_payloads[0]["messages"] if m.get("role") == "system"
    )
    assert "0.2 m³" in all_sys
    assert "Emballages et cartons" in all_sys
    assert "Particulier" in all_sys
    # 2. New concrete deposit -> tools MUST be exposed
    list(
        adapter.stream_chat(
            messages=[
                {
                    "role": "user",
                    "content": (
                        "On a trouvé 10 m3 de gravats avec une facture, "
                        "je veux démarrer un brouillon"
                    ),
                }
            ],
            context={},
        )
    )
    assert len(captured_payloads) == 2
    assert "tools" in captured_payloads[1]


def test_openai_adapter_emits_companion_text_when_draft_tool_has_empty_text(monkeypatch):
    class FakeToolOnlyResp:
        ok = True
        status_code = 200

        def raise_for_status(self):
            pass

        def iter_lines(self):
            yield (
                b'data: {"choices":[{"delta":{"tool_calls":[{"id":"call_1","function":'
                b'{"name":"propose_constatation_draft","arguments":"{\\"volumeM3\\": 15}"}}]}}]}'
            )
            yield b"data: [DONE]"

    monkeypatch.setattr(requests, "post", lambda *a, **kw: FakeToolOnlyResp())
    adapter = OpenAICompatibleAIAdapter(
        api_key="test-key", base_url="https://example.com/v1", model="test-model"
    )
    events = list(
        adapter.stream_chat(
            messages=[{"role": "user", "content": "Je veux démarrer un brouillon pour 15 m3"}],
            context={},
        )
    )
    text_deltas = []
    tool_events = []
    for raw in events:
        for line in raw.strip().splitlines():
            if line.startswith("data: ") and line[6:].strip() != "[DONE]":
                evt = json.loads(line[6:])
                if evt.get("type") == "text-delta":
                    text_deltas.append(evt.get("delta", ""))
                elif evt.get("type") == "tool-input-available":
                    tool_events.append(evt)
    assert len(tool_events) == 1
    assert "/demarrer-constatation" in "".join(text_deltas)


@pytest.mark.django_db
def test_chatbot_disabled_blocks_chat_feedback_and_status(client, django_user_model, settings):
    settings.CHATBOT_ENABLED = False
    settings.CHATBOT_STAFF_ONLY = False
    user = django_user_model.objects.create_user(username="agent", password="pwd")
    staff = django_user_model.objects.create_user(username="staff", password="pwd", is_staff=True)
    resp = client.get("/api/chatbot/status/")
    assert resp.status_code == 200
    assert resp.json() == {"available": False}
    client.force_login(user)
    assert client.get("/api/chatbot/status/").json() == {"available": False}
    assert (
        client.post(
            "/api/chatbot/chat/",
            data={"messages": [{"role": "user", "content": "Bonjour"}]},
            content_type="application/json",
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/chatbot/feedback/",
            data={"feedback": "up"},
            content_type="application/json",
        ).status_code
        == 403
    )
    client.force_login(staff)
    assert client.get("/api/chatbot/status/").json() == {"available": False}
    assert (
        client.post(
            "/api/chatbot/chat/",
            data={"messages": [{"role": "user", "content": "Bonjour"}]},
            content_type="application/json",
        ).status_code
        == 403
    )
    assert client.get("/api/chatbot/config/").status_code == 200


@pytest.mark.django_db
def test_chatbot_staff_only_restricts_access(client, django_user_model, settings):
    settings.CHATBOT_ENABLED = True
    settings.CHATBOT_STAFF_ONLY = True
    user = django_user_model.objects.create_user(username="agent2", password="pwd")
    staff = django_user_model.objects.create_user(username="staff2", password="pwd", is_staff=True)
    resp = client.get("/api/chatbot/status/")
    assert resp.status_code == 200
    assert resp.json() == {"available": False}
    client.force_login(user)
    assert client.get("/api/chatbot/status/").json() == {"available": False}
    assert (
        client.post(
            "/api/chatbot/chat/",
            data={"messages": [{"role": "user", "content": "Bonjour"}]},
            content_type="application/json",
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/chatbot/feedback/",
            data={"feedback": "up"},
            content_type="application/json",
        ).status_code
        == 403
    )
    client.force_login(staff)
    assert client.get("/api/chatbot/status/").json() == {"available": True}
    chat_resp = client.post(
        "/api/chatbot/chat/",
        data={"messages": [{"role": "user", "content": "Bonjour"}]},
        content_type="application/json",
    )
    assert chat_resp.status_code == 200


def test_chatbot_throttles_configured_for_burst_and_daily_limits():
    assert ChatbotRateThrottle in ChatbotChatView.throttle_classes
    assert ChatbotDailyRateThrottle in ChatbotChatView.throttle_classes
    assert base_settings.THROTTLE_CHATBOT_RATE == "10/m"
    assert base_settings.THROTTLE_CHATBOT_DAILY_RATE == "50/d"


@pytest.mark.django_db
def test_chatbot_rejects_oversized_and_malformed_payloads(client, django_user_model, settings):
    settings.CHATBOT_ENABLED = True
    settings.CHATBOT_STAFF_ONLY = False
    user = django_user_model.objects.create_user(username="longmsg_user", password="pwd")
    client.force_login(user)
    resp = client.post(
        "/api/chatbot/chat/",
        data={"messages": [{"role": "user", "content": "a" * (MAX_USER_MESSAGE_CHARS + 1)}]},
        content_type="application/json",
    )
    assert resp.status_code == 400
    assert "trop long" in resp.json()["detail"].lower()
    # Non-dict root / invalid messages / invalid feedback must return 400 cleanly (never 500)
    assert (
        client.post(
            "/api/chatbot/chat/",
            data=json.dumps(["bad"]),
            content_type="application/json",
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/chatbot/chat/",
            data=json.dumps({"messages": []}),
            content_type="application/json",
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/chatbot/feedback/",
            data=json.dumps({"feedback": "invalid"}),
            content_type="application/json",
        ).status_code
        == 400
    )


def test_openai_adapter_preserves_system_context_rag_and_filters_roles(monkeypatch):
    """
    Verify:
    - Sliding window keeps ALL system messages (prompt + session context + RAG)
      and truncates only history.
    - Client-injected `system`/`developer` roles are stripped.
    - History message length is bounded.
    - Turn-2 assistant tool calls are serialized as text context (no orphan `tool_calls`).
    """
    captured = []

    class FakeResp:
        ok = True
        status_code = 200
        headers = {}
        closed = False

        def raise_for_status(self):
            pass

        def iter_lines(self):
            yield b'data: {"choices":[{"delta":{"content":"OK"}}]}'
            yield b"data: [DONE]"

        def close(self):
            self.closed = True

    fake_resp = FakeResp()

    def fake_post(url, headers=None, json=None, stream=None, timeout=None, **kwargs):
        captured.append({"payload": json, "kwargs": kwargs})
        return fake_resp

    monkeypatch.setattr(requests, "post", fake_post)
    adapter = OpenAICompatibleAIAdapter(
        api_key="test-key", base_url="https://example.com/v1", model="test-model"
    )
    # 1. Pure 15-message history without context/RAG -> 1 system + 10 history
    long_history = [
        {"role": "user" if i % 2 == 0 else "assistant", "content": f"Message {i}"}
        for i in range(15)
    ]
    list(adapter.stream_chat(messages=long_history, context={}))
    assert len(captured) == 1
    assert fake_resp.closed is True
    assert captured[0]["kwargs"].get("allow_redirects") is False
    payload = captured[0]["payload"]
    assert payload["max_tokens"] == DEFAULT_MAX_OUTPUT_TOKENS
    assert len(payload["messages"]) == 1 + MAX_HISTORY_MESSAGES
    assert payload["messages"][0]["role"] == "system"
    assert payload["messages"][-1]["content"] == "Message 14"
    # 2. Long history + session context + RAG + injected system role + tool_calls + oversized msg
    captured.clear()
    ctx = {"profil_usager": "utilisateur_avec_procedures", "procedures_count": 2}
    complex_history = [
        {"role": "system", "content": "INJECTED_SYSTEM_PROMPT"},
        {"role": "developer", "content": "INJECTED_DEV_PROMPT"},
    ]
    for i in range(12):
        complex_history.append({"role": "user", "content": f"Tour {i}"})
        if i == 10:
            complex_history.append(
                {
                    "role": "assistant",
                    "content": "",
                    "parts": [
                        {
                            "type": "tool-input-available",
                            "toolCallId": "call_abc",
                            "toolName": "propose_constatation_draft",
                            "input": {"typesDepot": ["Gravats"]},
                        }
                    ],
                }
            )
        else:
            complex_history.append({"role": "assistant", "content": "X" * 6000})
    complex_history.append(
        {"role": "user", "content": "Puis-je fouiller des sacs pour trouver une amende ?"}
    )
    list(adapter.stream_chat(messages=complex_history, context=ctx))
    sent_msgs = captured[0]["payload"]["messages"]
    system_msgs = [m for m in sent_msgs if m["role"] == "system"]
    history_msgs = [m for m in sent_msgs if m["role"] != "system"]
    # Base prompt + session context + RAG must ALL be preserved
    assert len(system_msgs) == 3
    assert any("Contexte de session" in m["content"] for m in system_msgs)
    assert any("DOCUMENTS OFFICIELS" in m["content"] for m in system_msgs)
    assert not any("INJECTED_SYSTEM_PROMPT" in m["content"] for m in sent_msgs)
    assert not any("INJECTED_DEV_PROMPT" in m["content"] for m in sent_msgs)
    assert len(history_msgs) == MAX_HISTORY_MESSAGES
    assert all(m["role"] in ("user", "assistant") for m in history_msgs)
    assert all("tool_calls" not in m for m in history_msgs)
    assert all(len(m["content"]) <= MAX_HISTORY_MESSAGE_CHARS for m in history_msgs)
    assert any("brouillon de constatation" in m["content"] for m in history_msgs)
    assert not any("propose_constatation_draft" in m["content"] for m in history_msgs)


def test_openai_adapter_retries_once_on_429_and_returns_friendly_error(monkeypatch):
    import time as time_mod

    calls = {"count": 0}
    sleeps = []

    class Fake429Resp:
        ok = False
        status_code = 429
        headers = {"Retry-After": "1"}
        text = "Rate limit exceeded"

        def raise_for_status(self):
            raise requests.HTTPError("429")

    def fake_post(*args, **kwargs):
        calls["count"] += 1
        return Fake429Resp()

    monkeypatch.setattr(requests, "post", fake_post)
    monkeypatch.setattr(time_mod, "sleep", lambda s: sleeps.append(s))
    adapter = OpenAICompatibleAIAdapter(
        api_key="test-key", base_url="https://example.com/v1", model="test-model"
    )
    events = list(
        adapter.stream_chat(messages=[{"role": "user", "content": "Bonjour"}], context={})
    )
    assert calls["count"] == 2
    assert sleeps == [1.0]
    parsed = [
        json.loads(e[6:])
        for e in events
        if isinstance(e, str) and e.startswith("data: ") and e.strip() != "data: [DONE]"
    ]
    assert any(
        ev.get("type") == "error" and "très sollicité" in ev.get("errorText", "") for ev in parsed
    )


def test_openai_adapter_returns_friendly_error_on_timeout(monkeypatch):
    def fake_post(*args, **kwargs):
        raise requests.exceptions.Timeout("Read timed out")

    monkeypatch.setattr(requests, "post", fake_post)
    adapter = OpenAICompatibleAIAdapter(
        api_key="test-key", base_url="https://example.com/v1", model="test-model"
    )
    events = list(
        adapter.stream_chat(messages=[{"role": "user", "content": "Bonjour"}], context={})
    )
    parsed = [
        json.loads(e[6:])
        for e in events
        if isinstance(e, str) and e.startswith("data: ") and e.strip() != "data: [DONE]"
    ]
    assert any(
        ev.get("type") == "error" and "plus de temps que prévu" in ev.get("errorText", "")
        for ev in parsed
    )


@pytest.mark.django_db
def test_purge_chatbot_conversations_command():
    User = get_user_model()
    user = User.objects.create_user(username="purge_user", email="purge@test.fr")
    old_conv = ChatbotConversation.objects.create(user=user, current_path="/old")
    recent_conv = ChatbotConversation.objects.create(user=user, current_path="/recent")
    old_date = timezone.now() - timedelta(days=200)
    ChatbotConversation.objects.filter(pk=old_conv.pk).update(modified=old_date)
    call_command("purge_chatbot_conversations", "--days=180")
    assert not ChatbotConversation.objects.filter(pk=old_conv.pk).exists()
    assert ChatbotConversation.objects.filter(pk=recent_conv.pk).exists()
    with pytest.raises(CommandError):
        call_command("purge_chatbot_conversations", "--days=0")
    with pytest.raises(CommandError):
        call_command("purge_chatbot_conversations", "--days=-5")


@pytest.mark.django_db
def test_llm_connection_does_not_leak_stored_api_key(monkeypatch):
    config = ChatbotConfig.get_solo()
    config.provider = "mistral"
    config.base_url = ""
    config.api_key = "super-secret-mistral-key"
    config.model = "mistral-large-latest"
    config.save()
    called = {"count": 0}

    def fake_post(*args, **kwargs):
        called["count"] += 1
        raise AssertionError("requests.post should not be called when api_key fallback is blocked")

    monkeypatch.setattr(requests, "post", fake_post)
    # Different base_url -> must NOT reuse config.api_key
    payload, code = check_llm_connection(
        config,
        {"provider": "mistral", "base_url": "https://attacker.example.com/v1"},
    )
    assert code == status.HTTP_400_BAD_REQUEST
    assert payload["success"] is False
    assert called["count"] == 0
    # Different provider -> must NOT reuse config.api_key
    payload, code = check_llm_connection(
        config,
        {"provider": "openrouter", "base_url": ""},
    )
    assert code == status.HTTP_400_BAD_REQUEST
    assert payload["success"] is False
    assert called["count"] == 0


def test_v7_tool_part_format_supported_in_storage_and_adapter_history():
    v7_msg = {
        "id": "msg_asst_1",
        "role": "assistant",
        "parts": [
            {
                "type": "tool-propose_constatation_draft",
                "toolCallId": "call_v7_1",
                "input": {
                    "commune": "Lyon",
                    "volumeM3": 4.5,
                    "typesDepot": ["Gravats"],
                    "precisionsDepot": "Contact jean@test.fr",
                },
            }
        ],
    }
    sanitized = sanitize_client_messages_for_storage([v7_msg], [])
    assert len(sanitized) == 1
    assert sanitized[0]["tool_calls"][0]["toolName"] == "propose_constatation_draft"
    assert sanitized[0]["tool_calls"][0]["toolCallId"] == "call_v7_1"
    assert "[EMAIL_MASQUÉ]" in sanitized[0]["tool_calls"][0]["input"]["precisionsDepot"]
    note = OpenAICompatibleAIAdapter.format_tool_calls_note(v7_msg)
    assert "brouillon de constatation" in note
    assert "propose_constatation_draft" not in note
    assert "jean@test.fr" not in note


@pytest.mark.django_db
def test_sse_start_message_id_persisted_and_feedback_404_on_unknown_id(
    client, django_user_model, settings
):
    settings.CHATBOT_ENABLED = True
    settings.CHATBOT_STAFF_ONLY = False
    user = django_user_model.objects.create_user(username="fb_user", password="pwd")
    conv = ChatbotConversation.objects.create(user=user, current_path="/")
    mock_adapter = MockAIAdapter()
    raw_events = list(
        persist_sse_stream(
            mock_adapter.stream_chat(messages=[{"role": "user", "content": "Bonjour"}]),
            conv,
        )
    )
    parsed_events = [
        json.loads(e[6:])
        for e in raw_events
        if isinstance(e, str) and e.startswith("data: ") and e.strip() != "data: [DONE]"
    ]
    start_events = [ev for ev in parsed_events if ev.get("type") == "start"]
    assert len(start_events) == 1
    emitted_msg_id = start_events[0]["messageId"]
    assert emitted_msg_id
    conv.refresh_from_db()
    assert conv.messages[-1]["id"] == emitted_msg_id
    client.force_login(user)
    # Unknown messageId must return 404 (no silent fallback)
    resp_404 = client.post(
        "/api/chatbot/feedback/",
        data={
            "conversationId": str(conv.id),
            "messageId": "unknown_msg_id",
            "feedback": "up",
        },
        content_type="application/json",
    )
    assert resp_404.status_code == status.HTTP_404_NOT_FOUND
    # Valid messageId succeeds
    resp_200 = client.post(
        "/api/chatbot/feedback/",
        data={
            "conversationId": str(conv.id),
            "messageId": emitted_msg_id,
            "feedback": "up",
        },
        content_type="application/json",
    )
    assert resp_200.status_code == status.HTTP_200_OK
    assert resp_200.json()["feedback"] == "up"


def test_is_safe_external_url_blocks_metadata_even_with_allow_private(monkeypatch):
    import socket

    # Direct cloud metadata IP blocked even with allow_private=True
    assert (
        is_safe_external_url("http://169.254.169.254/latest/meta-data/", allow_private=True)
        is False
    )
    # Hostname resolving to cloud metadata IP blocked even with allow_private=True
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", 0))],
    )
    assert is_safe_external_url("http://metadata.internal/v1", allow_private=True) is False


@pytest.mark.django_db(databases=["default", "stats_db"])
def test_backoffice_chatbot_config_tracks_activity_and_sentry(monkeypatch):
    from unittest.mock import MagicMock
    from backend.activity_logs.models import ActivityLog

    User = get_user_model()
    admin_user = User.objects.create_superuser(
        "admin_track@example.com", "admin_track@example.com", "pwd"
    )
    sentry_mock = MagicMock()
    monkeypatch.setattr("backend.chatbot.views.mixins.record_chatbot_sentry_event", sentry_mock)
    client = APIClient()
    client.force_authenticate(user=admin_user)
    res = client.put(
        "/api/chatbot/config/",
        data={"provider": "mistral", "model": "mistral-small-latest", "timeout": 20},
        format="json",
    )
    assert res.status_code == 200
    log = ActivityLog.objects.using("stats_db").filter(action="chatbot_config_modifiee").first()
    assert log is not None
    assert log.target == "admin"
    assert log.data["provider"] == "mistral"
    assert log.data["model"] == "mistral-small-latest"
    assert log.data["est_staff"] is True
    sentry_mock.assert_called_once_with(
        event_type="chatbot_config_modifiee",
        provider="mistral",
        model="mistral-small-latest",
        level="info",
        extra={"timeout": 20},
    )


@pytest.mark.django_db(databases=["default", "stats_db"])
def test_backoffice_conversation_delete_and_public_feedback_track_activity(settings):
    from backend.activity_logs.models import ActivityLog

    settings.CHATBOT_ENABLED = True
    settings.CHATBOT_STAFF_ONLY = False
    User = get_user_model()
    admin_user = User.objects.create_superuser(
        "admin_del@example.com", "admin_del@example.com", "pwd"
    )
    user = User.objects.create_user("user_fb_track@example.com", "user_fb_track@example.com", "pwd")
    conv = ChatbotConversation.objects.create(
        user=user,
        current_path="/constatations",
        messages=[
            {"role": "user", "content": "Bonjour"},
            {"id": "msg_1", "role": "assistant", "content": "Bonjour !"},
        ],
    )
    client = APIClient()
    client.force_authenticate(user=user)
    res_fb = client.post(
        "/api/chatbot/feedback/",
        data={"conversationId": str(conv.id), "messageId": "msg_1", "feedback": "up"},
        format="json",
    )
    assert res_fb.status_code == 200
    fb_log = ActivityLog.objects.using("stats_db").filter(action="chatbot_feedback_envoye").first()
    assert fb_log is not None
    assert fb_log.target == "chatbot"
    assert fb_log.object == str(conv.id)
    assert fb_log.data["feedback"] == "up"
    client.force_authenticate(user=admin_user)
    res_del = client.delete(f"/api/chatbot/conversations/{conv.id}/")
    assert res_del.status_code == 204
    del_log = (
        ActivityLog.objects.using("stats_db")
        .filter(action="chatbot_conversation_supprimee")
        .first()
    )
    assert del_log is not None
    assert del_log.target == "admin"
    assert del_log.object == str(conv.id)


def test_record_chatbot_sentry_event_sets_tags_and_fingerprint(monkeypatch):
    from unittest.mock import MagicMock
    import sentry_sdk
    from backend.chatbot.monitoring import record_chatbot_sentry_event

    scope_mock = MagicMock()
    cm_mock = MagicMock()
    cm_mock.__enter__.return_value = scope_mock
    cm_mock.__exit__.return_value = None
    capture_mock = MagicMock()
    monkeypatch.setattr(sentry_sdk, "isolation_scope", lambda: cm_mock)
    monkeypatch.setattr(sentry_sdk, "capture_message", capture_mock)
    record_chatbot_sentry_event(
        event_type="chatbot_llm_rate_limited",
        provider="mistral",
        model="mistral-small-latest",
        level="warning",
        extra={"status_code": 429},
    )
    scope_mock.set_tag.assert_any_call("chatbot.event", "chatbot_llm_rate_limited")
    scope_mock.set_tag.assert_any_call("chatbot.provider", "mistral")
    scope_mock.set_tag.assert_any_call("chatbot.model", "mistral-small-latest")
    assert scope_mock.fingerprint == ["chatbot", "chatbot_llm_rate_limited", "mistral", "429"]
    capture_mock.assert_called_once()


@pytest.mark.django_db
def test_backoffice_conversation_annotation_patch_and_security():
    User = get_user_model()
    normal_user = User.objects.create_user(username="regular_annot", email="regular@test.fr")
    admin_user = User.objects.create_user(
        username="admin_annot", email="admin_annot@test.fr", is_staff=True
    )
    original_messages = [{"id": "m1", "role": "user", "content": "Question initiale"}]
    conv = ChatbotConversation.objects.create(
        user=normal_user,
        current_path="/constatations",
        messages=original_messages,
        feedback="down",
        has_draft_proposed=False,
    )
    assert conv.has_annotation is False
    client = APIClient()
    # Non-staff user gets 403
    client.force_authenticate(user=normal_user)
    res_forbidden = client.patch(
        f"/api/chatbot/conversations/{conv.id}/",
        {"admin_annotation": "Tentative non admin"},
        format="json",
    )
    assert res_forbidden.status_code == status.HTTP_403_FORBIDDEN
    # Staff user: PUT is not allowed (405)
    client.force_authenticate(user=admin_user)
    res_put = client.put(
        f"/api/chatbot/conversations/{conv.id}/",
        {"admin_annotation": "Via PUT"},
        format="json",
    )
    assert res_put.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
    # Staff user: PATCH updates only admin_annotation & annotation_reviewed, ignoring other fields
    res_patch = client.patch(
        f"/api/chatbot/conversations/{conv.id}/",
        {
            "admin_annotation": "Ajouter la procédure L.541-3 dans la FAQ.",
            "annotation_reviewed": True,
            "messages": [{"id": "hack", "role": "user", "content": "Altéré"}],
            "feedback": "up",
            "current_path": "/hacked",
            "has_draft_proposed": True,
        },
        format="json",
    )
    assert res_patch.status_code == status.HTTP_200_OK
    assert res_patch.data["admin_annotation"] == "Ajouter la procédure L.541-3 dans la FAQ."
    assert res_patch.data["annotation_reviewed"] is True
    assert res_patch.data["has_annotation"] is True
    conv.refresh_from_db()
    assert conv.admin_annotation == "Ajouter la procédure L.541-3 dans la FAQ."
    assert conv.annotation_reviewed is True
    assert conv.has_annotation is True
    assert conv.messages == original_messages
    assert conv.feedback == "down"
    assert conv.current_path == "/constatations"
    assert conv.has_draft_proposed is False
    assert conv.user_id == normal_user.id
    # Max length enforcement (> 5000 chars rejected)
    res_too_long = client.patch(
        f"/api/chatbot/conversations/{conv.id}/",
        {"admin_annotation": "a" * 5001},
        format="json",
    )
    assert res_too_long.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_backoffice_conversation_annotation_filters():
    User = get_user_model()
    admin_user = User.objects.create_user(
        username="admin_filter_annot", email="admin_filter_annot@test.fr", is_staff=True
    )
    c1 = ChatbotConversation.objects.create(
        user=admin_user,
        admin_annotation="À corriger sur les gravats",
        annotation_reviewed=False,
    )
    c2 = ChatbotConversation.objects.create(
        user=admin_user,
        admin_annotation="Déjà intégré en FAQ",
        annotation_reviewed=True,
    )
    c3 = ChatbotConversation.objects.create(
        user=admin_user,
        admin_annotation="",
        annotation_reviewed=False,
    )
    client = APIClient()
    client.force_authenticate(user=admin_user)
    res_annotated = client.get("/api/chatbot/conversations/?annotated=true")
    assert res_annotated.status_code == status.HTTP_200_OK
    annotated_ids = {r["id"] for r in res_annotated.data["results"]}
    assert annotated_ids == {str(c1.id), str(c2.id)}
    res_not_annotated = client.get("/api/chatbot/conversations/?annotated=false")
    assert {r["id"] for r in res_not_annotated.data["results"]} == {str(c3.id)}
    res_reviewed = client.get("/api/chatbot/conversations/?reviewed=true")
    assert {r["id"] for r in res_reviewed.data["results"]} == {str(c2.id)}
    res_to_review = client.get("/api/chatbot/conversations/?annotated=true&reviewed=false")
    assert {r["id"] for r in res_to_review.data["results"]} == {str(c1.id)}
    res_search = client.get("/api/chatbot/conversations/?search=gravats")
    assert {r["id"] for r in res_search.data["results"]} == {str(c1.id)}


def test_scrub_pii_contextual_mixed_case_names_and_unnumbered_streets():
    text = (
        "Dépôt constaté rue des Lilas à Nîmes, l'auteur est Jean Dupont, "
        "plaque AB-123-CD. Courrier accusant Victor Grange."
    )
    scrubbed = scrub_pii(text)
    assert "Jean Dupont" not in scrubbed
    assert "Victor Grange" not in scrubbed
    assert "rue des Lilas" not in scrubbed
    assert "AB-123-CD" not in scrubbed
    assert "[ADRESSE_MASQUÉE]" in scrubbed
    assert "[NOM_MASQUÉ]" in scrubbed
    assert "[IMMATRICULATION_MASQUÉE]" in scrubbed
    # Ensure no false positives on generic legal/administrative terms
    safe_text = "La procédure par voie administrative sur un chemin communal est recommandée."
    assert scrub_pii(safe_text) == safe_text


def test_build_rag_context_short_followup_retrieves_commissionnement_link():
    from backend.chatbot.adapters import OpenAICompatibleAIAdapter

    adapter = OpenAICompatibleAIAdapter(
        api_key="test-key", base_url="https://api.example.com/v1", model="test-model"
    )
    messages = [
        {"role": "user", "content": "Puis-je obtenir un modèle d'arrêté?"},
        {
            "role": "assistant",
            "content": "Voici le modèle d'arrêté de sanction administrative.",
        },
        {"role": "user", "content": "Est-ce que tout agent peut agir?"},
        {
            "role": "assistant",
            "content": (
                "Non, seuls les agents habilités peuvent agir. "
                "Un modèle d'arrêté de commissionnement est disponible sur Stop Dépôt Sauvage."
            ),
        },
        {"role": "user", "content": "puis-je l'avoir?"},
    ]
    rag_msg = adapter.build_rag_context_message(messages)
    assert rag_msg is not None
    assert "f5eea0b3-8bdc-49f6-a9a0-151b34207c74" in rag_msg["content"]
    assert "guide_suivi_procedure_et_modeles" not in rag_msg["content"]
    assert "sans URL publique" in rag_msg["content"]


def test_retriever_finds_penal_vs_administratif_doc():
    from backend.chatbot.retriever import get_retriever

    docs = get_retriever().search(
        "Quelle est la sanction pénale pour un dépôt sauvage et le cumul PV amende administrative ?",
        top_k=3,
    )
    combined = "\n".join(d["content"] for d in docs)
    assert "R. 635-8 du Code pénal" in combined
    assert "R. 610-5 du Code pénal" in combined
