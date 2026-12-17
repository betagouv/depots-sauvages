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
      step-id="notification-envoi"
      :actions="[actionEnvoi]"
      :disabled="disabled"
      @update-case="onUpdateCase"
    />

    <section class="fr-mt-4w" aria-labelledby="suivi-courrier-titre">
      <h5 id="suivi-courrier-titre" class="fr-h6 fr-mb-2w">Suivi du courrier</h5>
      <div class="fr-grid-row">
        <div class="fr-col-12 fr-col-md-8">
          <DsfrInput
            v-model="trackingNumberDraft"
            label="Numéro de suivi (optionnel)"
            :hint="trackingNumberHint"
            label-visible
            placeholder="ex. : 1A00915820380"
            maxlength="50"
            :disabled="disabled"
            @blur="commitTrackingNumber"
            @keydown.enter.prevent="commitTrackingNumber"
          />
        </div>
      </div>

      <div v-if="hasTrackingNumber" class="fr-mt-2w">
        <button
          type="button"
          class="fr-btn fr-icon-refresh-line fr-btn--icon-left"
          :disabled="disabled || isRefreshingLaPoste"
          :aria-describedby="hasLaPosteInfo(suivi) ? 'laposte-maj' : undefined"
          data-testid="laposte-refresh-btn"
          @click="onRefreshLaPoste"
        >
          {{
            isRefreshingLaPoste
              ? 'Actualisation en cours…'
              : 'Actualiser le statut automatiquement depuis La Poste'
          }}
        </button>
        <p
          v-if="hasLaPosteInfo(suivi)"
          id="laposte-maj"
          class="fr-hint-text fr-mt-1w fr-mb-0"
          data-testid="laposte-updated-at"
        >
          <template v-if="suivi.laposte_derniere_synchro">
            Dernière actualisation le {{ formatShortDate(suivi.laposte_derniere_synchro) }}.
          </template>
          Cliquez pour récupérer automatiquement les informations à jour de La Poste. Si vous
          souhaitez saisir les informations de suivi manuellement, vous pouvez supprimer le numéro
          de suivi.
        </p>
        <p class="fr-mt-1w fr-mb-0">
          <a
            :href="laPosteSuiviUrl"
            target="_blank"
            rel="noopener noreferrer"
            class="fr-link fr-link--sm"
            title="Consulter le suivi sur laposte.fr - nouvelle fenêtre"
            @click="trackEvent('Procédures', 'Suivi_Recommande_LaPoste')"
          >
            Consulter le suivi sur laposte.fr
          </a>
        </p>
      </div>
      <!-- Already visible elsewhere on the page in most cases: only announced to screen readers -->
      <p
        role="status"
        :class="refreshNotice.visible ? 'fr-text--sm fr-mt-1w fr-mb-0' : 'fr-sr-only'"
        data-testid="laposte-result"
      >
        {{ refreshNotice.text }}
      </p>

      <DsfrAlert
        v-if="laPosteError"
        :type="laPosteError.type"
        :title="laPosteError.titre"
        title-tag="h6"
        class="fr-mt-2w"
        data-testid="laposte-error"
      >
        <p class="fr-mb-0">{{ laPosteError.message }}</p>
      </DsfrAlert>

      <div class="suivi-infos fr-p-3w fr-mt-3w" data-testid="suivi-infos">
        <h6 class="fr-text--md fr-text--bold fr-mb-2w">Informations de suivi</h6>
        <div v-if="badge" class="fr-mb-2w" data-testid="suivi-statut">
          <p class="fr-badge fr-mb-1w" :class="`fr-badge--${badge.type}`">{{ badge.label }}</p>
          <p class="fr-mb-0">{{ messageStatut }}</p>
        </div>

        <template v-if="mode === 'laposte'">
          <dl class="fr-grid-row fr-grid-row--gutters fr-p-0 fr-mb-2w" data-testid="suivi-lecture">
            <div class="fr-col-12 fr-col-md-4">
              <dt class="fr-text--sm fr-text-mention--grey">Date d'envoi du courrier</dt>
              <dd class="fr-text--bold fr-m-0 fr-p-0">
                {{ formatShortDate(suivi.lettre_envoyee_date) || 'Non communiquée' }}
              </dd>
            </div>
            <div class="fr-col-12 fr-col-md-4">
              <dt class="fr-text--sm fr-text-mention--grey">Statut de l'accusé de réception</dt>
              <dd class="fr-text--bold fr-m-0 fr-p-0">
                {{ STATUT_LABELS[suivi.ar_statut] || 'En attente' }}
              </dd>
            </div>
            <div v-if="suivi.ar_statut !== 'npai'" class="fr-col-12 fr-col-md-4">
              <dt class="fr-text--sm fr-text-mention--grey">Date de début du contradictoire</dt>
              <dd class="fr-text--bold fr-m-0 fr-p-0">
                {{ formatShortDate(suivi.ar_presentation_date) || 'Pas encore connue' }}
              </dd>
            </div>
          </dl>
          <p class="fr-hint-text fr-mb-0">
            <span class="fr-icon-lock-line fr-icon--sm fr-mr-1v" aria-hidden="true"></span>
            Informations fournies par La Poste
          </p>
        </template>

        <template v-else>
          <div
            class="fr-grid-row fr-grid-row--gutters fr-grid-row--bottom"
            data-testid="suivi-saisie"
          >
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
                  Statut de l'accusé de réception
                </label>
                <select
                  id="ar-statut-select"
                  v-model="suivi.ar_statut"
                  class="fr-select"
                  :disabled="disabled"
                  data-testid="ar-statut-select"
                >
                  <option value="">Non sélectionné</option>
                  <option v-for="(label, value) in STATUT_LABELS" :key="value" :value="value">
                    {{ label }}
                  </option>
                </select>
              </div>
            </div>
            <div v-if="suivi.ar_statut && suivi.ar_statut !== 'npai'" class="fr-col-12 fr-col-md-4">
              <DsfrInput
                v-model="suivi.ar_presentation_date"
                label="Date de début du contradictoire"
                label-visible
                type="date"
                :max="today"
                :disabled="disabled"
                aria-describedby="date-debut-aide"
              />
            </div>
          </div>
          <p
            v-if="suivi.ar_statut && suivi.ar_statut !== 'npai'"
            id="date-debut-aide"
            class="fr-hint-text fr-mt-1w fr-mb-0"
            data-testid="date-debut-aide"
          >
            {{ DATE_DEBUT_AIDES[suivi.ar_statut] }}
          </p>
        </template>
      </div>
    </section>

    <ListeActions
      class="fr-mt-3w"
      step-id="notification-ar"
      :actions="[actionAccuse]"
      :disabled="disabled"
      @update-case="onUpdateCase"
    />

    <section class="fr-mt-4w" aria-labelledby="contradictoire-titre">
      <h5 id="contradictoire-titre" class="fr-h6 fr-mb-2w">Délai du contradictoire</h5>
      <DsfrAlert
        :type="contradictoire.type"
        :title="contradictoire.titre"
        title-tag="h6"
        data-testid="contradictoire"
      >
        <p class="fr-mb-0">{{ contradictoire.message }}</p>
      </DsfrAlert>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { getActivePinia } from 'pinia'
