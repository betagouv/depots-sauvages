import ProceduresTab from '@/components/backoffice/ProceduresTab.vue'
import { useBackofficeStore } from '@/stores/backoffice'
import { render, fireEvent } from '@testing-library/vue'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

const createTestRouter = async (initialPath = '/procedures-liste') => {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      {
        path: '/procedures-liste',
        component: { template: '<div />' },
      },
    ],
  })
  await router.push(initialPath)
  await router.isReady()
  return router
}

describe('ProceduresTab search', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    setActivePinia(createPinia())
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.restoreAllMocks()
  })

  it('does not hide backend results when search matches without accents, by email or by ID', async () => {
    const router = await createTestRouter('/procedures-liste?search=dupre')
    const store = useBackofficeStore()
    vi.spyOn(store, 'fetchProcedures').mockResolvedValue(undefined)
    store.procedures = [
      {
        id: 42,
        commune: 'Étampes',
        date_constat: '2026-06-27',
        constatant_role: 'Maire',
        volume_depot: '1m3',
        volume_m3: 1,
        nature_terrain: [],
        ceci_est_un_test: false,
        user_email: 'j.dupre@mairie.fr',
        agent: 'Géraldine Dupré',
        auteur_identifie: false,
        besoin_accompagnement: false,
        suivi_procedure: {
          etape_en_cours: 1,
          statut_traitement: 'Nouveau',
          personne_assignee: null,
        } as any,
      } as any,
    ]
    store.totalProceduresCount = 1

    const { getByText } = render(ProceduresTab, {
      global: {
        plugins: [router],
        stubs: { DsfrPagination: true },
      },
    })

    expect(getByText('Étampes')).toBeTruthy()
    expect(getByText('Géraldine Dupré')).toBeTruthy()
    expect(getByText('#42')).toBeTruthy()
  })

  it('debounces router.replace when typing in search input and keeps focus', async () => {
    const router = await createTestRouter('/procedures-liste')
    const replaceSpy = vi.spyOn(router, 'replace')
    const store = useBackofficeStore()
    vi.spyOn(store, 'fetchProcedures').mockResolvedValue(undefined)

    const { getByLabelText } = render(ProceduresTab, {
      global: {
        plugins: [router],
        stubs: { DsfrPagination: true },
      },
    })

    const input = getByLabelText('Rechercher') as HTMLInputElement
    input.focus()
    expect(document.activeElement).toBe(input)

    await fireEvent.update(input, 'd')
    await fireEvent.update(input, 'du')
    await fireEvent.update(input, 'dup')

    expect(replaceSpy).not.toHaveBeenCalled()
    expect(document.activeElement).toBe(input)

    vi.advanceTimersByTime(250)
    expect(replaceSpy).toHaveBeenCalledTimes(1)
    expect(replaceSpy).toHaveBeenCalledWith({ query: { search: 'dup' } })
    expect(document.activeElement).toBe(input)
  })
})
