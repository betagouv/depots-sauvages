<template>
  <div v-if="isOpen" class="assistant-drawer-overlay" @click.self="closeDrawer">
    <aside
      class="assistant-drawer"
      role="dialog"
      aria-modal="true"
      aria-labelledby="assistant-drawer-title"
    >
      <!-- Header du Drawer -->
      <header class="assistant-header fr-p-3w">
        <div class="assistant-header-content">
          <div class="assistant-title-group">
            <div class="assistant-avatar fr-mr-2w">
              <span class="fr-icon-question-answer-line fr-icon--md text-primary" aria-hidden="true"></span>
            </div>
            <div>
              <div class="assistant-badge-pill fr-mb-1v">Assistant IA</div>
              <h2 id="assistant-drawer-title" class="fr-h6 fr-mb-0 assistant-main-title">
                Stop Dépot Sauvage
              </h2>
              <p class="fr-text--xs fr-text-mention--grey fr-mb-0">
                Aide juridique, procédure &amp; constatation
              </p>
            </div>
          </div>
          <div class="header-actions">
            <button
              v-if="messages.length > 0"
              class="fr-btn fr-btn--tertiary-no-outline fr-btn--sm fr-icon-delete-line header-action-btn"
              title="Nouvelle conversation"
              aria-label="Nouvelle conversation"
              @click="clearChat"
            ></button>
            <button
              class="fr-btn fr-btn--tertiary-no-outline fr-btn--sm fr-icon-close-line close-btn-round"
              title="Fermer le volet d'assistance"
              aria-label="Fermer"
              @click="closeDrawer"
            ></button>
          </div>
        </div>
      </header>

      <!-- Zone des messages ou invitation connexion -->
      <section class="assistant-body fr-p-3w" ref="chatBodyRef" @scroll="handleScroll">
        <!-- État non connecté : invitation ProConnect -->
        <div v-if="!userStore.isAuthenticated" class="unauthenticated-container fr-my-auto">
          <LoginInvitation
            title="Assistant réservé aux agents publics et élus"
            description="Pour bénéficier de l'assistance juridique et préparer vos dossiers en toute sécurité, veuillez vous connecter via ProConnect."
            :redirectTo="route.fullPath"
          />
        </div>

        <!-- État connecté -->
        <template v-else>
          <!-- Message de bienvenue initial si aucun message -->
          <div v-if="messages.length === 0" class="welcome-box premium-box fr-p-3w fr-mb-2w">
            <div class="welcome-badge fr-text--xs fr-mb-1w">
              <span class="fr-icon-sparkling-fill fr-icon--xs fr-mr-1v"></span>
              Conseils personnalisés
            </div>
            <p class="fr-text--sm fr-mb-2w welcome-text">
              {{ welcomeMessage }}
            </p>
            <div class="quick-prompts-container">
              <p class="fr-text--xs fr-text-mention--grey fr-mb-1w quick-prompts-label">Suggestions rapides :</p>
              <div class="quick-prompts">
                <button
                  v-for="(prompt, idx) in quickPrompts"
                  :key="idx"
                  class="premium-prompt-pill"
                  @click="sendQuickPrompt(prompt)"
                >
                  <span class="fr-icon-arrow-right-s-line fr-icon--xs fr-mr-1v" aria-hidden="true"></span>
                  <span>{{ prompt }}</span>
                </button>
              </div>
            </div>
          </div>

          <!-- Liste des messages -->
          <div
            v-for="message in messages"
            :key="message.id"
            class="chat-bubble-row"
            :class="{ 'user-row': message.role === 'user', 'assistant-row': message.role === 'assistant' }"
          >
            <div class="chat-bubble" :class="{ 'user-bubble': message.role === 'user', 'assistant-bubble': message.role === 'assistant' }">
              <div class="bubble-sender fr-text--xs fr-mb-1v">
                {{ message.role === 'user' ? 'Vous' : 'Stop Dépot Sauvage' }}
              </div>

              <!-- Contenu texte pour utilisateur (texte direct) ou assistant (Markdown assaini) -->
              <div
                v-if="message.role === 'user' && getMessageText(message)"
                class="user-message-content fr-text--sm"
              >
                {{ getMessageText(message) }}
              </div>
              <div
                v-else-if="getMessageText(message)"
                class="message-rendered-markdown fr-text--sm"
                @click="handleMarkdownClick"
                v-html="renderMarkdown(getMessageText(message))"
              ></div>

              <!-- Actions sur le message assistant : Copier & Feedback (👍 / 👎) -->
              <div v-if="message.role === 'assistant' && getMessageText(message)" class="message-actions-bar fr-mt-1w">
                <button
                  class="action-icon-btn"
                  :class="{ 'copied': copiedMessageId === message.id }"
                  :title="copiedMessageId === message.id ? 'Copié !' : 'Copier la réponse'"
                  :aria-label="copiedMessageId === message.id ? 'Copié' : 'Copier la réponse'"
                  @click="copyMessageContent(message)"
                >
                  <span :class="copiedMessageId === message.id ? 'fr-icon-check-line text-success' : 'fr-icon-clipboard-line'" aria-hidden="true"></span>
                  <span v-if="copiedMessageId === message.id" class="action-btn-label">Copié</span>
                </button>

                <button
                  class="action-icon-btn"
                  :class="{ 'active-thumb': feedbackMap[message.id] === 'up' }"
                  title="Réponse utile"
                  aria-label="Réponse utile"
                  @click="toggleFeedback(message.id, 'up')"
                >
                  <span class="fr-icon-thumb-up-line" aria-hidden="true"></span>
                </button>

                <button
                  class="action-icon-btn"
                  :class="{ 'active-thumb': feedbackMap[message.id] === 'down' }"
                  title="Réponse à améliorer"
                  aria-label="Réponse à améliorer"
                  @click="toggleFeedback(message.id, 'down')"
                >
                  <span class="fr-icon-thumb-down-line" aria-hidden="true"></span>
                </button>
              </div>

              <!-- Action contextuelle : aide au volume quand l'assistant sollicite une estimation -->
              <div
                v-if="message.role === 'assistant' && isLastAssistantMessage(message) && status !== 'streaming' && isAskingVolume(message)"
                class="volume-context-action fr-mt-2w"
              >
                <button
                  type="button"
                  class="fr-btn fr-btn--secondary fr-btn--sm fr-btn--icon-left fr-icon-ruler-line"
                  @click="openVolumeModalForChat"
                >
                  Estimer le volume (repères visuels)
                </button>
              </div>

              <!-- Suggestions dynamiques de rebond (Follow-up chips) pour le dernier message assistant -->
              <div
                v-if="message.role === 'assistant' && isLastAssistantMessage(message) && status !== 'streaming' && dynamicFollowUps.length > 0"
                class="follow-up-chips-container fr-mt-2w"
              >
                <div class="follow-up-label fr-text--xs fr-mb-1v">
                  <span class="fr-icon-lightbulb-line fr-icon--xs fr-mr-1v"></span>
                  Suggestions de questions :
                </div>
                <div class="follow-up-chips">
                  <button
                    v-for="(chip, chipIdx) in dynamicFollowUps"
                    :key="chipIdx"
                    class="follow-up-chip-btn"
                    @click="sendQuickPrompt(chip)"
                  >
                    <span class="fr-icon-arrow-right-s-line fr-icon--xs fr-mr-1v" aria-hidden="true"></span>
                    <span>{{ chip }}</span>
                  </button>
                </div>
              </div>

              <!-- Tool Calls : Generative UI (ex: Brouillon de constatation) -->
              <template v-if="getToolCalls(message).length > 0">
                <div
                  v-for="toolCall in getToolCalls(message)"
                  :key="toolCall.toolCallId || toolCall.id"
                  class="tool-call-container fr-mt-2w"
                >
                  <!-- Carte spécifique à propose_constatation_draft -->
                  <div v-if="toolCall.toolName === 'propose_constatation_draft'" class="draft-card premium-draft-card fr-p-3w">
                    <div class="draft-card-header fr-mb-2w">
                      <div class="draft-card-icon-wrap fr-mr-1w">
                        <span class="fr-icon-file-text-line fr-icon--sm text-primary"></span>
                      </div>
                      <div>
                        <strong class="fr-text--sm d-block draft-card-title">Brouillon de constatation préparé</strong>
                        <span class="fr-text--xs fr-text-mention--grey">Prêt à être finalisé sur le site</span>
                      </div>
                    </div>
                    <ul class="draft-recap-list fr-text--xs fr-mb-2w">
                      <li v-if="toolCall.input?.commune">
                        <span class="recap-label">Commune :</span> <span class="recap-value">{{ toolCall.input.commune }}</span>
                      </li>
                      <li v-if="toolCall.input?.typesDepot?.length">
                        <span class="recap-label">Déchets :</span> <span class="recap-value">{{ toolCall.input.typesDepot.join(', ') }}</span>
                      </li>
                      <li v-if="typeof toolCall.input?.volumeM3 === 'number' || toolCall.input?.volumeDepot">
                        <span class="recap-label">Volume estimé :</span> <span class="recap-value">{{ typeof toolCall.input?.volumeM3 === 'number' ? `${toolCall.input.volumeM3} m³` : toolCall.input.volumeDepot }}</span>
                      </li>
                      <li v-if="toolCall.input?.localisationDepot">
                        <span class="recap-label">Lieu :</span> <span class="recap-value">{{ toolCall.input.localisationDepot }}</span>
                      </li>
                    </ul>

                    <!-- Bouton modale pour ajuster / choisir le volume du brouillon -->
                    <div class="fr-my-2w">
                      <button
                        type="button"
                        class="fr-btn fr-btn--secondary fr-btn--sm fr-btn--icon-left fr-icon-ruler-line w-100 justify-center"
                        @click="openVolumeModalForDraft(toolCall.input)"
                      >
                        {{ typeof toolCall.input?.volumeM3 === 'number' ? `Ajuster le volume (${toolCall.input.volumeM3} m³)` : "Aide au volume (repères visuels)" }}
                      </button>
                    </div>

                    <button
                      type="button"
                      class="fr-btn fr-btn--sm fr-btn--icon-left fr-icon-checkbox-circle-line w-100 justify-center premium-draft-action-btn fr-mt-1w"
                      :disabled="isApplyingDraft"
                      @click="applyDraftAndRedirect(toolCall.input, toolCall.toolCallId || toolCall.id)"
                    >
                      <span v-if="isApplyingDraft">Application en cours...</span>
                      <span v-else-if="appliedDraftsMap[toolCall.toolCallId || toolCall.id]">
                        {{ isOnConstatationForm ? 'Formulaire mis à jour ✓' : 'Brouillon créé ✓' }}
                      </span>
                      <span v-else>
                        {{ isOnConstatationForm ? 'Mettre à jour le formulaire' : 'Créer mon brouillon de constatation' }}
                      </span>
                    </button>
                    <p
                      v-if="appliedDraftsMap[toolCall.toolCallId || toolCall.id]"
                      class="fr-text--xs text-success fr-mt-1v fr-mb-0 text-center"
                    >
                      Données fusionnées dans votre formulaire sans écraser vos saisies.
                    </p>
                  </div>
                </div>
              </template>
            </div>
          </div>

          <!-- Indicateur de streaming / chargement -->
          <div v-if="status === 'streaming' || status === 'submitted'" class="loading-bubble-row">
            <div class="chat-bubble assistant-bubble loading-bubble">
              <span class="typing-indicator fr-mr-1w">
                <span></span><span></span><span></span>
              </span>
              <span class="fr-text--xs fr-text-mention--grey">L'assistant rédige sa réponse...</span>
            </div>
          </div>

          <!-- Erreur éventuelle -->
          <div v-if="error" class="fr-alert fr-alert--error fr-alert--sm fr-mt-2w">
            <p class="fr-text--xs">Une erreur est survenue lors de l'échange. Veuillez réessayer.</p>
          </div>
        </template>

        <!-- Bouton flottant de reprise du scroll vers le bas -->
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

      <!-- Footer : Formulaire de saisie Premium (uniquement si connecté) -->
      <footer v-if="userStore.isAuthenticated" class="assistant-footer fr-p-3w">
        <form @submit.prevent="handleSubmitMessage" class="chat-form">
          <div class="input-container premium-input-wrapper">
            <textarea
              v-model="inputMessage"
              class="fr-input chat-textarea premium-textarea"
              placeholder="Posez votre question ou décrivez le dépôt..."
              rows="2"
              @keydown="handleKeydown"
            ></textarea>
            <button
              type="submit"
              class="send-btn premium-send-btn"
              :disabled="!inputMessage.trim() || status === 'streaming'"
              title="Envoyer le message"
              aria-label="Envoyer"
            >
              <span class="fr-icon-arrow-right-line" aria-hidden="true"></span>
            </button>
          </div>
          <div class="footer-hint fr-text--xs fr-text-mention--grey fr-mt-1w">
            <span>Appuyez sur <strong>Entrée</strong> pour envoyer, <strong>Maj + Entrée</strong> pour aller à la ligne</span>
          </div>
          <div class="legal-mention fr-text--xs fr-text-mention--grey fr-mt-1v">
            <span class="fr-icon-information-line fr-icon--xs fr-mr-1v" aria-hidden="true"></span>
            Réponses générées par IA à titre indicatif. Les échanges sont enregistrés pour le suivi et l’amélioration du service. Ne saisissez pas de données personnelles de tiers (nom, plaque d’immatriculation, adresse).
            <router-link to="/donnees-personnelles" class="fr-link fr-text--xs" target="_blank">En savoir plus</router-link>
          </div>
        </form>
      </footer>

      <!-- Modale mutualisée des repères de volume -->
      <VolumeGuideModal
        :opened="isVolumeModalOpen"
        :current-volume-m3="currentVolumeForModal"
        @close="isVolumeModalOpen = false"
        @select-volume="onVolumeSelectedFromModal"
      />
    </aside>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick, watch, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useChat } from '@ai-sdk/vue'
