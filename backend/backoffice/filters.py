import unicodedata

import django_filters
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.models import Q, Value
from django.db.models.functions import Concat

from backend.constatations.models import Constatation
from backend.teams.models import Team, TeamAutoCreationExclusion


def strip_accents(text):
    if not text:
        return ""
    return "".join(
        c for c in unicodedata.normalize("NFD", str(text)) if unicodedata.category(c) != "Mn"
    ).lower()


class BackofficeProcedureFilterSet(django_filters.FilterSet):
    cas_reels = django_filters.CharFilter(method="filter_cas_reels")
    casReels = django_filters.CharFilter(method="filter_cas_reels")
    auteur_identifie = django_filters.CharFilter(method="filter_auteur_identifie")
    auteurIdentifie = django_filters.CharFilter(method="filter_auteur_identifie")
    besoin_accompagnement = django_filters.CharFilter(method="filter_besoin_accompagnement")
    besoinAccompagnement = django_filters.CharFilter(method="filter_besoin_accompagnement")
    etape = django_filters.CharFilter(method="filter_etape")
    traitement = django_filters.CharFilter(field_name="suivi_procedure__statut_traitement")
    assignee = django_filters.CharFilter(method="filter_assignee")
    search = django_filters.CharFilter(method="filter_search")

    class Meta:
        model = Constatation
        fields = [
            "cas_reels",
            "casReels",
            "auteur_identifie",
            "auteurIdentifie",
            "besoin_accompagnement",
            "besoinAccompagnement",
            "etape",
            "traitement",
            "assignee",
            "search",
        ]

    def filter_boolean_field(self, queryset, field_name, value):
        if value == "Oui":
            return queryset.filter(**{field_name: True})
        elif value == "Non":
            return queryset.filter(**{field_name: False})
        return queryset

    def filter_cas_reels(self, queryset, name, value):
        if value == "Oui":
            return queryset.filter(ceci_est_un_test=False)
        elif value == "Non":
            return queryset.filter(ceci_est_un_test=True)
        return queryset

    def filter_auteur_identifie(self, queryset, name, value):
        return self.filter_boolean_field(queryset, "auteur_identifie", value)

    def filter_besoin_accompagnement(self, queryset, name, value):
        return self.filter_boolean_field(queryset, "besoin_accompagnement", value)

    def filter_etape(self, queryset, name, value):
        if value and value != "Tous" and value.isdigit():
            etape_int = int(value)
            if etape_int >= 5:
                return queryset.filter(suivi_procedure__etape_en_cours__gte=5)
            return queryset.filter(suivi_procedure__etape_en_cours=etape_int)
        return queryset

    def filter_assignee(self, queryset, name, value):
        if not value or value == "Tous":
            return queryset
        if value in ("None", "null"):
            return queryset.filter(suivi_procedure__personne_assignee__isnull=True)
        elif value.isdigit():
            return queryset.filter(suivi_procedure__personne_assignee_id=int(value))
        return queryset

    def filter_search(self, queryset, name, value):
        value = (value or "").strip()
        if not value:
            return queryset
        cleaned_id = value.lstrip("#")
        procedure_id = int(cleaned_id) if cleaned_id.isdigit() else None
        if connection.vendor == "postgresql":
            queryset = queryset.annotate(
                agent_full_name=Concat("constatant_prenom", Value(" "), "constatant_nom"),
                agent_reverse_full_name=Concat("constatant_nom", Value(" "), "constatant_prenom"),
            )
            query = (
                Q(commune__unaccent__icontains=value)
                | Q(constatant_nom__unaccent__icontains=value)
                | Q(constatant_prenom__unaccent__icontains=value)
                | Q(agent_full_name__unaccent__icontains=value)
                | Q(agent_reverse_full_name__unaccent__icontains=value)
                | Q(user__email__unaccent__icontains=value)
            )
            if procedure_id is not None:
                query |= Q(id=procedure_id)
            return queryset.filter(query)
        normalized_query = strip_accents(value)
        matching_ids = []
        for pk, commune, nom, prenom, email in queryset.values_list(
            "id", "commune", "constatant_nom", "constatant_prenom", "user__email"
        ):
            full_name = f"{prenom or ''} {nom or ''}".strip()
            reverse_full_name = f"{nom or ''} {prenom or ''}".strip()
            if (
                (procedure_id is not None and pk == procedure_id)
                or normalized_query in strip_accents(commune)
                or normalized_query in strip_accents(nom)
                or normalized_query in strip_accents(prenom)
                or normalized_query in strip_accents(full_name)
                or normalized_query in strip_accents(reverse_full_name)
                or normalized_query in strip_accents(email)
            ):
                matching_ids.append(pk)
        return queryset.filter(id__in=matching_ids)


