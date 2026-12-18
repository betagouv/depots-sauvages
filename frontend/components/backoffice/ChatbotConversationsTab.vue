<template>
  <div class="fr-tabs__panel fr-tabs__panel--selected" role="tabpanel" tabindex="0">
    <!-- Header with key statistics -->
    <div class="bo-header-row fr-mb-3w">
      <div class="bo-header-row__title">
        <h2 class="fr-h3 fr-mb-1v">
          <span
            class="fr-icon-discuss-line fr-text-title--blue-france fr-mr-1w"
            aria-hidden="true"
          ></span>
          Suivi des conversations Chatbot
        </h2>
        <p class="fr-text--sm fr-text-mention--grey fr-mb-0">
          Consultez et analysez les questions et besoins exprimés par les agents et élus via
          l'Assistant IA.
        </p>
      </div>

      <div class="bo-header-row__actions">
        <button
          type="button"
          class="fr-btn fr-btn--secondary fr-btn--sm"
          :disabled="isLoading"
          @click="fetchConversations"
        >
          <span class="fr-icon-refresh-line fr-mr-1w" aria-hidden="true"></span>
          Actualiser
        </button>
      </div>
    </div>

    <div v-if="errorMessage" class="fr-alert fr-alert--error fr-mb-3w" role="alert">
      <p>{{ errorMessage }}</p>
    </div>

    <!-- Quick KPI indicator tiles -->
    <div class="fr-grid-row fr-grid-row--gutters fr-mb-3w">
      <div class="fr-col-12 fr-col-sm-6 fr-col-md-3">
        <div class="fr-card fr-p-2w kpi-card">
          <span class="fr-text--xs fr-text-mention--grey fr-mb-1v">Total conversations</span>
          <strong class="fr-h4 fr-mb-0 text-primary">{{ stats.total_conversations }}</strong>
        </div>
      </div>
      <div class="fr-col-12 fr-col-sm-6 fr-col-md-3">
        <div class="fr-card fr-p-2w kpi-card">
          <span class="fr-text--xs fr-text-mention--grey fr-mb-1v">Brouillons de constat créés</span>
          <strong class="fr-h4 fr-mb-0 text-success">{{ stats.drafts_count }}</strong>
        </div>
      </div>
      <div class="fr-col-12 fr-col-sm-6 fr-col-md-3">
        <div class="fr-card fr-p-2w kpi-card">
          <span class="fr-text--xs fr-text-mention--grey fr-mb-1v">Avis utiles (👍)</span>
          <strong class="fr-h4 fr-mb-0 text-success">{{ stats.positive_count }}</strong>
        </div>
      </div>
      <div class="fr-col-12 fr-col-sm-6 fr-col-md-3">
        <div class="fr-card fr-p-2w kpi-card">
          <span class="fr-text--xs fr-text-mention--grey fr-mb-1v">À améliorer (👎)</span>
          <strong class="fr-h4 fr-mb-0 text-danger">{{ stats.negative_count }}</strong>
        </div>
      </div>
    </div>

    <!-- Filters and search bar -->
    <div class="bo-filter-bar-container fr-mb-3w">
      <div class="bo-search-row">
        <label class="bo-filter-label" for="conv-search-input">Rechercher</label>
        <input
          id="conv-search-input"
          v-model="filters.search"
          type="text"
          class="fr-input bo-w-full"
          placeholder="Rechercher par email, contenu de message, page..."
          @keyup.enter="applyFilters"
        />
      </div>

      <div class="bo-filters-grid">
        <div class="bo-filter-group-vertical">
          <label class="bo-filter-label" for="filter-draft">Brouillon proposé</label>
          <select id="filter-draft" v-model="filters.hasDraft" class="fr-select" @change="applyFilters">
            <option value="">Tous</option>
            <option value="true">Oui (Brouillon généré)</option>
            <option value="false">Non</option>
          </select>
        </div>

        <div class="bo-filter-group-vertical">
          <label class="bo-filter-label" for="filter-feedback">Appréciation usager</label>
          <select
            id="filter-feedback"
            v-model="filters.feedback"
            class="fr-select"
            @change="applyFilters"
          >
            <option value="">Tous les retours</option>
            <option value="up">👍 Utile</option>
            <option value="down">👎 À améliorer</option>
            <option value="none">Sans avis</option>
          </select>
        </div>

        <div class="bo-filter-group-vertical">
          <label class="bo-filter-label" for="filter-annotated">Annotation</label>
          <select
            id="filter-annotated"
            v-model="filters.annotated"
            class="fr-select"
            @change="applyFilters"
          >
            <option value="">Toutes</option>
            <option value="true">Annotées</option>
            <option value="false">Non annotées</option>
          </select>
        </div>

        <div class="bo-filter-group-vertical">
          <label class="bo-filter-label" for="filter-reviewed">Traitement</label>
          <select
            id="filter-reviewed"
            v-model="filters.reviewed"
            class="fr-select"
            @change="applyFilters"
          >
            <option value="">Tous</option>
            <option value="false">À traiter</option>
            <option value="true">Traitées</option>
          </select>
        </div>

        <div class="bo-filter-group-vertical conv-filter-actions">
          <button type="button" class="fr-btn fr-btn--secondary fr-btn--sm" @click="resetFilters">
            Réinitialiser
          </button>
        </div>
      </div>
    </div>

    <!-- Status bar & pagination -->
    <div class="fr-mb-2w bo-info-bar conv-info-bar">
      <span class="fr-text--sm fr-text-mention--grey fr-mb-0">
        <strong>{{ totalCount }}</strong> conversation(s) trouvée(s)
        <span v-if="isLoading && conversations.length > 0" class="fr-ml-1w" role="status">
          (Actualisation...)
        </span>
      </span>

      <DsfrPagination
        v-if="totalPages > 1"
        :current-page="page - 1"
        :pages="pages"
        @update:current-page="(idx) => changePage(idx + 1)"
      />
    </div>

    <!-- Conversations list -->
    <div
      class="conv-list"
      :class="{ 'table-body--loading': isLoading && conversations.length > 0 }"
    >
      <div
        v-if="isLoading && conversations.length === 0"
        class="fr-callout fr-py-3w conv-cell-center"
        role="status"
        aria-live="polite"
      >
        Chargement des conversations...
      </div>
      <div
        v-else-if="!isLoading && conversations.length === 0"
        class="fr-callout fr-py-3w conv-cell-center fr-text-mention--grey"
      >
        Aucune conversation trouvée pour ces critères.
      </div>
      <article
        v-for="conv in conversations"
        :key="conv.id"
        class="conv-card fr-p-2w cursor-pointer hover-row"
        @click="openDetail(conv.id)"
      >
        <div class="conv-card__header fr-mb-1w">
          <div class="conv-card__meta fr-text--xs">
            <strong>{{ formatDate(conv.created) }}</strong>
            <span class="fr-text-mention--grey" aria-hidden="true">·</span>
            <span class="fr-text--bold">{{ conv.user_name || 'Agent' }}</span>
            <span v-if="conv.user_email" class="fr-text-mention--grey">
              ({{ conv.user_email }})
            </span>
            <span class="fr-text-mention--grey" aria-hidden="true">·</span>
            <code class="conv-card__path">{{ conv.current_path || '/' }}</code>
          </div>
          <div class="conv-card__actions whitespace-nowrap" @click.stop>
            <button
              type="button"
              class="fr-btn fr-btn--tertiary-no-outline fr-btn--sm fr-icon-eye-line"
              title="Consulter le fil complet"
              aria-label="Consulter le fil complet"
              @click="openDetail(conv.id)"
            ></button>
            <button
              type="button"
              class="fr-btn fr-btn--tertiary-no-outline fr-btn--sm fr-icon-delete-line text-danger"
              title="Supprimer la conversation"
              aria-label="Supprimer la conversation"
              @click="requestDelete(conv.id)"
            ></button>
          </div>
        </div>

        <p class="conv-card__message fr-text--sm fr-mb-2w" :title="conv.first_user_message">
          {{ conv.first_user_message || '—' }}
        </p>

        <div class="conv-card__footer">
          <span
            v-if="conv.annotation_reviewed"
            class="fr-badge fr-badge--sm fr-badge--success fr-badge--no-icon"
          >
            Traitée
          </span>
          <span v-else class="fr-badge fr-badge--sm fr-badge--no-icon"> À traiter </span>

          <span
            v-if="conv.has_annotation"
            class="fr-badge fr-badge--sm fr-badge--info fr-badge--no-icon"
          >
            Annotée
          </span>

          <span class="fr-badge fr-badge--sm fr-badge--no-icon">
            {{ conv.messages_count }} {{ conv.messages_count > 1 ? 'échanges' : 'échange' }}
          </span>

          <span
            v-if="conv.has_draft_proposed"
            class="fr-badge fr-badge--sm fr-badge--purple-glycine fr-badge--no-icon"
          >
            Brouillon proposé
          </span>

          <span
            v-if="conv.feedback === 'up'"
            class="fr-badge fr-badge--sm fr-badge--success fr-badge--no-icon"
            title="Utile"
            aria-label="Utile"
          >
            👍 Utile
          </span>
          <span
            v-else-if="conv.feedback === 'down'"
            class="fr-badge fr-badge--sm fr-badge--error fr-badge--no-icon"
            title="À améliorer"
            aria-label="À améliorer"
          >
            👎 À améliorer
          </span>
        </div>
      </article>
    </div>

    <!-- DSFR detail modal / Conversation thread viewer -->
    <DsfrModal
      :opened="Boolean(selectedConversation)"
      title="Conversation Chatbot"
      size="lg"
      :actions="detailModalActions"
      @close="closeDetail"
    >
      <div v-if="selectedConversation">
        <p class="fr-text--xs fr-text-mention--grey fr-mb-2w conv-modal-meta">
          <span>
            Utilisateur : <strong>{{ selectedConversation.user_email }}</strong> | Page :
            <code>{{ selectedConversation.current_path || '/' }}</code> | Créée le :
            {{ formatDate(selectedConversation.created) }}
          </span>
          <span class="conv-modal-id" :title="`Identifiant de conversation : ${selectedConversation.id}`">
            ID : <code>{{ selectedConversation.id }}</code>
          </span>
        </p>

        <div class="conversation-modal-body fr-p-2w">
          <div
            v-for="(msg, idx) in selectedConversation.messages"
            :key="msg.id || idx"
            class="dialog-bubble fr-mb-2w"
            :class="msg.role === 'user' ? 'dialog-bubble--user' : 'dialog-bubble--assistant'"
          >
            <div class="dialog-bubble__header fr-text--xs fr-mb-1v">
              <strong>
                {{
                  msg.role === 'user' ? selectedConversation.user_name || 'Usager' : 'Assistant IA'
                }}
              </strong>
              <span class="fr-ml-1w fr-text-mention--grey">{{ formatTime(msg.timestamp) }}</span>
              <span v-if="msg.feedback === 'up'" class="fr-ml-1w" title="Avis usager positif">
                👍
              </span>
              <span v-if="msg.feedback === 'down'" class="fr-ml-1w" title="Avis usager négatif">
                👎
              </span>
            </div>
            <div
              v-if="msg.role === 'assistant'"
              class="dialog-bubble__content dialog-bubble__content--markdown fr-text--sm"
              v-html="renderSafeMarkdown(msg.content)"
            ></div>
            <div v-else class="dialog-bubble__content dialog-bubble__content--user fr-text--sm">
              {{ msg.content }}
            </div>
            <div
              v-if="msg.tool_calls && msg.tool_calls.length > 0"
              class="dialog-tool-call fr-mt-1w fr-p-2w"
            >
              <span class="fr-badge fr-badge--sm fr-badge--info fr-mb-1v">
                Proposition de brouillon
              </span>
              <pre class="fr-text--xs fr-mb-0">{{ JSON.stringify(msg.tool_calls, null, 2) }}</pre>
            </div>
          </div>
        </div>

        <div class="annotation-section fr-mt-2w fr-p-2w">
          <div class="fr-input-group fr-mb-1w">
            <label class="fr-label" for="conv-admin-annotation">
              Annotation équipe (usage interne)
              <span class="fr-hint-text">
                Notez les points d'amélioration ou corrections à intégrer dans la base de
                connaissances.
              </span>
            </label>
            <textarea
              id="conv-admin-annotation"
              v-model="annotationForm.text"
              class="fr-input"
              rows="2"
              maxlength="5000"
              placeholder="Ex. : Préciser la procédure L.541-3 dans la FAQ..."
            ></textarea>
          </div>

          <div class="fr-checkbox-group fr-checkbox-group--sm fr-mb-1w">
            <input
              id="conv-annotation-reviewed"
              v-model="annotationForm.reviewed"
              type="checkbox"
            />
            <label class="fr-label" for="conv-annotation-reviewed">
              Prise en compte / Traitée
            </label>
          </div>

          <div class="annotation-section__actions">
            <button
              type="button"
              class="fr-btn fr-btn--sm"
              :disabled="isSavingAnnotation"
              @click="saveAnnotation"
            >
              {{ isSavingAnnotation ? 'Enregistrement...' : 'Enregistrer' }}
            </button>
          </div>

          <p
            v-if="annotationSuccessMessage"
            class="fr-text--xs text-success fr-mt-1w fr-mb-0 conv-cell-center"
            role="status"
          >
            {{ annotationSuccessMessage }}
          </p>
          <p
            v-if="annotationErrorMessage"
            class="fr-text--xs text-danger fr-mt-1w fr-mb-0 conv-cell-center"
            role="alert"
          >
            {{ annotationErrorMessage }}
          </p>
        </div>
      </div>
    </DsfrModal>

    <ConfirmModal
      :opened="Boolean(conversationToDelete)"
      title="Supprimer la conversation ?"
      message="Voulez-vous vraiment supprimer cette conversation ? Cette action est irréversible."
      confirm-button-label="Oui, supprimer"
      cancel-button-label="Annuler"
      :is-danger="true"
      @close="conversationToDelete = null"
      @confirm="executeDelete"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { DsfrModal, DsfrPagination } from '@gouvminint/vue-dsfr'