import { DefaultChatTransport } from 'ai'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import { API_URL, getCSRFToken, sendChatbotFeedback } from '../services/api'
import { useConstatationStore } from '../stores/constatation'
import { useUserStore } from '../stores/user'
import LoginInvitation from './shared/LoginInvitation.vue'
import VolumeGuideModal from './shared/VolumeGuideModal.vue'

const props = defineProps<{
  isOpen: boolean
}>()

const emit = defineEmits<{
  (e: 'close'): void
}>()

const router = useRouter()
const route = useRoute()
const constatationStore = useConstatationStore()
const userStore = useUserStore()

const inputMessage = ref('')
const chatBodyRef = ref<HTMLElement | null>(null)
const copiedMessageId = ref<string | null>(null)
const feedbackMap = ref<Record<string, 'up' | 'down'>>({})

// Smart scroll handling (User intent & auto-scroll)
const isUserScrolledUp = ref(false)
const SCROLL_BOTTOM_THRESHOLD = 70 // tolerance in pixels from container bottom

const handleScroll = () => {
  if (!chatBodyRef.value) return
  const { scrollTop, scrollHeight, clientHeight } = chatBodyRef.value
  const distanceFromBottom = scrollHeight - scrollTop - clientHeight
  isUserScrolledUp.value = distanceFromBottom > SCROLL_BOTTOM_THRESHOLD
}

