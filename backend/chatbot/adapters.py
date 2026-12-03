import json
import logging
import re
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

import requests
from django.conf import settings

from backend.chatbot.context import scrub_pii
from backend.chatbot.models import (
    DEFAULT_LLM_TIMEOUT,
    MAX_LLM_TIMEOUT,
    MIN_LLM_TIMEOUT,
    ChatbotConfig,
    get_default_system_prompt,
)
from backend.chatbot.monitoring import record_chatbot_sentry_event
from backend.chatbot.retriever import get_retriever
from backend.chatbot.security import is_safe_external_url
from backend.chatbot.services import (
    MAX_USER_MESSAGE_CHARS,
    PROVIDER_DEFAULTS,
    extract_raw_message_text,
    get_last_user_message_text,
)

logger = logging.getLogger(__name__)

MAX_HISTORY_MESSAGES = 10
MAX_HISTORY_MESSAGE_CHARS = 4000
DEFAULT_MAX_OUTPUT_TOKENS = 1024
RATE_LIMIT_RETRY_DELAY = 1.5

CONSTATATION_TYPE_DEPOT_CHOICES = [
    "Amiante",
    "Carrelage",
    "Déchets automobiles",
    "Déchets de construction",
    "Déchets électriques et électroniques",
    "Déchets médicaux",
    "Déchets verts",
    "Électroménager",
    "Encombrants",
    "Emballages et cartons",
    "Gravats",
    "Huiles",
    "Ordures ménagères",
    "Peintures et essences",
    "Pneus",
    "Textiles",
    "Tuiles",
    "Autre",
]

CONSTATATION_NATURE_TERRAIN_CHOICES = [
    "Terrain public",
    "Forêt domaniale",
    "Terrain privé",
    "Je ne sais pas",
]

TOOL_PROPOSE_CONSTATATION_DRAFT = {
    "type": "function",
    "function": {
        "name": "propose_constatation_draft",
        "description": (
            "Propose à l'utilisateur de pré-remplir un NOUVEAU brouillon de constatation "
            "sur Stop Dépôt Sauvage. UNIQUEMENT pour créer un nouveau constat de dépôt "
            "concret avec auteur identifiable. NE JAMAIS appeler cet outil pour calculer "
            "ou estimer une amende administrative, ni sur un dossier déjà créé."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "commune": {
                    "type": "string",
                    "description": "Nom de la commune concernée par le dépôt",
                },
                "localisationDepot": {
                    "type": "string",
                    "description": (
                        "Précision sur le lieu du dépôt (rue, chemin, lieu-dit, coordonnées)"
                    ),
                },
                "volumeM3": {
                    "type": "number",
                    "description": "Volume chiffré estimé en m3 (ex: 0.5, 2.0, 5.0, 15.0)",
                },
                "typesDepot": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "enum": CONSTATATION_TYPE_DEPOT_CHOICES,
                    },
                    "description": "Types de déchets constatés parmi la nomenclature officielle",
                },
                "natureTerrain": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "enum": CONSTATATION_NATURE_TERRAIN_CHOICES,
                    },
                    "description": (
                        "Nature du terrain : 'Terrain public', 'Forêt domaniale', "
                        "'Terrain privé' ou 'Je ne sais pas'"
                    ),
                },
                "auteurIdentifie": {
                    "type": "boolean",
                    "description": "Si l'auteur du dépôt a été identifié ou soupçonné",
                },
                "precisionsDepot": {
                    "type": "string",
                    "description": "Remarques ou détails complémentaires relevés",
                },
            },
            "required": ["typesDepot"],
        },
    },
}


def sse_event(data):
    """Format dictionary as Server-Sent Event for Vercel AI SDK."""
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


def stream_text_words(text_id, full_text, delay=0.045):
    """Emit text word-by-word with delay to produce a natural streaming effect."""
    tokens = re.findall(r"\S+\s*|\n", full_text)
    for token in tokens:
        yield sse_event({"type": "text-delta", "id": text_id, "delta": token})
        if delay > 0:
            time.sleep(delay)


class BaseAIAdapter:
    """Abstract interface for streaming chat adapters yielding Vercel AI SDK SSE events."""

    def stream_chat(self, messages, context=None):
        raise NotImplementedError