import ConfirmModal from '@/components/shared/ConfirmModal.vue'
import {
  deleteChatbotConversation,
  getChatbotConversationDetail,
  getChatbotConversations,
  updateChatbotConversationAnnotation,
  type ChatbotConversationDetail,
  type ChatbotConversationSummary,
} from '@/services/api'
import { extractApiErrorMessage } from '@/utils/apiErrors'
import { formatDate, formatTime } from '@/utils/date'
import { renderSafeMarkdown } from '@/utils/markdown'

const route = useRoute()
const router = useRouter()

const isLoading = ref(true)
const errorMessage = ref('')
const conversations = ref<ChatbotConversationSummary[]>([])
const totalCount = ref(0)
const page = ref(1)
const pageSize = ref(20)
const stats = reactive({
  total_conversations: 0,
  drafts_count: 0,
  positive_count: 0,
  negative_count: 0,
})

const filters = reactive({
  search: '',
  hasDraft: '',
  feedback: '',
  annotated: '',
  reviewed: '',
})

const selectedConversation = ref<ChatbotConversationDetail | null>(null)
const conversationToDelete = ref<string | null>(null)
const annotationForm = reactive({
  text: '',
  reviewed: false,
})
const isSavingAnnotation = ref(false)
const annotationSuccessMessage = ref('')
const annotationErrorMessage = ref('')

