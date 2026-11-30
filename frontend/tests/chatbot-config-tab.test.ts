import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ChatbotConfigTab from '../components/backoffice/ChatbotConfigTab.vue'
import * as api from '../services/api'

vi.mock('../services/api', () => ({
  getChatbotConfig: vi.fn(),
  updateChatbotConfig: vi.fn(),
  testChatbotConnection: vi.fn(),
}))

const confirmModalStub = {
  props: ['opened', 'title', 'message', 'confirmButtonLabel', 'cancelButtonLabel'],
  emits: ['close', 'confirm'],
  template: `
    <div v-if="opened" role="dialog" class="confirm-modal-stub">
      <p>{{ title }}</p>
      <button type="button" @click="$emit('confirm')">{{ confirmButtonLabel }}</button>
      <button type="button" @click="$emit('close')">{{ cancelButtonLabel }}</button>
    </div>
  `,
}

describe('ChatbotConfigTab.vue', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('affiche les données chargées depuis l’API', async () => {
    vi.mocked(api.getChatbotConfig).mockResolvedValue({
      id: 1,
      provider: 'openrouter',
      model: 'deepseek/deepseek-chat',
      base_url: 'https://openrouter.ai/api/v1',
      timeout: 40,
      system_prompt: 'Prompt de test initial',
      has_api_key: true,
      api_key_masked: 'sk-o••••••••6789',
      default_system_prompt: 'Prompt par défaut officiel',
    })

    const wrapper = mount(ChatbotConfigTab, {
      global: { stubs: { ConfirmModal: confirmModalStub } },
    })

    await vi.waitFor(() => {
      expect(wrapper.find('#chatbot-provider').exists()).toBe(true)
    })

    const select = wrapper.find('#chatbot-provider').element as HTMLSelectElement
    expect(select.value).toBe('openrouter')

    const modelInput = wrapper.find('#chatbot-model').element as HTMLInputElement
    expect(modelInput.value).toBe('deepseek/deepseek-chat')

    const textarea = wrapper.find('#chatbot-system-prompt').element as HTMLTextAreaElement
    expect(textarea.value).toBe('Prompt de test initial')

    const toggleKeyBtn = wrapper.find('button[aria-label="Afficher la clé d’API"]')
    expect(toggleKeyBtn.exists()).toBe(true)
    expect(toggleKeyBtn.attributes('aria-pressed')).toBe('false')
    await toggleKeyBtn.trigger('click')
    expect(toggleKeyBtn.attributes('aria-label')).toBe('Afficher la clé d’API')
    expect(toggleKeyBtn.attributes('aria-pressed')).toBe('true')
  })

  it('permet de restaurer le prompt par défaut', async () => {
    vi.mocked(api.getChatbotConfig).mockResolvedValue({
      id: 1,
      provider: 'mock',
      model: '',
      timeout: 40,
      system_prompt: 'Prompt modifié',
      default_system_prompt: 'Prompt par défaut officiel',
    })

    const wrapper = mount(ChatbotConfigTab, {
      global: { stubs: { ConfirmModal: confirmModalStub } },
    })
    await vi.waitFor(() => {
      expect(wrapper.find('#chatbot-system-prompt').exists()).toBe(true)
    })

    const restoreBtn = wrapper
      .findAll('button')
      .find((b) => b.text().includes('Restaurer prompt initial'))
    expect(restoreBtn).toBeDefined()
    await restoreBtn!.trigger('click')

    const textarea = wrapper.find('#chatbot-system-prompt').element as HTMLTextAreaElement
    expect(textarea.value).toBe('Prompt par défaut officiel')
  })

  it('met à jour le modèle et l’URL lors du changement de fournisseur', async () => {
    vi.mocked(api.getChatbotConfig).mockResolvedValue({
      id: 1,
      provider: 'openrouter',
      model: 'deepseek/deepseek-v4-flash-latest',
      base_url: 'https://openrouter.ai/api/v1',
      timeout: 40,
      system_prompt: 'Prompt',
    })

    const wrapper = mount(ChatbotConfigTab, {
      global: { stubs: { ConfirmModal: confirmModalStub } },
    })
    await vi.waitFor(() => {
      expect(wrapper.find('#chatbot-provider').exists()).toBe(true)
    })

    await wrapper.find('#chatbot-provider').setValue('albert')
    expect((wrapper.find('#chatbot-model').element as HTMLInputElement).value).toBe(
      'mistral-small-3-2-24b-instruct-2506'
    )
    expect((wrapper.find('#chatbot-base-url').element as HTMLInputElement).value).toBe(
      'https://albert.api.etalab.gouv.fr/v1'
    )

    await wrapper.find('#chatbot-provider').setValue('mistral')
    expect((wrapper.find('#chatbot-model').element as HTMLInputElement).value).toBe(
      'mistral-large-latest'
    )
    expect((wrapper.find('#chatbot-base-url').element as HTMLInputElement).value).toBe(
      'https://api.mistral.ai/v1'
    )
  })

  it('appelle updateChatbotConfig lors de la sauvegarde et resynchronise le formulaire', async () => {
    vi.mocked(api.getChatbotConfig).mockResolvedValue({
      id: 1,
      provider: 'mock',
      model: '',
      base_url: '',
      timeout: 40,
      system_prompt: 'Prompt original',
      default_system_prompt: 'Prompt original',
    })
    vi.mocked(api.updateChatbotConfig).mockResolvedValue({
      id: 1,
      provider: 'mistral',
      model: 'mistral-large-latest',
      base_url: 'https://api.mistral.ai/v1',
      timeout: 40,
      system_prompt: 'Prompt mis à jour',
    })

    const wrapper = mount(ChatbotConfigTab, {
      global: { stubs: { ConfirmModal: confirmModalStub } },
    })
    await vi.waitFor(() => {
      expect(wrapper.find('#chatbot-provider').exists()).toBe(true)
    })

    await wrapper.find('#chatbot-provider').setValue('mistral')
    await wrapper.find('#chatbot-system-prompt').setValue('Prompt mis à jour')

    const saveBtn = wrapper.findAll('button').find((b) => b.text().includes('Enregistrer'))
    expect(saveBtn).toBeDefined()
    await saveBtn!.trigger('click')

    expect(api.updateChatbotConfig).toHaveBeenCalledWith(
      expect.objectContaining({
        provider: 'mistral',
        model: 'mistral-large-latest',
        base_url: 'https://api.mistral.ai/v1',
        system_prompt: 'Prompt mis à jour',
      })
    )

    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('À jour')
    })
  })

  it('permet de supprimer la clé API via ConfirmModal et envoie clear_api_key', async () => {
    vi.mocked(api.getChatbotConfig).mockResolvedValue({
      id: 1,
      provider: 'openrouter',
      model: 'deepseek/deepseek-chat',
      base_url: 'https://openrouter.ai/api/v1',
      timeout: 40,
      system_prompt: 'Prompt',
      has_api_key: true,
      api_key_masked: 'sk-o••••••••1234',
    })
    vi.mocked(api.updateChatbotConfig).mockResolvedValue({
      id: 1,
      provider: 'openrouter',
      model: 'deepseek/deepseek-chat',
      base_url: 'https://openrouter.ai/api/v1',
      timeout: 40,
      system_prompt: 'Prompt',
      has_api_key: false,
      api_key_masked: '',
    })

    const wrapper = mount(ChatbotConfigTab, {
      global: { stubs: { ConfirmModal: confirmModalStub } },
    })
    await vi.waitFor(() => {
      expect(wrapper.find('#chatbot-provider').exists()).toBe(true)
    })

    const clearBtn = wrapper
      .findAll('button')
      .find((b) => b.text().includes("Effacer la clé d'API enregistrée"))
    expect(clearBtn).toBeDefined()
    await clearBtn!.trigger('click')

    const confirmBtn = wrapper.find('.confirm-modal-stub button')
    expect(confirmBtn.exists()).toBe(true)
    await confirmBtn.trigger('click')

    const saveBtn = wrapper.findAll('button').find((b) => b.text().includes('Enregistrer'))
    await saveBtn!.trigger('click')

    expect(api.updateChatbotConfig).toHaveBeenCalledWith(
      expect.objectContaining({
        clear_api_key: true,
      })
    )
  })

  it('affiche les erreurs DRF structurées lors de la sauvegarde', async () => {
    vi.mocked(api.getChatbotConfig).mockResolvedValue({
      id: 1,
      provider: 'openrouter',
      model: 'deepseek/deepseek-chat',
      base_url: 'https://openrouter.ai/api/v1',
      timeout: 25,
      system_prompt: 'Prompt',
    })
    vi.mocked(api.updateChatbotConfig).mockRejectedValue({
      timeout: ['Le timeout ne peut pas dépasser 25 secondes.'],
    })

    const wrapper = mount(ChatbotConfigTab, {
      global: { stubs: { ConfirmModal: confirmModalStub } },
    })
    await vi.waitFor(() => {
      expect(wrapper.find('#chatbot-timeout').exists()).toBe(true)
    })

    await wrapper.find('#chatbot-timeout').setValue(15)
    const saveBtn = wrapper.findAll('button').find((b) => b.text().includes('Enregistrer'))
    await saveBtn!.trigger('click')

    await vi.waitFor(() => {
      const alert = wrapper.find('[role="alert"]')
      expect(alert.exists()).toBe(true)
      expect(alert.text()).toContain('Le timeout ne peut pas dépasser 25 secondes.')
    })
  })

  it('appelle testChatbotConnection lors du clic sur le bouton de test', async () => {
    vi.mocked(api.getChatbotConfig).mockResolvedValue({
      id: 1,
      provider: 'openrouter',
      model: 'deepseek/deepseek-chat',
      timeout: 40,
      system_prompt: 'Prompt',
      has_api_key: true,
      api_key_masked: 'sk-o••••••••',
    })
    vi.mocked(api.testChatbotConnection).mockResolvedValue({
      success: true,
      message: 'Connexion réussie',
      latency_ms: 120,
      sample_reply: 'pong',
    })

    const wrapper = mount(ChatbotConfigTab, {
      global: { stubs: { ConfirmModal: confirmModalStub } },
    })
    await vi.waitFor(() => {
      expect(wrapper.find('#chatbot-provider').exists()).toBe(true)
    })

    const testBtn = wrapper.findAll('button').find((b) => b.text().includes('Tester la connexion'))
    expect(testBtn).toBeDefined()
    await testBtn!.trigger('click')

    expect(api.testChatbotConnection).toHaveBeenCalledWith(
      expect.objectContaining({
        provider: 'openrouter',
        model: 'deepseek/deepseek-chat',
      })
    )

    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('Connexion réussie !')
    })
  })
})
