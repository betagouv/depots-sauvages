<template>
  <div class="step-notification" :class="{ 'is-step-locked': disabled }">
    <StepLockBanner v-if="disabled" />

    <DsfrAlert type="info" title="Documents pour cette étape" class="fr-mb-4w">
      <p class="fr-mb-2w">
        Vous devez envoyer la lettre d'information à l'auteur présumé. Si vous ne l'avez pas encore
        téléchargée :
      </p>
      <DsfrButton secondary size="sm" @click="openUrl(lettreInfoUrl)">
        <span class="fr-icon-download-line fr-mr-1w" aria-hidden="true"></span>
        Télécharger la lettre d'information
      </DsfrButton>
    </DsfrAlert>

    <DsfrAlert type="info" small class="fr-mb-4w">
      <p class="fr-mb-0">Pensez à conserver une copie de tous les documents pour vos archives.</p>
    </DsfrAlert>

    <h4 class="fr-h6 fr-mb-2w">Ce qu'il vous reste à faire :</h4>
    <ListeActions
      step-id="notification"
      :actions="actions"
      :disabled="disabled"
      @update-case="onUpdateCase"
    />

    <div class="fr-mt-3w">
      <div class="fr-grid-row fr-grid-row--gutters">
        <div class="fr-col-12 fr-col-md-6">
          <DsfrInput
            v-model="suivi.numero_suivi_lettre"
            label="Numéro de suivi (optionnel)"
            label-visible
            placeholder="ex. : 1A00915820380"
            maxlength="50"
            :disabled="disabled"
            @blur="onTrackingNumberBlur"
          />
        </div>
      </div>

      <div
        v-if="hasTrackingNumber"
        class="fr-callout fr-mt-3w fr-mb-0 fr-p-2w"
        data-testid="laposte-status-box"
      >
        <div class="fr-grid-row fr-grid-row--middle fr-grid-row--gutters">
          <div class="fr-col">
            <p class="fr-text--sm fr-text--bold fr-mb-0">Suivi automatique La Poste</p>
            <p class="fr-hint-text fr-mb-0">
              Actualise la date d'envoi, le statut et la date de présentation de l'accusé de
              réception ci-dessous.
            </p>
          </div>
          <div class="fr-col-auto">
            <button
              type="button"
              class="fr-btn fr-btn--secondary fr-btn--sm fr-icon-refresh-line fr-btn--icon-left"
              :disabled="disabled || isRefreshingLaPoste"
              data-testid="laposte-refresh-btn"
              @click="onRefreshLaPoste"
            >
              {{ isRefreshingLaPoste ? 'Actualisation…' : 'Actualiser depuis La Poste' }}
            </button>
          </div>
        </div>

        <div v-if="laPosteErrorMessage" class="fr-mt-2w" data-testid="laposte-error">
          <p class="fr-badge fr-badge--sm fr-badge--warning fr-mb-1v">Suivi indisponible</p>
          <p class="fr-text--xs fr-mb-0">{{ laPosteErrorMessage }}</p>
        </div>
        <div
          v-else-if="suivi.laposte_statut_libelle"
          class="fr-mt-2w"
          data-testid="laposte-status-info"
        >
          <p class="fr-badge fr-badge--sm fr-mb-1v" :class="laPosteBadgeClass">
            {{ laPosteBadgeLabel }}
          </p>
          <p class="fr-text--xs fr-mb-0">{{ suivi.laposte_statut_libelle }}</p>
          <p v-if="laPosteDateLabel" class="fr-hint-text fr-mt-1v fr-mb-0">
            Mis à jour le {{ laPosteDateLabel }}
          </p>
          <p
            v-if="laPosteUpdatedMessage"
            class="fr-text--xs fr-mt-1w fr-mb-0"
            data-testid="laposte-updated-info"
          >
            <span class="fr-icon-checkbox-circle-line fr-icon--sm fr-mr-1v" aria-hidden="true" />
            {{ laPosteUpdatedMessage }}
          </p>
        </div>
        <p v-else-if="isRefreshingLaPoste" class="fr-hint-text fr-mt-2w fr-mb-0">
          Récupération du statut auprès de La Poste…
        </p>
        <p v-else class="fr-hint-text fr-mt-2w fr-mb-0">
          Aucun statut récupéré pour le moment.
        </p>

        <p v-if="laPosteSuiviUrl" class="fr-mt-2w fr-mb-0">
          <a
            :href="laPosteSuiviUrl"
            target="_blank"
            rel="noopener noreferrer"
            class="fr-link fr-link--sm"
            title="Suivre ce courrier sur laposte.fr - nouvelle fenêtre"
            @click="trackEvent('Procédures', 'Suivi_Recommande_LaPoste')"
          >
            Suivre ce courrier sur laposte.fr
          </a>
        </p>
      </div>

      <div class="fr-grid-row fr-grid-row--gutters fr-grid-row--top fr-mt-3w">
        <div class="fr-col-12 fr-col-md-4">
          <DsfrInput
            v-model="suivi.lettre_envoyee_date"
            label="Date d'envoi du courrier"
            label-visible
            type="date"
            :max="today"
            :disabled="disabled"
          />
        </div>
        <div class="fr-col-12 fr-col-md-4">
          <div class="fr-select-group fr-mb-0">
            <label class="fr-label" for="ar-statut-select">
              Statut de l'accusé réception
            </label>
            <select
              id="ar-statut-select"
              v-model="suivi.ar_statut"
              class="fr-select"
              :disabled="disabled"
              data-testid="ar-statut-select"
            >
              <option value="">Non sélectionné</option>
              <option
                v-for="option in arStatusOptions"
                :key="option.value"
                :value="option.value"
              >
                {{ option.text }}
              </option>
            </select>
          </div>
          <p
            v-if="arStatusHelpText"
            class="fr-hint-text fr-mt-1w fr-mb-0"
            data-testid="ar-statut-hint"
          >
            {{ arStatusHelpText }}
          </p>
        </div>
        <div v-if="suivi.ar_statut && suivi.ar_statut !== 'npai'" class="fr-col-12 fr-col-md-4">
          <DsfrInput
            v-model="suivi.ar_presentation_date"
            label="Date de présentation"
            label-visible
            type="date"
            :max="today"
            :disabled="disabled"
          />
          <p class="fr-hint-text fr-mt-1w fr-mb-0">
            Utilisée pour calculer le délai du contradictoire
          </p>
        </div>
      </div>
    </div>

    <transition name="fade-slide">
      <div
        v-if="suivi.ar_presentation_date && suivi.ar_recu && suivi.ar_statut !== 'npai'"
        class="fr-mt-4w"
      >
        <DsfrAlert
          type="info"
          :title="`La période du contradictoire se termine le ${contradictoire.dateFin}`"
        >
          <p>
            {{ contradictoire.joursRestantsLabel }}
          </p>
        </DsfrAlert>
      </div>
    </transition>

    <transition name="fade-slide">
      <div v-if="suivi.ar_statut === 'npai' && suivi.ar_recu" class="fr-mt-4w">
        <DsfrAlert type="info" title="L'auteur n'habite pas à l'adresse indiquée">
          <p class="fr-mb-0 fr-text--sm">
            Pour continuer la procédure, il est indispensable de notifier l'auteur présumé.
            Rendez-vous à <a href="#" @click.prevent="$emit('next-step')">l'étape suivante</a> pour
            décider de la suite à donner.
          </p>
        </DsfrAlert>
      </div>
    </transition>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { getActivePinia } from 'pinia'
