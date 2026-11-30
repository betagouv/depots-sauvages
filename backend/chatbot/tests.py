import json
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from backend.chatbot.context import build_safe_user_context, scrub_pii
from backend.constatations.models import Constatation


def test_scrub_pii():
    text = (
        "Bonjour, je suis Jean Dupont, contactez-moi au 06 12 34 56 78 ou par "
        "mail jean.dupont@collectivite.fr. L'auteur a la plaque AB-123-CD "
        "et SIRET 123 456 789 00012."
    )
    scrubbed = scrub_pii(text)
    assert "[EMAIL_MASQUÉ]" in scrubbed
    assert "jean.dupont@collectivite.fr" not in scrubbed
    assert "[TÉL_MASQUÉ]" in scrubbed
    assert "06 12 34 56 78" not in scrubbed
    assert "[IMMATRICULATION_MASQUÉE]" in scrubbed
    assert "AB-123-CD" not in scrubbed
    assert "[SIRET/SIREN_MASQUÉ]" in scrubbed
    assert "123 456 789 00012" not in scrubbed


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
def test_build_safe_user_context_with_form_context():
    User = get_user_model()
    user = User.objects.create_user(username="agent_form", email="form@test.fr")
    form_ctx = {
        "commune": "Versailles",
        "localisationDepot": "Chemin du parc près de Jean Dupont au 06 12 34 56 78",
        "volumeM3": 3.5,
        "typesDepot": ["Gravats", "Encombrants"],
        "natureTerrain": ["domaine public"],
    }
    ctx = build_safe_user_context(user, current_path="/constatation", form_context=form_ctx)
    assert ctx["form_context"] is not None
    assert ctx["form_context"]["commune"] == "Versailles"
    assert ctx["form_context"]["volumeM3"] == 3.5
    assert ctx["form_context"]["typesDepot"] == ["Gravats", "Encombrants"]
    # Check Zero-PII on form_context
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
        "messages": [
            {"role": "user", "content": "J'ai un problème de gravats déposés à Rennes"}
        ],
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


@pytest.mark.django_db
def test_get_ai_adapter_openrouter():
    from backend.chatbot.models import ChatbotConfig
    from backend.chatbot.adapters import OpenAICompatibleAIAdapter, get_ai_adapter

    config = ChatbotConfig.get_solo()
    config.provider = "openrouter"
    config.model = ""
    config.base_url = ""
    config.api_key = "test-openrouter-key"
    config.save()

    adapter = get_ai_adapter()
    assert isinstance(adapter, OpenAICompatibleAIAdapter)
    assert adapter.model == "~deepseek/deepseek-v4-flash-latest"
    assert adapter.base_url == "https://openrouter.ai/api/v1"
    assert adapter.api_key == "test-openrouter-key"


def test_knowledge_retriever_search():
    from backend.chatbot.retriever import get_retriever

    retriever = get_retriever()
    assert len(retriever.documents) > 40

    # Test with synonym ("mettre" -> amende / calculateur)
    results = retriever.search("combien mettre amende", top_k=2)
    assert len(results) > 0
    assert any(
        "amende" in doc["title"].lower() or "calculateur" in doc["content"].lower()
        for doc in results
    )

    # Test exclusion of citizen FAQ
    all_sources = [d["source"] for d in retriever.documents]
    assert not any("vous_n_êtes_pas_une_collectivité" in src for src in all_sources)


@pytest.mark.django_db
def test_chatbot_config_fixture_and_singleton():
    from django.core.management import call_command
    from backend.chatbot.models import ChatbotConfig

    call_command("loaddata", "chatbot_config")
    config = ChatbotConfig.get_solo()
    assert config.pk == 1
    assert "Assistant IA officiel" in config.system_prompt
    assert config.timeout == 40


@pytest.mark.django_db
def test_get_ai_adapter_from_db_config():
    from backend.chatbot.adapters import OpenAICompatibleAIAdapter, get_ai_adapter
    from backend.chatbot.models import ChatbotConfig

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
def test_backoffice_chatbot_config_api():
    from django.contrib.auth import get_user_model
    from rest_framework.test import APIClient
    from backend.chatbot.models import ChatbotConfig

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

    # Update chatbot configuration
    update_data = {
        "provider": "openrouter",
        "model": "deepseek/deepseek-chat",
        "api_key": "sk-or-v1-123456789",
        "system_prompt": "Prompt mis à jour",
        "timeout": 60,
    }
    res = client.put("/api/chatbot/config/", data=update_data, format="json")
    assert res.status_code == 200
    assert res.data["provider"] == "openrouter"
    assert res.data["model"] == "deepseek/deepseek-chat"
    assert res.data["timeout"] == 60
    assert res.data["has_api_key"] is True
    assert "••••" in res.data["api_key_masked"]

    config = ChatbotConfig.get_solo()
    assert config.provider == "openrouter"
    assert config.api_key == "sk-or-v1-123456789"
    assert config.system_prompt == "Prompt mis à jour"


