from django.db import models


class SuiviLaPosteMixin(models.Model):
    laposte_statut_code = models.CharField(
        max_length=20,
        blank=True,
        default="",
        verbose_name="Code statut La Poste",
    )
    laposte_statut_libelle = models.TextField(
        blank=True,
        default="",
        verbose_name="Libellé statut La Poste",
    )
    laposte_statut_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Date statut La Poste",
    )
    laposte_est_final = models.BooleanField(
        default=False,
        verbose_name="Suivi La Poste finalisé",
    )
    laposte_derniere_synchro = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Dernière synchronisation La Poste",
    )
    laposte_erreur = models.CharField(
        max_length=50,
        blank=True,
        default="",
        verbose_name="Erreur synchronisation La Poste",
    )

    class Meta:
        abstract = True
