import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import ChatbotConversationsTab from '../components/backoffice/ChatbotConversationsTab.vue'
import * as api from '../services/api'

const createTestRouter = async (initialPath = '/chatbot-conversations') => {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      {
        path: '/chatbot-conversations/:conversationId?',
        name: 'ChatbotConversationsBackoffice',
        component: ChatbotConversationsTab,
      },
    ],
  })
  await router.push(initialPath)
  await router.isReady()
  return router
}

vi.mock('../services/api', () => ({
  getChatbotConversations: vi.fn(),
  getChatbotConversationDetail: vi.fn(),
  updateChatbotConversationAnnotation: vi.fn(),
  deleteChatbotConversation: vi.fn(),
}))

const globalStubs = {
  DsfrModal: {
    props: ['opened', 'title', 'size', 'actions'],
    emits: ['close'],
    template: `
      <div v-if="opened" class="dsfr-modal-stub" role="dialog" :aria-label="title">
        <h2>{{ title }}</h2>
        <slot />
        <button
          v-for="action in actions"
          :key="action.label"
          type="button"
          @click="action.onClick"
        >
          {{ action.label }}
        </button>
      </div>
    `,
  },
  DsfrPagination: {
    props: ['currentPage', 'pages'],
    emits: ['update:current-page'],
    template: `
      <nav aria-label="Pagination" class="dsfr-pagination-stub">
        <button
          v-for="(p, idx) in pages"
          :key="p.label"
          type="button"
          :aria-current="idx === currentPage ? 'page' : undefined"
          @click="$emit('update:current-page', idx)"
        >
          {{ p.label }}
        </button>
      </nav>
    `,
  },
}

const baseSummary = {
  id: 'test-conv-1',
  user_email: 'agent@test.fr',
  user_name: 'Agent Test',
  current_path: '/demarrer-constatation',
  messages_count: 2,
  first_user_message: 'Bonjour\nJ’ai un problème de dépôt sauvage.',
  last_user_message: 'Bonjour\nJ’ai un problème de dépôt sauvage.',
  has_draft_proposed: false,
  feedback: 'up' as const,
  has_annotation: false,
  annotation_reviewed: false,
  created: '2026-03-01T10:00:00Z',
  modified: '2026-03-01T10:05:00Z',
}