@pytest.mark.django_db
def test_backoffice_chatbot_test_connection_endpoint(monkeypatch):
    from django.contrib.auth import get_user_model
    from rest_framework.test import APIClient
    from backend.chatbot.models import ChatbotConfig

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

    # Test with mock successful external HTTP call
    class MockResponse:
        status_code = 200

        def json(self):
            return {
                "choices": [
                    {"message": {"content": "pong response"}}
                ]
            }

    import requests
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: MockResponse())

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


@pytest.mark.django_db
def test_chatbot_debug_mode_logging(caplog):
    import logging
    from backend.chatbot.adapters import OpenAICompatibleAIAdapter

    adapter = OpenAICompatibleAIAdapter(
        api_key="test-key",
        model="test-model",
        base_url="https://api.test.com/v1",
        debug_mode=True,
    )

    with caplog.at_level(logging.INFO):
        # Verify that debug logs outgoing requests during a stream_chat call
        class MockStreamResponse:
            ok = True
            status_code = 200

            def iter_lines(self):
                yield b'data: {"choices": [{"delta": {"content": "Hello world"}}]}'
                yield b'data: [DONE]'

            def raise_for_status(self):
                pass

        import requests
        orig_post = requests.post
        requests.post = lambda *args, **kwargs: MockStreamResponse()
        try:
            generator = adapter.stream_chat(
                messages=[{"role": "user", "content": "Question de test"}]
            )
            list(generator)
        finally:
            requests.post = orig_post

    assert "[CHATBOT AI DEBUG REQUEST]" in caplog.text
    assert "test-model" in caplog.text
    assert "Question de test" in caplog.text
    assert "[CHATBOT AI DEBUG RESPONSE]" in caplog.text
    assert "Hello world" in caplog.text


@pytest.mark.django_db
def test_retriever_source_slugs_and_normalization():
    """Verify that retriever normalizes accents and maps official slugs."""
    from backend.chatbot.retriever import get_retriever

    retriever = get_retriever()
    assert len(retriever.documents) > 50

    # Search with accented vs unaccented words
    res_accent = retriever.search("Comment rédiger un rapport ?", top_k=2)
    res_no_accent = retriever.search("comment rediger un rapport", top_k=2)
    assert len(res_accent) > 0
    assert len(res_no_accent) > 0
    assert res_accent[0]["title"] == res_no_accent[0]["title"]

    # Verify presence of direct URL slug on FAQ chunk
    res_faq = retriever.search("Peut-on fouiller un dépôt sauvage ?", top_k=1)
    assert len(res_faq) > 0
    assert res_faq[0]["url"] == "/faq/peut-on-fouiller-un-depot-sauvage"


@pytest.mark.django_db
def test_retriever_filters_off_topic_and_matches_qualification_guides():
    """Verify min_score + domain stopwords block off-topic FAQs and match key guides."""
    from backend.chatbot.retriever import KnowledgeRetriever

    retriever = KnowledgeRetriever()

    # Generic greeting should not inject any off-topic FAQ
    assert retriever.search("Bonjour", top_k=3) == []

    # Field test queries should hit the qualification guide, not the ZPN FAQ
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


@pytest.mark.django_db
def test_adapter_no_fake_draft_fallback_when_debug_mode_false(monkeypatch):
    """Verify OpenAICompatibleAdapter does not append a fake draft message in prod mode."""
    from backend.chatbot.adapters import OpenAICompatibleAIAdapter

    class FakeResponse:
        ok = True
        status_code = 200

        def raise_for_status(self):
            pass

        def iter_lines(self):
            yield b'data: {"choices": [{"delta": {"content": "Oui, des photos smartphone suffisent."}}]}'
            yield b"data: [DONE]"

    monkeypatch.setattr("requests.post", lambda *args, **kwargs: FakeResponse())

    adapter = OpenAICompatibleAIAdapter(
        api_key="sk-test",
        model="test-model",
        base_url="https://api.example.com/v1",
        debug_mode=False,
    )
    chunks = list(adapter.stream_chat([{"role": "user", "content": "Photos téléphone ?"}]))
    joined = "".join(chunks)
    assert "Oui, des photos smartphone suffisent." in joined
    assert "brouillon de constatation" not in joined


