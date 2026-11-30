<template>
  <footer class="assistant-footer fr-p-3w">
    <form @submit.prevent="emit('submit')" class="chat-form">
      <div class="input-container premium-input-wrapper">
        <label for="assistant-chat-input" class="fr-sr-only">
          Votre question ou description du dépôt pour l'assistant IA
        </label>
        <textarea
          id="assistant-chat-input"
          ref="textareaRef"
          :value="modelValue"
          class="fr-input chat-textarea premium-textarea"
          placeholder="Posez votre question ou décrivez le dépôt..."
          rows="2"
          :maxlength="maxLength"
          @input="onInput"
          @keydown="handleKeydown"
        ></textarea>

        <button
          v-if="isBusy"
          type="button"
          class="send-btn stop-btn"
          title="Arrêter la génération"
          aria-label="Arrêter la génération"
          @click="emit('stop')"
        >
          <span class="fr-icon-stop-circle-line" aria-hidden="true"></span>
        </button>
        <button
          v-else
          type="submit"
          class="send-btn premium-send-btn"
          :disabled="!modelValue.trim() || isBusy"
          title="Envoyer le message"
          aria-label="Envoyer"
        >
          <span class="fr-icon-arrow-right-line" aria-hidden="true"></span>
        </button>
      </div>

      <div class="footer-hint fr-text--xs fr-text-mention--grey fr-mt-1w">
        <span>
          Appuyez sur <strong>Entrée</strong> pour envoyer, <strong>Maj + Entrée</strong> pour aller à la ligne
        </span>
        <span
          class="char-counter"
          :class="{ 'char-counter--limit': modelValue.length >= maxLength * 0.9 }"
        >
          {{ modelValue.length }} / {{ maxLength }}
        </span>
      </div>

      <div class="legal-mention fr-text--xs fr-text-mention--grey fr-mt-1v">
        <span class="fr-icon-information-line fr-icon--xs fr-mr-1v" aria-hidden="true"></span>
        Réponses générées par IA à titre indicatif. Les échanges sont enregistrés pour le suivi et l’amélioration du service. Ne saisissez pas de données personnelles de tiers (nom, plaque d’immatriculation, adresse).
        <router-link
          to="/donnees-personnelles"
          class="fr-link fr-text--xs"
          target="_blank"
          rel="noopener noreferrer"
          title="En savoir plus - nouvelle fenêtre"
        >
          En savoir plus
        </router-link>
      </div>
    </form>
  </footer>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { MAX_USER_MESSAGE_CHARS } from '@/constants/chatbotPrompts'

const props = withDefaults(
  defineProps<{
    modelValue: string
    isBusy: boolean
    maxLength?: number
  }>(),
  {
    maxLength: MAX_USER_MESSAGE_CHARS,
  }
)

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'submit'): void
  (e: 'stop'): void
}>()

const textareaRef = ref<HTMLTextAreaElement | null>(null)

const onInput = (event: Event) => {
  const target = event.target as HTMLTextAreaElement
  emit('update:modelValue', target.value)
}

const handleKeydown = (event: KeyboardEvent) => {
  if (
    event.key === 'Enter' &&
    !event.shiftKey &&
    !event.ctrlKey &&
    !event.altKey &&
    !event.metaKey
  ) {
    // Block IME confirmation keystrokes (including Safari WebKit keyCode 229 ordering quirk)
    if (event.isComposing || event.keyCode === 229) {
      return
    }
    event.preventDefault()
    if (!props.isBusy && props.modelValue.trim()) {
      emit('submit')
    }
  }
}

defineExpose({
  focusInput: () => textareaRef.value?.focus(),
})
</script>

<style scoped>
.assistant-footer {
  border-top: 1px solid var(--border-default-grey, #e5e5e5);
  background-color: #ffffff;
}

.premium-input-wrapper {
  display: flex;
  align-items: flex-end;
  gap: 0.75rem;
  background-color: var(--background-default-grey, #ffffff);
  border: 1px solid var(--border-default-grey, #ddd);
  border-radius: 14px;
  padding: 0.6rem 0.75rem;
  box-shadow: 0 2px 8px rgba(0, 0, 145, 0.04);
  transition: all 0.2s ease;
}

.premium-input-wrapper:focus-within {
  border-color: var(--border-active-blue-france, #000091);
  box-shadow: 0 0 0 1px var(--border-active-blue-france, #000091), 0 4px 16px rgba(0, 0, 145, 0.1);
}

.premium-textarea {
  border: none !important;
  box-shadow: none !important;
  background: transparent !important;
  resize: none;
  margin-bottom: 0;
  padding: 0.25rem 0.25rem !important;
  min-height: 72px !important;
  max-height: 180px;
  font-size: 0.95rem;
  line-height: 1.45;
}

.send-btn {
  height: 46px;
  width: 46px;
  border-radius: 12px;
  border: none;
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s ease;
  flex-shrink: 0;
  margin-bottom: 4px;
}

.premium-send-btn {
  background-color: var(--background-action-high-blue-france, #000091);
}

.premium-send-btn:hover:not(:disabled) {
  background-color: #1212ff;
  transform: translateY(-1px);
  box-shadow: 0 4px 10px rgba(0, 0, 145, 0.25);
}

.premium-send-btn:disabled {
  background-color: #e5e5e5;
  color: #929292;
  cursor: not-allowed;
}

.stop-btn {
  background-color: #c9191e;
}

.stop-btn:hover {
  background-color: #a11418;
  transform: translateY(-1px);
  box-shadow: 0 4px 10px rgba(201, 25, 30, 0.25);
}

.footer-hint {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.72rem;
}

.char-counter {
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.char-counter--limit {
  color: var(--text-default-warning, #b34000);
  font-weight: 600;
}
</style>
