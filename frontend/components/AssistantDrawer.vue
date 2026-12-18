<template>
  <div v-if="isOpen" class="assistant-drawer-overlay">
    <div
      ref="drawerRef"
      class="assistant-drawer"
      role="dialog"
      aria-modal="false"
      aria-labelledby="assistant-drawer-title"
      tabindex="-1"
    >
      <AssistantHeader
        :has-messages="messages.length > 0"
        @clear="handleClearChat"
        @close="closeDrawer"
      />

      <div class="assistant-disclaimer-wrapper fr-px-3w fr-pt-2w">
        <div class="assistant-disclaimer fr-px-2w fr-py-3v fr-background-contrast--info">
          <span
            class="fr-icon-information-fill fr-icon--sm assistant-disclaimer-icon"
            aria-hidden="true"
          ></span>
          <p class="fr-text--xs fr-mb-0 assistant-disclaimer-text">
            Cet assistant IA est expérimental, en cas de doute sur une de ses réponses, n’hésitez
            pas à nous contacter via
            <router-link to="/contact" class="fr-link fr-text--xs">le mail</router-link>.
          </p>
        </div>
      </div>

      <section class="assistant-body fr-p-3w" ref="chatBodyRef" @scroll="handleScroll">
        <div v-if="!userStore.isAuthenticated" class="unauthenticated-container fr-my-auto">
          <LoginInvitation
            title="Assistant réservé aux agents publics et élus"
            description="Pour bénéficier de l'assistance juridique et préparer vos dossiers en toute sécurité, veuillez vous connecter via ProConnect."
            :redirectTo="route.fullPath"
          />
        </div>

        <template v-else>
          <AssistantWelcome
            v-if="messages.length === 0"
            :welcome-message="welcomeMessage"
            :quick-prompts="quickPrompts"
            :disabled="isBusy"
            @select-prompt="onSelectPrompt"
          />

          <AssistantMessageItem
            v-for="message in messages"
            :key="message.id"
            :message="message"
            :is-last-assistant="isLastAssistantMessage(message)"
            :is-busy="isBusy"
            :is-copied="copiedMessageId === message.id"
            :feedback="feedbackMap[message.id]"
            :dynamic-follow-ups="dynamicFollowUps"
            :is-applying-draft="isApplyingDraft"
            :applied-drafts-map="appliedDraftsMap"
            :draft-volume-overrides="draftVolumeOverrides"
            :is-on-constatation-form="isOnConstatationForm"
            @copy="copyMessageContent"
            @feedback="toggleFeedback"
            @open-volume-for-chat="openVolumeModalForChat"
            @select-followup="onSelectPrompt"
            @open-volume-for-draft="openVolumeModalForDraft"
            @apply-draft="onApplyDraft"
          />

          <div v-if="isBusy" class="loading-bubble-row" role="status" aria-live="polite">
            <div class="chat-bubble assistant-bubble loading-bubble">
              <span class="typing-indicator fr-mr-1w" aria-hidden="true">
                <span></span><span></span><span></span>
              </span>
              <span class="fr-text--xs fr-text-mention--grey">
                L'assistant rédige sa réponse...
              </span>
            </div>
          </div>

          <div
            v-if="chatErrorMessage"
            class="fr-alert fr-alert--error fr-alert--sm fr-mt-2w"
            role="alert"
          >
            <p class="fr-text--xs">{{ chatErrorMessage }}</p>
          </div>
        </template>

        <transition name="fade-slide">
          <button
            v-if="userStore.isAuthenticated && isUserScrolledUp && messages.length > 0"
            type="button"
            class="scroll-bottom-floating-btn"
            :class="{ 'streaming-pulse': status === 'streaming' }"
            title="Revenir au bas de la discussion"
            aria-label="Faire défiler vers le bas"
            @click="scrollToBottom(true, 'smooth')"
          >
            <span class="fr-icon-arrow-down-line" aria-hidden="true"></span>
            <span v-if="status === 'streaming'" class="streaming-pill-label">
              Nouveaux messages...
            </span>
          </button>
        </transition>
      </section>

      <AssistantInputForm
        v-if="userStore.isAuthenticated"
        ref="inputFormRef"
        v-model="inputMessage"
        :is-busy="isBusy"
        @submit="onSubmit"
        @stop="stopStreaming"
      />

      <VolumeGuideModal
        :opened="isVolumeModalOpen"
        :current-volume-m3="currentVolumeForModal"
        @close="closeVolumeModal"
        @select-volume="onVolumeSelected"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useChatbotDraft } from '@/composables/useChatbotDraft'
import { useChatbotSession } from '@/composables/useChatbotSession'
import { useUserStore } from '@/stores/user'
import AssistantHeader from './chatbot/AssistantHeader.vue'
import AssistantInputForm from './chatbot/AssistantInputForm.vue'
import AssistantMessageItem from './chatbot/AssistantMessageItem.vue'
import AssistantWelcome from './chatbot/AssistantWelcome.vue'
import LoginInvitation from './shared/LoginInvitation.vue'
import VolumeGuideModal from './shared/VolumeGuideModal.vue'

