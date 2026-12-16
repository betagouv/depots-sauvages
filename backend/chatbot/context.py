import math
import re

from backend.constatations.views import get_user_constatations_queryset

# Regular expressions for scrubbing personally identifiable information (PII)
EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
PHONE_REGEX = re.compile(
    r"(?<!\w)(?:\+33\s*(?:\(0\)\s*)?|0033\s*(?:\(0\)\s*)?|0)\s*[1-9](?:[\s.-]*\d{2}){4}(?!\d)"
)
SIRET_SIREN_REGEX = re.compile(r"\b\d{3}\s*\d{3}\s*\d{3}(?:\s*\d{5})?\b")
IMMATRICULATION_REGEX = re.compile(
    r"\b[A-Z]{2}[-\s]?\d{3}[-\s]?[A-Z]{2}\b"
    r"|\b\d{1,4}[-\s]?(?!(?-i:et|ou|au|du|de|en|le|la|un|des|les|"
    r"par|sur|aux|ans|eur|kg|cm|mm|km|ha)\b)[A-Z]{2,3}[-\s]?\d{2}\b",
    re.IGNORECASE,
)
# Contextual vehicle plate (catches foreign plates, typos, or partial masks like "plaque XX-DDD-FF8")
CONTEXTUAL_IMMATRICULATION_REGEX = re.compile(
    r"(\b(?:plaque(?:\s+d['’]immatriculation)?|immatriculation|immat\.?|immatricul[ée]e?s?)\b"
    r"\s*(?::|est|n°|num[ée]ro)?\s*)"
    r"([A-Za-z0-9]{1,4}(?:-[A-Za-z0-9]{1,4}){1,2})\b",
    re.IGNORECASE,
)
# French postal addresses (e.g. "4 rue de paris", "12 bis avenue Victor Hugo, 75016 Paris")
_ADDRESS_STOP_WORDS = (
    r"et|ou|mais|donc|car|qui|que|qu['’]|dont|o[ùu]|il|elle|ils|elles|on|nous|vous|"
    r"est|sont|a|ont|[ée]tait|habite|jette|d[ée]pose|pour|avec|sans|dans|par"
)
ADDRESS_REGEX = re.compile(
    r"\b\d{1,4}(?:\s*(?:bis|ter|quater))?\s+"
    r"(?:rue|avenue|av\.?|boulevard|bd\.?|impasse|all[ée]e|chemin|route|rte\.?|"
    r"place|pl\.?|square|sq\.?|lieu-dit|cours|passage|voie|quai|faubourg|fbg\.?|"
    r"r[ée]sidence|lotissement|hameau|sentier|traverse)\b"
    r"(?:\s+(?:de\s+la|de\s+l['’]|du|des|de|d['’]|le|la|les|l['’]|aux|au|en|sur|sous))?"
    rf"(?:\s+(?!\b(?:{_ADDRESS_STOP_WORDS})\b)[A-Za-zÀ-ÖØ-öø-ÿ0-9'’-]+){{1,4}}"
    r"(?:\s*,?\s*\d{5}(?:\s+[A-Za-zÀ-ÖØ-öø-ÿ'’-]+){1,3})?",
    re.IGNORECASE,
)
# Unnumbered named French streets (e.g. "rue des Lilas", "avenue Victor Hugo")
UNNUMBERED_STREET_REGEX = re.compile(
    r"\b(?i:rue|avenue|boulevard|impasse|all[ée]e|chemin|route|square|faubourg|lotissement|sentier)\b"
    r"(?:\s+(?i:de\s+la|de\s+l['’]|du|des|de|d['’]|le|la|les|l['’]|aux|au))?"
    r"\s+[A-ZÀ-ÖØ-Þ][A-Za-zÀ-ÖØ-öø-ÿ'’-]+"
    r"(?:\s+[A-ZÀ-ÖØ-Þ][A-Za-zÀ-ÖØ-öø-ÿ'’-]+){0,2}"
)
# Contextual mixed-case person names (e.g. "l'auteur est Jean Dupont", "accusant Victor Grange")
CONTEXTUAL_PERSON_NAME_REGEX = re.compile(
    r"(\b(?i:l['’]auteur\s+est|auteur\s*:|contrevenant\s*(?:est|:)|responsable\s*(?:est|:)|"
    r"nomm[ée]e?|appel[ée]e?|s['’]appelle|accusant|nom\s*:)\s+)"
    r"([A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+(?:-[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+)?\s+"
    r"[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+(?:-[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+)?)\b"
)
# Nominative person names with civility (e.g. "M. Dupont", "Mme Marie Martin")
CIVILITE_NAME_REGEX = re.compile(
    r"\b(?:M\.|Mr\.?|Mme\.?|Mlle\.?|Monsieur|Madame|Mademoiselle)\s+"
    r"[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ'’-]+(?:\s+[A-ZÀ-ÖØ-Þ][A-Za-zÀ-ÖØ-öø-ÿ'’-]+){0,2}\b"
)
# "Prénom NOM" pattern with uppercase surname (e.g. "Arthur POLLUEUR")
PRENOM_NOM_MAJ_REGEX = re.compile(
    r"\b([A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+(?:-[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+)?)\s+"
    r"([A-ZÀ-ÖØ-Þ]{2,}(?:-[A-ZÀ-ÖØ-Þ]{2,})?)\b"
)
_EXCLUDED_FIRST_WORDS = frozenset(
    {
        "Le",
        "La",
        "Les",
        "Un",
        "Une",
        "Des",
        "Du",
        "Au",
        "Aux",
        "En",
        "Et",
        "Ou",
        "Mais",
        "Pour",
        "Par",
        "Sur",
        "Sous",
        "Dans",
        "Avec",
        "Sans",
        "Chez",
        "Vers",
        "De",
        "Ce",
        "Cet",
        "Cette",
        "Ces",
        "Mon",
        "Ma",
        "Mes",
        "Son",
        "Sa",
        "Ses",
        "Notre",
        "Votre",
        "Leur",
        "Qui",
        "Que",
        "Quel",
        "Quelle",
        "Voici",
        "Voilà",
        "Bonjour",
        "Bonsoir",
        "Merci",
        "Oui",
        "Non",
        "Si",
        "Il",
        "Elle",
        "On",
        "Nous",
        "Vous",
        "Ils",
        "Elles",
        "Je",
        "Tu",
        "Article",
        "Art",
        "Code",
        "Dossier",
        "Rapport",
        "Lettre",
        "Arrêté",
        "Titre",
        "Dépôt",
        "Déchet",
        "Déchets",
        "Terrain",
        "Plaque",
        "Numéro",
        "Adresse",
        "Commune",
        "Mairie",
        "Agent",
        "Auteur",
        "Stop",
        "Assistant",
        "Procédure",
        "Service",
        "Police",
        "Gendarmerie",
        "Préfet",
        "Maire",
    }
)
_EXCLUDED_UPPERCASE_ACRONYMS = frozenset(
    {
        "VHU",
        "LRAR",
        "NPAI",
        "EPCI",
        "OFB",
        "ONF",
        "SDS",
        "CE",
        "CGCT",
        "RGPD",
        "PII",
        "ID",
        "IA",
        "FAQ",
        "SIV",
        "FNI",
        "VIN",
        "SIRET",
        "SIREN",
        "AR",
        "PV",
        "OPJ",
        "APJA",
        "ASVP",
        "PM",
        "DREAL",
        "DDT",
        "DDTM",
        "ADEME",
        "DINUM",
        "API",
        "URL",
        "PDF",
        "EUR",
        "TTC",
        "HT",
        "M3",
        "CGU",
        "TV",
        "TVA",
        "SA",
        "SAS",
        "SARL",
        "EURL",
    }
)