import {
  applyLaPosteFields,
  clearLaPosteFields,
  useSuiviStore,
  type SuiviProcedure,
} from '../../stores/suivi-procedure'
import { getTodayISOString } from '../../utils/date'
import { buildLaPosteSuiviUrl } from '../../utils/procedure'
import {
  BADGES,
  STATUT_LABELS,
  formatShortDate,
  getInfoContradictoire,
  getMessageStatut,
  getModeSaisie,
  getSituationCourrier,
  hasLaPosteInfo,
  isOlderThanHistory,
} from '../../utils/suivi-courrier'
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

defineEmits(['next-step'])

const DATE_DEBUT_AIDES: Record<string, string> = {
  distribue:
    'Date de remise ou de retrait du courrier. En cas de remise en main propre, conservez un exemplaire du récépissé.',
  non_reclame: 'Date de première présentation du courrier.',
  refuse: 'Date du refus.',
}

const LAPOSTE_ERRORS: Record<
  string,
  { type: 'error' | 'warning'; titre: string; message: string }
> = {
  introuvable: {
    type: 'error',
    titre: 'Suivi introuvable',
    message:
      "La Poste ne trouve pas ce numéro. Vérifiez-le, ou réessayez demain si l'envoi est récent.",
  },
  format_invalide: {
    type: 'error',
    titre: 'Numéro de suivi non reconnu',
    message: 'Vérifiez le numéro : il comporte 11 à 15 caractères.',
  },
  indisponible: {
    type: 'warning',
    titre: 'La Poste ne répond pas',
    message:
      'Le service est momentanément indisponible. Votre numéro est enregistré : réessayez plus tard, ou renseignez les informations ci-dessous.',
  },
}

