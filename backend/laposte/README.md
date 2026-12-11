# App `backend.laposte` — Suivi automatique La Poste (V1)

Cette application Django isole l'intégration avec l'**API Suivi v2 de La Poste** pour le suivi des courriers recommandés (LRAR) associés aux procédures.

## Configuration

Définir la variable d'environnement `LAPOSTE_API_KEY` (clé Okapi La Poste) :

```env
LAPOSTE_API_KEY=votre_cle_okapi
```

- Si `LAPOSTE_API_KEY` est vide ou absente, aucun appel externe n'est effectué et `synchroniser_suivi_laposte` retourne `False` sans erreur.

## API Suivi v2

- **Endpoint** : `GET https://api.laposte.fr/suivi/v2/idships/{numero}?lang=fr_FR`
- **En-têtes** : `X-Okapi-Key: <LAPOSTE_API_KEY>`, `Accept: application/json`
- **Timeout** : `5` secondes
- **Gestion des erreurs** :
  - `200` (hors `returnCode == 104`) : succès
  - `400` ou format local invalide : `format_invalide`
  - `404` ou `returnCode == 104` : `introuvable`
  - `5xx`, timeout ou erreur réseau : `indisponible`

## Normalisation et réparation des numéros de suivi

`normaliser_numero_suivi(numero)` :
1. Supprime les espaces et caractères non-alphanumériques, puis convertit en majuscules.
2. Si la longueur dépasse 15 caractères (ex. préfixe saisi `AR`, `LR`, `RAR :`), tente d'extraire les 15 derniers caractères correspondant au motif `([0-9][A-Z0-9]{14})$`.
3. Valide que le numéro final comporte entre **11 et 15 caractères alphanumériques** ; sinon retourne `None` (`format_invalide`).

## Correspondance des codes La Poste → statuts métier

L'historique complet `shipment.event` est parcouru du plus ancien au plus récent :

| Code La Poste | Condition / Libellé | `ar_statut` | `ar_recu` | `ar_presentation_date` | `est_final` |
| --- | --- | --- | --- | --- | --- |
| `PC1` | Prise en charge | — | — | `lettre_envoyee_date` (si `entryDate` absent) | `False` |
| `MD3` / `AG1` | Avisé / au guichet (sans `DI1` ni `RE1`) | — | — | Date du 1er `MD3` | `False` |
| `DI1` | Distribué au destinataire | `distribue` | `True` | `deliveryDate` (ou date du `DI1`) | `True` |
| `RE1` | « pas été retiré » | `non_reclame` | `True` | Date du 1er `MD3` (si présent) | `True` |
| `RE1` | « adresse indiquée était incorrecte ou incomplète » | `npai` | `True` | — | `True` |
| `RE1` | « refus du destinataire » | `refuse` | `True` | Date du `RE1` (ou 1er `MD3`) | `True` |
| `DI2` | Retourné à l'expéditeur (ne jamais confondre avec `DI1`) | (inchangé) | `True` | (inchangé) | `True` |
| `PB1`, `MD1`, `ET1`, `DR1`, `ID1`, inconnus | Informatifs uniquement | — | — | — | `False` |

## Arbitrages V1

- **Respect des saisies manuelles** : `synchroniser_suivi_laposte` complète uniquement les champs vides (`lettre_envoyee_date`, `ar_presentation_date`, `ar_statut`) ou `False` (`ar_recu`), sans jamais écraser une saisie existante.
- **Isolation du modèle** : les champs techniques `laposte_*` sont regroupés dans le mixin abstrait `SuiviLaPosteMixin`, hérité par `SuiviProcedure` uniquement (non dupliqué dans `StatsSuiviProcedure`).
- **Pas de tâche cron en V1** : la synchronisation est déclenchée à la demande depuis le frontend (chargement de page, saisie/modification du numéro, bouton « Actualiser »).