def test_is_safe_external_url():
    """Verify SSRF protection against private IPs and internal networks."""
    from backend.chatbot.views import is_safe_external_url

    # Valid external URLs
    assert is_safe_external_url("https://openrouter.ai/api/v1") is True
    assert is_safe_external_url("https://api.mistral.ai/v1") is True

    # SSRF attempts (private or loopback IPs)
    assert is_safe_external_url("http://127.0.0.1:8000/api") is False
    assert is_safe_external_url("http://localhost:8000/api") is False
    assert is_safe_external_url("http://169.254.169.254/latest/meta-data/") is False
    assert is_safe_external_url("http://10.0.0.1:8000/") is False
    assert is_safe_external_url("ftp://openrouter.ai") is False


@pytest.mark.django_db
def test_chatbot_conversation_persistence_and_backoffice(client):
    """Verify persistence with scrub_pii, feedback transmission, and backoffice APIs."""
    import uuid
    from backend.chatbot.models import ChatbotConversation

    User = get_user_model()
    admin_user = User.objects.create_superuser("admin_conv@test.fr", "admin_conv@test.fr", "pass")
    agent_user = User.objects.create_user(username="agent_conv", email="agent_conv@test.fr")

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
    # Consume stream
    list(res.streaming_content)

    # Database assertions
    conv = ChatbotConversation.objects.get(id=conv_id)
    assert conv.user == agent_user
    assert conv.current_path == "/commencer-constatation"
    assert conv.has_draft_proposed is True
    # Masked PII in stored conversation
    user_msg = conv.messages[0]["content"]
    assert "06 12 34 56 78" not in user_msg
    assert "[TÉL_MASQUÉ]" in user_msg

    # 2. Transmit user feedback (up)
    fb_payload = {
        "conversationId": conv_id,
        "feedback": "up",
    }
    fb_res = client.post(
        "/api/chatbot/feedback/",
        data=json.dumps(fb_payload),
        content_type="application/json",
    )
    assert fb_res.status_code == 200
    conv.refresh_from_db()
    assert conv.feedback == "up"

    # 3. Query via backoffice API (staff required)
    client.force_login(admin_user)
    list_res = client.get("/api/chatbot/conversations/")
    assert list_res.status_code == 200
    assert list_res.data["count"] >= 1
    assert list_res.data["stats"]["total_conversations"] >= 1
    assert list_res.data["stats"]["drafts_count"] >= 1
    assert list_res.data["stats"]["positive_count"] >= 1

    # Detail view of a conversation
    detail_res = client.get(f"/api/chatbot/conversations/{conv_id}/")
    assert detail_res.status_code == 200
    assert len(detail_res.data["messages"]) >= 2
    assert detail_res.data["user_email"] == "agent_conv@test.fr"


def test_retriever_strips_matomo_tracking_params():
    from backend.chatbot.retriever import KnowledgeRetriever

    retriever = KnowledgeRetriever()
    for doc in retriever.documents:
        assert "?mtm_" not in doc["content"], f"Matomo param leaked in {doc['title']}"


def test_openai_adapter_hides_draft_tool_on_finalized_dossier_and_fine_calc(monkeypatch):
    import requests
    from backend.chatbot.adapters import OpenAICompatibleAIAdapter

    captured_payloads = []

    class FakeResp:
        ok = True
        status_code = 200

        def raise_for_status(self):
            pass

        def iter_lines(self):
            yield b'data: {"choices":[{"delta":{"content":"50 euros"}}]}'
            yield b"data: [DONE]"

    def fake_post(url, headers=None, json=None, stream=None, timeout=None):
        captured_payloads.append(json)
        return FakeResp()

    monkeypatch.setattr(requests, "post", fake_post)
    adapter = OpenAICompatibleAIAdapter(
        api_key="test-key", base_url="https://example.com/v1", model="test-model"
    )

    # 1. Finalized dossier (#9292) -> tools must NOT be exposed, exact 0.2 m³ must be in system prompt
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
                    "content": "On a trouvé 10 m3 de gravats avec une facture, je veux démarrer un brouillon",
                }
            ],
            context={},
        )
    )
    assert len(captured_payloads) == 2
    assert "tools" in captured_payloads[1]


