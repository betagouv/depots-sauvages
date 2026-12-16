<template>
  <div class="fr-container fr-py-6w">
    <Chargement v-if="showLoading" />
    <LoginInvitation v-else-if="!isUserAuthenticated" />
    <div v-else-if="error" class="fr-alert fr-alert--error fr-mb-4w" role="alert">
      <p>{{ error }}</p>
    </div>
    <div v-else-if="procedureData">
      <div class="fr-grid-row">
        <div class="fr-col-12 fr-col-md-10 fr-col-offset-md-1">
          <header class="fr-mb-4w">
            <div class="fr-grid-row fr-grid-row--middle fr-mb-3w">
              <div class="fr-col-auto fr-mr-3w">
                <h1 class="fr-h1 fr-mb-0">Procédure #{{ procedureData.id }}</h1>
              </div>
              <div class="fr-col-auto" v-if="hasProcedure">
                <DsfrBadge
                  :type="auteurIdentifie ? 'success' : 'info'"
                  :label="auteurIdentifie ? 'Auteur identifié' : 'Auteur non identifié'"
                  class="fr-badge--no-icon"
                />
              </div>
              <div v-if="estClotureAnticipee" class="fr-col-auto fr-ml-1w">
                <DsfrBadge type="" label="Clôturé avant la fin" class="fr-badge--no-icon" />
              </div>
            </div>

            <DsfrAlert
              v-if="estClotureAnticipee"
              type="info"
              title="Ce dossier est clôturé et archivé"
              title-tag="h2"
              class="fr-mb-4w"
            >
              <p>
                Motif : {{ getMotifClotureLabel(suiviProcedure.cloture_anticipee_motif) }}. Les étapes
                restent consultables, mais ne sont plus modifiables.
              </p>
              <p v-if="suiviProcedure.cloture_anticipee_precisions" class="fr-mt-1w">
                Précisions : {{ suiviProcedure.cloture_anticipee_precisions }}
              </p>
              <DsfrButton secondary size="sm" class="fr-mt-2w" @click="rouvrirDossier">
                Rouvrir le dossier
              </DsfrButton>
              <p v-if="erreurReouverture" class="fr-error-text" role="alert">
                {{ erreurReouverture }}
              </p>
            </DsfrAlert>

            <p v-else class="fr-text--lead fr-mb-4w">Suivi des actions que vous devez réaliser.</p>

            <Metadata
              :procedure="procedureData"
              :suivi="suiviProcedure"
              class="fr-mb-3w"
            />

            <div v-if="!estClotureAnticipee" class="fr-mt-2w">
              <DsfrButton secondary @click="router.push(modifyUrl)">
                <span class="fr-icon-edit-line fr-mr-1w" aria-hidden="true"></span>
                Modifier la constatation
              </DsfrButton>
            </div>
          </header>

          <InfosComplementaires
            v-if="hasProcedure"
            :suivi="suiviProcedure"
            :constatation-id="constatationId"
          />

          <StepperProcedure :steps="steps" v-model:currentStep="activeStep">
            <template #step-0>
              <Constatation :auteur-identifie="auteurIdentifie" />
            </template>
            <template #step-1="{ locked }">
              <AucuneProcedure v-if="!hasProcedure" :modify-url="modifyUrl" />
              <Documents
                v-else
                :suivi="suiviProcedure"
                :has-procedure="hasProcedure"
                :auteur-identifie="auteurIdentifie"
                :doc-constat-url="getDocConstatUrl(procedureData.id)"
                :lettre-info-url="getLettreInfoUrl(procedureData.id)"
                :constatation-id="procedureData.id"
                :disabled="locked"
              />
            </template>
            <template v-if="hasProcedure" #step-2="{ locked }">
              <Notification
                v-if="auteurIdentifie"
                :suivi="suiviProcedure"
                :lettre-info-url="getLettreInfoUrl(procedureData.id)"
                :constatation-id="procedureData.id"
                :disabled="locked"
                @next-step="activeStep = 3"
              />
              <Identification
                v-else
                :suivi="suiviProcedure"
                :auteur-identifie="auteurIdentifie"
                :constatation-id="procedureData.id"
                :disabled="locked"
              />
              <EncartClotureAnticipee
                v-if="etapeEncartCloture === 2"
                @cloturer="ouvrirModaleCloture"
              />
            </template>
            <template v-if="hasProcedure" #step-3="{ locked }">
              <SuiviDecision
                v-if="auteurIdentifie"
                :suivi="suiviProcedure"
                :constatation-id="procedureData.id"
                :modify-url="modifyUrl"
                :disabled="locked"
                @back-to-notification="activeStep = 2"
              />
              <MettreAjourDossier
                v-else-if="suiviProcedure.identification_reussie === true"
                :modify-url="modifyUrl"
              />
              <ClotureSansAuteur
                v-else-if="suiviProcedure.identification_reussie === false"
                :suivi="suiviProcedure"
                :constatation-id="procedureData.id"
                :disabled="locked"
              />
              <EncartClotureAnticipee
                v-if="etapeEncartCloture === 3"
                @cloturer="ouvrirModaleCloture"
              />
            </template>
            <template v-if="hasProcedure" #step-4="{ locked }">
              <SuiviActions
                v-if="auteurIdentifie"
                :suivi="suiviProcedure"
                :constatation-id="procedureData.id"
                :disabled="locked"
                @back-to-decision="activeStep = 3"
                @go-to-cloture="activeStep = 5"
              />
            </template>
            <template v-if="hasProcedure" #step-5="{ locked }">
              <Cloture
                v-if="auteurIdentifie"
                :suivi="suiviProcedure"
                :constatation-id="procedureData.id"
                :disabled="locked"
                @back-to-decision="activeStep = 3"
              />
              <EncartClotureAnticipee
                v-if="etapeEncartCloture === 5"
                @cloturer="ouvrirModaleCloture"
              />
            </template>
          </StepperProcedure>

          <ModaleClotureAnticipee
            :opened="modaleClotureOuverte"
            :cloture="estClotureAnticipee"
            :constatation-id="procedureData.id"
            :lettre-envoyee="suiviProcedure.lettre_envoyee"
            :en-cours="clotureEnCours"
            :erreur="erreurCloture"
            @close="modaleClotureOuverte = false"
            @confirmer="cloturerAvantLaFin"
            @mes-procedures="router.push('/mes-procedures')"
          />

          <ConflictResolutionModal
            :opened="suiviStore.conflictModalVisible"
            :updatedBy="suiviStore.conflictDetails?.updatedBy"
            :message="suiviStore.conflictDetails?.message"
            @close="suiviStore.conflictModalVisible = false"
            @reload="handleConflictReload"
            @force-save="handleConflictForceSave"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, provide, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import StepperProcedure from '../components/StepperProcedure.vue'