// LocalStorage storage keys
const CHAT_STORAGE_KEY = 'protectenvi_chatbot_history_v1'
const CHAT_CONV_ID_KEY = 'protectenvi_chatbot_conversation_id_v1'

const conversationId = ref<string>(localStorage.getItem(CHAT_CONV_ID_KEY) || '')
if (!conversationId.value) {
  conversationId.value = (typeof crypto !== 'undefined' && crypto.randomUUID) ? crypto.randomUUID() : `conv_${Date.now()}`
  try {
    localStorage.setItem(CHAT_CONV_ID_KEY, conversationId.value)
  } catch (e) {}
}

const loadStoredMessages = () => {
  try {
    const raw = localStorage.getItem(CHAT_STORAGE_KEY)
    if (raw) {
      const parsed = JSON.parse(raw)
      if (Array.isArray(parsed) && parsed.length > 0) {
        return parsed
      }
    }
  } catch (e) {
    console.warn('Could not restore chat history:', e)
  }
  return undefined
}

// Check if user is currently on the constatation form page
const isOnConstatationForm = computed(() => {
  const p = route.path
  return p === '/constatation' || p.startsWith('/constatation/')
})

// Store applied tool calls to display a visual success indicator
const appliedDraftsMap = ref<Record<string, boolean>>({})