def test_openai_adapter_emits_companion_text_when_draft_tool_has_empty_text(monkeypatch):
    import json as json_lib
    import requests
    from backend.chatbot.adapters import OpenAICompatibleAIAdapter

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
                evt = json_lib.loads(line[6:])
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

    # Anonymous status
    resp = client.get("/api/chatbot/status/")
    assert resp.status_code == 200
    assert resp.json() == {"available": False}

    # Regular user blocked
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

    # Staff user also blocked on chat/feedback when CHATBOT_ENABLED=False,
    # but can still access backoffice config to prepare deployment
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

    # Anonymous cannot see chatbot
    resp = client.get("/api/chatbot/status/")
    assert resp.status_code == 200
    assert resp.json() == {"available": False}

    # Regular authenticated user is blocked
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

    # Staff user has access
    client.force_login(staff)
    assert client.get("/api/chatbot/status/").json() == {"available": True}
    chat_resp = client.post(
        "/api/chatbot/chat/",
        data={"messages": [{"role": "user", "content": "Bonjour"}]},
        content_type="application/json",
    )
    assert chat_resp.status_code == 200


def test_chatbot_throttles_configured_for_burst_and_daily_limits():
    from backend.chatbot.views import ChatbotChatView
    from backend.settings import base as base_settings
    from backend.throttling.throttles import ChatbotDailyRateThrottle, ChatbotRateThrottle

    assert ChatbotRateThrottle in ChatbotChatView.throttle_classes
    assert ChatbotDailyRateThrottle in ChatbotChatView.throttle_classes
    assert base_settings.THROTTLE_CHATBOT_RATE == "10/m"
    assert base_settings.THROTTLE_CHATBOT_DAILY_RATE == "50/d"


@pytest.mark.django_db
def test_chatbot_rejects_oversized_user_message(client, django_user_model, settings):
    from backend.chatbot.views import MAX_USER_MESSAGE_CHARS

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


def test_openai_adapter_bounds_history_and_sets_max_tokens(monkeypatch):
    import requests
    from backend.chatbot.adapters import (
        DEFAULT_MAX_OUTPUT_TOKENS,
        MAX_HISTORY_MESSAGES,
        OpenAICompatibleAIAdapter,
    )

    captured = []

    class FakeResp:
        ok = True
        status_code = 200
        headers = {}

        def raise_for_status(self):
            pass

        def iter_lines(self):
            yield b'data: {"choices":[{"delta":{"content":"OK"}}]}'
            yield b"data: [DONE]"

    def fake_post(url, headers=None, json=None, stream=None, timeout=None):
        captured.append(json)
        return FakeResp()

    monkeypatch.setattr(requests, "post", fake_post)
    adapter = OpenAICompatibleAIAdapter(
        api_key="test-key", base_url="https://example.com/v1", model="test-model"
    )

    # 15 alternating messages (exceeds MAX_HISTORY_MESSAGES=10)
    long_history = []
    for i in range(15):
        role = "user" if i % 2 == 0 else "assistant"
        long_history.append({"role": role, "content": f"Message {i}"})

    list(adapter.stream_chat(messages=long_history, context={}))
    assert len(captured) == 1
    payload = captured[0]
    assert payload["max_tokens"] == DEFAULT_MAX_OUTPUT_TOKENS
    # 1 system prompt + MAX_HISTORY_MESSAGES recent messages
    assert len(payload["messages"]) == 1 + MAX_HISTORY_MESSAGES
    assert payload["messages"][0]["role"] == "system"
    assert payload["messages"][-1]["content"] == "Message 14"


def test_openai_adapter_retries_once_on_429_and_returns_friendly_error(monkeypatch):
    import json as json_lib
    import time
    import requests
    from backend.chatbot.adapters import OpenAICompatibleAIAdapter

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
    monkeypatch.setattr(time, "sleep", lambda s: sleeps.append(s))

    adapter = OpenAICompatibleAIAdapter(
        api_key="test-key", base_url="https://example.com/v1", model="test-model"
    )
    events = list(
        adapter.stream_chat(messages=[{"role": "user", "content": "Bonjour"}], context={})
    )
    assert calls["count"] == 2
    assert sleeps == [1.0]
    parsed = [
        json_lib.loads(e[6:])
        for e in events
        if isinstance(e, str) and e.startswith("data: ") and e.strip() != "data: [DONE]"
    ]
    assert any(
        ev.get("type") == "error" and "très sollicité" in ev.get("errorText", "")
        for ev in parsed
    )


def test_openai_adapter_returns_friendly_error_on_timeout(monkeypatch):
    import json as json_lib
    import requests
    from backend.chatbot.adapters import OpenAICompatibleAIAdapter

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
        json_lib.loads(e[6:])
        for e in events
        if isinstance(e, str) and e.startswith("data: ") and e.strip() != "data: [DONE]"
    ]
    assert any(
        ev.get("type") == "error" and "plus de temps que prévu" in ev.get("errorText", "")
        for ev in parsed
    )