const totalPages = computed(() => Math.ceil(totalCount.value / pageSize.value) || 1)

const pages = computed(() =>
  Array.from({ length: totalPages.value }, (_, i) => ({
    label: String(i + 1),
    title: `Page ${i + 1}`,
    href: '#',
  }))
)

const routeConversationId = computed(() => {
  const id = route?.params?.conversationId
  return typeof id === 'string' && id.trim() ? id.trim() : null
})

const syncConversationUrl = (id: string | null) => {
  if (!router) return
  const targetPath = id
    ? `/chatbot-conversations/${encodeURIComponent(id)}`
    : '/chatbot-conversations'
  if (route?.path === targetPath) return
  router.push({ path: targetPath, query: route?.query })
}

const closeDetail = () => {
  latestDetailId++
  selectedConversation.value = null
  syncConversationUrl(null)
}

const detailModalActions = computed(() => [
  {
    label: 'Fermer',
    secondary: true,
    onClick: closeDetail,
  },
])

let latestFetchId = 0
let latestDetailId = 0
const isDeleting = ref(false)

const fetchConversations = async () => {
  const requestId = ++latestFetchId
  isLoading.value = true
  errorMessage.value = ''
  try {
    const res = await getChatbotConversations({
      page: page.value,
      page_size: pageSize.value,
      search: filters.search.trim() || undefined,
      has_draft: filters.hasDraft || undefined,
      feedback: filters.feedback || undefined,
      annotated: filters.annotated || undefined,
      reviewed: filters.reviewed || undefined,
    })
    if (requestId !== latestFetchId) return

    const results = res.results || []
    const count = res.count || 0
    totalCount.value = count

    if (results.length === 0 && page.value > 1 && count > 0) {
      const clampedPage = Math.max(1, Math.min(page.value - 1, Math.ceil(count / pageSize.value)))
      page.value = clampedPage
      await fetchConversations()
      return
    }

    conversations.value = results
    if (res.stats) {
      stats.total_conversations = res.stats.total_conversations || 0
      stats.drafts_count = res.stats.drafts_count || 0
      stats.positive_count = res.stats.positive_count || 0
      stats.negative_count = res.stats.negative_count || 0
    }
  } catch (err: unknown) {
    if (requestId !== latestFetchId) return
    console.error('Error fetching chatbot conversations:', err)
    errorMessage.value = extractApiErrorMessage(
      err,
      'Impossible de charger les conversations du Chatbot.'
    )
  } finally {
    if (requestId === latestFetchId) {
      isLoading.value = false
    }
  }
}