class BackofficeUserFilterSet(django_filters.FilterSet):
    search = django_filters.CharFilter(method="filter_search")
    procedures_count = django_filters.CharFilter(method="filter_procedures_count")
    has_procedures = django_filters.CharFilter(method="filter_has_procedures")
    has_proconnect = django_filters.CharFilter(method="filter_has_proconnect")
    team__name = django_filters.CharFilter(
        field_name="profile__team__name", lookup_expr="icontains"
    )
    team__siret = django_filters.CharFilter(
        field_name="profile__team__siret", lookup_expr="icontains"
    )
    team_name = django_filters.CharFilter(field_name="profile__team__name", lookup_expr="icontains")
    team_siret = django_filters.CharFilter(
        field_name="profile__team__siret", lookup_expr="icontains"
    )
    has_team = django_filters.CharFilter(method="filter_has_team")

    class Meta:
        model = get_user_model()
        fields = [
            "search",
            "procedures_count",
            "has_procedures",
            "has_proconnect",
            "team__name",
            "team__siret",
            "team_name",
            "team_siret",
            "has_team",
        ]

    def filter_search(self, queryset, name, value):
        value = (value or "").strip()
        if not value:
            return queryset
        if connection.vendor == "postgresql":
            queryset = queryset.annotate(
                user_full_name=Concat("first_name", Value(" "), "last_name"),
                user_reverse_full_name=Concat("last_name", Value(" "), "first_name"),
            )
            return queryset.filter(
                Q(email__unaccent__icontains=value)
                | Q(first_name__unaccent__icontains=value)
                | Q(last_name__unaccent__icontains=value)
                | Q(user_full_name__unaccent__icontains=value)
                | Q(user_reverse_full_name__unaccent__icontains=value)
                | Q(profile__team__name__unaccent__icontains=value)
                | Q(profile__team__siret__icontains=value)
                | Q(proconnect_profile__siret__icontains=value)
                | Q(proconnect_profile__siren__icontains=value)
                | Q(proconnect_profile__organization_label__unaccent__icontains=value)
            )
        normalized_query = strip_accents(value)
        matching_ids = []
        for (
            pk,
            email,
            first_name,
            last_name,
            team_name,
            team_siret,
            pc_siret,
            pc_siren,
            pc_org,
        ) in queryset.values_list(
            "id",
            "email",
            "first_name",
            "last_name",
            "profile__team__name",
            "profile__team__siret",
            "proconnect_profile__siret",
            "proconnect_profile__siren",
            "proconnect_profile__organization_label",
        ):
            full_name = f"{first_name or ''} {last_name or ''}".strip()
            reverse_full_name = f"{last_name or ''} {first_name or ''}".strip()
            if (
                normalized_query in strip_accents(email)
                or normalized_query in strip_accents(first_name)
                or normalized_query in strip_accents(last_name)
                or normalized_query in strip_accents(full_name)
                or normalized_query in strip_accents(reverse_full_name)
                or normalized_query in strip_accents(team_name)
                or normalized_query in strip_accents(team_siret)
                or normalized_query in strip_accents(pc_siret)
                or normalized_query in strip_accents(pc_siren)
                or normalized_query in strip_accents(pc_org)
            ):
                matching_ids.append(pk)
        return queryset.filter(id__in=matching_ids)

    def filter_has_team(self, queryset, name, value):
        if value == "Oui" or value == "true" or value == "1":
            return queryset.filter(profile__team__isnull=False)
        elif value == "Non" or value == "false" or value == "0":
            return queryset.filter(Q(profile__isnull=True) | Q(profile__team__isnull=True))
        return queryset

    def filter_procedures_count(self, queryset, name, value):
        if value == "0" or value == "zero":
            return queryset.filter(procedures_count=0)
        elif value == ">0" or value == "gt0":
            return queryset.filter(procedures_count__gt=0)
        return queryset

    def filter_has_procedures(self, queryset, name, value):
        if value == "Oui" or value == "true" or value == "1":
            return queryset.filter(procedures_count__gt=0)
        elif value == "Non" or value == "false" or value == "0":
            return queryset.filter(procedures_count=0)
        return queryset

    def filter_has_proconnect(self, queryset, name, value):
        if value == "Oui" or value == "true" or value == "1":
            return queryset.filter(proconnect_profile__isnull=False)
        elif value == "Non" or value == "false" or value == "0":
            return queryset.filter(proconnect_profile__isnull=True)
        return queryset


class BackofficeTeamFilterSet(django_filters.FilterSet):
    search = django_filters.CharFilter(method="filter_search")

    class Meta:
        model = Team
        fields = ["search", "siret", "siren"]

    def filter_search(self, queryset, name, value):
        if value:
            return queryset.filter(
                Q(name__icontains=value) | Q(siret__icontains=value) | Q(siren__icontains=value)
            )
        return queryset


class BackofficeTeamAutoCreationExclusionFilterSet(django_filters.FilterSet):
    search = django_filters.CharFilter(method="filter_search")

    class Meta:
        model = TeamAutoCreationExclusion
        fields = ["search", "siren"]

    def filter_search(self, queryset, name, value):
        if value:
            return queryset.filter(
                Q(label__icontains=value) | Q(siren__icontains=value) | Q(reason__icontains=value)
            )
        return queryset
