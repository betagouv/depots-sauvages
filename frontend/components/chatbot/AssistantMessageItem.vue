<template>
  <div
    class="chat-bubble-row"
    :class="{ 'user-row': message.role === 'user', 'assistant-row': message.role === 'assistant' }"
  >
    <div
      class="chat-bubble"
      :class="{
        'user-bubble': message.role === 'user',
        'assistant-bubble': message.role === 'assistant',
      }"
    >
      <div class="bubble-sender fr-text--xs fr-mb-1v">
        {{ message.role === 'user' ? 'Vous' : 'Stop Dépôt Sauvage' }}
      </div>

      <div v-if="message.role === 'user' && messageText" class="user-message-content fr-text--sm">
        {{ messageText }}
      </div>
      <div
        v-else-if="messageText"
        class="message-rendered-markdown fr-text--sm"
        @click="onMarkdownClick"
        v-html="renderedMarkdown"
      ></div>

      <div
        v-if="message.role === 'assistant' && messageText"
        class="message-actions-bar fr-mt-1w"
      >
        <button
          type="button"
          class="action-icon-btn"
          :class="{ copied: isCopied }"
          :title="isCopied ? 'Copié !' : 'Copier la réponse'"
          :aria-label="isCopied ? 'Copié' : 'Copier la réponse'"
          @click="emit('copy', message)"
        >
          <span
            :class="isCopied ? 'fr-icon-check-line text-success' : 'fr-icon-clipboard-line'"
            aria-hidden="true"
          ></span>
          <span v-if="isCopied" class="action-btn-label" aria-hidden="true">Copié</span>
        </button>
        <span class="fr-sr-only" role="status" aria-live="polite">
          {{ isCopied ? 'Réponse copiée dans le presse-papiers' : '' }}
        </span>

        <button
          type="button"
          class="action-icon-btn"
          :class="{ 'active-thumb': feedback === 'up' }"
          :disabled="isLastAssistant && isBusy"
          title="Réponse utile"
          aria-label="Réponse utile"
          :aria-pressed="feedback === 'up'"
          @click="emit('feedback', message.id, 'up')"
        >
          <span class="fr-icon-thumb-up-line" aria-hidden="true"></span>
        </button>

        <button
          type="button"
          class="action-icon-btn"
          :class="{ 'active-thumb': feedback === 'down' }"
          :disabled="isLastAssistant && isBusy"
          title="Réponse à améliorer"
          aria-label="Réponse à améliorer"
          :aria-pressed="feedback === 'down'"
          @click="emit('feedback', message.id, 'down')"
        >
          <span class="fr-icon-thumb-down-line" aria-hidden="true"></span>
        </button>
      </div>

      <div v-if="showVolumePrompt" class="volume-context-action fr-mt-2w">
        <button
          type="button"
          class="fr-btn fr-btn--secondary fr-btn--sm fr-btn--icon-left fr-icon-ruler-line"
          @click="emit('open-volume-for-chat')"
        >
          Estimer le volume (repères visuels)
        </button>
      </div>

      <div v-if="showFollowUps" class="follow-up-chips-container fr-mt-2w">
        <div class="follow-up-label fr-text--xs fr-mb-1v">
          <span class="fr-icon-lightbulb-line fr-icon--xs fr-mr-1v" aria-hidden="true"></span>
          Suggestions de questions :
        </div>
        <div class="follow-up-chips">
          <button
            v-for="(chip, chipIdx) in dynamicFollowUps"
            :key="chipIdx"
            type="button"
            class="follow-up-chip-btn"
            :disabled="isBusy"
            @click="emit('select-followup', chip)"
          >
            <span class="fr-icon-arrow-right-s-line fr-icon--xs fr-mr-1v" aria-hidden="true"></span>
            <span>{{ chip }}</span>
          </button>
        </div>
      </div>

      <template v-if="toolCalls.length > 0">
        <div
          v-for="toolCall in toolCalls"
          :key="toolCall.toolCallId || toolCall.id"
          class="tool-call-container fr-mt-2w"
        >
          <AssistantDraftCard
            v-if="toolCall.toolName === 'propose_constatation_draft'"
            :draft-input="getEffectiveDraftInput(toolCall)"
            :is-applying-draft="isApplyingDraft"
            :is-applied="Boolean(appliedDraftsMap[toolCall.toolCallId || toolCall.id])"
            :is-on-constatation-form="isOnConstatationForm"
            @open-volume-modal="
              emit(
                'open-volume-for-draft',
                getEffectiveDraftInput(toolCall),
                toolCall.toolCallId || toolCall.id
              )
            "
            @apply-draft="
              emit(
                'apply-draft',
                getEffectiveDraftInput(toolCall),
                toolCall.toolCallId || toolCall.id
              )
            "
          />
        </div>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { getMessageText, getToolCalls, isMessageAskingVolume } from '@/composables/useChatbotSession'
import { handleMarkdownLinkClick, renderSafeMarkdown } from '@/utils/markdown'
import AssistantDraftCard from './AssistantDraftCard.vue'

const props = defineProps<{
  message: any
  isLastAssistant: boolean
  isBusy: boolean
  isCopied: boolean
  feedback?: 'up' | 'down'
  dynamicFollowUps: string[]
  isApplyingDraft: boolean
  appliedDraftsMap: Record<string, boolean>
  draftVolumeOverrides?: Record<string, number>
  isOnConstatationForm: boolean
}>()

