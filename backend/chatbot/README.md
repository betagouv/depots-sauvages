# Assistant IA (Chatbot) — Documentation Technique

Ce module Django (`backend/chatbot`) implémente l'Assistant IA réglementaire et contextuel de **Stop Dépôt Sauvage**. Il accompagne les agents de collectivités dans la qualification des dépôts sauvages, le suivi des procédures administratives/pénales et le pré-remplissage de brouillons de constatation.

> Pour la vision sécurité & RGPD (haut niveau), consulter également [docs/assistant-ia-securite.md](../../docs/assistant-ia-securite.md).

---

## 1. Architecture & Flux de traitement

```mermaid
flowchart TB
    subgraph Frontend ["Frontend Vue.js"]
        Drawer["AssistantDrawer.vue + chatbot/*"]
        Session["useChatbotSession.ts\n(@ai-sdk/vue + localStorage)"]
        Draft["useChatbotDraft.ts\n(mapping & pré-remplissage)"]
        BO["Backoffice\n(ChatbotConfigTab / ChatbotConversationsTab)"]
    end

    subgraph API ["API Django REST (backend/chatbot/views/)"]
        Status["GET /api/chatbot/status/"]
        Chat["POST /api/chatbot/chat/\n(SSE StreamingHttpResponse)"]
        Feedback["POST /api/chatbot/feedback/"]
        BOViews["/api/chatbot/config/\n/api/chatbot/test-connection/\n/api/chatbot/conversations/"]
    end

    subgraph Core ["Cœur métier (backend/chatbot/)"]
        Perm["permissions.py\n(CHATBOT_ENABLED / STAFF_ONLY)"]
        Sec["security.py\n(Anti-SSRF)"]
        Ctx["context.py\n(Zero-PII + contexte dossiers)"]
        RAG["retriever.py\n(BM25 léger + synonymes)"]
        Svc["services.py\n(persistance SSE + feedback + test)"]
        Adp["adapters.py\n(Mock / OpenAI-compatible)"]
    end

    subgraph Data ["Données & Externes"]
        DB[("PostgreSQL / SQLite\nChatbotConfig (singleton)\nChatbotConversation")]
        KB[("knowledge/\nfaq, blog, modeles, custom")]
        LLM["Fournisseur LLM\n(Albert, Mistral, OpenRouter, Custom)"]
    end

    Drawer --> Session --> Chat
    Session --> Status
    Session --> Feedback
    Drawer --> Draft
    BO --> BOViews

    Chat --> Perm
    Chat --> Ctx
    Chat --> Svc
    Chat --> Adp
    Adp --> Sec
    Adp --> RAG --> KB
    Adp -->|HTTP stream| LLM
    Svc --> DB
    BOViews --> DB
```

### Cycle de vie d'une requête `POST /api/chatbot/chat/`

1. **Authentification, permissions et throttling** :
   - `SessionAuthentication` + `IsAuthenticated` + `CanAccessChatbot` (`CHATBOT_ENABLED`, `CHATBOT_STAFF_ONLY`).
   - Limitation de débit via `ChatbotRateThrottle` (rafale) et `ChatbotDailyRateThrottle` (quota journalier).
2. **Validation & garde-fous d'entrée** :
   - `ChatbotChatRequestSerializer` valide le payload (max 50 messages, assainissement de `currentPath`).
   - Le dernier message utilisateur doit être non vide et ne pas dépasser `MAX_USER_MESSAGE_CHARS` (2 000 caractères).
3. **Persistance initiale (Zero-PII)** :
   - `resolve_or_create_conversation` résout ou crée la `ChatbotConversation` (UUID).
   - `sanitize_client_messages_for_storage` applique `scrub_pii()` sur tous les messages avant sauvegarde.