import Chargement from '../components/procedures/Chargement.vue'
import EncartClotureAnticipee from '../components/procedures/EncartClotureAnticipee.vue'
import Metadata from '../components/procedures/Metadata.vue'
import ModaleClotureAnticipee from '../components/procedures/ModaleClotureAnticipee.vue'
import ConflictResolutionModal from '../components/shared/ConflictResolutionModal.vue'
import LoginInvitation from '../components/shared/LoginInvitation.vue'
import AucuneProcedure from '../components/steps/AucuneProcedure.vue'
import Cloture from '../components/steps/Cloture.vue'
import ClotureSansAuteur from '../components/steps/ClotureSansAuteur.vue'
import Constatation from '../components/steps/Constatation.vue'
import Documents from '../components/steps/Documents.vue'
import Identification from '../components/steps/Identification.vue'
import InfosComplementaires from '../components/steps/InfosComplementaires.vue'
import MettreAjourDossier from '../components/steps/MettreAjourDossier.vue'
import Notification from '../components/steps/Notification.vue'
import SuiviActions from '../components/steps/SuiviActions.vue'
import SuiviDecision from '../components/steps/SuiviDecision.vue'
import { API_URLS, fetchResource, getUserInfo } from '../services/api'
import { trackUserAction } from '../services/tracking'
import { getDocConstatUrl, getLettreInfoUrl } from '../services/urls'
import { useSuiviStore } from '../stores/suivi-procedure'
import { DOSSIER_CLOTURE, getMotifClotureLabel } from '../utils/cloture-anticipee'
import { debounce } from '../utils/debounce'
import { getStepTitles } from '../utils/procedure-steps'
import { openTallyPopup } from '../utils/tally'

// Formulaire de mesure de l'utilité de l'outil pour initier une procédure
const UTILITE_INITIATION_PROCEDURE_FORM_ID = 'OD9RMg'

const route = useRoute()
const router = useRouter()
const suiviStore = useSuiviStore()