def _scrub_prenom_nom_maj(match):
    first, last = match.group(1), match.group(2)
    if first in _EXCLUDED_FIRST_WORDS or last in _EXCLUDED_UPPERCASE_ACRONYMS:
        return match.group(0)
    return "[NOM_MASQUÉ]"


def scrub_pii(text):
    """
    Remove or mask nominative and sensitive data (emails, phone numbers,
    SIRET/SIREN numbers, vehicle registration plates, postal addresses,
    and nominative person names) before forwarding to LLM or storing.
    """
    if not text or not isinstance(text, str):
        return ""
    scrubbed = EMAIL_REGEX.sub("[EMAIL_MASQUÉ]", text)
    scrubbed = PHONE_REGEX.sub("[TÉL_MASQUÉ]", scrubbed)
    scrubbed = SIRET_SIREN_REGEX.sub("[SIRET/SIREN_MASQUÉ]", scrubbed)
    scrubbed = CONTEXTUAL_IMMATRICULATION_REGEX.sub(r"\1[IMMATRICULATION_MASQUÉE]", scrubbed)
    scrubbed = IMMATRICULATION_REGEX.sub("[IMMATRICULATION_MASQUÉE]", scrubbed)
    scrubbed = ADDRESS_REGEX.sub("[ADRESSE_MASQUÉE]", scrubbed)
    scrubbed = UNNUMBERED_STREET_REGEX.sub("[ADRESSE_MASQUÉE]", scrubbed)
    scrubbed = CIVILITE_NAME_REGEX.sub("[NOM_MASQUÉ]", scrubbed)
    scrubbed = CONTEXTUAL_PERSON_NAME_REGEX.sub(r"\1[NOM_MASQUÉ]", scrubbed)
    scrubbed = PRENOM_NOM_MAJ_REGEX.sub(_scrub_prenom_nom_maj, scrubbed)
    return scrubbed


