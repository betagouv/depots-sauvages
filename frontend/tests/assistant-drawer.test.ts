import { createTestingPinia } from '@pinia/testing'
import { mount } from '@vue/test-utils'
import { nextTick, reactive, ref } from 'vue'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { axe } from 'vitest-axe'
import AssistantDrawer from '../components/AssistantDrawer.vue'
import { getChatbotUserKey, useChatbotSession } from '../composables/useChatbotSession'
import { CHAT_FEEDBACK_KEY_PREFIX, CHAT_STORAGE_KEY_PREFIX } from '../constants/chatbotPrompts'
import * as api from '../services/api'
import { useUserStore } from '../stores/user'

const route = reactive({ path: '/se-preparer', fullPath: '/se-preparer' })
const routerPush = vi.fn()

vi.mock('vue-router', () => ({
  useRoute: () => route,
  useRouter: () => ({ push: routerPush }),
}))

vi.mock('../services/api', async () => {
  const actual = await vi.importActual('../services/api')
  return {
    ...actual,
    sendChatbotFeedback: vi.fn(),
  }
})

// Shared mutable mocks for @ai-sdk/vue
const mockSendMessage = vi.fn()
const mockStop = vi.fn()
const mockClearError = vi.fn()
const mockMessages = ref<any[]>([])
const mockStatus = ref<'ready' | 'submitted' | 'streaming' | 'error'>('ready')
const mockError = ref<any>(undefined)
let capturedTransportOptions: any = null

vi.mock('ai', async () => {
  const actual = await vi.importActual<typeof import('ai')>('ai')
  return {
    ...actual,
    DefaultChatTransport: class MockDefaultChatTransport {
      constructor(opts: any) {
        capturedTransportOptions = opts
      }
    },
  }
})

vi.mock('@ai-sdk/vue', () => ({
  useChat: (opts: any) => {
    if (opts?.messages !== undefined) {
      mockMessages.value = opts.messages
    }
    return {
      id: ref('chat-1'),
      messages: mockMessages,
      status: mockStatus,
      error: mockError,
      sendMessage: mockSendMessage,
      stop: mockStop,
      clearError: mockClearError,
      regenerate: vi.fn(),
      resumeStream: vi.fn(),
      addToolOutput: vi.fn(),
      addToolApprovalResponse: vi.fn(),
    }
  },
}))

const globalStubs = {
  RouterLink: {
    props: ['to'],
    template: '<a :href="to"><slot /></a>',
  },
  LoginInvitation: { template: '<div class="login-invitation-stub">Connexion</div>' },
  VolumeGuideModal: {
    props: ['opened', 'currentVolumeM3'],
    template: '<div v-if="opened" class="volume-modal-stub"></div>',
  },
}

