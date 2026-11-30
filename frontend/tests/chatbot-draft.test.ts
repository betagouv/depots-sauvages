import { createTestingPinia } from '@pinia/testing'
import { mount } from '@vue/test-utils'
import { reactive } from 'vue'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  applyMappedDraftToConstatation,
  mapToolDraftToConstatation,
  useChatbotDraft,
} from '../composables/useChatbotDraft'
import ConstatationFormPage from '../pages/constatation-form.vue'
import * as api from '../services/api'
import { useConstatationStore } from '../stores/constatation'
import { useUserStore } from '../stores/user'
import { createEmptyConstatation } from '../types/constatation'

const route = reactive({ path: '/', fullPath: '/', params: {} as Record<string, string> })
const routerPush = vi.fn()
const routerReplace = vi.fn()

vi.mock('vue-router', () => ({
  useRoute: () => route,
  useRouter: () => ({
    push: routerPush,
    replace: routerReplace,
    currentRoute: { value: route },
  }),
}))

vi.mock('../services/api', async () => {
  const actual = await vi.importActual('../services/api')
  return {
    ...actual,
    createResource: vi.fn(),
    updateResource: vi.fn(),
    fetchResource: vi.fn(),
    getUserInfo: vi.fn(),
  }
})

describe('mapToolDraftToConstatation', () => {
  it('normalise natureTerrain et filtre typesDepot contre les options canoniques', () => {
    const mapped = mapToolDraftToConstatation({
      commune: '  Lyon  ',
      localisationDepot: 'Chemin rural 4',
      volumeM3: '4.5',
      volumeDepot: 'Entre 3 et 10m3',
      natureTerrain: ['domaine public', 'propriété privée', 'forêt domaniale', 'valeur inconnue'],
      typesDepot: ['gravats', 'pneu', 'déchets verts', 'electromenager', 'déchet imaginaire'],
      auteurIdentifie: false,
      precisionsDepot: 'Dépôt près de la haie',
    })

    expect(mapped.commune).toBe('Lyon')
    expect(mapped.localisationDepot).toBe('Chemin rural 4')
    expect(mapped.volumeM3).toBe(4.5)
    expect(mapped.volumeDepot).toBe('Entre 3 et 10m3')
    expect(mapped.natureTerrain).toEqual(['Terrain public', 'Terrain privé', 'Forêt domaniale'])
    expect(mapped.typesDepot).toEqual(['Gravats', 'Pneus', 'Déchets verts', 'Électroménager'])
    expect(mapped.auteurIdentifie).toBe(false)
    expect(mapped.precisionsDepot).toBe('Dépôt près de la haie')
  })
})

describe('applyMappedDraftToConstatation', () => {
  it('n’écrase aucun champ déjà saisi sur le formulaire, y compris volumeM3', () => {
    const formData = createEmptyConstatation()
    formData.commune = 'Marseille'
    formData.localisationDepot = 'Rue existante'
    formData.volumeM3 = 12
    formData.typesDepot = ['Amiante']
    formData.natureTerrain = ['Terrain privé']
    formData.precisionsDepot = 'Observation initiale'
    formData.auteurIdentifie = true

    const mapped = mapToolDraftToConstatation({
      commune: 'Lyon',
      localisationDepot: 'Autre chemin',
      volumeM3: 2.5,
      typesDepot: ['Gravats', 'Amiante'],
      natureTerrain: ['domaine public'],
      precisionsDepot: 'Note IA',
      auteurIdentifie: false,
    })

    applyMappedDraftToConstatation(formData, mapped)

    expect(formData.commune).toBe('Marseille')
    expect(formData.localisationDepot).toBe('Rue existante')
    expect(formData.volumeM3).toBe(12)
    expect(formData.typesDepot).toEqual(['Amiante', 'Gravats'])
    expect(formData.natureTerrain).toEqual(['Terrain privé', 'Terrain public'])
    expect(formData.precisionsDepot).toBe('Observation initiale\nNote IA')
    expect(formData.auteurIdentifie).toBe(true)
  })
})