def resolve_etape_metier(suivi, procedure):
    """
    Determine the human-readable procedure step for the assistant context
    (mirrors the dashboard columns).
    """
    if procedure.is_draft:
        return "Brouillon à finaliser"
    if suivi and suivi.cloture_anticipee_motif:
        return "Clôturé avant la fin"
    if not procedure.auteur_identifie:
        if suivi and suivi.dossier_archive:
            return "Clôturé (Auteur non identifié)"
        if suivi and suivi.identification_reussie is False:
            return "Identification infructueuse (prêt pour clôture)"
        return "Recherche de l'auteur présumé"
    if not suivi:
        return "Pièces de procédure à signer"
    # Check document signature status
    if not (suivi.preuves_fournies and suivi.constatation_signee and suivi.lettre_signe):
        return "Documents à signer (Rapport et/ou Lettre d'information)"
    if not suivi.lettre_envoyee:
        return "Lettre d'information prête à être envoyée (LRAR)"
    if not (suivi.ar_recu and (suivi.ar_statut == "npai" or suivi.ar_presentation_date)):
        return "En attente de retour de l'accusé de réception (AR)"
    if suivi.ar_statut == "npai":
        if suivi.decision_poursuite == "abandon":
            return "Abandon validé (Auteur introuvable NPAI)"
        return "Courrier retourné NPAI - Recherche d'adresse nécessaire"
    if suivi.decision_poursuite == "sanction":
        if suivi.dossier_archive:
            return "Dossier clôturé (Sanction)"
        if suivi.notification_sanction_envoyee and suivi.titre_recette_emis:
            return "Amende notifiée et titre émis (en attente recouvrement Trésor public)"
        return "Action de sanction en cours (Arrêté et Titre à finaliser)"
    if suivi.decision_poursuite == "abandon":
        return "Dossier en cours d'abandon de poursuites"
    return "Période du contradictoire ou décision de poursuite à prendre"


def summarize_procedure(proc):
    """Build a Zero-PII summary dict for a single constatation/procedure."""
    suivi = getattr(proc, "suivi_procedure", None)
    return {
        "id": proc.id,
        "est_brouillon": proc.is_draft,
        "etape_metier": resolve_etape_metier(suivi, proc),
        "volume_estime": (
            f"{float(proc.volume_m3):g} m³"
            if proc.volume_m3 is not None
            else (proc.volume_depot or "Inconnu")
        ),
        "volume_m3": float(proc.volume_m3) if proc.volume_m3 is not None else None,
        "types_depot": proc.types_depot or [],
        "nature_terrain": proc.nature_terrain or ["non renseigné"],
        "auteur_identifie": proc.auteur_identifie is True,
        "statut_auteur": proc.statut_auteur
        or ("Entreprise" if proc.entreprise_francaise else "Particulier"),
        "ar_statut": getattr(suivi, "ar_statut", None) if suivi else None,
        "ar_presentation_date": (
            str(suivi.ar_presentation_date) if suivi and suivi.ar_presentation_date else None
        ),
        "decision_poursuite": getattr(suivi, "decision_poursuite", None) if suivi else None,
        "montant_amende": (
            float(suivi.montant_amende) if suivi and suivi.montant_amende is not None else None
        ),
        "dossier_archive": getattr(suivi, "dossier_archive", False) if suivi else False,
    }


