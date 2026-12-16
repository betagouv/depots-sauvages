from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers

from backend.procedures.models import SuiviProcedure
from backend.teams.models import get_user_display_name


class SuiviProcedureResumeSerializer(serializers.ModelSerializer):
    """
    Summary of procedure follow-up sent with the list of procedures
    (dashboard "Mes procédures"). Contains fields needed to determine which
    sections are completed and place each file in its corresponding column.
    """

    class Meta:
        model = SuiviProcedure
        fields = [
            "etape_en_cours",
            "preuves_fournies",
            "constatation_signee",
            "lettre_signe",
            "identification_reussie",
            "lettre_envoyee",
            "lettre_envoyee_date",
            "copie_archives",
            "ar_recu",
            "ar_statut",
            "ar_presentation_date",
            "decision_poursuite",
            "montant_fixe",
            "montant_amende",
            "arrete_redige",
            "titre_recette_emis",
            "notification_sanction_envoyee",
            "motif_abandon",
            "souhaite_notifier_abandon",
            "notification_abandon_envoyee",
            "titre_recette_confirme",
            "montant_recouvre",
            "dossier_archive",
            "cloture_anticipee_motif",
        ]


class SuiviProcedureSerializer(serializers.ModelSerializer):
    # The cleanup can still happen after an early closure, and browsing the steps updates
    # etape_en_cours: these fields stay editable while the rest of the record is frozen.
    EDITABLE_AFTER_EARLY_CLOSURE = {
        "etape_en_cours",
        "nettoyage_fait",
        "nettoyage_par",
        "observations_internes",
        "statut_traitement",
        "personne_assignee",
        "notes_traitement",
    }

    updated_by_name = serializers.SerializerMethodField()

    class Meta:
        model = SuiviProcedure
        fields = [
            "id",
            "created",
            "modified",
            "constatation",
            "updated_by_name",
            "etape_en_cours",
            "preuves_fournies",
            "constatation_signee",
            "lettre_signe",
            "identification_reussie",
            "lettre_envoyee",
            "lettre_envoyee_date",
            "numero_suivi_lettre",
            "copie_archives",
            "ar_recu",
            "ar_statut",
            "ar_presentation_date",
            "decision_poursuite",
            "montant_fixe",
            "montant_amende",
            "arrete_redige",
            "titre_recette_emis",
            "notification_sanction_envoyee",
            "motif_abandon",
            "souhaite_notifier_abandon",
            "notification_abandon_envoyee",
            "nettoyage_fait",
            "nettoyage_par",
            "date_recouvrement_effective",
            "titre_recette_confirme",
            "montant_recouvre",
            "dossier_archive",
            "cloture_anticipee_motif",
            "cloture_anticipee_precisions",
            "cloture_anticipee_le",
            "observations_internes",
        ]

        read_only_fields = (
            "created",
            "modified",
            "constatation",
            "updated_by_name",
            "cloture_anticipee_le",
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        closed = bool(self.instance and self.instance.cloture_anticipee_motif)
        reopening = attrs.get("cloture_anticipee_motif") == ""
        if closed and not reopening:
            changed = any(
                value != getattr(self.instance, field)
                for field, value in attrs.items()
                if field not in self.EDITABLE_AFTER_EARLY_CLOSURE
            )
            if changed:
                raise serializers.ValidationError(
                    "Ce dossier est clôturé. Rouvrez-le pour le modifier."
                )
        return attrs

    def update(self, instance, validated_data):
        was_closed = bool(instance.cloture_anticipee_motif)
        is_closed = bool(
            validated_data.get("cloture_anticipee_motif", instance.cloture_anticipee_motif)
        )
        if is_closed and not was_closed:
            validated_data["cloture_anticipee_le"] = timezone.now()
            validated_data["dossier_archive"] = True
        elif was_closed and not is_closed:
            validated_data["cloture_anticipee_le"] = None
            validated_data["cloture_anticipee_precisions"] = ""
            validated_data["dossier_archive"] = False
        return super().update(instance, validated_data)

    def get_updated_by_name(self, obj):
        user = getattr(obj, "updated_by", None)
        return get_user_display_name(user)


class SuiviProcedureStaffSerializer(SuiviProcedureSerializer):
    personne_assignee = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_staff=True),
        allow_null=True,
        required=False,
    )

    class Meta(SuiviProcedureSerializer.Meta):
        fields = SuiviProcedureSerializer.Meta.fields + [
            "statut_traitement",
            "personne_assignee",
            "date_pilotage",
            "notes_traitement",
        ]
        read_only_fields = (
            "created",
            "modified",
            "constatation",
            "date_pilotage",
            "cloture_anticipee_le",
        )
