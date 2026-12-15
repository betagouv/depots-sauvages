import { createTestingPinia } from '@pinia/testing'
import { mount } from '@vue/test-utils'
import { nextTick, reactive } from 'vue'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import BackofficePage from '../pages/backoffice.vue'
import { useBackofficeStore } from '../stores/backoffice'

const route = reactive({
  path: '/chatbot-config',
  params: {} as Record<string, string>,
  query: {},
  meta: { tab: 'chatbot' } as Record<string, unknown>,
})

vi.mock('vue-router', () => ({
  useRoute: () => route,
  useRouter: () => ({ push: vi.fn() }),
}))

const stubs = {
  DashboardTab: true,
  ProceduresTab: true,
  DetailTab: true,
  UsersTab: true,
  ProConnectConfigTab: true,
  ChatbotConfigTab: true,
  ChatbotConversationsTab: true,
}

describe('BackofficePage - chargement conditionnel par onglet', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('ne déclenche pas fetchProcedures pour les onglets chatbot et chatbot-conversations', () => {
    for (const tab of ['chatbot', 'chatbot-conversations', 'users', 'proconnect']) {
      route.meta = { tab }
      const pinia = createTestingPinia({ stubActions: true })
      const store = useBackofficeStore(pinia)
      const wrapper = mount(BackofficePage, {
        global: { plugins: [pinia], stubs },
      })

      expect(store.fetchProcedures).not.toHaveBeenCalled()
      expect(store.fetchDashboardStats).not.toHaveBeenCalled()
      wrapper.unmount()
    }
  })

  it('déclenche fetchDashboardStats pour dashboard sans écraser les procédures sur list et detail', () => {
    route.meta = { tab: 'list' }
    const piniaList = createTestingPinia({ stubActions: true })
    const storeList = useBackofficeStore(piniaList)
    const wList = mount(BackofficePage, { global: { plugins: [piniaList], stubs } })
    expect(storeList.fetchProcedures).not.toHaveBeenCalled()
    expect(storeList.fetchDashboardStats).not.toHaveBeenCalled()
    wList.unmount()

    route.meta = { tab: 'detail' }
    const piniaDetail = createTestingPinia({ stubActions: true })
    const storeDetail = useBackofficeStore(piniaDetail)
    const wDetail = mount(BackofficePage, { global: { plugins: [piniaDetail], stubs } })
    expect(storeDetail.fetchProcedures).not.toHaveBeenCalled()
    expect(storeDetail.fetchDashboardStats).not.toHaveBeenCalled()
    wDetail.unmount()

    route.meta = { tab: 'dashboard' }
    const piniaDash = createTestingPinia({ stubActions: true })
    const storeDash = useBackofficeStore(piniaDash)
    const wDash = mount(BackofficePage, { global: { plugins: [piniaDash], stubs } })
    expect(storeDash.fetchDashboardStats).toHaveBeenCalledTimes(1)
    expect(storeDash.fetchProcedures).not.toHaveBeenCalled()
    wDash.unmount()
  })

  it('charge les stats lors de la navigation dynamique de chatbot vers dashboard', async () => {
    route.meta = { tab: 'chatbot' }
    const pinia = createTestingPinia({ stubActions: true })
    const store = useBackofficeStore(pinia)
    const wrapper = mount(BackofficePage, { global: { plugins: [pinia], stubs } })

    expect(store.fetchDashboardStats).not.toHaveBeenCalled()
    expect(store.fetchProcedures).not.toHaveBeenCalled()

    route.meta = { tab: 'dashboard' }
    await nextTick()

    expect(store.fetchDashboardStats).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })
})