describe('useChatbotDraft + ConstatationStore pending flag', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    route.path = '/'
    route.fullPath = '/'
  })

  it('hors /constatation, resetStore() est toujours appelé avant d’appliquer le brouillon et marque hasPendingChatbotDraft', async () => {
    const pinia = createTestingPinia({ stubActions: false })
    const store = useConstatationStore(pinia)
    const userStore = useUserStore(pinia)
    userStore.userInfo = { is_authenticated: true, proconnect_enabled: true }

    // Simule un ancien dossier resté en mémoire dans le store
    store.currentId = 99
    store.lastSyncedModified = '2026-01-01T00:00:00Z'
    store.formData.commune = 'Ancienne Commune'
    store.formData.volumeM3 = 8

    vi.mocked(api.createResource).mockResolvedValue({ id: 123 })

    const { applyDraftAndRedirect } = useChatbotDraft()
    const onBeforeNavigate = vi.fn()

    await applyDraftAndRedirect(
      {
        commune: 'Nantes',
        volumeM3: 3,
        typesDepot: ['Gravats'],
        natureTerrain: ['domaine public'],
      },
      'tool-1',
      onBeforeNavigate
    )

    expect(store.currentId).toBe(123)
    expect(store.formData.commune).toBe('Nantes')
    expect(store.formData.volumeM3).toBe(3)
    expect(store.formData.natureTerrain).toEqual(['Terrain public'])
    expect(onBeforeNavigate).toHaveBeenCalledTimes(1)
    expect(routerPush).toHaveBeenCalledWith('/constatation/123')
  })

  it('sur /constatation, fusionne sans resetStore(), ne ferme pas le drawer et n’écrase pas volumeM3', async () => {
    route.path = '/constatation'
    route.fullPath = '/constatation'

    const pinia = createTestingPinia({ stubActions: false })
    const store = useConstatationStore(pinia)
    const userStore = useUserStore(pinia)
    userStore.userInfo = { is_authenticated: true, proconnect_enabled: true }

    store.formData.commune = 'Bordeaux'
    store.formData.volumeM3 = 7.5
    vi.mocked(api.createResource).mockResolvedValue({ id: 55 })

    const { applyDraftAndRedirect, appliedDraftsMap } = useChatbotDraft()
    const onBeforeNavigate = vi.fn()

    await applyDraftAndRedirect(
      {
        commune: 'Toulouse',
        volumeM3: 1.5,
        typesDepot: ['Pneus'],
        natureTerrain: ['propriété privée'],
      },
      'tool-2',
      onBeforeNavigate
    )

    expect(store.formData.commune).toBe('Bordeaux')
    expect(store.formData.volumeM3).toBe(7.5)
    expect(store.formData.typesDepot).toEqual(['Pneus'])
    expect(store.formData.natureTerrain).toEqual(['Terrain privé'])
    expect(appliedDraftsMap.value['tool-2']).toBe(true)
    expect(onBeforeNavigate).not.toHaveBeenCalled()
    expect(routerPush).not.toHaveBeenCalled()
  })

  it('consumePendingChatbotDraft() retourne true une seule fois puis false', () => {
    const pinia = createTestingPinia({ stubActions: false })
    const store = useConstatationStore(pinia)

    expect(store.consumePendingChatbotDraft()).toBe(false)
    store.markPendingChatbotDraft()
    expect(store.hasPendingChatbotDraft).toBe(true)
    expect(store.consumePendingChatbotDraft()).toBe(true)
    expect(store.hasPendingChatbotDraft).toBe(false)
    expect(store.consumePendingChatbotDraft()).toBe(false)
  })

  it('constatation-form.vue réinitialise un dossier résiduel sans flag pending, mais conserve un brouillon chatbot pending', async () => {
    route.path = '/constatation'
    route.fullPath = '/constatation'
    route.params = {}

    vi.mocked(api.getUserInfo).mockResolvedValue({
      is_authenticated: true,
      proconnect_enabled: true,
      first_name: 'Jean',
      last_name: 'Dupont',
    })

    const pinia = createTestingPinia({ stubActions: false })
    const store = useConstatationStore(pinia)
    store.formData.commune = 'Ancien Dossier'
    store.formData.volumeM3 = 10
    store.currentId = 42

    // 1. Sans flag hasPendingChatbotDraft -> doit appeler resetStore()
    const wrapper1 = mount(ConstatationFormPage, {
      global: {
        plugins: [pinia],
        stubs: {
          ConstatationForm: true,
          ConflictResolutionModal: true,
          LoginInvitation: true,
          PageLoader: true,
        },
      },
    })

    await vi.waitFor(() => {
      expect(store.currentId).toBeNull()
      expect(store.formData.commune).toBe('')
      expect(store.formData.volumeM3).toBeNull()
    })
    wrapper1.unmount()

    // 2. Avec flag hasPendingChatbotDraft -> doit préserver le brouillon chatbot
    store.formData.commune = 'Rennes'
    store.formData.volumeM3 = 3
    store.markPendingChatbotDraft()

    const wrapper2 = mount(ConstatationFormPage, {
      global: {
        plugins: [pinia],
        stubs: {
          ConstatationForm: true,
          ConflictResolutionModal: true,
          LoginInvitation: true,
          PageLoader: true,
        },
      },
    })

    await vi.waitFor(() => {
      expect(store.hasPendingChatbotDraft).toBe(false)
      expect(store.formData.commune).toBe('Rennes')
      expect(store.formData.volumeM3).toBe(3)
    })
    wrapper2.unmount()
  })
})