// Safe constatation store data (Zero-PII) to contextualize the assistant
const getSafeStoreContext = () => {
  const data = constatationStore.formData
  if (!data) return null
  const ctx: Record<string, any> = {}
  if (data.commune) ctx.commune = data.commune
  if (data.localisationDepot) ctx.localisationDepot = data.localisationDepot
  if (typeof data.volumeM3 === 'number') ctx.volumeM3 = data.volumeM3
  else if (data.volumeDepot) ctx.volumeDepot = data.volumeDepot
  if (Array.isArray(data.typesDepot) && data.typesDepot.length > 0) ctx.typesDepot = data.typesDepot
  if (Array.isArray(data.natureTerrain) && data.natureTerrain.length > 0) ctx.natureTerrain = data.natureTerrain
  if (typeof data.auteurIdentifie === 'boolean') ctx.auteurIdentifie = data.auteurIdentifie
  if (data.precisionsDepot) ctx.precisionsDepot = data.precisionsDepot
  return Object.keys(ctx).length > 0 ? ctx : null
}

// Transport configured for Django chatbot API with CSRF token and navigation context
const transport = new DefaultChatTransport({
  api: `${API_URL}/chatbot/chat/`,
  credentials: 'include',
  headers: () => {
    const csrfToken = getCSRFToken()
    return csrfToken ? { 'X-CSRFToken': csrfToken } : {}
  },
  body: () => ({
    conversationId: conversationId.value,
    context: {
      conversationId: conversationId.value,
      currentPath: route.fullPath,
      formContext: getSafeStoreContext(),
    },
  }),
})

// useChat composable
const { messages, status, error, sendMessage } = useChat({
  transport,
  messages: loadStoredMessages(),
})

// Intercept internal links rendered inside Markdown to use SPA navigation (Vue Router)
const handleMarkdownClick = (event: MouseEvent) => {
  const target = event.target as HTMLElement | null
  const link = target?.closest('a')
  if (!link) return

  const href = link.getAttribute('href')
  if (!href || href.startsWith('http://') || href.startsWith('https://') || href.startsWith('mailto:') || href.startsWith('#')) {
    return
  }

  if (href.startsWith('/')) {
    event.preventDefault()
    router.push(href)
  }
}

