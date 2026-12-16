"""
Local stand-in for the La Poste API, enabled with LAPOSTE_SIMULATION (local settings only).
Each test tracking number plays one scenario, with dates relative to today.
"""

from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

from backend.laposte.constants import ERROR_NOT_FOUND, ERROR_UNAVAILABLE

UNAVAILABLE_NUMBERS = ("TESTPANNE001", "TESTPANNE002", "TESTPANNE003")
# Down on the first call, working on the second one
RECOVERING_NUMBER = "TESTREPRISE01"

PC1 = "Votre courrier a été pris en charge par La Poste."
MD3 = "Le destinataire était absent, un avis de passage a été déposé."
AG1 = "Votre courrier est disponible en point de retrait."
DI1 = "Votre courrier a été distribué."
RETURNED = "Votre courrier est retourné à l'expéditeur."

# number -> events as (code, days before today, label)
SCENARIOS = {
    "TESTENCOURS01": [("PC1", 2, PC1)],
    "TESTENGARDE01": [("PC1", 7, PC1), ("MD3", 5, MD3), ("AG1", 4, AG1)],
    "TESTDISTRIB01": [("PC1", 5, PC1), ("DI1", 3, DI1)],
    "TESTREPRISE01": [("PC1", 5, PC1), ("DI1", 3, DI1)],
    "TESTTERMINE01": [("PC1", 18, PC1), ("DI1", 15, DI1)],
    "TESTRETIRE001": [("PC1", 18, PC1), ("MD3", 16, MD3), ("AG1", 15, AG1), ("DI1", 4, DI1)],
    "TESTRECLAME01": [
        ("PC1", 22, PC1),
        ("MD3", 20, MD3),
        ("AG1", 19, AG1),
        ("RE1", 3, f"Le courrier n'a pas été retiré dans les délais. {RETURNED}"),
    ],
    "TESTREFUSE001": [("PC1", 6, PC1), ("RE1", 4, f"Refus du destinataire. {RETURNED}")],
    "TESTADRESSE01": [
        ("PC1", 8, PC1),
        ("RE1", 5, f"L'adresse indiquée était incorrecte ou incomplète. {RETURNED}"),
    ],
}


def simulate_laposte_tracking(tracking_number):
    if tracking_number in UNAVAILABLE_NUMBERS:
        return None, ERROR_UNAVAILABLE
    if tracking_number == RECOVERING_NUMBER:
        if cache.add("laposte-simulation-down", True):
            return None, ERROR_UNAVAILABLE
        cache.delete("laposte-simulation-down")
    events = SCENARIOS.get(tracking_number)
    if events is None:
        return None, ERROR_NOT_FOUND
    now = timezone.localtime()
    return {
        "returnCode": 200,
        "shipment": {
            "event": [
                {"code": code, "label": label, "date": (now - timedelta(days=days)).isoformat()}
                for code, days, label in events
            ]
        },
    }, ""
