import json
from pathlib import Path

from django.db import migrations
from django.db.models import F, OuterRef, Subquery


def load_initial_exclusions(apps, schema_editor):
    TeamAutoCreationExclusion = apps.get_model("teams", "TeamAutoCreationExclusion")
    fixture_path = (
        Path(__file__).resolve().parent.parent
        / "fixtures"
        / "initial_team_autocreation_exclusions.json"
    )
    if fixture_path.exists():
        with open(fixture_path, encoding="utf-8") as f:
            exclusions_data = json.load(f)
        for item in exclusions_data:
            fields = item.get("fields", {})
            siren = fields.get("siren", "")
            label = fields.get("label", "")
            reason = fields.get("reason", "")
            # Avoid duplicates if fixture was partially or already loaded
            if siren:
                TeamAutoCreationExclusion.objects.get_or_create(
                    siren=siren,
                    defaults={"label": label, "reason": reason},
                )


def populate_and_migrate_teams(apps, schema_editor):
    User = apps.get_model("auth", "User")
    Team = apps.get_model("teams", "Team")
    UserProfile = apps.get_model("teams", "UserProfile")
    TeamAutoCreationExclusion = apps.get_model("teams", "TeamAutoCreationExclusion")
    Constatation = apps.get_model("constatations", "Constatation")
    SuiviProcedure = apps.get_model("procedures", "SuiviProcedure")
    ProConnectProfile = apps.get_model("proconnect", "ProConnectProfile")
    # 0. Ensure initial exclusions are loaded
    load_initial_exclusions(apps, schema_editor)
    # 1. Backfill created_by and updated_by on Constatation from existing user (only when null)
    Constatation.objects.filter(user__isnull=False, created_by__isnull=True).update(
        created_by=F("user")
    )
    Constatation.objects.filter(user__isnull=False, updated_by__isnull=True).update(
        updated_by=F("user")
    )
    # 2. Backfill updated_by on SuiviProcedure from constatation.updated_by (only when null)
    SuiviProcedure.objects.filter(
        constatation__isnull=False,
        updated_by__isnull=True,
        constatation__updated_by__isnull=False,
    ).update(
        updated_by_id=Subquery(
            Constatation.objects.filter(pk=OuterRef("constatation_id")).values("updated_by_id")[:1]
        )
    )
    # 3. Retrieve excluded SIREN set
    excluded_sirens = set(
        TeamAutoCreationExclusion.objects.exclude(siren="").values_list("siren", flat=True)
    )
    # 4. Ensure all existing users have a UserProfile
    existing_profile_user_ids = set(UserProfile.objects.values_list("user_id", flat=True))
    missing_profiles = [
        UserProfile(user_id=user_id)
        for user_id in User.objects.values_list("id", flat=True)
        if user_id not in existing_profile_user_ids
    ]
    if missing_profiles:
        UserProfile.objects.bulk_create(missing_profiles, ignore_conflicts=True)
    # 5. Migrate users with eligible ProConnect profiles to Teams
    for profile in ProConnectProfile.objects.select_related("user"):
        siret = (profile.siret or "").strip()
        siren = (profile.siren or "").strip() or (siret[:9] if len(siret) >= 9 else "")
        user = profile.user
        if not siret or len(siret) != 14:
            continue
        if siren in excluded_sirens:
            continue
        team_name = (profile.organization_label or "").strip() or f"Organisation {siret}"
        team, _ = Team.objects.get_or_create(
            siret=siret,
            defaults={"name": team_name, "siren": siren},
        )
        user_profile, _ = UserProfile.objects.get_or_create(user=user)
        if not user_profile.team_id:
            user_profile.team = team
            user_profile.save(update_fields=["team"])
        # Associate historical user's constatations with the team
        Constatation.objects.filter(user=user, team__isnull=True).update(team=team)


def reverse_populate(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("teams", "0002_create_user_profile"),
        ("constatations", "0010_constatation_created_by_constatation_team_and_more"),
        ("procedures", "0009_suiviprocedure_updated_by"),
        ("proconnect", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(populate_and_migrate_teams, reverse_populate),
    ]
