<template>
  <div class="fr-container fr-py-6w">
    <PageLoader v-if="showLoading" />

    <div v-else-if="!userInfo?.is_authenticated">
      <LoginInvitation
        title="Connectez-vous pour démarrer"
        description="Pour initier une procédure et accéder au formulaire de constatation, vous devez vous connecter avec ProConnect."
        redirectTo="/constatation"
      />
    </div>

    <div v-else>
      <h1 class="fr-h1 fr-mb-2w">Constatation de dépôt sauvage</h1>

      <form @submit.prevent="submitForm" novalidate>
        <ConstatationForm />
      </form>

      <ConflictResolutionModal
        :opened="store.conflictModalVisible"
        :updatedBy="store.conflictDetails?.updatedBy"
        :message="store.conflictDetails?.message"
        @close="store.conflictModalVisible = false"
        @reload="handleConflictReload"
        @force-save="handleConflictForceSave"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import ConstatationForm from '../components/forms/constatation/ConstatationForm.vue'
import ConflictResolutionModal from '../components/shared/ConflictResolutionModal.vue'
import LoginInvitation from '../components/shared/LoginInvitation.vue'
import PageLoader from '../components/shared/PageLoader.vue'
import { getUserInfo, type UserInfo } from '../services/api'
import { useConstatationStore } from '../stores/constatation'

import camelcaseKeys from 'camelcase-keys'

const router = useRouter()
const store = useConstatationStore()
const userInfo = ref<UserInfo | null>(null)
const showLoading = ref(true)

onMounted(async () => {
  try {
    userInfo.value = await getUserInfo()
    if (userInfo.value?.is_authenticated) {
      const editId = router.currentRoute.value.params.id
      if (editId) {
        const id = parseInt(editId as string, 10)
        if (!isNaN(id)) {
          try {
            await store.loadConstatation(id)
          } catch (error: any) {
            router.replace({ name: 'NotFound' })
            return
          }
        }
      } else {
        // Si le store contient déjà des modifications (ex: prérempli depuis le chatbot),
        // on ne réinitialise pas pour ne pas effacer les données saisies
        const hasExistingData =
          Boolean(store.formData.commune) ||
          Boolean(store.formData.localisationDepot) ||
          (Array.isArray(store.formData.typesDepot) && store.formData.typesDepot.length > 0) ||
          store.formData.volumeM3 !== null ||
          Boolean(store.formData.volumeDepot)
        if (!hasExistingData) {
          store.resetStore()
        }

        // The contact person fills the form and receives follow-ups.
        // He is by default the logged-in user on a brand new draft.
        // He can also be the legal 'constatant',
        // or he can be filling the form on behalf of someone else.
        if (!store.formData.contactNom && userInfo.value.last_name) {
          store.formData.contactNom = userInfo.value.last_name
        }
        if (!store.formData.contactPrenom && userInfo.value.first_name) {
          store.formData.contactPrenom = userInfo.value.first_name
        }
      }
    }
  } catch (error) {
    console.error('Failed to fetch data:', error)
  } finally {
    showLoading.value = false
  }
})

import { debounce } from '../utils/debounce'

const debouncedAutoSave = debounce(() => {
  if (store.isReloading) return
  if (store.formData.commune) {
    store.autoSave()
  }
}, 2000)

watch(
  () => store.formData,
  () => {
    if (store.isReloading) return
    if (store.hasBeenSubmitted) store.validate(true)
    debouncedAutoSave()
  },
  { deep: true }
)

onUnmounted(() => {
  debouncedAutoSave.cancel()
})

const scrollToFirstError = async () => {
  await nextTick()
  const firstError = document.querySelector<HTMLElement>(
    '.fr-fieldset--error, .fr-input-group--error, .fr-select-group--error, .fr-alert--error'
  )
  firstError?.scrollIntoView({ behavior: 'smooth', block: 'center' })
}

const submitForm = async () => {
  debouncedAutoSave.cancel()

  // Si un conflit non résolu est déjà actif, ouvrir la modal d'arbitrage
  if (store.conflictModalVisible || store.conflictDetails) {
    store.conflictModalVisible = true
    return
  }

  if (store.saveError) {
    scrollToFirstError()
    return
  }
  if (!store.validate()) {
    scrollToFirstError()
    return
  }
  try {
    const data = await store.saveFormData()
    if (data && data.id) {
      router.push(`/constatation-fin/${data.id}`)
    }
  } catch (error: any) {
    console.error('Erreur lors de la sauvegarde:', error)
    if (
      error?.error === 'CONCURRENT_MODIFICATION' ||
      error?.status === 409 ||
      (error && error.updated_by && error.server_modified)
    ) {
      store.conflictModalVisible = true
      return
    }
    if (error && typeof error === 'object') {
      const camelErrors = camelcaseKeys(error as Record<string, any>)
      for (const [key, val] of Object.entries(camelErrors)) {
        if (Array.isArray(val) && val.length > 0) {
          store.errors[key] = val[0]
        } else if (typeof val === 'string') {
          store.errors[key] = val
        }
      }
    }
    scrollToFirstError()
  }
}

const handleConflictReload = async () => {
  debouncedAutoSave.cancel()
  if (store.currentId) {
    await store.resolveConflictReload(store.currentId)
  }
}

const handleConflictForceSave = async () => {
  debouncedAutoSave.cancel()
  try {
    const data = await store.forceSave()
    if (data && data.id && !data.is_draft) {
      router.push(`/constatation-fin/${data.id}`)
    }
  } catch (err) {
    console.error('Erreur lors du force save:', err)
  }
}
</script>

<style scoped></style>