describe('ChatbotConversationsTab.vue', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('affiche les conversations et gère les retours à la ligne et le Markdown sécurisé dans le détail', async () => {
    vi.mocked(api.getChatbotConversations).mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 20,
      stats: {
        total_conversations: 1,
        drafts_count: 0,
        positive_count: 1,
        negative_count: 0,
      },
      results: [baseSummary],
    })

    vi.mocked(api.getChatbotConversationDetail).mockResolvedValue({
      ...baseSummary,
      admin_annotation: '',
      messages: [
        {
          id: 'msg-1',
          role: 'user',
          content: 'Bonjour\nJ’ai un problème de dépôt sauvage.\nDeuxième ligne.',
          timestamp: '2026-03-01T10:00:00Z',
        },
        {
          id: 'msg-2',
          role: 'assistant',
          content:
            'Voici les étapes à suivre :\n- Notifier le maire\n- Consulter [Légifrance](https://www.legifrance.gouv.fr)\n\nFin du message.',
          timestamp: '2026-03-01T10:01:00Z',
          feedback: 'up',
        },
      ],
    })

    const wrapper = mount(ChatbotConversationsTab, {
      global: { stubs: globalStubs },
    })

    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('agent@test.fr')
    })

    await wrapper.find('.hover-row').trigger('click')

    await vi.waitFor(() => {
      expect(wrapper.find('.dsfr-modal-stub').exists()).toBe(true)
    })

    const userMsg = wrapper.find('.dialog-bubble__content--user')
    expect(userMsg.exists()).toBe(true)
    expect(userMsg.text()).toContain('Bonjour\nJ’ai un problème de dépôt sauvage.\nDeuxième ligne.')

    const assistantMsg = wrapper.find('.dialog-bubble__content--markdown')
    expect(assistantMsg.exists()).toBe(true)
    expect(assistantMsg.html()).toContain('<ul>')
    expect(assistantMsg.html()).toContain('<li>Notifier le maire</li>')
    expect(assistantMsg.html()).toContain('rel="noopener noreferrer"')
    expect(assistantMsg.html()).toContain('<p>Fin du message.</p>')
  })

  it('affiche les erreurs API dans une alerte accessible', async () => {
    vi.mocked(api.getChatbotConversations).mockRejectedValue({
      detail: 'Accès non autorisé aux conversations.',
    })

    const wrapper = mount(ChatbotConversationsTab, {
      global: { stubs: globalStubs },
    })

    await vi.waitFor(() => {
      const alert = wrapper.find('[role="alert"]')
      expect(alert.exists()).toBe(true)
      expect(alert.text()).toContain('Accès non autorisé aux conversations.')
    })
  })

  it('utilise ConfirmModal pour supprimer une conversation et expose aria-label sur les boutons icônes', async () => {
    vi.mocked(api.getChatbotConversations).mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 20,
      stats: {
        total_conversations: 1,
        drafts_count: 0,
        positive_count: 1,
        negative_count: 0,
      },
      results: [baseSummary],
    })
    vi.mocked(api.deleteChatbotConversation).mockResolvedValue(undefined)

    const wrapper = mount(ChatbotConversationsTab, {
      global: { stubs: globalStubs },
    })

    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('agent@test.fr')
    })

    const viewBtn = wrapper.find('button[aria-label="Consulter le fil complet"]')
    const deleteBtn = wrapper.find('button[aria-label="Supprimer la conversation"]')
    expect(viewBtn.exists()).toBe(true)
    expect(deleteBtn.exists()).toBe(true)

    await deleteBtn.trigger('click')

    const confirmBtn = wrapper
      .findAll('button')
      .find((b) => b.text().includes('Oui, supprimer'))
    expect(confirmBtn).toBeDefined()
    await confirmBtn!.trigger('click')

    await vi.waitFor(() => {
      expect(api.deleteChatbotConversation).toHaveBeenCalledWith('test-conv-1')
    })
  })

  it('pagine via DsfrPagination lorsque plusieurs pages existent', async () => {
    vi.mocked(api.getChatbotConversations).mockResolvedValue({
      count: 25,
      page: 1,
      page_size: 20,
      stats: {
        total_conversations: 25,
        drafts_count: 2,
        positive_count: 3,
        negative_count: 1,
      },
      results: [baseSummary],
    })

    const wrapper = mount(ChatbotConversationsTab, {
      global: { stubs: globalStubs },
    })

    await vi.waitFor(() => {
      expect(wrapper.find('.dsfr-pagination-stub').exists()).toBe(true)
    })

    const page2Btn = wrapper.findAll('.dsfr-pagination-stub button').find((b) => b.text() === '2')
    expect(page2Btn).toBeDefined()
    await page2Btn!.trigger('click')

    expect(api.getChatbotConversations).toHaveBeenLastCalledWith(
      expect.objectContaining({ page: 2, page_size: 20 })
    )
  })

  it('permet d’annoter une conversation et de filtrer par annotation / traitement', async () => {
    vi.mocked(api.getChatbotConversations).mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 20,
      stats: {
        total_conversations: 1,
        drafts_count: 0,
        positive_count: 1,
        negative_count: 0,
      },
      results: [baseSummary],
    })
    vi.mocked(api.getChatbotConversationDetail).mockResolvedValue({
      ...baseSummary,
      admin_annotation: '',
      messages: [],
    })
    vi.mocked(api.updateChatbotConversationAnnotation).mockResolvedValue({
      ...baseSummary,
      admin_annotation: 'Enrichir la FAQ sur les gravats',
      has_annotation: true,
      annotation_reviewed: true,
      messages: [],
    })

    const wrapper = mount(ChatbotConversationsTab, {
      global: { stubs: globalStubs },
    })

    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('agent@test.fr')
    })

    // Filter by annotated & reviewed
    await wrapper.find('#filter-annotated').setValue('true')
    expect(api.getChatbotConversations).toHaveBeenLastCalledWith(
      expect.objectContaining({ annotated: 'true' })
    )
    await wrapper.find('#filter-reviewed').setValue('false')
    expect(api.getChatbotConversations).toHaveBeenLastCalledWith(
      expect.objectContaining({ annotated: 'true', reviewed: 'false' })
    )

    // Open modal & save annotation
    await wrapper.find('.hover-row').trigger('click')
    await vi.waitFor(() => {
      expect(wrapper.find('#conv-admin-annotation').exists()).toBe(true)
    })

    await wrapper.find('#conv-admin-annotation').setValue('Enrichir la FAQ sur les gravats')
    await wrapper.find('#conv-annotation-reviewed').setValue(true)

    const saveBtn = wrapper
      .findAll('button')
      .find((b) => b.text().trim() === 'Enregistrer')
    expect(saveBtn).toBeDefined()
    await saveBtn!.trigger('click')

    await vi.waitFor(() => {
      expect(api.updateChatbotConversationAnnotation).toHaveBeenCalledWith('test-conv-1', {
        admin_annotation: 'Enrichir la FAQ sur les gravats',
        annotation_reviewed: true,
      })
      expect(wrapper.find('.dsfr-modal-stub').exists()).toBe(false)
      expect(wrapper.text()).toContain('Traitée')
      expect(wrapper.text()).toContain('Annotée')
    })
  })

  it('distingue indépendamment le statut de traitement et la présence d’une annotation', async () => {
    vi.mocked(api.getChatbotConversations).mockResolvedValue({
      count: 4,
      page: 1,
      page_size: 20,
      stats: {
        total_conversations: 4,
        drafts_count: 0,
        positive_count: 0,
        negative_count: 0,
      },
      results: [
        { ...baseSummary, id: 'conv-1', has_annotation: false, annotation_reviewed: false },
        { ...baseSummary, id: 'conv-2', has_annotation: true, annotation_reviewed: false },
        { ...baseSummary, id: 'conv-3', has_annotation: false, annotation_reviewed: true },
        { ...baseSummary, id: 'conv-4', has_annotation: true, annotation_reviewed: true },
      ],
    })

    const wrapper = mount(ChatbotConversationsTab, {
      global: { stubs: globalStubs },
    })

    await vi.waitFor(() => {
      expect(wrapper.findAll('.conv-card')).toHaveLength(4)
    })

    const cards = wrapper.findAll('.conv-card')
    expect(cards[0].text()).toContain('À traiter')
    expect(cards[0].text()).not.toContain('Annotée')

    expect(cards[1].text()).toContain('À traiter')
    expect(cards[1].text()).toContain('Annotée')

    expect(cards[2].text()).toContain('Traitée')
    expect(cards[2].text()).not.toContain('Annotée')

    expect(cards[3].text()).toContain('Traitée')
    expect(cards[3].text()).toContain('Annotée')
  })

  it('synchronise l’URL avec l’ID de conversation et affiche l’ID dans la modale', async () => {
    vi.mocked(api.getChatbotConversations).mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 20,
      stats: {
        total_conversations: 1,
        drafts_count: 0,
        positive_count: 1,
        negative_count: 0,
      },
      results: [baseSummary],
    })
    vi.mocked(api.getChatbotConversationDetail).mockResolvedValue({
      ...baseSummary,
      admin_annotation: '',
      messages: [],
    })

    const router = await createTestRouter('/chatbot-conversations')
    const wrapper = mount(ChatbotConversationsTab, {
      global: { plugins: [router], stubs: globalStubs },
    })

    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('agent@test.fr')
    })

    await wrapper.find('.hover-row').trigger('click')

    await vi.waitFor(() => {
      expect(wrapper.find('.dsfr-modal-stub').exists()).toBe(true)
      expect(router.currentRoute.value.path).toBe('/chatbot-conversations/test-conv-1')
    })

    const modalId = wrapper.find('.conv-modal-id')
    expect(modalId.exists()).toBe(true)
    expect(modalId.text()).toContain('test-conv-1')

    const closeBtn = wrapper.findAll('.dsfr-modal-stub button').find((b) => b.text().trim() === 'Fermer')
    expect(closeBtn).toBeDefined()
    await closeBtn!.trigger('click')

    await vi.waitFor(() => {
      expect(wrapper.find('.dsfr-modal-stub').exists()).toBe(false)
      expect(router.currentRoute.value.path).toBe('/chatbot-conversations')
    })
  })

  it('ouvre automatiquement la modale si l’URL contient un ID de conversation', async () => {
    vi.mocked(api.getChatbotConversations).mockResolvedValue({
      count: 1,
      page: 1,
      page_size: 20,
      stats: {
        total_conversations: 1,
        drafts_count: 0,
        positive_count: 1,
        negative_count: 0,
      },
      results: [baseSummary],
    })
    vi.mocked(api.getChatbotConversationDetail).mockResolvedValue({
      ...baseSummary,
      admin_annotation: '',
      messages: [],
    })

    const router = await createTestRouter('/chatbot-conversations/test-conv-1')
    const wrapper = mount(ChatbotConversationsTab, {
      global: { plugins: [router], stubs: globalStubs },
    })

    await vi.waitFor(() => {
      expect(api.getChatbotConversationDetail).toHaveBeenCalledWith('test-conv-1')
      expect(wrapper.find('.dsfr-modal-stub').exists()).toBe(true)
      expect(wrapper.find('.conv-modal-id').text()).toContain('test-conv-1')
    })
  })
})