const applyFilters = () => {
  page.value = 1
  fetchConversations()
}

const resetFilters = () => {
  filters.search = ''
  filters.hasDraft = ''
  filters.feedback = ''
  filters.annotated = ''
  filters.reviewed = ''
  page.value = 1
  fetchConversations()
}

const changePage = (newPage: number) => {
  if (newPage >= 1 && newPage <= totalPages.value) {
    page.value = newPage
    fetchConversations()
  }
}

const openDetail = async (id: string, options: { syncUrl?: boolean } = {}) => {
  if (options.syncUrl !== false) {
    syncConversationUrl(id)
  }
  const detailReqId = ++latestDetailId
  errorMessage.value = ''
  annotationSuccessMessage.value = ''
  annotationErrorMessage.value = ''
  try {
    const detail = await getChatbotConversationDetail(id)
    if (detailReqId !== latestDetailId) return
    selectedConversation.value = detail
    annotationForm.text = detail.admin_annotation || ''
    annotationForm.reviewed = Boolean(detail.annotation_reviewed)
  } catch (err: unknown) {
    if (detailReqId !== latestDetailId) return
    console.error('Error fetching conversation detail:', err)
    errorMessage.value = extractApiErrorMessage(
      err,
      'Impossible de charger le détail de cette conversation.'
    )
  }
}