class MockAIAdapter(BaseAIAdapter):
    """Realistic mock adapter simulating regulatory advice and draft generation."""

    def stream_chat(self, messages, context=None):
        text_id = f"txt_{uuid.uuid4().hex[:8]}"
        last_user_message = get_last_user_message_text(messages)
        query = last_user_message.lower()
        logger.debug("MockAIAdapter stream_chat messages=%d", len(messages or []))
        keywords_draft = [
            "gravat",
            "déchet",
            "dechet",
            "pneu",
            "brouillon",
            "constat",
            "encombrant",
            "amiante",
            "déposer",
            "deposer",
            "signalement",
        ]
        wants_draft = any(kw in query for kw in keywords_draft)
        yield sse_event({"type": "start", "messageId": text_id})
        yield sse_event({"type": "text-start", "id": text_id})
        if wants_draft:
            intro_text = (
                "J'ai bien pris note de ces éléments concernant le dépôt sauvage constaté. "
                "Conformément à la réglementation (Code de l'environnement, art. L. 541-3), "
                "une première constatation contradictoire sur le terrain est indispensable "
                "pour amorcer la procédure administrative ou pénale.\n\n"
                "Voici les éléments prêts pour votre dossier. Vous pouvez valider "
                "et créer votre brouillon de constatation ci-dessous :"
            )
            yield from stream_text_words(text_id, intro_text)
            yield sse_event({"type": "text-end", "id": text_id})
            types_depot = []
            if "gravat" in query:
                types_depot.append("Gravats")
            if "pneu" in query:
                types_depot.append("Pneus")
            if "amiante" in query:
                types_depot.append("Amiante")
            if "vert" in query:
                types_depot.append("Déchets verts")
            if not types_depot:
                types_depot = ["Encombrants"]
            volume_m3 = 2.0
            if "10" in query or "important" in query or "gros" in query:
                volume_m3 = 6.0
            elif "petit" in query or "sac" in query or "moins" in query:
                volume_m3 = 0.5
            commune_match = re.search(
                r"(?:à|a|sur|commune de)\s+([A-ZÀ-Ÿ][a-zà-ÿ\-]+)", last_user_message
            )
            commune = commune_match.group(1) if commune_match else ""
            tool_call_id = f"call_{uuid.uuid4().hex[:10]}"
            tool_input = {
                "commune": commune,
                "localisationDepot": "Chemin rural / abords de voirie",
                "volumeM3": volume_m3,
                "typesDepot": types_depot,
                "natureTerrain": ["Terrain public"],
                "auteurIdentifie": False,
                "precisionsDepot": (
                    f"Signalé via l'assistant contextuel : {last_user_message.strip()}"
                ),
            }
            yield sse_event(
                {
                    "type": "tool-input-available",
                    "toolCallId": tool_call_id,
                    "toolName": "propose_constatation_draft",
                    "input": tool_input,
                }
            )
        elif any(kw in query for kw in ("délai", "delai", "procédure", "procedure")):
            text = (
                "Pour les dépôts sauvages, deux voies de procédure sont mobilisables par le "
                "maire ou l'agent assermenté :\n\n"
                "1. **Voie administrative (L. 541-3 C. Env.)** :\n"
                "- Transmission d'une mise en demeure avec un délai contradictoire "
                "(généralement 10 jours ouvrés pour formuler des observations).\n"
                "- Si le dépôt n'est pas évacué : arrêté d'astreinte journalière "
                "(jusqu'à 1500 €/jour) ou amende administrative (jusqu'à 15 000 €).\n\n"
                "2. **Voie pénale (R. 635-8 du Code pénal)** :\n"
                "- Rédaction d'un Procès-Verbal d'infraction, transmis au Procureur de la "
                "République dans les 5 jours de sa clôture.\n\n"
                "Avez-vous déjà relevé des indices ou identifié le contrevenant ?"
            )
            yield from stream_text_words(text_id, text)
            yield sse_event({"type": "text-end", "id": text_id})
        else:
            text = (
                "Bonjour ! Je suis l'assistant réglementaire de Stop Dépôt Sauvage.\n\n"
                "Je peux vous accompagner pour :\n"
                "- Connaître les règles et délais des procédures administratives et pénales.\n"
                "- Vérifier les pouvoirs de police du maire ou des agents assermentés.\n"
                "- **Préparer une constatation** et générer un brouillon en quelques secondes.\n\n"
                "Décrivez-moi le dépôt constaté ou posez-moi votre question juridique !"
            )
            yield from stream_text_words(text_id, text)
            yield sse_event({"type": "text-end", "id": text_id})


