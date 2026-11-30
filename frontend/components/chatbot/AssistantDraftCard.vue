<template>
  <div class="draft-card premium-draft-card fr-p-3w">
    <div class="draft-card-header fr-mb-2w">
      <div class="draft-card-icon-wrap fr-mr-1w">
        <span class="fr-icon-file-text-line fr-icon--sm text-primary" aria-hidden="true"></span>
      </div>
      <div>
        <strong class="fr-text--sm draft-card-title">Brouillon de constatation préparé</strong>
        <span class="fr-text--xs fr-text-mention--grey">Prêt à être finalisé sur le site</span>
      </div>
    </div>

    <ul class="draft-recap-list fr-text--xs fr-mb-2w">
      <li v-if="mappedDraft.commune">
        <span class="recap-label">Commune :</span>
        <span class="recap-value">{{ mappedDraft.commune }}</span>
      </li>
      <li v-if="mappedDraft.typesDepot.length > 0">
        <span class="recap-label">Déchets :</span>
        <span class="recap-value">{{ mappedDraft.typesDepot.join(', ') }}</span>
      </li>
      <li v-if="typeof mappedDraft.volumeM3 === 'number' || mappedDraft.volumeDepot">
        <span class="recap-label">Volume estimé :</span>
        <span class="recap-value">
          {{ typeof mappedDraft.volumeM3 === 'number' ? `${mappedDraft.volumeM3} m³` : mappedDraft.volumeDepot }}
        </span>
      </li>
      <li v-if="mappedDraft.localisationDepot">
        <span class="recap-label">Lieu :</span>
        <span class="recap-value">{{ mappedDraft.localisationDepot }}</span>
      </li>
    </ul>

    <div class="fr-my-2w">
      <button
        type="button"
        class="fr-btn fr-btn--secondary fr-btn--sm fr-btn--icon-left fr-icon-ruler-line draft-card-btn"
        @click="emit('open-volume-modal')"
      >
        {{
          typeof mappedDraft.volumeM3 === 'number'
            ? `Ajuster le volume (${mappedDraft.volumeM3} m³)`
            : 'Aide au volume (repères visuels)'
        }}
      </button>
    </div>

    <button
      type="button"
      class="fr-btn fr-btn--sm fr-btn--icon-left fr-icon-checkbox-circle-line draft-card-btn premium-draft-action-btn fr-mt-1w"
      :disabled="isApplyingDraft"
      @click="emit('apply-draft')"
    >
      <span v-if="isApplyingDraft">Application en cours...</span>
      <span v-else-if="isApplied">
        {{ isOnConstatationForm ? 'Formulaire mis à jour ✓' : 'Brouillon créé ✓' }}
      </span>
      <span v-else>
        {{ isOnConstatationForm ? 'Mettre à jour le formulaire' : 'Créer mon brouillon de constatation' }}
      </span>
    </button>

    <p v-if="isApplied" class="fr-text--xs text-success fr-mt-1v fr-mb-0 draft-card-feedback">
      Données fusionnées dans votre formulaire sans écraser vos saisies.
    </p>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { mapToolDraftToConstatation } from '@/composables/useChatbotDraft'

const props = defineProps<{
  draftInput: Record<string, any> | null | undefined
  isApplyingDraft: boolean
  isApplied: boolean
  isOnConstatationForm: boolean
}>()

const emit = defineEmits<{
  (e: 'open-volume-modal'): void
  (e: 'apply-draft'): void
}>()

const mappedDraft = computed(() => mapToolDraftToConstatation(props.draftInput))
</script>

<style scoped>
.premium-draft-card {
  background: linear-gradient(135deg, #f5f6fd 0%, #eef0fc 100%);
  border: 1px solid var(--border-default-blue-france, #cdd6ff);
  border-left: 4px solid var(--border-active-blue-france, #000091);
  border-radius: 12px;
  box-shadow: 0 4px 16px rgba(0, 0, 145, 0.08);
}

.draft-card-header {
  display: flex;
  align-items: center;
}

.draft-card-icon-wrap {
  width: 34px;
  height: 34px;
  background-color: #ffffff;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 2px 6px rgba(0, 0, 145, 0.08);
  flex-shrink: 0;
}

.draft-card-title {
  display: block;
  color: var(--text-action-high-blue-france, #000091);
}

.draft-recap-list {
  list-style: none;
  padding: 0.75rem;
  background-color: #ffffff;
  border-radius: 8px;
  border: 1px solid rgba(0, 0, 145, 0.06);
}

.draft-recap-list li {
  margin-bottom: 0.35rem;
  display: flex;
  justify-content: space-between;
  gap: 0.5rem;
}

.draft-recap-list li:last-child {
  margin-bottom: 0;
}

.recap-label {
  color: var(--text-label-grey, #666);
  font-weight: 500;
}

.recap-value {
  font-weight: 600;
  color: var(--text-title-grey, #161616);
  text-align: right;
}

.draft-card-btn {
  width: 100%;
  justify-content: center;
}

.draft-card-feedback {
  text-align: center;
}

.premium-draft-action-btn {
  border-radius: 8px !important;
  font-weight: 600;
  padding: 0.65rem 1rem;
  box-shadow: 0 4px 12px rgba(0, 0, 145, 0.18);
  transition: all 0.2s ease;
}

.premium-draft-action-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 6px 16px rgba(0, 0, 145, 0.25);
}

.text-primary {
  color: var(--text-action-high-blue-france, #000091);
}

.text-success {
  color: #18753c;
}
</style>