describe('useChatbotSession & AssistantDrawer', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
    mockMessages.value = []
    mockStatus.value = 'ready'
    mockError.value = undefined
    capturedTransportOptions = null
    route.path = '/se-preparer'
    route.fullPath = '/se-preparer'
  })

  it('scope localStorage par utilisateur et isole l’historique entre agents', async () => {
    const pinia = createTestingPinia({ stubActions: false })
    const userStore = useUserStore(pinia)

    const key1 = getChatbotUserKey({
      is_authenticated: true,
      proconnect_enabled: true,
      email: 'agent1@commune.fr',
    })
    const key2 = getChatbotUserKey({
      is_authenticated: true,
      proconnect_enabled: true,
      email: 'agent2@commune.fr',
    })
    expect(key1).toBeTruthy()
    expect(key2).toBeTruthy()
    expect(key1).not.toBe(key2)

    localStorage.setItem(
      `${CHAT_STORAGE_KEY_PREFIX}_${key1}`,
      JSON.stringify([{ id: 'm1', role: 'user', parts: [{ type: 'text', text: 'Msg Agent 1' }] }])
    )
    localStorage.setItem(
      `${CHAT_STORAGE_KEY_PREFIX}_${key2}`,
      JSON.stringify([{ id: 'm2', role: 'user', parts: [{ type: 'text', text: 'Msg Agent 2' }] }])
    )

    userStore.userInfo = {
      is_authenticated: true,
      proconnect_enabled: true,
      email: 'agent1@commune.fr',
    }

    const wrapper = mount(AssistantDrawer, {
      props: { isOpen: true },
      global: { plugins: [pinia], stubs: globalStubs },
    })

    expect(wrapper.text()).toContain('Msg Agent 1')
    expect(wrapper.text()).not.toContain('Msg Agent 2')

    // Changement d'agent sur poste partagé
    userStore.userInfo = {
      is_authenticated: true,
      proconnect_enabled: true,
      email: 'agent2@commune.fr',
    }
    await nextTick()

    expect(wrapper.text()).toContain('Msg Agent 2')
    expect(wrapper.text()).not.toContain('Msg Agent 1')
    wrapper.unmount()
  })

  it('synchronise conversationId depuis le header X-Conversation-Id', async () => {
    const pinia = createTestingPinia({ stubActions: false })
    const userStore = useUserStore(pinia)
    userStore.userInfo = {
      is_authenticated: true,
      proconnect_enabled: true,
      email: 'agent@commune.fr',
    }

    const session = useChatbotSession()
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response('', {
        status: 200,
        headers: { 'X-Conversation-Id': 'server-uuid-999' },
      })
    )

    await capturedTransportOptions.fetch('/api/chatbot/chat/', { method: 'POST' })
    expect(session.conversationId.value).toBe('server-uuid-999')
    fetchSpy.mockRestore()
  })

  it('persiste feedbackMap et effectue un rollback si sendChatbotFeedback échoue', async () => {
    const pinia = createTestingPinia({ stubActions: false })
    const userStore = useUserStore(pinia)
    userStore.userInfo = {
      is_authenticated: true,
      proconnect_enabled: true,
      email: 'agent@commune.fr',
    }
    const userKey = getChatbotUserKey(userStore.userInfo)!

    const session = useChatbotSession()
    vi.mocked(api.sendChatbotFeedback).mockRejectedValueOnce(new Error('Network error'))

    await session.toggleFeedback('msg-42', 'up')

    expect(session.feedbackMap.value['msg-42']).toBeUndefined()
    expect(localStorage.getItem(`${CHAT_FEEDBACK_KEY_PREFIX}_${userKey}`)).toBeNull()
  })

  it('corrige la coquille, bloque la double soumission en status=submitted, gère maxlength=2000 et expose stop()', async () => {
    const pinia = createTestingPinia({ stubActions: false })
    const userStore = useUserStore(pinia)
    userStore.userInfo = {
      is_authenticated: true,
      proconnect_enabled: true,
      email: 'agent@commune.fr',
    }

    const wrapper = mount(AssistantDrawer, {
      props: { isOpen: true },
      global: { plugins: [pinia], stubs: globalStubs },
    })

    expect(wrapper.text()).toContain('Stop Dépôt Sauvage')
    expect(wrapper.text()).not.toContain('Stop Dépot Sauvage')
    expect(wrapper.text()).toContain(
      'Cet assistant IA est expérimental, en cas de doute sur une de ses réponses, n’hésitez pas à nous contacter via'
    )

    const textarea = wrapper.find('#assistant-chat-input')
    expect(textarea.attributes('maxlength')).toBe('2000')
    expect(wrapper.find('label[for="assistant-chat-input"].fr-sr-only').exists()).toBe(true)

    await textarea.setValue('Bonjour assistant')
    expect(wrapper.text()).toContain('17 / 2000')

    // Passage à status='submitted' -> doit bloquer la soumission et afficher le bouton Stop
    mockStatus.value = 'submitted'
    await nextTick()

    const stopBtn = wrapper.find('button[aria-label="Arrêter la génération"]')
    expect(stopBtn.exists()).toBe(true)
    expect(wrapper.find('[role="status"][aria-live="polite"]').exists()).toBe(true)

    await wrapper.find('form').trigger('submit')
    expect(mockSendMessage).not.toHaveBeenCalled()

    await stopBtn.trigger('click')
    expect(mockStop).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })

  it('affiche des messages d’erreur contextualisés avec role="alert"', async () => {
    const pinia = createTestingPinia({ stubActions: false })
    const userStore = useUserStore(pinia)
    userStore.userInfo = {
      is_authenticated: true,
      proconnect_enabled: true,
      email: 'agent@commune.fr',
    }

    mockError.value = { statusCode: 429, message: 'Too many requests' }

    const wrapper = mount(AssistantDrawer, {
      props: { isOpen: true },
      global: { plugins: [pinia], stubs: globalStubs },
    })

    const alert = wrapper.find('[role="alert"]')
    expect(alert.exists()).toBe(true)
    expect(alert.text()).toContain('trop de messages')
    wrapper.unmount()
  })

  it('gère Escape, focus initial et restauration du focus à la fermeture, et garde le drawer ouvert sur lien interne', async () => {
    const pinia = createTestingPinia({ stubActions: false })
    const userStore = useUserStore(pinia)
    userStore.userInfo = {
      is_authenticated: true,
      proconnect_enabled: true,
      email: 'agent@commune.fr',
    }

    mockMessages.value = [
      {
        id: 'a-1',
        role: 'assistant',
        parts: [{ type: 'text', text: 'Voir [la page se préparer](/se-preparer).' }],
      },
    ]

    const triggerBtn = document.createElement('button')
    triggerBtn.textContent = 'Assistant IA'
    document.body.appendChild(triggerBtn)
    triggerBtn.focus()

    const wrapper = mount(AssistantDrawer, {
      attachTo: document.body,
      props: { isOpen: false },
      global: { plugins: [pinia], stubs: globalStubs },
    })

    await wrapper.setProps({ isOpen: true })
    await nextTick()
    await nextTick()

    expect(document.activeElement?.id).toBe('assistant-chat-input')

    // Clic sur lien interne -> navigue via router sans fermer le drawer
    const internalLink = wrapper.find('.message-rendered-markdown a[href="/se-preparer"]')
    expect(internalLink.exists()).toBe(true)
    await internalLink.trigger('click')
    expect(routerPush).toHaveBeenCalledWith('/se-preparer')
    expect(wrapper.emitted('close')).toBeFalsy()

    // Appui sur Escape -> émet close et restaure le focus à la fermeture
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    expect(wrapper.emitted('close')).toBeTruthy()

    await wrapper.setProps({ isOpen: false })
    await nextTick()
    await nextTick()
    expect(document.activeElement).toBe(triggerBtn)

    wrapper.unmount()
    triggerBtn.remove()
  })

  it('clearChat réinitialise messages, feedbackMap et appliedDraftsMap', async () => {
    const pinia = createTestingPinia({ stubActions: false })
    const userStore = useUserStore(pinia)
    userStore.userInfo = {
      is_authenticated: true,
      proconnect_enabled: true,
      email: 'agent@commune.fr',
    }
    route.path = '/constatation'
    route.fullPath = '/constatation'

    mockMessages.value = [
      {
        id: 'a-draft',
        role: 'assistant',
        parts: [
          { type: 'text', text: 'Voici votre brouillon.' },
          {
            type: 'tool-input-available',
            toolCallId: 'tc-1',
            toolName: 'propose_constatation_draft',
            input: {
              typesDepot: ['Gravats'],
              natureTerrain: ['domaine public'],
            },
          },
        ],
      },
    ]

    const wrapper = mount(AssistantDrawer, {
      props: { isOpen: true },
      global: { plugins: [pinia], stubs: globalStubs },
    })

    const applyBtn = wrapper
      .findAll('button')
      .find((b) => b.text().includes('Mettre à jour le formulaire'))
    expect(applyBtn).toBeDefined()
    await applyBtn!.trigger('click')
    await nextTick()
    expect(wrapper.text()).toContain('Formulaire mis à jour ✓')

    const clearBtn = wrapper.find('button[aria-label="Nouvelle conversation"]')
    expect(clearBtn.exists()).toBe(true)
    await clearBtn.trigger('click')
    await nextTick()

    expect(mockStop).toHaveBeenCalled()
    expect(mockClearError).toHaveBeenCalled()
    expect(wrapper.text()).not.toContain('Formulaire mis à jour ✓')

    // Si on réaffiche le même toolCallId après clearChat, il ne doit plus apparaître comme déjà appliqué
    mockMessages.value = [
      {
        id: 'a-draft-2',
        role: 'assistant',
        parts: [
          { type: 'text', text: 'Nouveau brouillon.' },
          {
            type: 'tool-input-available',
            toolCallId: 'tc-1',
            toolName: 'propose_constatation_draft',
            input: { typesDepot: ['Gravats'] },
          },
        ],
      },
    ]
    await nextTick()
    expect(wrapper.text()).toContain('Mettre à jour le formulaire')
    expect(wrapper.text()).not.toContain('Formulaire mis à jour ✓')
    wrapper.unmount()
  })

  it('respecte les critères automatiques d’accessibilité (axe-core)', async () => {
    const pinia = createTestingPinia({ stubActions: false })
    const userStore = useUserStore(pinia)
    userStore.userInfo = {
      is_authenticated: true,
      proconnect_enabled: true,
      email: 'agent@commune.fr',
    }

    mockMessages.value = [
      {
        id: 'u-1',
        role: 'user',
        parts: [{ type: 'text', text: 'Question sur un dépôt sauvage' }],
      },
      {
        id: 'a-1',
        role: 'assistant',
        parts: [{ type: 'text', text: 'Réponse structurée avec [lien](/se-preparer).' }],
      },
    ]

    const wrapper = mount(AssistantDrawer, {
      props: { isOpen: true },
      global: { plugins: [pinia], stubs: globalStubs },
    })

    const results = await axe(wrapper.element)
    expect(results.violations).toHaveLength(0)
    wrapper.unmount()
  })
})
