import { defineStore } from 'pinia'
import { reactive, ref } from 'vue'
import { API_URL, fetchResource, patchResource } from '../services/api'

export interface ConflictDetails {
  updatedBy: string
  message: string
  serverModified: string
}

export interface SuiviProcedure {
  // Méta
  etape_en_cours: number

  // Étape 1 : Pièces de procédure
  preuves_fournies: boolean
  constatation_signee: boolean
  lettre_signe: boolean

  // Étape 2 : Notification
  lettre_envoyee: boolean
  lettre_envoyee_date: string
  numero_suivi_lettre: string
  copie_archives: boolean
  ar_recu: boolean
  ar_statut: string
  ar_presentation_date: string

  // Étape 4 : Actions selon décision
  montant_fixe: boolean
  arrete_redige: boolean
  titre_recette_emis: boolean
  notification_sanction_envoyee: boolean
  notification_abandon_envoyee: boolean
  decision_poursuite: string // 'sanction' | 'abandon' | 'recherche_adresse' | ''
  souhaite_notifier_abandon: boolean | null

  montant_amende: number | null
  motif_abandon: string
  date_recouvrement_effective: string
  nettoyage_fait: boolean | null
  nettoyage_par: string
  observations_internes: string

  titre_recette_confirme: boolean
  montant_recouvre: boolean
  dossier_archive: boolean
  cloture_anticipee_motif: string
  cloture_anticipee_precisions: string
  identification_reussie: boolean | null
  modified?: string | null
  updated_by_name?: string | null
}

/** Empty procedure tracking instance before any user input. */
export const createEmptySuivi = (): SuiviProcedure => ({
  etape_en_cours: 1,
  preuves_fournies: false,
  constatation_signee: false,
  lettre_signe: false,
  lettre_envoyee: false,
  lettre_envoyee_date: '',
  numero_suivi_lettre: '',
  copie_archives: false,
  ar_recu: false,
  ar_statut: '',
  ar_presentation_date: '',
  montant_fixe: false,
  arrete_redige: false,
  titre_recette_emis: false,
  notification_sanction_envoyee: false,
  notification_abandon_envoyee: false,
  decision_poursuite: '',
  souhaite_notifier_abandon: null,
  montant_amende: null,
  motif_abandon: '',
  date_recouvrement_effective: '',
  nettoyage_fait: null,
  nettoyage_par: '',
  observations_internes: '',
  titre_recette_confirme: false,
  montant_recouvre: false,
  dossier_archive: false,
  cloture_anticipee_motif: '',
  cloture_anticipee_precisions: '',
  identification_reussie: null,
})

/**
 * Indicates whether a procedure tracking section is completed based solely on user input.
 * Shared rule between the "Fait" badges on the tracking page and columns in "Mes procédures" dashboard.
 * Step 0 (constatation) is not handled here as it relies on stepper navigation.
 */
