from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from backend.constatations.models import Constatation
from backend.laposte.client import sync_laposte_tracking

SIGNED = {"preuves_fournies": True, "constatation_signee": True, "lettre_signe": True}

# (dashboard name, tracking number, fields already stored when La Poste no longer answers)
CASES = [
    ("01 En cours d'acheminement", "TESTENCOURS01", None),
    ("02 En garde à La Poste", "TESTENGARDE01", None),
    ("03 Distribué, délai en cours", "TESTDISTRIB01", None),
    ("04 Distribué, délai dépassé", "TESTTERMINE01", None),
    ("05 Retiré pendant la garde", "TESTRETIRE001", None),
    ("06 Non réclamé", "TESTRECLAME01", None),
    ("07 Refusé", "TESTREFUSE001", None),
    ("08 Adresse incorrecte", "TESTADRESSE01", None),
    ("09 Numéro introuvable", "TESTINCONNU01", None),
    ("10 Panne dès la 1re saisie", "TESTPANNE001", None),
    (
        "11 Plus de 60 jours, distribué",
        "TESTANCIEN001",
        {
            "laposte_statut_code": "DI1",
            "laposte_est_final": True,
            "laposte_statut_date": 72,
            "ar_statut": "distribue",
            "ar_presentation_date": 72,
        },
    ),
    (
        "12 Plus de 60 jours, resté en garde",
        "TESTANCIEN002",
        {"laposte_statut_code": "AG1", "laposte_statut_date": 70},
    ),
    ("13 Sans numéro de suivi", "", None),
    (
        "14 Panne à l'actualisation, en garde",
        "TESTPANNE002",
        {"sent": 7, "laposte_statut_code": "AG1", "laposte_statut_date": 4},
    ),
    (
        "15 Panne à l'actualisation, distribué",
        "TESTPANNE003",
        {
            "sent": 5,
            "laposte_statut_code": "DI1",
            "laposte_est_final": True,
            "laposte_statut_date": 3,
            "ar_statut": "distribue",
            "ar_presentation_date": 3,
        },
    ),
]


class Command(BaseCommand):
    help = "Crée une procédure fictive par situation de suivi La Poste. Local uniquement."

    def add_arguments(self, parser):
        parser.add_argument("--email", default="demo@example.com")

    def handle(self, *args, **options):
        if not getattr(settings, "LAPOSTE_SIMULATION", False):
            raise CommandError("Commande réservée à la simulation locale (LAPOSTE_SIMULATION).")
        email = options["email"].strip().lower()
        user, _ = get_user_model().objects.get_or_create(
            username=email, defaults={"email": email, "first_name": "Compte", "last_name": "Démo"}
        )
        Constatation.objects.filter(user=user, ceci_est_un_test=True).delete()
        for name, number, stored in CASES:
            self.create_case(user, name, number, stored)
        self.stdout.write(self.style.SUCCESS(f"{len(CASES)} procédures créées pour {email}."))

    def create_case(self, user, name, number, stored):
        today = timezone.localdate()
        constatation = Constatation.objects.create(
            user=user,
            ceci_est_un_test=True,
            is_draft=False,
            commune="Commune de test",
            localisation_depot="Chemin des Saules",
            date_constat=today - timedelta(days=80 if stored else 25),
            auteur_identifie=True,
            statut_auteur="particulier",
            auteur_nom=name,
            precisions_depot="Dossier fictif",
        )
        suivi = constatation.suivi_procedure
        for field, value in SIGNED.items():
            setattr(suivi, field, value)
        suivi.etape_en_cours = 2
        suivi.lettre_envoyee = True
        suivi.numero_suivi_lettre = number
        if stored:
            stored = dict(stored)
            suivi.lettre_envoyee_date = today - timedelta(days=stored.pop("sent", 75))
            for field, value in stored.items():
                if field == "laposte_statut_date":
                    value = timezone.now() - timedelta(days=value)
                    suivi.laposte_derniere_synchro = value
                elif field == "ar_presentation_date":
                    value = today - timedelta(days=value)
                setattr(suivi, field, value)
            suivi.save()
            return
        suivi.save()
        if number:
            sync_laposte_tracking(suivi)