4. **Construction du contexte métier sécurisé (`context.py`)** :
   - `build_safe_user_context` construit un contexte strictement anonymisé : profil primo-usager vs utilisateur avec procédures, page active, résumé du dossier consulté (ou du formulaire en cours), et 5 derniers dossiers.
   - Aucune donnée personnelle (nom d'auteur, adresse précise, plaque, e-mail, téléphone) n'est injectée.
5. **Préparation du prompt & RAG (`adapters.py` + `retriever.py`)** :
   - Assemblage des messages système : `system_prompt` (configuré en base ou issu de la fixture) + contexte de session + extraits RAG (`top_k=2` via `KnowledgeRetriever.search`).
   - Filtrage strict des rôles clients (`user` / `assistant` uniquement, interdiction d'injecter `system` ou `tool`).
   - Conversion des anciens `tool_calls` en notes texte pour éviter les erreurs HTTP 400 (appels orphelins) sur les tours suivants.
   - Fenêtre glissante sur les `MAX_HISTORY_MESSAGES` (10) derniers messages d'historique.
   - Activation conditionnelle de l'outil `propose_constatation_draft` (`_should_allow_draft_tool` : désactivé sur un dossier déjà enregistré ou pour un pur calcul d'amende).
6. **Streaming SSE & persistance asynchrone** :
   - `OpenAICompatibleAIAdapter.stream_chat` ouvre un flux HTTP vers `/chat/completions` (avec validation anti-SSRF, `allow_redirects=False` et 1 retry automatique sur HTTP 429).
   - Les chunks OpenAI sont traduits en événements SSE compatibles **Vercel AI SDK v7** (`start`, `text-start`, `text-delta`, `text-end`, `tool-input-available`, `error`).
   - `persist_sse_stream` intercepte le flux à la volée sans bloquer la diffusion temps réel et enregistre la réponse expurgée (et ses éventuels `tool_calls`) dans un bloc `finally` sous transaction atomique (`select_for_update`).

---

## 2. Cartographie des fichiers

### Backend (`backend/chatbot/`)

| Fichier | Rôle principal |
| :--- | :--- |
| `models.py` | `ChatbotConfig` (singleton `django-solo` pour le provider, modèle, clé API, `base_url`, `timeout` 5–25s, `system_prompt`) et `ChatbotConversation` (historique JSON expurgé, flag `has_draft_proposed`, `feedback`). |
| `adapters.py` | Adaptateurs LLM (`MockAIAdapter`, `OpenAICompatibleAIAdapter`), définition de l'outil `propose_constatation_draft`, formatage SSE Vercel AI SDK, gestion du retry 429 et des timeouts. |
| `context.py` | Épurateur Zero-PII (`scrub_pii` : e-mails, téléphones, SIRET/SIREN, plaques SIV/FNI et contextuelles, adresses postales, noms/civilités) et construction du contexte métier anonymisé (`build_safe_user_context`). |
| `retriever.py` | Moteur RAG léger en mémoire (`KnowledgeRetriever`, singleton `@lru_cache`) : normalisation sans accents, stopwords métier, dictionnaire de synonymes juridiques (`SYNONYMS_MAP`) et scoring BM25 simplifié avec bonus sur le titre. |
| `services.py` | Logique de persistance de conversation, interception/sauvegarde du flux SSE (`persist_sse_stream`), gestion des feedbacks (`apply_conversation_feedback`) et test de connexion LLM (`test_llm_connection`). |
| `security.py` | Protection Anti-SSRF (`is_safe_external_url`) : bloque schémas non autorisés, identifiants dans l'URL, IP privées/loopback/link-local/métadonnées cloud après résolution DNS (y compris IPv4-mapped, 6to4, Teredo). |
| `permissions.py` | Contrôle des feature flags (`is_chatbot_available_for_user`, permission DRF `CanAccessChatbot`). |
| `serializers.py` | Validation des requêtes publiques/backoffice, masquage de la clé API (`api_key_masked`, `has_api_key`, `clear_api_key`), sérialisation des conversations. |
| `views/public.py` | Endpoints usagers : `ChatbotStatusView`, `ChatbotChatView`, `ChatbotFeedbackView`. |
| `views/backoffice.py` | Endpoints staff (`IsAdminUser`) : configuration, test de connexion, liste paginée/filtrable avec KPIs agrégés, détail et suppression de conversations. |
| `views/mixins.py` | Mixins partagés `ChatbotAuthMixin` et `ChatbotBackofficeMixin`. |
| `urls.py` | Routage monté sous `/api/chatbot/` dans `backend/urls.py`. |
| `admin.py` | Enregistrement dans l'admin Django (`SingletonModelAdmin` pour `ChatbotConfig`). |
| `fixtures/chatbot_config.json` | Prompt système par défaut (source de vérité de `get_default_system_prompt()`). |
| `knowledge/` | Base documentaire Markdown versionnée (voir [knowledge/README.md](./knowledge/README.md)). |
| `management/commands/purge_chatbot_conversations.py` | Commande Django de purge RGPD (180 jours par défaut, planifiée dans `cron.json`). |
| `tests.py` | Suite de tests unitaires et d'intégration (sécurité, SSRF, Zero-PII, RAG, adaptateurs, SSE, vues publiques et backoffice). |

### Frontend associé (`frontend/`)

- **Composants usager** : `components/AssistantDrawer.vue` et `components/chatbot/` (`AssistantHeader.vue`, `AssistantWelcome.vue`, `AssistantMessageItem.vue`, `AssistantDraftCard.vue`, `AssistantInputForm.vue`).
- **Composables** :
  - `composables/useChatbotSession.ts` : intégration `@ai-sdk/vue` (`useChat` + `DefaultChatTransport`), persistance locale par hash utilisateur non-PII (`localStorage`), feedback optimiste avec rollback.
  - `composables/useChatbotDraft.ts` : normalisation et mapping de l'outil `propose_constatation_draft` vers le store Pinia `constatation` (sans écraser les champs déjà saisis).
- **Utilitaires & constantes** : `utils/chatbotFollowUps.ts` (chips de relance contextuelles avec garde-fous Zero-PII), `utils/markdown.ts` (rendu Markdown sécurisé), `constants/chatbotPrompts.ts`, `constants/chatbotProviders.ts`.
- **Backoffice** : `components/backoffice/ChatbotConfigTab.vue` et `ChatbotConversationsTab.vue`.

---

## 3. Endpoints API

Tous les endpoints sont montés sous `/api/chatbot/` :

| Méthode | Endpoint | Accès | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/chatbot/status/` | Public (`AllowAny`) | Retourne `{"available": bool}` selon `CHATBOT_ENABLED` et `CHATBOT_STAFF_ONLY`. |
| `POST` | `/api/chatbot/chat/` | Authentifié + `CanAccessChatbot` | Stream SSE de conversation (`text/event-stream`). Retourne `X-Conversation-Id`. |
| `POST` | `/api/chatbot/feedback/` | Authentifié + `CanAccessChatbot` | Enregistre un feedback (`up`, `down`, ou `""`) sur un message ou une conversation. |
| `GET` / `PUT` / `PATCH` | `/api/chatbot/config/` | Staff (`IsAdminUser`) | Lecture et mise à jour de `ChatbotConfig`. La clé API n'est jamais renvoyée en clair. |
| `POST` | `/api/chatbot/test-connection/` | Staff (`IsAdminUser`) | Teste la connectivité et les identifiants d'un fournisseur LLM (avec contrôle anti-SSRF). |
| `GET` | `/api/chatbot/conversations/` | Staff (`IsAdminUser`) | Liste paginée, filtrable (`search`, `has_draft`, `feedback`) avec statistiques globales. |
| `GET` / `DELETE` | `/api/chatbot/conversations/<uuid>/` | Staff (`IsAdminUser`) | Détail complet (messages expurgés) ou suppression d'une conversation. |

---

## 4. Configuration & Variables d'environnement

### Feature flags (settings Django)

| Variable | Défaut | Description |
| :--- | :--- | :--- |
| `CHATBOT_ENABLED` | `False` (prod) / `True` (local) | Active ou désactive complètement le chatbot. |
| `CHATBOT_STAFF_ONLY` | `False` | Restreint l'accès aux utilisateurs `is_staff=True` (utile pour les phases de recette). |

### Configuration dynamique (`ChatbotConfig` en base)

Modifiable depuis le backoffice (`/backoffice` > onglet Chatbot) ou l'admin Django :
- **`provider`** : `mock` (par défaut, sans appel réseau), `albert` (Étalab / DINUM), `mistral`, `openrouter`, `custom` (OpenAI-compatible).
- **`model`** : identifiant du modèle (sinon valeur par défaut dans `PROVIDER_DEFAULTS`).
- **`api_key`** : clé Bearer du fournisseur (jamais exposée par l'API, masquée en lecture).
- **`base_url`** : surcharge optionnelle de l'URL de base (soumise à `is_safe_external_url` ; les IP privées ne sont tolérées qu'en `DEBUG=True`).
- **`timeout`** : entre `5` et `25` secondes (plafonné à 25s pour rester sous le timeout Gunicorn).
- **`system_prompt`** : instructions maîtresses (si vide, repli sur `fixtures/chatbot_config.json`).

---

## 5. Scripts, Maintenance & Tests

### Régénérer la base de connaissances RAG
```bash
pipenv run python scripts/build_chatbot_knowledge.py
```
Détails dans [backend/chatbot/knowledge/README.md](./knowledge/README.md).

### Évaluer le comportement du chatbot sur des scénarios métier
```bash
pipenv run python scripts/eval_chatbot_scenarios.py
# Ou en mode interactif / scénario ciblé :
pipenv run python scripts/eval_chatbot_scenarios.py --scenario constatation_complete
pipenv run python scripts/eval_chatbot_scenarios.py --interactive
```

### Purge RGPD des conversations (> 180 jours)
```bash
pipenv run python manage.py purge_chatbot_conversations --days 180
```
Cette commande est exécutée automatiquement via `cron.json`.

### Lancer les tests
```bash
# Backend (Django / pytest)
pipenv run pytest backend/chatbot/tests.py

# Frontend (Vitest)
yarn vitest run frontend/tests/assistant-drawer.test.ts \
  frontend/tests/chatbot-config-tab.test.ts \
  frontend/tests/chatbot-conversations-tab.test.ts \
  frontend/tests/chatbot-draft.test.ts \
  frontend/tests/chatbot-followups.test.ts \
  frontend/tests/markdown.test.ts
```