const props = defineProps<{
  isOpen: boolean
}>()

const emit = defineEmits<{
  (e: 'close'): void
}>()

const route = useRoute()
const userStore = useUserStore()

const drawerRef = ref<HTMLElement | null>(null)
const chatBodyRef = ref<HTMLElement | null>(null)
const inputFormRef = ref<InstanceType<typeof AssistantInputForm> | null>(null)

let previousFocusedElement: HTMLElement | null = null
let skipNextFocusRestore = false

const isUserScrolledUp = ref(false)
const SCROLL_BOTTOM_THRESHOLD = 70

const {
  messages,
  status,
  isBusy,
  chatErrorMessage,
  inputMessage,
  copiedMessageId,
  feedbackMap,
  dynamicFollowUps,
  welcomeMessage,
  quickPrompts,
  clearChat,
  stopStreaming,
  isLastAssistantMessage,
  copyMessageContent,
  toggleFeedback,
  handleSubmitMessage,
  sendQuickPrompt,
} = useChatbotSession()

const {
  isOnConstatationForm,
  isApplyingDraft,
  appliedDraftsMap,
  draftVolumeOverrides,
  isVolumeModalOpen,
  currentVolumeForModal,
  openVolumeModalForChat,
  openVolumeModalForDraft,
  closeVolumeModal,
  onVolumeSelectedFromModal,
  resetAppliedDrafts,
  applyDraftAndRedirect,
} = useChatbotDraft()

const handleScroll = () => {
  if (!chatBodyRef.value) return
  const { scrollTop, scrollHeight, clientHeight } = chatBodyRef.value
  const distanceFromBottom = scrollHeight - scrollTop - clientHeight
  isUserScrolledUp.value = distanceFromBottom > SCROLL_BOTTOM_THRESHOLD
}

const scrollToBottom = (force = false, behavior: ScrollBehavior = 'auto') => {
  nextTick(() => {
    if (!chatBodyRef.value) return
    if (isUserScrolledUp.value && !force) return

    if (behavior === 'smooth' && typeof chatBodyRef.value.scrollTo === 'function') {
      chatBodyRef.value.scrollTo({
        top: chatBodyRef.value.scrollHeight,
        behavior: 'smooth',
      })
    } else {
      chatBodyRef.value.scrollTop = chatBodyRef.value.scrollHeight
    }

    if (force) {
      isUserScrolledUp.value = false
    }
  })
}

const closeDrawer = () => {
  emit('close')
}

const handleClearChat = () => {
  clearChat(resetAppliedDrafts)
}

const onSubmit = () => {
  isUserScrolledUp.value = false
  handleSubmitMessage(() => scrollToBottom(true, 'smooth'))
}

const onSelectPrompt = (prompt: string) => {
  isUserScrolledUp.value = false
  sendQuickPrompt(prompt, () => scrollToBottom(true, 'smooth'))
}

const onVolumeSelected = (val: number, label: string) => {
  onVolumeSelectedFromModal(val, label, (messageText) => {
    onSelectPrompt(messageText)
  })
}

const onApplyDraft = (draftInput: unknown, toolCallId?: string) => {
  applyDraftAndRedirect(draftInput, toolCallId, () => {
    skipNextFocusRestore = true
    closeDrawer()
  })
}

const getFocusableElements = (): HTMLElement[] => {
  if (!drawerRef.value) return []
  const selector =
    'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
  return Array.from(drawerRef.value.querySelectorAll<HTMLElement>(selector)).filter(
    (el) => el.getAttribute('aria-hidden') !== 'true'
  )
}

const handleGlobalKeydown = (event: KeyboardEvent) => {
  if (!props.isOpen || isVolumeModalOpen.value) return

  if (event.key === 'Escape') {
    event.preventDefault()
    closeDrawer()
    return
  }

  if (event.key === 'Tab') {
    const focusables = getFocusableElements()
    if (focusables.length === 0) return

    const first = focusables[0]
    const last = focusables[focusables.length - 1]
    const active = document.activeElement as HTMLElement | null

    if (event.shiftKey) {
      if (!active || active === first || !drawerRef.value?.contains(active)) {
        event.preventDefault()
        last.focus()
      }
    } else if (!active || active === last || !drawerRef.value?.contains(active)) {
      event.preventDefault()
      first.focus()
    }
  }
}

onMounted(() => {
  document.addEventListener('keydown', handleGlobalKeydown)
})

onUnmounted(() => {
  document.removeEventListener('keydown', handleGlobalKeydown)
})

watch(
  () => [messages.value, status.value],
  () => {
    scrollToBottom(false)
  }
)