import { useSuiviStore, type SuiviProcedure } from '../../stores/suivi-procedure'
import { getTodayISOString } from '../../utils/date'
import { calculateContradictoire, buildLaPosteSuiviUrl } from '../../utils/procedure'
import ListeActions, { type Action } from './ListeActions.vue'
import StepLockBanner from './StepLockBanner.vue'

import { trackAndOpenLink, trackEvent } from '../../services/matomo'
import { trackUserAction } from '../../services/tracking'

const props = defineProps<{
  suivi: SuiviProcedure
  lettreInfoUrl: string
  constatationId?: number | string
  disabled?: boolean
}>()

const getSuiviStore = () => (getActivePinia() ? useSuiviStore() : null)
const isRefreshingLaPoste = ref(false)
const lastSyncedNumber = ref(props.suivi.numero_suivi_lettre?.trim() || '')
const laPosteUpdatedFields = ref<string[]>([])

const laPosteUpdatedMessage = computed(() => {
  if (!laPosteUpdatedFields.value.length) return ''
  const fields = laPosteUpdatedFields.value.join(', ')
  return `Champs mis à jour depuis La Poste : ${fields}.`
})

const openUrl = (url: string) => {
  trackAndOpenLink('Procédures', 'Téléchargement_Lettre_Info', url)
}