// The identifier in the URL corresponds to the underlying Constatation ID.
// Each follow-up procedure (SuiviProcedure) is linked 1:1 to its Constatation.
const constatationId = computed(
  () => (route.params.constatation_id as string) || (route.query.constatation_id as string)
)
const suiviProcedure = computed(() => suiviStore.getOrCreateSuivi(constatationId.value))
const showLoading = ref(true)
const error = ref<string | null>(null)
const procedureData = ref<any>(null)
const isUserAuthenticated = ref(false)
const activeStep = computed({
  get: () => suiviProcedure.value.etape_en_cours,
  set: (val) => (suiviProcedure.value.etape_en_cours = val),
})

const hasProcedure = computed(() => procedureData.value?.created !== false)
const auteurIdentifie = computed(() => procedureData.value?.auteur_identifie ?? false)

const modifyUrl = computed(() => `/constatation/${constatationId.value}`)

// Auto-save logic with debounce
const isInitialLoading = ref(true)

const debouncedSave = debounce(() => {
  if (isInitialLoading.value || suiviStore.isReloading) return
  if (suiviStore.conflictModalVisible) return
  if (constatationId.value && procedureData.value?.id) {
    suiviStore
      .saveSuivi(constatationId.value, procedureData.value.id, { isExplicitSubmit: false })
      .catch(() => {
        // Conflicts (409) and validation errors (400) are already handled/logged by the store
      })
  }
}, 1000)

watch(
  () => suiviProcedure.value,
  () => {
    if (isInitialLoading.value || suiviStore.isReloading) return
    debouncedSave()
  },
  { deep: true }
)

// Popup de mesure de l'utilité de l'outil, dès que la lettre d'information a été envoyée
// (procédure effectivement lancée), en excluant les dossiers de test.
const shouldShowUtiliteSurvey = computed(
  () => suiviProcedure.value.lettre_envoyee && procedureData.value?.ceci_est_un_test !== true
)

watch(
  shouldShowUtiliteSurvey,
  (show) => {
    if (show) {
      openTallyPopup(UTILITE_INITIATION_PROCEDURE_FORM_ID, {
        layout: 'default',
        doNotShowAfterSubmit: true,
        hideTitle: true,
        autoClose: 2000,
      })
    }
  },
  { immediate: true }
)

const estClotureAnticipee = computed(() => Boolean(suiviProcedure.value.cloture_anticipee_motif))
const peutCloturerAvantLaFin = computed(
  () => hasProcedure.value && !suiviProcedure.value.dossier_archive
)
provide(DOSSIER_CLOTURE, estClotureAnticipee)

// Without an identified author, the closing section only appears later: use the last visible step
const etapeEncartCloture = computed(() => {
  if (!peutCloturerAvantLaFin.value) return null
  if (auteurIdentifie.value) return 5
  return suiviProcedure.value.identification_reussie === null ? 2 : 3
})

const modaleClotureOuverte = ref(false)
const clotureEnCours = ref(false)
const erreurCloture = ref('')
const erreurReouverture = ref('')

const ouvrirModaleCloture = () => {
  erreurCloture.value = ''
  modaleClotureOuverte.value = true
}

const enregistrerCloture = async (motif: string, precisions: string) => {
  debouncedSave.cancel()
  clotureEnCours.value = true
  try {
    await suiviStore.saveSuivi(constatationId.value, procedureData.value.id, {
      changes: {
        cloture_anticipee_motif: motif,
        cloture_anticipee_precisions: precisions,
        dossier_archive: Boolean(motif),
      },
    })
    return true
  } catch {
    return false
  } finally {
    clotureEnCours.value = false
  }
}

const cloturerAvantLaFin = async (cloture: { motif: string; precisions: string }) => {
  erreurCloture.value = ''
  if (await enregistrerCloture(cloture.motif, cloture.precisions)) {
    trackUserAction('procedure_cloturee', procedureData.value.id, {
      cloture_anticipee: true,
      motif: cloture.motif,
    })
  } else if (suiviStore.conflictModalVisible) {
    modaleClotureOuverte.value = false
  } else {
    erreurCloture.value = "Le dossier n'a pas pu être clôturé. Réessayez dans quelques instants."
  }
}

const rouvrirDossier = async () => {
  erreurReouverture.value = ''
  if (!(await enregistrerCloture('', '')) && !suiviStore.conflictModalVisible) {
    erreurReouverture.value =
      "Le dossier n'a pas pu être rouvert. Réessayez dans quelques instants."
  }
}

const getStepStatus = (index: number) =>
  suiviStore.isStepCompleted(constatationId.value, index, {
    auteurIdentifie: auteurIdentifie.value,
    currentStep: activeStep.value,
  })