// Automatic persistence in localStorage
watch(
  messages,
  (newMessages) => {
    try {
      if (newMessages && newMessages.length > 0) {
        localStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(newMessages))
      } else {
        localStorage.removeItem(CHAT_STORAGE_KEY)
      }
    } catch (e) {
      // quota or private mode
    }
  },
  { deep: true }
)

const clearChat = () => {
  messages.value = []
  feedbackMap.value = {}
  conversationId.value = (typeof crypto !== 'undefined' && crypto.randomUUID) ? crypto.randomUUID() : `conv_${Date.now()}`
  try {
    localStorage.removeItem(CHAT_STORAGE_KEY)
    localStorage.setItem(CHAT_CONV_ID_KEY, conversationId.value)
  } catch (e) {}
}

const isLastAssistantMessage = (message: any) => {
  for (let i = messages.value.length - 1; i >= 0; i--) {
    if (messages.value[i].role === 'assistant') {
      return messages.value[i].id === message.id
    }
  }
  return false
}

const copyMessageContent = async (message: any) => {
  const text = getMessageText(message)
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
    copiedMessageId.value = message.id
    setTimeout(() => {
      if (copiedMessageId.value === message.id) {
        copiedMessageId.value = null
      }
    }, 2000)
  } catch (e) {
    console.warn('Clipboard write failed:', e)
  }
}

const toggleFeedback = async (messageId: string, type: 'up' | 'down') => {
  const nextVal = feedbackMap.value[messageId] === type ? '' : type
  if (!nextVal) {
    delete feedbackMap.value[messageId]
  } else {
    feedbackMap.value[messageId] = nextVal
  }

  try {
    await sendChatbotFeedback({
      conversationId: conversationId.value,
      messageId,
      feedback: nextVal as any,
    })
  } catch (e) {
    console.warn('Could not record feedback to server:', e)
  }
}

// Dynamic contextual follow-ups based on the last exchange (user + assistant),
// excluding topics already asked in the conversation.
const dynamicFollowUps = computed<string[]>(() => {
  if (messages.value.length === 0) return []
  const lastAssistant = [...messages.value].reverse().find((m) => m.role === 'assistant')
  if (!lastAssistant) return []

  // Avoid cluttering with follow-up suggestions if a draft action tool is already available
  if (getToolCalls(lastAssistant).length > 0) return []

  const lastUser = [...messages.value].reverse().find((m) => m.role === 'user')
  const userText = lastUser ? getMessageText(lastUser).toLowerCase() : ''
  const assistantText = getMessageText(lastAssistant).toLowerCase()
  const combined = `${userText} ${assistantText}`

  // Collect normalized past user messages to avoid suggesting already-asked questions
  const askedQuestions = new Set(
    messages.value
      .filter((m) => m.role === 'user')
      .map((m) => getMessageText(m).trim().toLowerCase())
  )

  const pickFresh = (candidates: string[]) =>
    candidates.filter((q) => !askedQuestions.has(q.trim().toLowerCase())).slice(0, 2)

  // Priority topic detection: specific contexts first, generic identification last
  if (
    combined.includes('véhicule') ||
    combined.includes('vhu') ||
    combined.includes('épave') ||
    combined.includes('carcasse') ||
    combined.includes('plaque') ||
    combined.includes('immatriculation') ||
    combined.includes('caméra') ||
    combined.includes('piège')
  ) {
    return pickFresh([
      'Comment obtenir l’identité du titulaire d’une plaque d’immatriculation ?',
      'Des photos prises avec mon téléphone suffisent-elles ?',
      'Comment appliquer le coefficient ×2 pour déchet dangereux ?',
    ])
  }
  if (combined.includes('artisan') || combined.includes('commanditaire') || combined.includes('mégot')) {
    return pickFresh([
      'Des photos prises avec mon téléphone suffisent-elles ?',
      'Quelles preuves joindre au rapport de constatation ?',
      'Comment se déroule le délai contradictoire de 10 jours ?',
    ])
  }
  if (combined.includes('propriété privée') || combined.includes('terrain privé')) {
    return pickFresh([
      'Le maire peut-il agir sur un terrain privé ?',
      'Faut-il mettre en demeure le propriétaire du terrain ?',
    ])
  }
  if (combined.includes('amende') || combined.includes('astreinte') || combined.includes('15 000')) {
    return pickFresh([
      'Comment notifier l’amende au contrevenant ?',
      'Quelle est la formule de calcul de l’amende ?',
    ])
  }
  if (combined.includes('mise en demeure') || combined.includes('contradictoire') || combined.includes('délai')) {
    return pickFresh([
      'Que faire si le contrevenant ne répond pas après 10 jours ?',
      'Mon courrier est revenu en pli non réclamé : que faire ?',
    ])
  }
  if (
    combined.includes('habilit') ||
    combined.includes('délibération') ||
    combined.includes('préparer') ||
    combined.includes('commissionnement')
  ) {
    return pickFresh([
      'Qui signe le rapport et la lettre d’information ?',
      'Y a-t-il une différence entre zone Police nationale et Gendarmerie ?',
      'Comment identifier l’auteur d’un dépôt sauvage ?',
    ])
  }
  if (
    combined.includes('témoignage') ||
    combined.includes('identifier') ||
    combined.includes('fouille') ||
    combined.includes('indice')
  ) {
    return pickFresh([
      'Des photos prises avec mon téléphone suffisent-elles ?',
      'Quelles preuves joindre au rapport de constatation ?',
      'Mon cas est-il éligible à la procédure administrative ?',
    ])
  }

  return pickFresh([
    'Comment identifier l’auteur d’un dépôt sauvage ?',
    'Qui est habilité à constater et signer le rapport ?',
  ])
})