watch(
  routeConversationId,
  (id) => {
    if (id) {
      if (selectedConversation.value?.id !== id) {
        openDetail(id, { syncUrl: false })
      }
    } else if (selectedConversation.value) {
      latestDetailId++
      selectedConversation.value = null
    }
  },
  { immediate: true }
)

const saveAnnotation = async () => {
  if (!selectedConversation.value || isSavingAnnotation.value) return
  isSavingAnnotation.value = true
  annotationSuccessMessage.value = ''
  annotationErrorMessage.value = ''
  try {
    const updated = await updateChatbotConversationAnnotation(selectedConversation.value.id, {
      admin_annotation: annotationForm.text,
      annotation_reviewed: annotationForm.reviewed,
    })
    selectedConversation.value = updated
    annotationForm.text = updated.admin_annotation || ''
    annotationForm.reviewed = Boolean(updated.annotation_reviewed)
    const idx = conversations.value.findIndex((c) => c.id === updated.id)
    if (idx !== -1) {
      conversations.value[idx] = {
        ...conversations.value[idx],
        has_annotation: updated.has_annotation,
        annotation_reviewed: updated.annotation_reviewed,
        modified: updated.modified,
      }
    }
    closeDetail()
  } catch (err: unknown) {
    console.error('Error saving conversation annotation:', err)
    annotationErrorMessage.value = extractApiErrorMessage(
      err,
      "Impossible d'enregistrer l'annotation."
    )
  } finally {
    isSavingAnnotation.value = false
  }
}

const requestDelete = (id: string) => {
  conversationToDelete.value = id
}

const executeDelete = async () => {
  const id = conversationToDelete.value
  if (!id || isDeleting.value) return

  isDeleting.value = true
  errorMessage.value = ''
  try {
    await deleteChatbotConversation(id)
    conversationToDelete.value = null
    if (selectedConversation.value?.id === id) {
      closeDetail()
    }
    await fetchConversations()
  } catch (err: unknown) {
    console.error('Error deleting conversation:', err)
    conversationToDelete.value = null
    errorMessage.value = extractApiErrorMessage(
      err,
      'Erreur lors de la suppression de la conversation.'
    )
  } finally {
    isDeleting.value = false
  }
}