const emit = defineEmits<{
  (e: 'copy', message: any): void
  (e: 'feedback', messageId: string, type: 'up' | 'down'): void
  (e: 'open-volume-for-chat'): void
  (e: 'select-followup', chip: string): void
  (e: 'open-volume-for-draft', draftInput: any, toolCallId?: string): void
  (e: 'apply-draft', draftInput: any, toolCallId?: string): void
}>()

const router = useRouter()

const messageText = computed(() => getMessageText(props.message))
const toolCalls = computed(() => getToolCalls(props.message))

const getEffectiveDraftInput = (toolCall: any) => {
  const id = toolCall.toolCallId || toolCall.id
  const override = id ? props.draftVolumeOverrides?.[id] : undefined
  if (typeof override === 'number' && toolCall.input && typeof toolCall.input === 'object') {
    return { ...toolCall.input, volumeM3: override }
  }
  return toolCall.input
}

// Memoized per message so streaming updates only re-parse the active message.
const renderedMarkdown = computed(() =>
  props.message.role === 'assistant' && messageText.value
    ? renderSafeMarkdown(messageText.value)
    : ''
)

const showVolumePrompt = computed(
  () =>
    props.message.role === 'assistant' &&
    props.isLastAssistant &&
    !props.isBusy &&
    isMessageAskingVolume(props.message)
)

const showFollowUps = computed(
  () =>
    props.message.role === 'assistant' &&
    props.isLastAssistant &&
    !props.isBusy &&
    props.dynamicFollowUps.length > 0
)

const onMarkdownClick = (event: MouseEvent) => {
  handleMarkdownLinkClick(event, router)
}
</script>

<style scoped>
.chat-bubble-row {
  display: flex;
  width: 100%;
}

.chat-bubble-row.user-row {
  justify-content: flex-end;
}

.chat-bubble-row.assistant-row {
  justify-content: flex-start;
}

.chat-bubble {
  max-width: 86%;
  border-radius: 16px;
  padding: 0.65rem 1rem;
  word-break: break-word;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.04);
}

.user-bubble {
  background: linear-gradient(135deg, #000091 0%, #1e1eaf 100%);
  color: #ffffff;
  border-bottom-right-radius: 4px;
  min-width: 90px;
}

.user-bubble .bubble-sender {
  color: rgba(255, 255, 255, 0.75);
  font-weight: 600;
  font-size: 0.7rem;
  margin-bottom: 0.2rem;
}

.user-bubble .user-message-content {
  line-height: 1.35;
  word-break: break-word;
  white-space: pre-wrap;
}

.assistant-bubble {
  background-color: #ffffff;
  color: var(--text-default-grey, #161616);
  border-bottom-left-radius: 4px;
  border: 1px solid rgba(0, 0, 145, 0.08);
}

.assistant-bubble .bubble-sender {
  color: var(--text-action-high-blue-france, #000091);
  font-weight: 600;
  font-size: 0.7rem;
  margin-bottom: 0.25rem;
}

.message-rendered-markdown {
  line-height: 1.45;
}

.message-rendered-markdown :deep(p) {
  margin-bottom: 0.45rem;
}

.message-rendered-markdown :deep(p:last-child) {
  margin-bottom: 0;
}

.message-rendered-markdown :deep(ul),
.message-rendered-markdown :deep(ol) {
  padding-left: 1.25rem;
  margin-bottom: 0.45rem;
  margin-top: 0.2rem;
}

.message-rendered-markdown :deep(li) {
  margin-bottom: 0.25rem;
}

.message-actions-bar {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  padding-top: 0.35rem;
  border-top: 1px solid rgba(0, 0, 145, 0.06);
}

.action-icon-btn {
  background: transparent;
  border: 1px solid transparent;
  border-radius: 6px;
  padding: 0.2rem 0.4rem;
  font-size: 0.75rem;
  color: var(--text-mention--grey, #666);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  transition: all 0.15s ease;
}

.action-icon-btn:hover {
  background-color: var(--background-alt-grey, #f0f2f8);
  color: var(--text-action-high-blue-france, #000091);
}

.action-icon-btn.copied {
  color: #18753c;
  background-color: #eafbe7;
}

.action-icon-btn.active-thumb {
  color: var(--text-action-high-blue-france, #000091);
  background-color: #e8edff;
  font-weight: 600;
}

.action-btn-label {
  font-size: 0.7rem;
  font-weight: 600;
}

.text-success {
  color: #18753c;
}

.follow-up-chips-container {
  padding-top: 0.5rem;
}

.follow-up-label {
  font-weight: 600;
  color: var(--text-action-high-blue-france, #000091);
  display: flex;
  align-items: center;
}

.follow-up-chips {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.follow-up-chip-btn {
  background: linear-gradient(135deg, #f8f9fe 0%, #f0f3ff 100%);
  border: 1px solid var(--border-default-blue-france, #dbe2ff);
  border-radius: 8px;
  padding: 0.4rem 0.65rem;
  font-size: 0.78rem;
  text-align: left;
  color: var(--text-action-high-blue-france, #000091);
  font-weight: 500;
  display: flex;
  align-items: center;
  cursor: pointer;
  transition: all 0.2s ease;
}

.follow-up-chip-btn:hover:not(:disabled) {
  background: #e4eaff;
  border-color: var(--border-active-blue-france, #000091);
  transform: translateX(3px);
}

.follow-up-chip-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
</style>