// Adaptive welcome message based on user profile and current page
const proceduresCount = computed(() => userStore.userInfo?.procedures_count ?? 0)

const welcomeMessage = computed(() => {
  const path = route.path
  if (path.includes('suivi-procedure')) {
    return "Bonjour ! J'ai chargé le contexte de votre dossier en cours. Que souhaitez-vous vérifier (délais contradictoires, modèle de courrier, amende) ?"
  }
  if (path.includes('constatation')) {
    return "Bonjour ! Je reste ouvert à vos côtés pendant votre constatation pour lever vos doutes ponctuels (photos, preuves, volume, terrain public/privé)."
  }
  if (path.includes('se-preparer') || proceduresCount.value === 0) {
    return "Bonjour ! Je vous aide à préparer votre commune avant un premier cas, à vérifier si une situation est éligible ou à identifier un auteur."
  }
  return "Bonjour ! Je suis à vos côtés pour qualifier vos situations, sécuriser vos procédures et évaluer les amendes administratives."
})

// Contextual quick prompts aligned with the 4 core user expectations
const quickPrompts = computed(() => {
  const currentPath = route.path

  // On procedure follow-up pages
  if (currentPath.includes('suivi-procedure')) {
    return [
      'Quelle est la prochaine étape à réaliser sur ce dossier ?',
      'Comment calculer le montant de l’amende administrative ?',
      'Mon courrier est revenu en pli non réclamé : que faire ?',
    ]
  }

  // On constatation form pages (reassurance during 1st constatation)
  if (currentPath.includes('constatation')) {
    return [
      'Des photos prises avec mon téléphone suffisent-elles ?',
      'Comment estimer le volume des déchets (m³) ?',
      'Quelle différence entre domaine public et terrain privé ?',
    ]
  }

  // On preparation page or first-time user with 0 procedures
  if (currentPath.includes('se-preparer') || proceduresCount.value === 0) {
    return [
      'Comment identifier l’auteur d’un dépôt (indices, caméras, témoignage) ?',
      'Comment préparer ma commune avant d’avoir un premier cas ?',
      'Mon cas est-il éligible à la procédure administrative ?',
      'Qui est habilité à constater et signer le rapport ?',
    ]
  }

  // Returning user with existing procedures
  return [
    'Comment identifier l’auteur d’un dépôt (indices, témoignage, plaque d’immatriculation) ?',
    'Artisan ou propriétaire : qui est responsable du dépôt ?',
    'Où en sont mes dossiers et quelles sont les priorités ?',
  ]
})

const closeDrawer = () => {
  emit('close')
}

const sendQuickPrompt = (prompt: string) => {
  inputMessage.value = prompt
  handleSubmitMessage()
}

const handleKeydown = (event: KeyboardEvent) => {
  // Support standard ChatGPT / Gemini behavior:
  // - Enter alone (no Shift, Ctrl, Alt, Meta) => Submit message
  // - Shift + Enter or Ctrl + Enter => Insert newline
  // - Ignore while composing in IME
  if (
    event.key === 'Enter' &&
    !event.shiftKey &&
    !event.ctrlKey &&
    !event.altKey &&
    !event.metaKey &&
    !event.isComposing
  ) {
    event.preventDefault()
    handleSubmitMessage()
  }
}

const handleSubmitMessage = () => {
  const text = inputMessage.value.trim()
  if (!text || status.value === 'streaming') return

  inputMessage.value = ''
  // Reset scrolled up state on message send
  isUserScrolledUp.value = false
  sendMessage({ text })
  scrollToBottom(true, 'smooth')
}