export const isSuiviStepCompleted = (
  suivi: SuiviProcedure,
  stepIndex: number,
  context: { auteurIdentifie: boolean }
): boolean => {
  switch (stepIndex) {
    case 1:
      return (
        suivi.preuves_fournies &&
        suivi.constatation_signee &&
        (!context.auteurIdentifie || suivi.lettre_signe)
      )
    case 2:
      if (!context.auteurIdentifie) {
        return suivi.identification_reussie !== null
      }
      return (
        suivi.lettre_envoyee &&
        Boolean(suivi.lettre_envoyee_date) &&
        suivi.ar_recu &&
        Boolean(suivi.ar_statut) &&
        (suivi.ar_statut === 'npai' || Boolean(suivi.ar_presentation_date))
      )
    case 3:
      if (suivi.decision_poursuite === 'recherche_adresse') return false
      return suivi.decision_poursuite !== ''
    case 4:
      if (suivi.decision_poursuite === 'sanction') {
        const montant =
          suivi.montant_amende === null ||
          suivi.montant_amende === undefined ||
          (suivi.montant_amende as any) === ''
            ? null
            : Number(suivi.montant_amende)
        const montantValide =
          montant !== null && !Number.isNaN(montant) && montant >= 0 && montant <= 15000
        return (
          suivi.montant_fixe &&
          montantValide &&
          suivi.arrete_redige &&
          suivi.titre_recette_emis &&
          suivi.notification_sanction_envoyee
        )
      }
      if (suivi.decision_poursuite === 'abandon') {
        if (suivi.motif_abandon === 'Auteur introuvable (NPAI)') {
          return true
        }
        return (
          suivi.motif_abandon !== '' &&
          (suivi.motif_abandon === 'Un auteur identifié' ||
            suivi.souhaite_notifier_abandon === false ||
            (suivi.souhaite_notifier_abandon === true && suivi.notification_abandon_envoyee))
        )
      }
      return false
    case 5:
      if (suivi.decision_poursuite === 'sanction') {
        return (
          suivi.titre_recette_confirme &&
          suivi.montant_recouvre &&
          Boolean(suivi.date_recouvrement_effective) &&
          suivi.dossier_archive
        )
      }
      return suivi.dossier_archive
    default:
      return false
  }
}

/**
 * Checks if a step in the sequence is unlocked (i.e. all preceding steps are completed).
 * Step 0 (constatation) is always unlocked.
 */
export const isSuiviStepUnlocked = (
  suivi: SuiviProcedure | null | undefined,
  stepIndex: number,
  context: { auteurIdentifie: boolean; hasProcedure?: boolean }
): boolean => {
  if (stepIndex <= 0) return true
  if (!suivi) return false
  if (suivi.cloture_anticipee_motif) return false

  // Step 1 requires Step 0 (which is the constatation itself, completed by default on this page)
  for (let i = 1; i < stepIndex; i++) {
    if (!isSuiviStepCompleted(suivi, i, context)) {
      return false
    }
  }
  return true
}

