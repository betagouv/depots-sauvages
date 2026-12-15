import DetailTab from '@/components/backoffice/DetailTab.vue'
import { useBackofficeStore } from '@/stores/backoffice'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import * as api from '@/services/api'

vi.mock('@/services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/services/api')>()
  return {
    ...actual,
    fetchResource: vi.fn(),
    patchResource: vi.fn(),
  }
})

const mockProcedure2977 = {
  id: 2977,
  commune: 'Milhaud',
  date_constat: '2026-11-30',
  constatant_role: 'Agent',
  volume_depot: '2m3',
  volume_m3: 2,
  nature_terrain: [],
  ceci_est_un_test: false,
  user_email: 'nordine.ibrahimi@milhaud.fr',
  agent: 'Nordine IBRAHIMI',
  auteur_identifie: true,
  besoin_accompagnement: false,
  suivi_procedure: {
    etape_en_cours: 4,
    statut_traitement: 'Ouvert',
    personne_assignee: null,
    notes_traitement: '',
  },
} as any

const stubs = {
  StepperTimeline: true,
  DetailTabGeneral: true,
  DetailTabDescription: true,
  DetailTabAuthor: true,
  DetailTabPrejudice: true,
  DetailTabDocuments: true,
  DetailTabPilotage: true,
  DetailTabObservations: true,
  DetailTabSuiviActions: true,
}

describe('DetailTab & backoffice store - chargement par ID', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('charge la procédure #2977 via API même si elle est absente de la page courante de store.procedures', async () => {
    vi.mocked(api.fetchResource).mockImplementation(async (url: string) => {
      if (url.includes('/backoffice-procedures/2977/')) {
        return mockProcedure2977
      }
      if (url.includes('/backoffice-staff/')) {
        return [{ id: 10, name: 'Anthony Gatti', email: 'anthony@example.com' }]
      }
      return []
    })

    const store = useBackofficeStore()
    store.procedures = []

    const wrapper = mount(DetailTab, {
      props: { selectedProcedureId: 2977 },
      global: { stubs },
    })

    await vi.waitFor(() => {
      expect(store.selectedProcedure?.id).toBe(2977)
    })

    expect(api.fetchResource).toHaveBeenCalledWith(expect.stringContaining('/backoffice-procedures/2977/'))
    expect(store.getProcedureById(2977)?.commune).toBe('Milhaud')
    expect(wrapper.text()).not.toContain('Veuillez sélectionner une procédure')
    wrapper.unmount()
  })

  it('permet de modifier le suivi sur une procédure chargée uniquement via selectedProcedure', async () => {
    vi.mocked(api.patchResource).mockResolvedValue({
      ...mockProcedure2977.suivi_procedure,
      statut_traitement: 'Résolu',
    })

    const store = useBackofficeStore()
    store.procedures = []
    store.selectedProcedure = structuredClone(mockProcedure2977)

    store.updateTraitement(2977, 'Résolu')

    await vi.waitFor(() => {
      expect(api.patchResource).toHaveBeenCalledWith(
        expect.stringContaining('/suivi-procedure/2977/'),
        expect.objectContaining({ statut_traitement: 'Résolu' })
      )
    })

    expect(store.selectedProcedure?.suivi_procedure.statut_traitement).toBe('Résolu')
  })
})