const getMessageText = (message: any): string => {
  let text = ''
  if (typeof message.content === 'string') {
    text = message.content
  } else if (Array.isArray(message.parts)) {
    text = message.parts
      .filter((p: any) => p.type === 'text')
      .map((p: any) => p.text)
      .join('')
  }
  // Clean residual technical tags from vLLM / DeepSeek tool-calls
  if (text) {
    text = text.replace(/<\|[A-Z0-9_]+\|[^>]*>/gi, '').replace(/<\/\|[A-Z0-9_]+\|[^>]*>/gi, '').trim()
  }
  return text
}

const getToolCalls = (message: any): any[] => {
  const tools: any[] = []
  if (Array.isArray(message.parts)) {
    for (const part of message.parts) {
      if (part.type === 'tool-input-available' || part.type?.startsWith('tool-')) {
        const resolvedName =
          part.toolName ||
          (part.type?.startsWith('tool-') ? part.type.replace(/^tool-/, '') : '')
        tools.push({
          ...part,
          toolName: resolvedName,
        })
      }
    }
  }
  return tools
}

const renderMarkdown = (content: string): string => {
  if (!content) return ''
  const rawHtml = marked.parse(content, { breaks: true, gfm: true }) as string
  return DOMPurify.sanitize(rawHtml)
}

const updateDraftVolume = (inputData: any, val: number, _label: string) => {
  if (!inputData) return
  inputData.volumeM3 = val
}

const isVolumeModalOpen = ref(false)
const volumeModalDraftTarget = ref<any>(null)

const currentVolumeForModal = computed<number | null>(() => {
  if (volumeModalDraftTarget.value && typeof volumeModalDraftTarget.value.volumeM3 === 'number') {
    return volumeModalDraftTarget.value.volumeM3
  }
  return null
})

const isAskingVolume = (message: any) => {
  if (message.role !== 'assistant') return false
  if (getToolCalls(message).length > 0) return false
  const text = getMessageText(message).toLowerCase()
  if (!text) return false
  const hasVolumeTerm =
    text.includes('volume') ||
    text.includes('m³') ||
    text.includes('m3') ||
    text.includes('mètre cube') ||
    text.includes('mètres cubes')
  const hasEstimationOrQuestion =
    text.includes('estim') ||
    text.includes('évalu') ||
    text.includes('quantité') ||
    text.includes('combien') ||
    text.includes('préciser') ||
    text.includes('indiquer') ||
    text.includes('taille') ||
    text.includes('?')
  return hasVolumeTerm && hasEstimationOrQuestion
}

const openVolumeModalForChat = () => {
  volumeModalDraftTarget.value = null
  isVolumeModalOpen.value = true
}

const openVolumeModalForDraft = (draftInput: any) => {
  volumeModalDraftTarget.value = draftInput
  isVolumeModalOpen.value = true
}

const onVolumeSelectedFromModal = (val: number, label: string) => {
  if (volumeModalDraftTarget.value) {
    updateDraftVolume(volumeModalDraftTarget.value, val, label)
    volumeModalDraftTarget.value = null
  } else {
    inputMessage.value = `Le volume estimé du dépôt est d'environ ${val} m³ (${label}).`
    handleSubmitMessage()
  }
  isVolumeModalOpen.value = false
}

const isApplyingDraft = ref(false)