export const useSuiviStore = defineStore('suiviProcedure', () => {
  const procedures = reactive<Record<string, SuiviProcedure>>({})
  const lastSyncedModified = reactive<Record<string, string | null>>({})
  const serverSnapshots = reactive<Record<string, string>>({})
  const conflictModalVisible = ref(false)
  const conflictBannerVisible = ref(false)
  const conflictDetails = ref<ConflictDetails | null>(null)
  const isReloading = ref(false)

  const serializeForDiff = (data: any): string => {
    if (!data) return ''
    const copy = { ...data }
    delete copy.modified
    delete copy.created
    delete copy.last_synced_modified
    delete copy.force
    return JSON.stringify(copy)
  }

  const isDirty = (constatationId: string): boolean => {
    const current = procedures[constatationId]
    const snapshot = serverSnapshots[constatationId]
    if (!current) return false
    // Si aucun snapshot n'est encore enregistré, considérer comme dirty
    if (!snapshot) return true
    return serializeForDiff(current) !== snapshot
  }

  const getOrCreateSuivi = (constatationId: string): SuiviProcedure => {
    if (!procedures[constatationId] || typeof procedures[constatationId] !== 'object') {
      procedures[constatationId] = createEmptySuivi()
    }
    return procedures[constatationId]
  }

  const isStepCompleted = (
    constatationId: string,
    stepIndex: number,
    context: { auteurIdentifie: boolean; currentStep: number }
  ): boolean => {
    const suivi = procedures[constatationId]
    if (!suivi && stepIndex > 0) return false

    // Pour l'étape 0, on se base sur le fait qu'on a avancé dans le stepper
    if (stepIndex === 0) {
      return context.currentStep > 0
    }

    if (!suivi) return false

    return isSuiviStepCompleted(suivi, stepIndex, context)
  }

  const isStepUnlocked = (
    constatationId: string,
    stepIndex: number,
    context: { auteurIdentifie: boolean }
  ): boolean => {
    const suivi = procedures[constatationId]
    return isSuiviStepUnlocked(suivi, stepIndex, context)
  }

  const fetchSuivi = async (constatationId: string, internalConstatationId: number) => {
    try {
      const data = await fetchResource(`${API_URL}/suivi-procedure/${internalConstatationId}/`)
      if (data && typeof data === 'object') {
        if (procedures[constatationId]) {
          Object.assign(procedures[constatationId], data)
        } else {
          procedures[constatationId] = data
        }
        if (data.modified) {
          lastSyncedModified[constatationId] = data.modified
        }
        serverSnapshots[constatationId] = serializeForDiff(procedures[constatationId])
      }
      conflictModalVisible.value = false
      conflictBannerVisible.value = false
      conflictDetails.value = null
    } catch (e) {
      console.error('Erreur lors du chargement du suivi:', e)
    }
  }

  const saveSuivi = async (
    constatationId: string,
    internalConstatationId: number,
    options: {
      force?: boolean
      isExplicitSubmit?: boolean
      // Applied to the local state only once the server has accepted them
      changes?: Partial<SuiviProcedure>
    } = {}
  ) => {
    const suivi = procedures[constatationId]
    if (!suivi) return

    // Si pas forcé et pas d'action explicite, vérifier si les données ont réellement changé
    if (!options.force && !options.changes && !isDirty(constatationId)) {
      return suivi
    }

    const payload: any = { ...suivi, ...options.changes }
    if (options.force) {
      payload.force = true
    } else if (lastSyncedModified[constatationId]) {
      payload.last_synced_modified = lastSyncedModified[constatationId]
    }

    try {
      const res = await patchResource(
        `${API_URL}/suivi-procedure/${internalConstatationId}/`,
        payload
      )
      if (options.changes && procedures[constatationId]) {
        Object.assign(procedures[constatationId], options.changes)
      }
      if (res && typeof res === 'object') {
        if (res.modified) {
          lastSyncedModified[constatationId] = res.modified
          if (procedures[constatationId]) {
            procedures[constatationId].modified = res.modified
          }
        }
        if (res.updated_by_name && procedures[constatationId]) {
          procedures[constatationId].updated_by_name = res.updated_by_name
        }
      }
      serverSnapshots[constatationId] = serializeForDiff(procedures[constatationId])
      conflictModalVisible.value = false
      conflictBannerVisible.value = false
      conflictDetails.value = null
      return res
    } catch (e: any) {
      if (
        e?.error === 'CONCURRENT_MODIFICATION' ||
        e?.status === 409 ||
        (e && e.updated_by && e.server_modified)
      ) {
        conflictDetails.value = {
          updatedBy: e.updated_by || 'Un autre utilisateur',
          message: e.message || 'Ce dossier a été modifié par un autre utilisateur entre-temps.',
          serverModified: e.server_modified || '',
        }
        conflictModalVisible.value = true
        conflictBannerVisible.value = false
      }
      console.error('Erreur lors de la sauvegarde du suivi:', e)
      throw e
    }
  }

  const forceSave = async (constatationId: string, internalConstatationId: number) => {
    return await saveSuivi(constatationId, internalConstatationId, { force: true })
  }

  const resolveConflictReload = async (
    constatationId: string,
    internalConstatationId: number
  ) => {
    isReloading.value = true
    conflictModalVisible.value = false
    conflictBannerVisible.value = false
    conflictDetails.value = null
    try {
      await fetchSuivi(constatationId, internalConstatationId)
    } finally {
      // Laisser le temps à Vue de propager la mutation sans déclencher d'autosave
      setTimeout(() => {
        isReloading.value = false
      }, 100)
    }
  }

  return {
    procedures,
    lastSyncedModified,
    conflictModalVisible,
    conflictBannerVisible,
    conflictDetails,
    isReloading,
    isDirty,
    getOrCreateSuivi,
    isStepCompleted,
    isStepUnlocked,
    fetchSuivi,
    saveSuivi,
    forceSave,
    resolveConflictReload,
  }
})