class OpenAICompatibleAIAdapter(BaseAIAdapter):
    """Generic adapter for OpenRouter, Mistral, Albert, or any OpenAI-compatible provider."""

    def __init__(
        self,
        api_key,
        model,
        base_url,
        timeout=DEFAULT_LLM_TIMEOUT,
        system_prompt=None,
    ):
        self.api_key = api_key
        self.model = model
        self.base_url = (base_url or "").rstrip("/")
        raw_timeout = int(timeout or DEFAULT_LLM_TIMEOUT)
        self.timeout = min(max(raw_timeout, MIN_LLM_TIMEOUT), MAX_LLM_TIMEOUT)
        self.system_prompt = system_prompt or get_default_system_prompt()

    def build_session_context_message(
        self, context: Optional[Dict[str, Any]]
    ) -> Optional[Dict[str, str]]:
        """Format the anonymized user/page/dossier context as a passive system message."""
        if not isinstance(context, dict) or not context:
            return None
        ctx_desc = []
        if profil := context.get("profil_usager"):
            ctx_desc.append(
                f"Profil usager : {profil} "
                f"({context.get('procedures_count', 0)} procédure(s) enregistrée(s))"
            )
        if current_path := context.get("current_path") or context.get("currentPath"):
            ctx_desc.append(f"Page active : {current_path}")
        if dossier_actif := context.get("dossier_actif"):
            vol_m3 = dossier_actif.get("volume_m3")
            vol_label = (
                f"{float(vol_m3):g} m³"
                if vol_m3 is not None
                else dossier_actif.get("volume_estime", "Inconnu")
            )
            types_list = dossier_actif.get("types_depot") or []
            types_label = ", ".join(types_list) if types_list else "non précisés"
            statut_auteur = dossier_actif.get("statut_auteur") or "non précisé"
            etat_dossier = (
                "brouillon" if dossier_actif.get("est_brouillon") else "dossier enregistré"
            )
            ctx_desc.append(
                f"Dossier consulté à l'écran #{dossier_actif.get('id')} ({etat_dossier}) : "
                f"étape '{dossier_actif.get('etape_metier')}', "
                f"volume exact : {vol_label}, "
                f"déchets : {types_label}, "
                f"statut auteur : {statut_auteur}, "
                f"auteur identifié : {dossier_actif.get('auteur_identifie')}, "
                f"statut AR : {dossier_actif.get('ar_statut')}"
            )
        elif form_context := context.get("form_context"):
            form_fields = []
            if commune := form_context.get("commune"):
                form_fields.append(f"Commune : {commune}")
            if volume_m3 := form_context.get("volumeM3"):
                form_fields.append(f"Volume : {volume_m3} m³")
            if types := form_context.get("typesDepot"):
                form_fields.append(f"Déchets : {', '.join(types)}")
            if terrain := form_context.get("natureTerrain"):
                form_fields.append(f"Terrain : {', '.join(terrain)}")
            if form_fields:
                ctx_desc.append(
                    "Formulaire de constatation en cours de saisie sur la page : "
                    f"{'; '.join(form_fields)} (À préserver et enrichir sans écraser)"
                )
        elif dossiers := context.get("dossiers_recents"):
            recap_dossiers = ", ".join(
                f"#{d.get('id')} ({d.get('etape_metier')})" for d in dossiers[:3]
            )
            ctx_desc.append(f"Historique passif des dossiers : {recap_dossiers}")
        if not ctx_desc:
            return None
        return {
            "role": "system",
            "content": (
                "Contexte de session (Information d'arrière-plan passive - "
                "NE PAS en parler sauf demande expresse de l'usager) : " + " | ".join(ctx_desc)
            ),
        }

    def build_rag_context_message(self, messages: List[Dict[str, Any]]) -> Optional[Dict[str, str]]:
        """Query the local RAG retriever using the last 2 user turns (and last assistant turn on short follow-ups)."""
        user_queries = []
        last_assistant_text = ""
        for m in reversed(messages):
            if not isinstance(m, dict):
                continue
            role = m.get("role")
            if role == "user":
                text = extract_raw_message_text(m).strip()
                if text:
                    user_queries.append(text)
                if len(user_queries) >= 2:
                    break
            elif role == "assistant" and not last_assistant_text and len(user_queries) == 1:
                last_assistant_text = extract_raw_message_text(m).strip()[:300]
        query_parts = list(reversed(user_queries))
        if user_queries and last_assistant_text and len(user_queries[0].split()) <= 6:
            query_parts.insert(-1, last_assistant_text)
        combined_query = " ".join(query_parts)
        if not combined_query:
            return None
        try:
            relevant_docs = get_retriever().search(combined_query, top_k=3)
        except Exception as e:
            logger.warning("Error retrieving knowledge docs: %s", e)
            return None
        if not relevant_docs:
            return None
        rag_context_blocks = [
            (
                f"### Fiche interne (sans URL publique — ne pas créer de lien) : "
                f"{doc['title']}\n{doc['content']}"
                if str(doc.get("source", "")).startswith(
                    ("Guide (", "Modèle (", "custom/", "modeles/")
                )
                else f"### Source : {doc['source']} ({doc['title']})\n{doc['content']}"
            )
            for doc in relevant_docs
        ]
        return {
            "role": "system",
            "content": (
                "DOCUMENTS OFFICIELS ET JURIDIQUES DE RÉFÉRENCE "
                "(À respecter impérativement) :\n\n"
                + "\n\n---\n\n".join(rag_context_blocks)
                + "\n\nCONSIGNE : Utilise ces documents officiels pour formuler "
                "une réponse juridiquement exacte."
            ),
        }

    @staticmethod
    def format_tool_calls_note(msg: Dict[str, Any]) -> str:
        """
        Convert historical assistant tool calls into concise plain-text context.
        Avoids sending orphan `tool_calls` without matching `role="tool"` messages,
        which causes HTTP 400 on OpenAI / OpenRouter / Mistral on turn 2+.
        """
        summaries = []
        if isinstance(raw_tool_calls := msg.get("tool_calls"), list):
            for tc in raw_tool_calls:
                if not isinstance(tc, dict):
                    continue
                if isinstance(fn := tc.get("function"), dict):
                    name = fn.get("name", "")
                    args = fn.get("arguments", "")
                else:
                    name = tc.get("toolName") or tc.get("name") or ""
                    args = json.dumps(tc.get("input") or tc.get("args") or {}, ensure_ascii=False)
                if name:
                    summaries.append(f"{name}({scrub_pii(str(args))[:300]})")
        if not summaries and isinstance(parts := msg.get("parts"), list):
            for part in parts:
                if not isinstance(part, dict):
                    continue
                part_type = part.get("type") or ""
                if not isinstance(part_type, str) or not part_type.startswith("tool-"):
                    continue
                name = part.get("toolName") or part.get("name") or ""
                if not name and part_type not in ("tool-input-available", "tool-call"):
                    name = part_type[len("tool-") :]
                args = json.dumps(part.get("input") or part.get("args") or {}, ensure_ascii=False)
                if name:
                    summaries.append(f"{name}({scrub_pii(args)[:300]})")
        if not summaries:
            return ""
        return f"[Proposition de brouillon déjà soumise à l'usager : {'; '.join(summaries)}]"

    def prepare_openai_messages(
        self,
        messages: List[Dict[str, Any]],
        context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Assemble the OpenAI-compatible message list: system prompt + session context + RAG,
        followed by PII-scrubbed user/assistant history within a sliding window.
        """
        system_messages: List[Dict[str, Any]] = [{"role": "system", "content": self.system_prompt}]
        if session_msg := self.build_session_context_message(context):
            system_messages.append(session_msg)
        if rag_msg := self.build_rag_context_message(messages):
            system_messages.append(rag_msg)
        history_messages: List[Dict[str, Any]] = []
        for msg in messages:
            if not isinstance(msg, dict):
                continue
            role = msg.get("role")
            if role not in ("user", "assistant"):
                # Strictly forbid client-injected system / developer / tool roles
                continue
            max_chars = MAX_USER_MESSAGE_CHARS if role == "user" else MAX_HISTORY_MESSAGE_CHARS
            raw_text = extract_raw_message_text(msg).strip()
            clean_text = scrub_pii(raw_text[:MAX_HISTORY_MESSAGE_CHARS])[:max_chars]
            if role == "assistant":
                tool_note = self.format_tool_calls_note(msg)
                if tool_note:
                    clean_text = (
                        f"{clean_text}\n{tool_note}".strip() if clean_text else tool_note
                    )[:MAX_HISTORY_MESSAGE_CHARS]
            if not clean_text:
                continue
            history_messages.append({"role": role, "content": clean_text})
        # Albert / vLLM rejects requests where the final message is from the assistant
        while history_messages and history_messages[-1]["role"] == "assistant":
            history_messages.pop()
        # Sliding window applies strictly to history, always preserving all system messages
        history_messages = history_messages[-MAX_HISTORY_MESSAGES:]
        return system_messages + history_messages

    def should_allow_draft_tool(
        self,
        openai_messages: List[Dict[str, Any]],
        context: Optional[Dict[str, Any]],
    ) -> bool:
        """
        Decide whether to expose propose_constatation_draft to the LLM.
        Disabled on already-saved dossiers and on pure fine-calculation questions.
        """
        if isinstance(context, dict):
            dossier_actif_ctx = context.get("dossier_actif")
            if (
                isinstance(dossier_actif_ctx, dict)
                and dossier_actif_ctx.get("est_brouillon") is False
            ):
                return False
        last_q_low = next(
            (
                str(m.get("content", "")).lower()
                for m in reversed(openai_messages)
                if m.get("role") == "user"
            ),
            "",
        )
        fine_calc_keywords = (
            "amende",
            "calcul",
            "tarif",
            "barème",
            "bareme",
            "formule",
            "montant",
        )
        draft_explicit_keywords = (
            "brouillon",
            "pré-remplir",
            "preremplir",
            "nouveau constat",
            "démarrer une constatation",
        )
        if any(k in last_q_low for k in fine_calc_keywords) and not any(
            k in last_q_low for k in draft_explicit_keywords
        ):
            return False
        return True

    def close_response(self, resp: Any) -> None:
        if resp is not None and hasattr(resp, "close"):
            try:
                resp.close()
            except Exception:
                pass

    def open_stream_with_retry(
        self,
        url: str,
        headers: Dict[str, str],
        payload: Dict[str, Any],
    ) -> Tuple[Optional[Any], Optional[str]]:
        """
        Open a streaming POST request to the LLM provider with a single automatic retry
        on HTTP 429 (honoring Retry-After up to 3s) and strict redirect blocking.
        Returns (response, None) on success or (None, sse_error_event) on failure.
        """
        resp = None
        try:
            resp = requests.post(
                url,
                headers=headers,
                json=payload,
                stream=True,
                timeout=self.timeout,
                allow_redirects=False,
            )
            if resp.status_code == 429:
                retry_after = RATE_LIMIT_RETRY_DELAY
                raw_retry_after = getattr(resp, "headers", {}).get("Retry-After")
                if raw_retry_after:
                    try:
                        retry_after = min(max(float(raw_retry_after), 0.5), 3.0)
                    except (TypeError, ValueError):
                        retry_after = RATE_LIMIT_RETRY_DELAY
                logger.warning(
                    "LLM API rate-limited (429) on %s, retrying once in %.1fs",
                    url,
                    retry_after,
                )
                self.close_response(resp)
                time.sleep(retry_after)
                resp = requests.post(
                    url,
                    headers=headers,
                    json=payload,
                    stream=True,
                    timeout=self.timeout,
                    allow_redirects=False,
                )
            if resp.status_code == 429:
                logger.warning("LLM API still rate-limited (429) after retry on %s", url)
                record_chatbot_sentry_event(
                    event_type="chatbot_llm_rate_limited",
                    provider=self.base_url,
                    model=self.model,
                    level="warning",
                    extra={"status_code": 429},
                )
                self.close_response(resp)
                return None, sse_event(
                    {
                        "type": "error",
                        "errorText": (
                            "L'assistant est très sollicité en ce moment, "
                            "veuillez réessayer dans quelques instants."
                        ),
                    }
                )
            if 300 <= resp.status_code < 400:
                logger.warning("Blocked HTTP %s redirect from LLM URL %s", resp.status_code, url)
                record_chatbot_sentry_event(
                    event_type="chatbot_llm_redirect_blocked",
                    provider=self.base_url,
                    model=self.model,
                    level="warning",
                    extra={"status_code": resp.status_code},
                )
                self.close_response(resp)
                return None, sse_event(
                    {
                        "type": "error",
                        "errorText": "Erreur de communication avec le fournisseur d'IA.",
                    }
                )
            if not resp.ok:
                logger.error(
                    "LLM API returned error %s on %s: %s",
                    resp.status_code,
                    url,
                    getattr(resp, "text", "")[:300],
                )
                self.close_response(resp)
                resp.raise_for_status()
            return resp, None
        except requests.exceptions.Timeout:
            self.close_response(resp)
            logger.warning("Timeout (%ss) during LLM request to %s", self.timeout, url)
            record_chatbot_sentry_event(
                event_type="chatbot_llm_timeout",
                provider=self.base_url,
                model=self.model,
                level="warning",
                extra={"timeout": self.timeout},
            )
            return None, sse_event(
                {
                    "type": "error",
                    "errorText": "La réponse prend plus de temps que prévu, veuillez réessayer.",
                }
            )
        except Exception as e:
            self.close_response(resp)
            logger.exception("Error during LLM request to %s: %s", url, e)
            return None, sse_event(
                {
                    "type": "error",
                    "errorText": "Erreur de communication avec le fournisseur d'IA.",
                }
            )

    def iter_sse_events(self, resp: Any, text_id: str):
        """Translate an OpenAI streaming HTTP response into Vercel AI SDK v7 SSE events."""
        yield sse_event({"type": "start", "messageId": text_id})
        yield sse_event({"type": "text-start", "id": text_id})
        accumulated_tool_call: Optional[Dict[str, Any]] = None
        accumulated_text_chunks: List[str] = []
        try:
            for line in resp.iter_lines():
                if not line:
                    continue
                decoded_line = line.decode("utf-8", errors="replace")
                if not decoded_line.startswith("data: "):
                    continue
                data_str = decoded_line[6:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    chunk = json.loads(data_str)
                    choices = chunk.get("choices") or []
                    if not choices:
                        continue
                    delta = choices[0].get("delta", {})
                    if content_delta := delta.get("content"):
                        # Preventive filtering of residual vLLM / DeepSeek tool-call tags
                        if "</｜DSML｜" in content_delta or "<｜DSML｜" in content_delta:
                            continue
                        accumulated_text_chunks.append(content_delta)
                        yield sse_event(
                            {"type": "text-delta", "id": text_id, "delta": content_delta}
                        )
                    if tool_calls := delta.get("tool_calls"):
                        for tc in tool_calls:
                            if accumulated_tool_call is None:
                                accumulated_tool_call = {
                                    "id": tc.get("id") or f"call_{uuid.uuid4().hex[:8]}",
                                    "name": tc.get("function", {}).get("name", ""),
                                    "arguments": tc.get("function", {}).get("arguments", ""),
                                }
                            elif fn := tc.get("function"):
                                if fn_name := fn.get("name"):
                                    accumulated_tool_call["name"] = fn_name
                                if args_chunk := fn.get("arguments"):
                                    accumulated_tool_call["arguments"] += args_chunk
                except Exception as e:
                    logger.warning("Error decoding LLM chunk: %s", e)
                    continue
        except requests.exceptions.Timeout:
            logger.warning("LLM stream timed out mid-response")
            yield sse_event(
                {
                    "type": "error",
                    "errorText": (
                        "Le service d'intelligence artificielle a mis trop de temps à répondre."
                    ),
                }
            )
            return
        except requests.exceptions.RequestException as e:
            logger.warning("LLM stream interrupted: %s", e)
            yield sse_event(
                {
                    "type": "error",
                    "errorText": (
                        "La connexion avec le service d'intelligence artificielle "
                        "a été interrompue."
                    ),
                }
            )
            return
        if (
            accumulated_tool_call
            and accumulated_tool_call.get("name") == "propose_constatation_draft"
            and not "".join(accumulated_text_chunks).strip()
        ):
            companion_text = (
                "J'ai pré-rempli les informations de votre constatation ci-dessous. "
                "Vous pouvez les vérifier et lancer votre dossier via "
                "[**Démarrer une constatation**](/demarrer-constatation)."
            )
            accumulated_text_chunks.append(companion_text)
            yield sse_event({"type": "text-delta", "id": text_id, "delta": companion_text})
        yield sse_event({"type": "text-end", "id": text_id})
        logger.debug(
            "LLM stream completed model=%s chars=%d tool=%s",
            self.model,
            sum(len(c) for c in accumulated_text_chunks),
            accumulated_tool_call.get("name") if accumulated_tool_call else None,
        )
        if accumulated_tool_call and accumulated_tool_call.get("name"):
            try:
                args = json.loads(accumulated_tool_call["arguments"] or "{}")
            except Exception:
                args = {}
            yield sse_event(
                {
                    "type": "tool-input-available",
                    "toolCallId": accumulated_tool_call["id"],
                    "toolName": accumulated_tool_call["name"],
                    "input": args,
                }
            )

    def stream_chat(self, messages, context=None):
        """Validate SSRF safety, send the prepared payload, and yield Vercel AI SDK SSE events."""
        allow_private_network = bool(getattr(settings, "DEBUG", False))
        if not is_safe_external_url(self.base_url, allow_private=allow_private_network):
            logger.warning("Blocked unsafe LLM base_url: %s", self.base_url)
            record_chatbot_sentry_event(
                event_type="chatbot_llm_ssrf_blocked",
                provider=self.base_url,
                model=self.model,
                level="warning",
            )
            yield sse_event(
                {
                    "type": "error",
                    "errorText": (
                        "Configuration de l'URL du fournisseur d'IA invalide ou non autorisée."
                    ),
                }
            )
            return
        text_id = f"txt_{uuid.uuid4().hex[:8]}"
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        openai_messages = self.prepare_openai_messages(messages, context=context)
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": openai_messages,
            "stream": True,
            "max_tokens": DEFAULT_MAX_OUTPUT_TOKENS,
        }
        if self.should_allow_draft_tool(openai_messages, context):
            payload["tools"] = [TOOL_PROPOSE_CONSTATATION_DRAFT]
            payload["tool_choice"] = "auto"
        logger.debug(
            "LLM request url=%s model=%s timeout=%ss messages=%d tools=%s",
            url,
            self.model,
            self.timeout,
            len(openai_messages),
            "tools" in payload,
        )
        resp, error_event = self.open_stream_with_retry(url, headers, payload)
        if error_event is not None:
            yield error_event
            return
        try:
            yield from self.iter_sse_events(resp, text_id)
        finally:
            self.close_response(resp)


def get_ai_adapter():
    """
    Instantiate the AI adapter from the ChatbotConfig database singleton.
    """
    db_config = None
    try:
        db_config = ChatbotConfig.get_solo()
    except Exception as e:
        logger.warning("Could not load ChatbotConfig from database: %s", e)
    provider = (
        (db_config.provider if db_config and db_config.provider else None) or "mock"
    ).lower()
    api_key = (db_config.api_key if db_config and db_config.api_key else None) or ""
    model = (db_config.model if db_config and db_config.model else None) or ""
    base_url = (db_config.base_url if db_config and db_config.base_url else None) or ""
    raw_timeout = (
        db_config.timeout if db_config and db_config.timeout else None
    ) or DEFAULT_LLM_TIMEOUT
    timeout = min(max(int(raw_timeout), MIN_LLM_TIMEOUT), MAX_LLM_TIMEOUT)
    system_prompt = (
        db_config.system_prompt if db_config and db_config.system_prompt else None
    ) or get_default_system_prompt()
    if provider == "mock":
        return MockAIAdapter()
    if provider in PROVIDER_DEFAULTS:
        defaults = PROVIDER_DEFAULTS[provider]
        return OpenAICompatibleAIAdapter(
            api_key=api_key,
            model=model or defaults["model"],
            base_url=base_url or defaults["base_url"],
            timeout=timeout,
            system_prompt=system_prompt,
        )
    if provider == "custom":
        return OpenAICompatibleAIAdapter(
            api_key=api_key,
            model=model,
            base_url=base_url,
            timeout=timeout,
            system_prompt=system_prompt,
        )
    logger.warning("Unknown AI provider '%s', falling back to mock.", provider)
    return MockAIAdapter()
