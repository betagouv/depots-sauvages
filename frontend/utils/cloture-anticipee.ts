import type { InjectionKey, Ref } from 'vue'

// Lets the lock banner, nested in every step, explain why the step is locked
export const DOSSIER_CLOTURE: InjectionKey<Ref<boolean>> = Symbol('dossier-cloture')

// Values must match MotifClotureAnticipee in backend/procedures/models.py
export const MOTIFS_CLOTURE_ANTICIPEE = [
  { value: 'erreur_saisie', label: 'Erreur de saisie' },
  { value: 'doublon', label: 'Doublon' },
  { value: 'test', label: 'Dossier de test' },
  { value: 'auteur_decede', label: 'Auteur présumé décédé' },
  { value: 'mauvaise_personne', label: 'Mauvaise personne mise en cause' },
  { value: 'decision_executif', label: "Décision du maire ou du président de l'EPCI" },
  { value: 'autre', label: 'Autre motif' },
]

export const getMotifClotureLabel = (motif?: string | null) =>
  MOTIFS_CLOTURE_ANTICIPEE.find(({ value }) => value === motif)?.label ?? ''