watch(
  () => props.isOpen,
  async (open, prevOpen) => {
    if (open) {
      skipNextFocusRestore = false
      if (!prevOpen && typeof document !== 'undefined') {
        previousFocusedElement = document.activeElement as HTMLElement | null
      }
      isUserScrolledUp.value = false
      if (!userStore.isAuthenticated) {
        userStore.fetchUserInfo(true).catch(() => {})
      } else {
        scrollToBottom(true)
      }
      await nextTick()
      if (userStore.isAuthenticated && inputFormRef.value) {
        inputFormRef.value.focusInput()
      } else {
        drawerRef.value?.focus()
      }
    } else if (prevOpen) {
      closeVolumeModal()
      await nextTick()
      if (
        !skipNextFocusRestore &&
        previousFocusedElement &&
        typeof previousFocusedElement.focus === 'function' &&
        document.contains(previousFocusedElement)
      ) {
        previousFocusedElement.focus()
      }
      previousFocusedElement = null
      skipNextFocusRestore = false
    }
  }
)
</script>

<style scoped>
.assistant-drawer-overlay {
  position: fixed;
  top: 0;
  left: 0;
  width: 100vw;
  height: 100vh;
  background-color: transparent;
  pointer-events: none;
  z-index: 1050;
  display: flex;
  justify-content: flex-end;
  padding: 1rem;
}

.assistant-drawer {
  pointer-events: auto;
  width: 520px;
  max-width: 100%;
  height: calc(100vh - 2rem);
  background-color: var(--background-default-grey, #ffffff);
  border-radius: 20px;
  border: 1px solid rgba(0, 0, 145, 0.08);
  box-shadow: 0 12px 40px rgba(0, 0, 145, 0.16);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  animation: slideIn 0.3s cubic-bezier(0.16, 1, 0.3, 1);
}

.assistant-disclaimer-wrapper {
  background-color: #fafbfe;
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

.assistant-body {
  position: relative;
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
  background-color: #fafbfe;
  scroll-behavior: smooth;
}

.chat-bubble {
  max-width: 86%;
  border-radius: 16px;
  padding: 0.65rem 1rem;
  word-break: break-word;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.04);
}

.assistant-bubble {
  background-color: #ffffff;
  color: var(--text-default-grey, #161616);
  border-bottom-left-radius: 4px;
  border: 1px solid rgba(0, 0, 145, 0.08);
}

.typing-indicator {
  display: inline-flex;
  gap: 4px;
}

.typing-indicator span {
  width: 6px;
  height: 6px;
  background-color: var(--text-action-high-blue-france, #000091);
  border-radius: 50%;
  animation: typingBounce 1.2s infinite ease-in-out;
}

.typing-indicator span:nth-child(2) {
  animation-delay: 0.2s;
}

.typing-indicator span:nth-child(3) {
  animation-delay: 0.4s;
}

@keyframes typingBounce {
  0%,
  80%,
  100% {
    transform: scale(0.6);
    opacity: 0.4;
  }
  40% {
    transform: scale(1);
    opacity: 1;
  }
}

.loading-bubble {
  display: flex;
  align-items: center;
  padding: 0.65rem 1rem;
}

.scroll-bottom-floating-btn {
  position: sticky;
  bottom: 0.75rem;
  align-self: center;
  z-index: 20;
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  background-color: #ffffff;
  color: var(--text-action-high-blue-france, #000091);
  border: 1px solid var(--border-default-blue-france, #cdd6ff);
  border-radius: 9999px;
  padding: 0.4rem 0.85rem;
  font-size: 0.75rem;
  font-weight: 600;
  box-shadow: 0 4px 14px rgba(0, 0, 145, 0.16);
  cursor: pointer;
  transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
}

.scroll-bottom-floating-btn:hover {
  background-color: #f0f3ff;
  border-color: var(--border-active-blue-france, #000091);
  transform: translateY(-2px);
  box-shadow: 0 6px 18px rgba(0, 0, 145, 0.22);
}

.scroll-bottom-floating-btn.streaming-pulse {
  background-color: #000091;
  color: #ffffff;
  border-color: #000091;
  box-shadow: 0 4px 16px rgba(0, 0, 145, 0.35);
  animation: pulseButton 2s infinite ease-in-out;
}

.scroll-bottom-floating-btn.streaming-pulse:hover {
  background-color: #1212ff;
  border-color: #1212ff;
}

.streaming-pill-label {
  font-size: 0.72rem;
  font-weight: 600;
}

@keyframes pulseButton {
  0% {
    box-shadow: 0 0 0 0 rgba(0, 0, 145, 0.4);
  }
  70% {
    box-shadow: 0 0 0 8px rgba(0, 0, 145, 0);
  }
  100% {
    box-shadow: 0 0 0 0 rgba(0, 0, 145, 0);
  }
}

.fade-slide-enter-active,
.fade-slide-leave-active {
  transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1);
}

.fade-slide-enter-from,
.fade-slide-leave-to {
  opacity: 0;
  transform: translateY(12px) scale(0.95);
}

@keyframes fadeIn {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes slideIn {
  from {
    transform: translateX(100%);
  }
  to {
    transform: translateX(0);
  }
}

@media (max-width: 576px) {
  .assistant-drawer-overlay {
    padding: 0;
  }
  .assistant-drawer {
    width: 100vw;
    height: 100vh;
    border-radius: 0;
  }
}
</style>