defineEmits(['next-step'])

const today = getTodayISOString()

const hasTrackingNumber = computed(() => Boolean(props.suivi.numero_suivi_lettre?.trim()))
const laPosteSuiviUrl = computed(() => buildLaPosteSuiviUrl(props.suivi.numero_suivi_lettre))

const contradictoire = computed(() => calculateContradictoire(props.suivi.ar_presentation_date))

const arStatusOptions = [
  { text: 'Distribué', value: 'distribue' },
  { text: 'Refusé', value: 'refuse' },
  { text: 'Non réclamé', value: 'non_reclame' },
  { text: 'NPAI', value: 'npai' },
]

const AR_STATUS_HELP: Record<string, string> = {
  distribue: 'Remis au destinataire au 1er passage ou retiré au guichet',
  refuse: 'Le destinataire a refusé le pli lors de la présentation',
  non_reclame:
    "Pli avisé mais non retiré au bureau de poste dans le délai imparti (retourné à l'expéditeur)",
  npai: "N'habite pas à l'adresse indiquée, ou adresse incorrecte / incomplète",
}

const arStatusHelpText = computed(() => AR_STATUS_HELP[props.suivi.ar_statut] || '')

const LAPOSTE_ERROR_MESSAGES: Record<string, string> = {
  format_invalide:
    'Format de numéro non reconnu par La Poste (11 à 15 caractères attendus).',
  introuvable:
    'Suivi non disponible pour le moment (envoi récent, de plus de 60 jours ou numéro à vérifier).',
  indisponible: 'Service La Poste momentanément indisponible, réessayez plus tard.',
}

const laPosteErrorMessage = computed(() => {
  const err = props.suivi.laposte_erreur
  if (!err) return ''
  return LAPOSTE_ERROR_MESSAGES[err] || LAPOSTE_ERROR_MESSAGES.indisponible
})

const laPosteBadgeClass = computed(() => {
  if (props.suivi.laposte_est_final) {
    return props.suivi.ar_statut === 'distribue' ? 'fr-badge--success' : 'fr-badge--info'
  }
  return 'fr-badge--new'
})

const laPosteBadgeLabel = computed(() => {
  if (props.suivi.laposte_est_final) return 'Statut final'
  return 'En cours'
})

const laPosteDateLabel = computed(() => {
  const raw = props.suivi.laposte_statut_date || props.suivi.laposte_derniere_synchro
  if (!raw) return ''
  const parsed = new Date(raw)
  if (Number.isNaN(parsed.getTime())) return raw
  return parsed.toLocaleDateString('fr-FR')
})

const isSentWithin60Days = (dateStr?: string): boolean => {
  if (!dateStr) return true
  const sent = new Date(dateStr)
  if (Number.isNaN(sent.getTime())) return true
  const diffMs = Date.now() - sent.getTime()
  const diffDays = diffMs / (1000 * 60 * 60 * 24)
  return diffDays < 60
}

const syncLaPoste = async (options?: { force?: boolean }) => {
  const suiviStore = getSuiviStore()
  if (!suiviStore || !props.constatationId || !props.suivi.numero_suivi_lettre?.trim()) return
  if (isRefreshingLaPoste.value) return
  isRefreshingLaPoste.value = true
  laPosteUpdatedFields.value = []
  const forceUpdate = Boolean(options?.force)
  const prevLettreDate = props.suivi.lettre_envoyee_date || ''
  const prevArStatut = props.suivi.ar_statut || ''
  const prevArDate = props.suivi.ar_presentation_date || ''
  try {
    const res = await suiviStore.refreshLaPosteTracking(props.constatationId, options)
    if (res && typeof res === 'object') {
      props.suivi.laposte_statut_code = res.laposte_statut_code ?? ''
      props.suivi.laposte_statut_libelle = res.laposte_statut_libelle ?? ''
      props.suivi.laposte_statut_date = res.laposte_statut_date ?? null
      props.suivi.laposte_est_final = Boolean(res.laposte_est_final)
      props.suivi.laposte_derniere_synchro = res.laposte_derniere_synchro ?? null
      props.suivi.laposte_erreur = res.laposte_erreur ?? ''
      if (res.lettre_envoyee && !props.suivi.lettre_envoyee) {
        props.suivi.lettre_envoyee = true
      }
      if (res.lettre_envoyee_date && (forceUpdate || !props.suivi.lettre_envoyee_date)) {
        props.suivi.lettre_envoyee_date = res.lettre_envoyee_date
      }
      if (res.ar_recu && !props.suivi.ar_recu) {
        props.suivi.ar_recu = true
      }
      if (res.ar_statut && (forceUpdate || !props.suivi.ar_statut)) {
        props.suivi.ar_statut = res.ar_statut
      }
      if (res.ar_presentation_date && (forceUpdate || !props.suivi.ar_presentation_date)) {
        props.suivi.ar_presentation_date = res.ar_presentation_date
      }
      const updated: string[] = []
      if ((props.suivi.lettre_envoyee_date || '') !== prevLettreDate) {
        updated.push("date d'envoi")
      }
      if ((props.suivi.ar_statut || '') !== prevArStatut) {
        updated.push("statut de l'accusé réception")
      }
      if ((props.suivi.ar_presentation_date || '') !== prevArDate) {
        updated.push('date de présentation')
      }
      laPosteUpdatedFields.value = updated
    }
    lastSyncedNumber.value = props.suivi.numero_suivi_lettre.trim()
  } finally {
    isRefreshingLaPoste.value = false
  }
}