def clean_single_line(value, max_len=120) -> str:
    """Collapse newlines, scrub PII, and truncate a form field value."""
    text = " ".join(str(value).splitlines()).strip()
    return scrub_pii(text)[:max_len]


def sanitize_form_context(form_context):
    """Whitelist, validate, and PII-scrub active constatation form fields."""
    if not isinstance(form_context, dict) or not form_context:
        return None
    safe_form_data = {}
    if commune := form_context.get("commune"):
        safe_form_data["commune"] = clean_single_line(commune, max_len=120)
    if localisation := form_context.get("localisationDepot"):
        safe_form_data["localisationDepot"] = clean_single_line(localisation, max_len=160)
    if form_context.get("volumeM3") is not None:
        try:
            vol = float(form_context["volumeM3"])
            if math.isfinite(vol) and 0 <= vol <= 10000:
                safe_form_data["volumeM3"] = vol
        except (ValueError, TypeError):
            pass
    if isinstance(types := form_context.get("typesDepot"), list):
        safe_form_data["typesDepot"] = [clean_single_line(t, max_len=80) for t in types[:20] if t]
    if isinstance(terrain := form_context.get("natureTerrain"), list):
        safe_form_data["natureTerrain"] = [
            clean_single_line(t, max_len=80) for t in terrain[:10] if t
        ]
    if isinstance(form_context.get("auteurIdentifie"), bool):
        safe_form_data["auteurIdentifie"] = form_context["auteurIdentifie"]
    if precisions := form_context.get("precisionsDepot"):
        safe_form_data["precisionsDepot"] = clean_single_line(precisions, max_len=500)
    return safe_form_data


def build_safe_user_context(user, current_path="", form_context=None):
    """
    Build a strictly anonymized and safe (Zero-PII) context dictionary
    for the AI assistant's system prompt.
    Also incorporates the active state of the constatation form if provided.
    """
    if not user or not getattr(user, "is_authenticated", False):
        return {
            "is_authenticated": False,
            "profil_usager": "anonyme",
            "procedures_count": 0,
            "dossiers": [],
        }
    procedures_qs = get_user_constatations_queryset(user).select_related("suivi_procedure")
    procedures_count = procedures_qs.count()
    # Detect the ID of an active procedure from the route
    # e.g., /suivi-procedure/14, /constatation/14, or /constatation-fin/14
    active_id_match = re.search(
        r"/(?:suivi-procedure|constatation(?:-fin)?)/(\d+)", current_path or ""
    )
    active_procedure_id = int(active_id_match.group(1)) if active_id_match else None
    recent_procedures = list(procedures_qs.order_by("-id")[:5])
    dossiers_summary = [summarize_procedure(proc) for proc in recent_procedures]
    dossier_actif_summary = None
    if active_procedure_id:
        dossier_actif_summary = next(
            (item for item in dossiers_summary if item["id"] == active_procedure_id), None
        )
        if dossier_actif_summary is None:
            active_proc = procedures_qs.filter(id=active_procedure_id).first()
            if active_proc is not None:
                dossier_actif_summary = summarize_procedure(active_proc)
    profil_usager = (
        "primo_utilisateur_sans_procedure"
        if procedures_count == 0
        else "utilisateur_avec_procedures"
    )
    return {
        "is_authenticated": True,
        "profil_usager": profil_usager,
        "procedures_count": procedures_count,
        "current_path": current_path,
        "form_context": sanitize_form_context(form_context),
        "dossier_actif": dossier_actif_summary,
        "dossiers_recents": dossiers_summary,
    }