const getSuiviStore = () => (getActivePinia() ? useSuiviStore() : null)
const normalizeNumber = (numero?: string) => (numero || '').replace(/\s/g, '').toUpperCase()

const today = getTodayISOString()
const isRefreshingLaPoste = ref(false)
const refreshNotice = ref({ text: '', visible: false })
const notify = (text: string, visible = false) => {
  refreshNotice.value = { text, visible }
}
const lastSyncedNumber = ref(normalizeNumber(props.suivi.numero_suivi_lettre))

// A number being typed is neither saved nor searched, so a typo never erases what is known
const trackingNumberDraft = ref(props.suivi.numero_suivi_lettre ?? '')
watch(
  () => props.suivi.numero_suivi_lettre,
  (numero) => {
    trackingNumberDraft.value = numero ?? ''
  }
)

const hasTrackingNumber = computed(() => Boolean(props.suivi.numero_suivi_lettre?.trim()))
const laPosteSuiviUrl = computed(() => buildLaPosteSuiviUrl(props.suivi.numero_suivi_lettre))
const mode = computed(() => getModeSaisie(props.suivi))
const badge = computed(() => {
  const situation = getSituationCourrier(props.suivi)
  return situation ? BADGES[situation] : null
})
const messageStatut = computed(() => getMessageStatut(props.suivi))
const contradictoire = computed(() => getInfoContradictoire(props.suivi))

// Known information stays valid when La Poste stops answering (history limited to 60 days)
const laPosteError = computed(() => {
  const code = props.suivi.laposte_erreur
  if (!code || !hasTrackingNumber.value) return null
  if (hasLaPosteInfo(props.suivi) && code !== 'indisponible') return null
  const error = LAPOSTE_ERRORS[code] ?? LAPOSTE_ERRORS.indisponible
  if (!hasLaPosteInfo(props.suivi)) return error
  return {
    ...error,
    message:
      'Le service est momentanément indisponible. Les dernières informations connues sont conservées. Réessayez plus tard.',
  }
})

// Once La Poste has given information, the text under the button replaces the hint
const trackingNumberHint = computed(() =>
  hasLaPosteInfo(props.suivi)
    ? undefined
    : 'Renseignez-le pour remplir automatiquement les informations de suivi du courrier.'
)

const openUrl = (url: string) => {
  trackAndOpenLink('Procédures', 'Téléchargement_Lettre_Info', url)
}