const isStepUnlocked = (index: number) =>
  suiviStore.isStepUnlocked(constatationId.value, index, {
    auteurIdentifie: auteurIdentifie.value,
  })

const getStepLock = (index: number) => ({
  locked: !isStepUnlocked(index),
  lockedLabel: estClotureAnticipee.value ? 'Dossier clôturé' : undefined,
})

const steps = computed(() => {
  if (!constatationId.value) return []

  if (!hasProcedure.value) {
    return [
      { title: 'Réaliser la constatation', completed: getStepStatus(0), locked: false },
      { title: 'Mettre à jour la procédure', completed: false, locked: false },
    ]
  }

  if (!auteurIdentifie.value) {
    const titles = getStepTitles({
      auteurIdentifie: false,
      identificationReussie: suiviProcedure.value.identification_reussie,
    })
    const baseSteps = [
      { title: titles[0], completed: getStepStatus(0), locked: false },
      { title: titles[1], completed: getStepStatus(1), ...getStepLock(1) },
      { title: titles[2], completed: getStepStatus(2), ...getStepLock(2) },
    ]

    if (suiviProcedure.value.identification_reussie === true) {
      baseSteps.push({ title: titles[3], completed: false, ...getStepLock(3) })
    } else if (suiviProcedure.value.identification_reussie === false) {
      baseSteps.push({ title: titles[3], completed: getStepStatus(5), ...getStepLock(3) })
    }

    return baseSteps
  }

  const titles = getStepTitles({
    auteurIdentifie: true,
    decisionPoursuite: suiviProcedure.value.decision_poursuite,
  })

  return [
    { title: titles[0], completed: getStepStatus(0), locked: false },
    { title: titles[1], completed: getStepStatus(1), ...getStepLock(1) },
    { title: titles[2], completed: getStepStatus(2), ...getStepLock(2) },
    { title: titles[3], completed: getStepStatus(3), ...getStepLock(3) },
    { title: titles[4], completed: getStepStatus(4), ...getStepLock(4) },
    { title: titles[5], completed: getStepStatus(5), ...getStepLock(5) },
  ]
})

// When navigating from dashboard (?etape=N), scroll directly to active section and set focus
let allerALaSectionOuverte = false
const afficherSectionOuverte = async () => {
  await nextTick()
  const section = document.querySelector<HTMLElement>('.step--active')
  if (!section) return
  section.scrollIntoView({ block: 'start' })
  section.querySelector<HTMLElement>('.step-title')?.focus({ preventScroll: true })
}

onMounted(async () => {
  const currentConstatationId =
    (route.params.constatation_id as string) || (route.query.constatation_id as string)

  if (!currentConstatationId) {
    error.value = 'Identifiant de procédure manquant.'
    showLoading.value = false
    return
  }

  try {
    const user = await getUserInfo()
    isUserAuthenticated.value = user.is_authenticated

    if (!isUserAuthenticated.value) {
      showLoading.value = false
      return
    }

    // Fetch constatation data directly
    const procedureRes = await fetchResource(`${API_URLS.constatations}${currentConstatationId}/`)
    procedureData.value = procedureRes

    // Then fetch procedure tracking data using the internal ID
    await suiviStore.fetchSuivi(currentConstatationId, procedureRes.id)

    const etapeDemandee = Number.parseInt(String(route.query.etape ?? ''), 10)
    if (
      Number.isInteger(etapeDemandee) &&
      etapeDemandee >= 0 &&
      etapeDemandee < steps.value.length
    ) {
      activeStep.value = etapeDemandee
      allerALaSectionOuverte = true
    }
  } catch (err: any) {
    router.replace({ name: 'NotFound' })
    return
  } finally {
    showLoading.value = false
    await nextTick()
    isInitialLoading.value = false
    if (allerALaSectionOuverte) await afficherSectionOuverte()
  }
})

const handleConflictReload = async () => {
  debouncedSave.cancel()
  const currentConstatationId = constatationId.value
  const internalId = procedureData.value?.id
  if (currentConstatationId && internalId) {
    await suiviStore.resolveConflictReload(currentConstatationId, internalId)
  }
}

const handleConflictForceSave = async () => {
  debouncedSave.cancel()
  const currentConstatationId = constatationId.value
  const internalId = procedureData.value?.id
  if (currentConstatationId && internalId) {
    try {
      await suiviStore.forceSave(currentConstatationId, internalId)
    } catch (err) {
      console.error('Erreur lors du force save suivi:', err)
    }
  }
}
</script>

<style scoped>
.text-center {
  text-align: center;
}
</style>