const onRefreshLaPoste = async () => {
  await syncLaPoste({ force: true })
}

const onTrackingNumberBlur = async () => {
  const suiviStore = getSuiviStore()
  const trackingNumber = props.suivi.numero_suivi_lettre?.trim() || ''
  if (
    !suiviStore ||
    !trackingNumber ||
    trackingNumber === lastSyncedNumber.value ||
    !props.constatationId
  )
    return
  const key = String(props.constatationId)
  const numericId = Number(props.constatationId)
  if (!Number.isNaN(numericId) && suiviStore.procedures[key]) {
    try {
      await suiviStore.saveSuivi(key, numericId, { isExplicitSubmit: false })
    } catch {
      return
    }
  }
  await syncLaPoste({ force: true })
}

onMounted(() => {
  if (
    props.suivi.numero_suivi_lettre?.trim() &&
    !props.suivi.laposte_est_final &&
    isSentWithin60Days(props.suivi.lettre_envoyee_date)
  ) {
    void syncLaPoste()
  }
})

const actions = computed((): Action[] => [
  {
    id: 'lettre_envoyee',
    label: "Envoyer la lettre d'information en recommandé avec accusé de réception",
    completed: props.suivi.lettre_envoyee,
  },
  {
    id: 'ar_recu',
    label:
      "Réceptionner l'accusé de réception : c'est le point de départ de la période du contradictoire",
    completed: props.suivi.ar_recu,
  },
])

const trackAccuseReception = () => {
  if (props.suivi.ar_recu) {
    trackUserAction('accuse_reception_enregistre', props.constatationId, {
      ar_statut: props.suivi.ar_statut,
      date_presentation_ar: props.suivi.ar_presentation_date,
    })
  }
}

// Filling in a sub-step field checks its box (never the other way round), so the step
// stays consistent with what the agent entered now that fields are always visible.
watch(
  () => [props.suivi.ar_statut, props.suivi.ar_presentation_date],
  ([statut, date]) => {
    if (statut || date) {
      props.suivi.ar_recu = true
    }
    trackAccuseReception()
  }
)

const trackLettreEnvoyee = (dateEnvoi: string) => {
  trackUserAction('notification_auteur_envoyee', props.constatationId, {
    date_envoi: dateEnvoi,
  })
}

watch(
  () => props.suivi.lettre_envoyee_date,
  (newDate) => {
    if (newDate) {
      props.suivi.lettre_envoyee = true
      trackLettreEnvoyee(newDate)
    }
  }
)

watch(
  () => props.suivi.numero_suivi_lettre,
  (numero) => {
    if (numero?.trim() && !props.suivi.lettre_envoyee) {
      props.suivi.lettre_envoyee = true
      trackLettreEnvoyee(props.suivi.lettre_envoyee_date || today)
    }
  }
)

const onUpdateCase = (action: Action, val: boolean) => {
  switch (action.id) {
    case 'lettre_envoyee':
      props.suivi.lettre_envoyee = val
      if (val) {
        trackLettreEnvoyee(props.suivi.lettre_envoyee_date || today)
      }
      break
    case 'ar_recu':
      props.suivi.ar_recu = val
      if (val) {
        trackAccuseReception()
      }
      break
  }
}
</script>
