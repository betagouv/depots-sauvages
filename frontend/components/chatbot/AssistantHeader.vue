<template>
  <header class="assistant-header fr-p-3w">
    <div class="assistant-header-content">
      <div class="assistant-title-group">
        <div class="assistant-avatar fr-mr-2w">
          <span class="fr-icon-question-answer-line fr-icon--md text-primary" aria-hidden="true"></span>
        </div>
        <div>
          <div class="assistant-badge-pill fr-mb-1v">Assistant IA</div>
          <h2 id="assistant-drawer-title" class="fr-h6 fr-mb-0 assistant-main-title">
            Stop Dépôt Sauvage
          </h2>
          <p class="fr-text--xs fr-text-mention--grey fr-mb-0">
            Aide juridique, procédure &amp; constatation
          </p>
        </div>
      </div>
      <div class="header-actions">
        <button
          v-if="hasMessages"
          type="button"
          class="fr-btn fr-btn--tertiary-no-outline fr-btn--sm fr-icon-delete-line header-action-btn"
          title="Nouvelle conversation"
          aria-label="Nouvelle conversation"
          @click="emit('clear')"
        ></button>
        <button
          ref="closeButtonRef"
          type="button"
          class="fr-btn fr-btn--tertiary-no-outline fr-btn--sm fr-icon-close-line close-btn-round"
          title="Fermer le volet d'assistance"
          aria-label="Fermer"
          @click="emit('close')"
        ></button>
      </div>
    </div>
    <div class="assistant-disclaimer fr-px-2w fr-py-3v fr-mt-2w fr-background-contrast--info">
      <span
        class="fr-icon-information-fill fr-icon--sm assistant-disclaimer-icon"
        aria-hidden="true"
      ></span>
      <p class="fr-text--xs fr-mb-0 assistant-disclaimer-text">
        Cet assistant IA est expérimental, en cas de doute sur une de ses réponses, n’hésitez pas à
        nous contacter via
        <router-link to="/contact" class="fr-link fr-text--xs">le mail</router-link>.
      </p>
    </div>
  </header>
</template>

<script setup lang="ts">
import { ref } from 'vue'

defineProps<{
  hasMessages: boolean
}>()

const emit = defineEmits<{
  (e: 'clear'): void
  (e: 'close'): void
}>()

const closeButtonRef = ref<HTMLButtonElement | null>(null)

defineExpose({
  focusCloseButton: () => closeButtonRef.value?.focus(),
})
</script>

<style scoped>
.assistant-header {
  border-bottom: 1px solid var(--border-default-grey, #e5e5e5);
  background: linear-gradient(180deg, #ffffff 0%, #f8f9fe 100%);
}

.assistant-header-content {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.header-action-btn {
  width: 36px;
  height: 36px;
  border-radius: 50% !important;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: var(--background-alt-grey, #f6f6f6);
  color: var(--text-mention--grey, #666);
  transition: all 0.2s ease;
}

.header-action-btn:hover {
  background-color: #fee9e9;
  color: #c9191e;
}

.assistant-title-group {
  display: flex;
  align-items: center;
}

.assistant-avatar {
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: linear-gradient(135deg, #eef0fc 0%, #dfe4fd 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 2px 8px rgba(0, 0, 145, 0.1);
  border: 1px solid var(--border-default-blue-france, #d0d7ff);
}

.assistant-badge-pill {
  display: inline-block;
  font-size: 0.68rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  color: var(--text-action-high-blue-france, #000091);
  background-color: #e8edff;
  padding: 0.15rem 0.5rem;
  border-radius: 20px;
}

.assistant-main-title {
  font-weight: 700;
  color: var(--text-title-grey, #161616);
}

.close-btn-round {
  width: 36px;
  height: 36px;
  border-radius: 50% !important;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: var(--background-alt-grey, #f6f6f6);
  transition: all 0.2s ease;
}

.close-btn-round:hover {
  background-color: #e5e5e5;
  transform: rotate(90deg);
}

.text-primary {
  color: var(--text-action-high-blue-france, #000091);
}

.assistant-disclaimer {
  display: flex;
  align-items: flex-start;
  gap: 0.625rem;
  border-radius: 10px;
  border: 1px solid var(--border-default-blue-france, #d0d7ff);
}

.assistant-disclaimer-icon {
  color: var(--text-default-info, #0063cb);
  flex-shrink: 0;
  margin-top: 1px;
}

.assistant-disclaimer-text {
  line-height: 1.45;
  color: var(--text-default-grey, #161616);
}
</style>
