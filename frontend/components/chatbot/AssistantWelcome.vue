<template>
  <div class="welcome-box premium-box fr-p-3w fr-mb-2w">
    <div class="welcome-badge fr-text--xs fr-mb-1w">
      <span class="fr-icon-sparkling-2-fill fr-icon--xs fr-mr-1v" aria-hidden="true"></span>
      Conseils personnalisés
    </div>
    <p class="fr-text--sm fr-mb-2w welcome-text">
      {{ welcomeMessage }}
    </p>
    <div class="quick-prompts-container">
      <p class="fr-text--xs fr-text-mention--grey fr-mb-1w quick-prompts-label">
        Suggestions rapides :
      </p>
      <div class="quick-prompts">
        <button
          v-for="(prompt, idx) in quickPrompts"
          :key="idx"
          type="button"
          class="premium-prompt-pill"
          :disabled="disabled"
          @click="emit('select-prompt', prompt)"
        >
          <span class="fr-icon-arrow-right-s-line fr-icon--xs fr-mr-1v" aria-hidden="true"></span>
          <span>{{ prompt }}</span>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
withDefaults(
  defineProps<{
    welcomeMessage: string
    quickPrompts: string[]
    disabled?: boolean
  }>(),
  {
    disabled: false,
  }
)

const emit = defineEmits<{
  (e: 'select-prompt', prompt: string): void
}>()
</script>

<style scoped>
.welcome-box {
  border-radius: 14px;
}

.welcome-badge {
  display: inline-flex;
  align-items: center;
  color: var(--text-action-high-blue-france, #000091);
  font-weight: 600;
}

.welcome-text {
  line-height: 1.5;
  color: var(--text-default-grey, #2b2b2b);
}

.quick-prompts-label {
  font-weight: 600;
}

.quick-prompts {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
}

.premium-prompt-pill {
  background-color: #ffffff;
  border: 1px solid var(--border-default-blue-france, #cdd6ff);
  border-radius: 10px;
  padding: 0.55rem 0.75rem;
  font-size: 0.8rem;
  text-align: left;
  color: var(--text-action-high-blue-france, #000091);
  font-weight: 500;
  display: flex;
  align-items: center;
  box-shadow: 0 2px 6px rgba(0, 0, 145, 0.04);
  transition: all 0.2s ease;
  cursor: pointer;
}

.premium-prompt-pill:hover:not(:disabled) {
  background-color: #f0f3ff;
  border-color: var(--border-active-blue-france, #000091);
  transform: translateX(3px);
  box-shadow: 0 4px 10px rgba(0, 0, 145, 0.08);
}

.premium-prompt-pill:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
</style>