onMounted(() => {
  fetchConversations()
})
</script>

<style scoped>
.bo-header-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 1rem;
}

.bo-header-row__actions {
  display: flex;
  gap: 0.75rem;
  flex-shrink: 0;
}

.kpi-card {
  background-color: var(--background-default-grey);
  border: 1px solid var(--border-default-grey);
  border-radius: 8px;
  display: flex;
  flex-direction: column;
}

.text-primary {
  color: var(--text-action-high-blue-france, #000091);
}

.text-success {
  color: var(--text-default-success, #18753c);
}

.text-danger {
  color: var(--text-default-error, #ce0500);
}

.conv-filter-actions {
  display: flex;
  align-items: flex-end;
}

.conv-info-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 1rem;
  min-height: 2.5rem;
}

.table-body--loading {
  opacity: 0.55;
  pointer-events: none;
  transition: opacity 0.15s ease;
}

.conv-cell-center {
  text-align: center;
}

.conv-cell-right {
  text-align: right;
}

.hover-row:hover {
  background-color: #f6f6f6;
}

.cursor-pointer {
  cursor: pointer;
}

.whitespace-nowrap {
  white-space: nowrap;
}

.conv-list {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.conv-card {
  background-color: var(--background-default-grey);
  border: 1px solid var(--border-default-grey);
  border-radius: 8px;
  transition: background-color 0.15s ease, border-color 0.15s ease;
}

.conv-card:hover {
  border-color: var(--border-active-blue-france, #000091);
}

.conv-card__header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 0.75rem;
}

.conv-card__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.35rem 0.5rem;
  min-width: 0;
}

.conv-card__path {
  word-break: break-all;
}

.conv-card__actions {
  display: flex;
  align-items: center;
  flex-shrink: 0;
}

.conv-card__message {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  word-break: break-word;
}

.conv-card__footer {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}

.conv-modal-meta {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.conv-modal-id {
  opacity: 0.8;
  white-space: nowrap;
}

.conversation-modal-body {
  max-height: clamp(180px, 36vh, 380px);
  overflow-y: auto;
  background-color: #f9f9fb;
  border-radius: 8px;
  border: 1px solid var(--border-default-grey, #e5e5e5);
}

.dialog-bubble {
  padding: 0.85rem 1rem;
  border-radius: 8px;
  max-width: 85%;
}

.dialog-bubble--user {
  background-color: #e8edff;
  border: 1px solid #d0d7ff;
  margin-left: auto;
}

.dialog-bubble--assistant {
  background-color: #ffffff;
  border: 1px solid var(--border-default-grey, #e5e5e5);
  margin-right: auto;
}

.dialog-bubble__content {
  line-height: 1.5;
  word-break: break-word;
}

.dialog-bubble__content--user {
  white-space: pre-wrap;
}

.dialog-bubble__content--markdown {
  word-break: break-word;
}

.dialog-bubble__content--markdown :deep(p) {
  margin-bottom: 0.5rem;
}

.dialog-bubble__content--markdown :deep(p:last-child) {
  margin-bottom: 0;
}

.dialog-bubble__content--markdown :deep(ul),
.dialog-bubble__content--markdown :deep(ol) {
  padding-left: 1.25rem;
  margin-bottom: 0.5rem;
  margin-top: 0.25rem;
}

.dialog-bubble__content--markdown :deep(li) {
  margin-bottom: 0.25rem;
}

.dialog-bubble__content--markdown :deep(pre) {
  background-color: #f0f2f8;
  padding: 0.5rem;
  border-radius: 4px;
  overflow-x: auto;
  white-space: pre-wrap;
}

.dialog-bubble__content--markdown :deep(code) {
  background-color: #f0f2f8;
  padding: 0.1rem 0.25rem;
  border-radius: 3px;
  font-size: 0.875em;
}

.dialog-tool-call {
  background-color: #f0f2f8;
  border-radius: 4px;
  border-left: 3px solid var(--text-action-high-blue-france, #000091);
}

.annotation-section {
  background-color: var(--background-alt-grey, #f6f6f6);
  border: 1px solid var(--border-default-grey, #e5e5e5);
  border-radius: 8px;
}

.annotation-section__actions {
  display: flex;
  justify-content: center;
}
</style>
