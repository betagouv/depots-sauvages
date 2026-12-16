import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ModaleClotureAnticipee from '../components/procedures/ModaleClotureAnticipee.vue'
import * as api from '../services/api'
import { createEmptySuivi, isSuiviStepUnlocked, useSuiviStore } from '../stores/suivi-procedure'

vi.mock('../services/api', async () => ({
  ...(await vi.importActual('../services/api')),
  fetchResource: vi.fn(),
  patchResource: vi.fn(),
}))

const monter = (props = {}) =>
  mount(ModaleClotureAnticipee, {
    props: { opened: true, cloture: false, constatationId: 12, ...props },
    global: {
      stubs: {
        DsfrModal: {
          props: ['title', 'actions'],
          template:
            '<div><h1>{{ title }}</h1><slot /><button v-for="a in actions" :key="a.label" @click="a.onClick">{{ a.label }}</button></div>',
        },
      },
    },
  })

const cliquer = (wrapper: ReturnType<typeof monter>, label: string) =>
  wrapper
    .findAll('button')
    .find((b) => b.text() === label)!
    .trigger('click')

describe('Modale de clôture avant la fin', () => {
  it('exige un motif', async () => {
    const wrapper = monter()
    await cliquer(wrapper, 'Clôturer et archiver')
    expect(wrapper.text()).toContain('Choisissez un motif pour clôturer le dossier.')
    expect(wrapper.emitted('confirmer')).toBeUndefined()
  })

  it('transmet le motif et les précisions', async () => {
    const wrapper = monter()
    await wrapper.find('#motif-cloture-doublon').trigger('click')
    await wrapper.find('textarea').setValue(' Voir le dossier 8 ')
    await cliquer(wrapper, 'Clôturer et archiver')
    expect(wrapper.emitted('confirmer')).toEqual([
      [{ motif: 'doublon', precisions: 'Voir le dossier 8' }],
    ])
  })

  it("rappelle d'informer l'auteur si la lettre est partie, sauf en cas de décès", async () => {
    expect(monter().text()).not.toContain("modèle de notification d'abandon")
    const wrapper = monter({ lettreEnvoyee: true })
    expect(wrapper.text()).toContain("modèle de notification d'abandon")
    await wrapper.find('#motif-cloture-auteur_decede').trigger('click')
    expect(wrapper.text()).not.toContain("modèle de notification d'abandon")
  })

  it('confirme la clôture et l’archivage', () => {
    const wrapper = monter({ cloture: true })
    expect(wrapper.find('h1').text()).toBe('La procédure est clôturée et archivée')
  })
})

describe('Enregistrement de la clôture avant la fin', () => {
  const changes = { cloture_anticipee_motif: 'test', dossier_archive: true }

  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it("ne modifie le dossier qu'une fois la réponse du serveur reçue", async () => {
    const store = useSuiviStore()
    const suivi = store.getOrCreateSuivi('12')
    vi.mocked(api.patchResource).mockRejectedValueOnce({ status: 500 })
    await expect(store.saveSuivi('12', 12, { changes })).rejects.toBeTruthy()
    expect(suivi.cloture_anticipee_motif).toBe('')

    vi.mocked(api.patchResource).mockResolvedValueOnce({ modified: '2026-12-16T10:00:00Z' })
    await store.saveSuivi('12', 12, { changes })
    expect(store.procedures['12']).toMatchObject(changes)

    // Nothing left for the autosave to send
    await store.saveSuivi('12', 12)
    expect(api.patchResource).toHaveBeenCalledTimes(2)
  })

  it('verrouille toutes les étapes', () => {
    const suivi = { ...createEmptySuivi(), cloture_anticipee_motif: 'test' }
    expect(isSuiviStepUnlocked(suivi, 1, { auteurIdentifie: true })).toBe(false)
  })
})