const syncLaPoste = async ({ force = false } = {}) => {
  const suiviStore = getSuiviStore()
  if (!suiviStore || !props.constatationId || !hasTrackingNumber.value) return
  if (isRefreshingLaPoste.value) return
  const requestedNumber = normalizeNumber(props.suivi.numero_suivi_lettre)
  isRefreshingLaPoste.value = true
  notify('')
  const before = { statut: props.suivi.ar_statut, date: props.suivi.ar_presentation_date }
  try {
    const key = String(props.constatationId)
    if (force && suiviStore.procedures[key]) {
      await suiviStore.saveSuivi(key, Number(key), { isExplicitSubmit: false })
    }
    const res = await suiviStore.refreshLaPosteTracking(props.constatationId, { force })
    if (!res) {
      throw new Error('La Poste refresh failed')
    }
    applyLaPosteFields(props.suivi, res)
    lastSyncedNumber.value = normalizeNumber(props.suivi.numero_suivi_lettre)
    if (force) {
      notify(
        laPosteError.value?.titre ??
          `Suivi actualisé : ${badge.value?.label ?? 'statut à renseigner'}.`
      )
    } else if (
      (before.statut || before.date) &&
      (before.statut !== props.suivi.ar_statut || before.date !== props.suivi.ar_presentation_date)
    ) {
      notify("Informations mises à jour d'après La Poste.", true)
    }
  } catch {
    notify("L'actualisation a échoué. Réessayez plus tard.", true)
  } finally {
    isRefreshingLaPoste.value = false
  }
  // The answer described the number that has been replaced in the meantime
  if (normalizeNumber(props.suivi.numero_suivi_lettre) !== requestedNumber) {
    clearLaPosteFields(props.suivi)
    notify('')
    await syncLaPoste({ force: true })
  }
}

const onRefreshLaPoste = () => syncLaPoste({ force: true })

const commitTrackingNumber = async () => {
  props.suivi.numero_suivi_lettre = trackingNumberDraft.value.trim()
  await nextTick()
  if (normalizeNumber(props.suivi.numero_suivi_lettre) === lastSyncedNumber.value) return
  await syncLaPoste({ force: true })
}

onMounted(() => {
  const { lettre_envoyee_date: sentDate, laposte_est_final: isFinal } = props.suivi
  if (!isFinal && !isOlderThanHistory(sentDate)) void syncLaPoste()
})

const actionEnvoi = computed<Action>(() => ({
  id: 'lettre_envoyee',
  label: "Envoyer la lettre d'information en recommandé avec accusé de réception",
  completed: props.suivi.lettre_envoyee,
}))

const actionAccuse = computed<Action>(() => ({
  id: 'ar_recu',
  label: "Réceptionner et archiver l'accusé de réception",
  completed: props.suivi.ar_recu,
}))

const trackLettreEnvoyee = (dateEnvoi: string) => {
  trackUserAction('notification_auteur_envoyee', props.constatationId, {
    date_envoi: dateEnvoi,
  })
}

// Filling in the sending date or the tracking number means the letter was sent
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
    if (normalizeNumber(numero) !== lastSyncedNumber.value) {
      clearLaPosteFields(props.suivi)
      lastSyncedNumber.value = ''
      notify('')
    }
    if (numero?.trim() && !props.suivi.lettre_envoyee) {
      props.suivi.lettre_envoyee = true
      trackLettreEnvoyee(props.suivi.lettre_envoyee_date || today)
    }
  }
)

const onUpdateCase = (action: Action, val: boolean) => {
  if (action.id === 'lettre_envoyee') {
    props.suivi.lettre_envoyee = val
    if (val) trackLettreEnvoyee(props.suivi.lettre_envoyee_date || today)
    return
  }
  props.suivi.ar_recu = val
  if (val) {
    trackUserAction('accuse_reception_enregistre', props.constatationId, {
      ar_statut: props.suivi.ar_statut,
      date_presentation_ar: props.suivi.ar_presentation_date,
    })
  }
}
</script>

<style scoped>
.suivi-infos {
  border: 1px solid var(--border-default-grey);
}

.suivi-infos .fr-select-group .fr-label {
  font-weight: 400 !important;
}
</style>
