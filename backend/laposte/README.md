# App `backend.laposte` — Suivi automatique La Poste

Cette application Django isole l'intégration avec l'**API Suivi v2 de La Poste** pour le suivi des courriers recommandés (LRAR) associés aux procédures.

## Configuration

Définir les variables d'environnement suivantes :

```env
LAPOSTE_API_KEY=votre_cle_okapi
# Optionnel : limite par utilisateur sur l'endpoint d'actualisation (défaut : 15/m)
THROTTLE_LAPOSTE_RATE=15/m
```

- Si `LAPOSTE_API_KEY` est vide ou absente, aucun appel externe n'est effectué et `sync_laposte_tracking` retourne `False` sans erreur.

## Deux modes de saisie des données de suivi

L'étape **Notification** fonctionne selon deux modes mutuellement exclusifs (déterminés côté frontend par `getModeSaisie` dans `frontend/utils/suivi-courrier.ts`) :

1. **Mode automatique (La Poste fait foi)** :
   - Activé dès qu'un numéro de suivi est renseigné et que La Poste a retourné un statut (`laposte_statut_code`).
   - Les champs `lettre_envoyee_date`, `ar_statut` et `ar_presentation_date` sont **remplis automatiquement** par `apply_laposte_result` et affichés en **lecture seule** dans l'interface.
   - Si La Poste ne renvoie pas encore de date de début du contradictoire (ex. courrier en acheminement ou en garde `MD3` / `AG1`), le délai ne démarre pas.
   - **Protection après décision** : si une décision finale est déjà prise (`decision_poursuite` dans `FINAL_DECISIONS` : `sanction`, `abandon`), la synchronisation met à jour les métadonnées `laposte_*` mais **ne modifie plus** les dates ni le statut AR.
   - La case « Réceptionner et archiver l'accusé de réception » (`ar_recu`) reste **toujours une action manuelle** de l'agent.

2. **Mode manuel** :
   - Activé lorsqu'aucun numéro de suivi n'est renseigné, lorsqu'aucune information La Poste n'a encore été récupérée (erreur `format_invalide`, `introuvable`, `indisponible`), ou lorsque l'événement final La Poste ne permet pas de déterminer un motif exploitable (`laposte_est_final` sans `ar_statut` / date).
   - L'agent saisit librement la date d'envoi, le statut de l'AR et la date de début du contradictoire.
   - Pour reprendre la main en mode manuel après un suivi automatique, l'agent supprime le numéro de suivi (ce qui réinitialise les champs `laposte_*` ainsi que les champs issus de l'ancien courrier si aucune décision finale n'est prise).

## API Suivi v2

- **Endpoint externe** : `GET https://api.laposte.fr/suivi/v2/idships/{tracking_number}?lang=fr_FR`
- **En-têtes** : `X-Okapi-Key: <LAPOSTE_API_KEY>`, `Accept: application/json`
- **Timeout** : `5` secondes
- **Endpoint interne** : `POST /api/suivi-procedure/<constatation_id>/actualiser-suivi-laposte/`
  - Cooldown de `30` secondes entre deux synchronisations automatiques (`force=false`).
  - Protégé par `LaPosteRefreshThrottle` (`THROTTLE_LAPOSTE_RATE`, défaut `15/m` par utilisateur), y compris avec `force=true`.
- **Gestion des erreurs** :
  - `200` (hors `returnCode == 104`) : succès
  - `400` ou format local invalide : `format_invalide`
  - `404` ou `returnCode == 104` : `introuvable`
  - `5xx`, timeout ou erreur réseau : `indisponible`

## Normalisation et réparation des numéros de suivi

`normalize_tracking_number(tracking_number)` :
1. Supprime les espaces et caractères non-alphanumériques, puis convertit en majuscules.
2. Si la longueur dépasse 15 caractères (ex. préfixe saisi `AR`, `LR`, `RAR :`), tente d'extraire les 15 derniers caractères correspondant au motif `([0-9][A-Z0-9]{14})$`.
3. Valide que le numéro final comporte entre **11 et 15 caractères alphanumériques** (`^[A-Z0-9]{11,15}$`) ; sinon retourne `None` (`format_invalide`).

## Correspondance des codes La Poste → statuts métier

L'historique complet `shipment.event` est parcouru du plus ancien au plus récent dans `analyze_laposte_tracking` :

| Code La Poste | Condition / Libellé | `ar_statut` | `ar_presentation_date` | `is_final` |
| --- | --- | --- | --- | --- |
| `PC1` | Prise en charge | — | `lettre_envoyee_date` (si `entryDate` absent) | `False` |
| `MD3` / `AG1` | Avisé / en garde au guichet (sans `DI1` ni `RE1`) | — | *(aucune : pas de délai pendant la garde)* | `False` |
| `DI1` | Distribué au destinataire | `distribue` | `deliveryDate` (ou date du `DI1`) | `True` |
| `RE1` | « pas été retiré » | `non_reclame` | Date du 1er `MD3` (si présent) | `True` |
| `RE1` | « adresse indiquée était incorrecte ou incomplète » | `npai` | — | `True` |
| `RE1` | « refus du destinataire » | `refuse` | Date du `RE1` (ou 1er `MD3`) | `True` |
| `DI2` | Retourné à l'expéditeur (ne jamais confondre avec `DI1`) | *(inchangé)* | *(inchangé)* | `True` |
| `PB1`, `MD1`, `ET1`, `DR1`, `ID1`, inconnus | Informatifs uniquement | — | — | `False` |

## Arbitrages techniques

- **Écriture ciblée** : `sync_laposte_tracking` utilise `suivi.save(update_fields=...)` pour ne jamais écraser d'autres champs édités en parallèle.
- **Isolation du modèle** : les champs techniques `laposte_*` sont regroupés dans le mixin abstrait `SuiviLaPosteMixin`, hérité par `SuiviProcedure` uniquement (non dupliqué dans `StatsSuiviProcedure`), et exposés en `read_only_fields` dans les serializers DRF.
- **Pas de tâche cron** : la synchronisation est déclenchée à la demande depuis le frontend (chargement de page si non finalisé et < 60 jours, saisie/modification du numéro, bouton « Actualiser »).