const applyDraftAndRedirect = async (inputData: any, toolCallId?: string) => {
  if (!inputData || isApplyingDraft.value) return
  isApplyingDraft.value = true

  try {
    // 1. Non-destructive merge: preserve existing user inputs where appropriate
    if (inputData.commune && (!constatationStore.formData.commune || !isOnConstatationForm.value)) {
      constatationStore.formData.commune = inputData.commune
    } else if (inputData.commune && !constatationStore.formData.commune) {
      constatationStore.formData.commune = inputData.commune
    }

    if (inputData.localisationDepot) {
      if (!constatationStore.formData.localisationDepot) {
        constatationStore.formData.localisationDepot = inputData.localisationDepot
      } else if (!isOnConstatationForm.value) {
        constatationStore.formData.localisationDepot = inputData.localisationDepot
      }
    }

    if (typeof inputData.volumeM3 === 'number') {
      constatationStore.formData.volumeM3 = inputData.volumeM3
      constatationStore.formData.volumeDepot = '' as any
    } else if (inputData.volumeDepot) {
      if (!constatationStore.formData.volumeM3 && !constatationStore.formData.volumeDepot) {
        constatationStore.formData.volumeDepot = inputData.volumeDepot
      }
    }

    // List merge (typesDepot): union without duplicates to preserve already selected options
    if (Array.isArray(inputData.typesDepot) && inputData.typesDepot.length > 0) {
      const existingTypes = new Set(constatationStore.formData.typesDepot || [])
      inputData.typesDepot.forEach((t: any) => existingTypes.add(t))
      constatationStore.formData.typesDepot = Array.from(existingTypes)
    }

    // List merge (natureTerrain): union without duplicates
    if (Array.isArray(inputData.natureTerrain) && inputData.natureTerrain.length > 0) {
      const existingTerrain = new Set(constatationStore.formData.natureTerrain || [])
      inputData.natureTerrain.forEach((t: any) => existingTerrain.add(t))
      constatationStore.formData.natureTerrain = Array.from(existingTerrain)
    }

    if (inputData.precisionsDepot) {
      if (!constatationStore.formData.precisionsDepot) {
        constatationStore.formData.precisionsDepot = inputData.precisionsDepot
      } else if (!constatationStore.formData.precisionsDepot.includes(inputData.precisionsDepot)) {
        constatationStore.formData.precisionsDepot = `${constatationStore.formData.precisionsDepot}\n${inputData.precisionsDepot}`.trim()
      }
    }

    if (typeof inputData.auteurIdentifie === 'boolean') {
      if (constatationStore.formData.auteurIdentifie === null || !isOnConstatationForm.value) {
        constatationStore.formData.auteurIdentifie = inputData.auteurIdentifie
      }
    }

    // Mark tool as applied
    if (toolCallId) {
      appliedDraftsMap.value[toolCallId] = true
    }

    // 2. Differentiated navigation behavior based on whether user is already on the form
    if (isOnConstatationForm.value) {
      // Already on the form page: auto-save if commune is present without page reload
      if (userStore.isAuthenticated && constatationStore.formData.commune) {
        try {
          await constatationStore.autoSave()
        } catch (err) {
          console.warn('Auto-save encountered an error while updating form from chat:', err)
        }
      }
      // Keep drawer open for visual confirmation while real-time form reflects values
    } else {
      // Not yet on the form: save and navigate to /constatation
      let targetPath = '/constatation'
      if (userStore.isAuthenticated && constatationStore.formData.commune) {
        try {
          const savedDraft = await constatationStore.autoSave()
          if (savedDraft?.id) {
            targetPath = `/constatation/${savedDraft.id}`
          }
        } catch (err) {
          console.warn('Auto-save of draft before redirect encountered an error, proceeding to form:', err)
        }
      }

      closeDrawer()
      await router.push(targetPath)
    }
  } finally {
    isApplyingDraft.value = false
  }
}

const scrollToBottom = (force = false, behavior: ScrollBehavior = 'auto') => {
  nextTick(() => {
    if (!chatBodyRef.value) return
    // If user scrolled up to read and force is not set, respect scroll position
    if (isUserScrolledUp.value && !force) return

    if (behavior === 'smooth') {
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

// Auto-scroll on new message / streaming updates
watch(
  () => [messages.value, status.value],
  () => {
    scrollToBottom(false)
  },
  { deep: true }
)

// Scroll on drawer open and refresh user info if needed
watch(
  () => props.isOpen,
  (open) => {
    if (open) {
      isUserScrolledUp.value = false
      if (!userStore.isAuthenticated) {
        userStore.fetchUserInfo(true).catch(() => {})
      }
      scrollToBottom(true)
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
  background-color: rgba(0, 0, 18, 0.45);
  backdrop-filter: blur(4px);
  z-index: 1050;
  display: flex;
  justify-content: flex-end;
  animation: fadeIn 0.25s cubic-bezier(0.16, 1, 0.3, 1);
  padding: 1rem;
}

.assistant-drawer {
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

/* Welcome Box & Suggestions */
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

.premium-prompt-pill:hover {
  background-color: #f0f3ff;
  border-color: var(--border-active-blue-france, #000091);
  transform: translateX(3px);
  box-shadow: 0 4px 10px rgba(0, 0, 145, 0.08);
}

/* Bulles de discussion */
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

/* Actions sous le message (copier, vote) */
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

/* Follow-up chips dynamiques (suggestions de relance) */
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

.follow-up-chip-btn:hover {
  background: #e4eaff;
  border-color: var(--border-active-blue-france, #000091);
  transform: translateX(3px);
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

/* Carte de brouillon Premium */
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
}

.draft-card-title {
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

.premium-draft-action-btn {
  border-radius: 8px !important;
  font-weight: 600;
  padding: 0.65rem 1rem;
  box-shadow: 0 4px 12px rgba(0, 0, 145, 0.18);
  transition: all 0.2s ease;
}

.premium-draft-action-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 6px 16px rgba(0, 0, 145, 0.25);
}

/* Animation Typing */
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
  0%, 80%, 100% {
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

/* Footer & Formulaire Premium */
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

.premium-send-btn {
  height: 46px;
  width: 46px;
  border-radius: 12px;
  border: none;
  background-color: var(--background-action-high-blue-france, #000091);
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s ease;
  flex-shrink: 0;
  margin-bottom: 4px;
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

.footer-hint {
  text-align: right;
  font-size: 0.72rem;
}

/* Bouton flottant de défilement vers le bas */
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
