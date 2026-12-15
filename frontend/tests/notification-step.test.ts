import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import NotificationStep from '../components/steps/Notification.vue'
import * as api from '../services/api'
import * as matomo from '../services/matomo'
import { useSuiviStore, type SuiviProcedure } from '../stores/suivi-procedure'
import { buildLaPosteSuiviUrl } from '../utils/procedure'

vi.mock('../services/matomo', () => ({
  trackAndOpenLink: vi.fn(),
  trackEvent: vi.fn(),
}))

vi.mock('../services/tracking', () => ({
  trackUserAction: vi.fn(),
}))

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>()
  return {
    ...actual,
    postResource: vi.fn(),
    patchResource: vi.fn(),
    fetchResource: vi.fn(),
  }
})

describe('Notification.vue & Suivi La Poste', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    vi.mocked(api.postResource).mockResolvedValue(null)
  })

  describe('buildLaPosteSuiviUrl', () => {
    it('retourne une URL La Poste avec le numéro nettoyé d’espaces et en majuscules', () => {
      expect(buildLaPosteSuiviUrl('1a 009 158 2038 0')).toBe(
        'https://www.laposte.fr/outils/suivre-vos-envois?code=1A00915820380'
      )
    })

    it('retourne une chaîne vide si aucun numéro n’est fourni', () => {
      expect(buildLaPosteSuiviUrl('')).toBe('')
      expect(buildLaPosteSuiviUrl('   ')).toBe('')
      expect(buildLaPosteSuiviUrl(null)).toBe('')
      expect(buildLaPosteSuiviUrl(undefined)).toBe('')
    })

    it('utilise une base URL personnalisée si fournie', () => {
      expect(buildLaPosteSuiviUrl('1A009', 'https://custom.laposte.fr/suivi')).toBe(
        'https://custom.laposte.fr/suivi?code=1A009'
      )
    })
  })

  describe('Composant Notification', () => {
    const makeSuivi = (
      trackingNumber = '',
      overrides: Partial<SuiviProcedure> = {}
    ): SuiviProcedure => ({
      etape_en_cours: 2,
      preuves_fournies: true,
      constatation_signee: true,
      lettre_signe: true,
      lettre_envoyee: true,
      lettre_envoyee_date: '2026-10-14',
      numero_suivi_lettre: trackingNumber,
      copie_archives: false,
      ar_recu: false,
      ar_statut: '',
      ar_presentation_date: '',
      montant_fixe: false,
      arrete_redige: false,
      titre_recette_emis: false,
      notification_sanction_envoyee: false,
      notification_abandon_envoyee: false,
      decision_poursuite: '',
      souhaite_notifier_abandon: null,
      montant_amende: null,
      motif_abandon: '',
      date_recouvrement_effective: '',
      nettoyage_fait: null,
      nettoyage_par: '',
      observations_internes: '',
      titre_recette_confirme: false,
      montant_recouvre: false,
      dossier_archive: false,
      identification_reussie: true,
      laposte_statut_code: '',
      laposte_statut_libelle: '',
      laposte_statut_date: null,
      laposte_est_final: false,
      laposte_derniere_synchro: null,
      laposte_erreur: '',
      ...overrides,
    })

    const defaultStubs = {
      DsfrAlert: true,
      DsfrButton: true,
      DsfrInput: true,
      DsfrSelect: {
        name: 'DsfrSelect',
        props: ['modelValue', 'label', 'options', 'defaultUnselectedText'],
        template: '<select />',
      },
      ListeActions: {
        template:
          '<div><slot name="extra-lettre_envoyee" /><slot name="extra-ar_recu" /></div>',
      },
    }

    it('affiche le lien de suivi La Poste lorsque le numéro est renseigné', async () => {
      const wrapper = mount(NotificationStep, {
        props: {
          suivi: makeSuivi('1A00915820380'),
          lettreInfoUrl: '/api/lettre-info/1',
          constatationId: 1,
        },
        global: {
          stubs: defaultStubs,
        },
      })

      const link = wrapper.find('a[href*="laposte.fr"]')
      expect(link.exists()).toBe(true)
      expect(link.attributes('href')).toBe(
        'https://www.laposte.fr/outils/suivre-vos-envois?code=1A00915820380'
      )
      expect(link.attributes('target')).toBe('_blank')

      await link.trigger('click')
      expect(matomo.trackEvent).toHaveBeenCalledWith('Procédures', 'Suivi_Recommande_LaPoste')
    })

    it('masque le lien La Poste si aucun numéro n’est renseigné', () => {
      const wrapper = mount(NotificationStep, {
        props: {
          suivi: makeSuivi(''),
          lettreInfoUrl: '/api/lettre-info/1',
          constatationId: 1,
        },
        global: {
          stubs: defaultStubs,
        },
      })

      const link = wrapper.find('a[href*="laposte.fr"]')
      expect(link.exists()).toBe(false)
      expect(wrapper.find('[data-testid="laposte-status-box"]').exists()).toBe(false)
    })

    it('affiche le conseil de conservation pour les archives et ne propose plus la case copie_archives', () => {
      const wrapper = mount(NotificationStep, {
        props: {
          suivi: makeSuivi(''),
          lettreInfoUrl: '/api/lettre-info/1',
          constatationId: 1,
        },
        global: {
          stubs: {
            DsfrButton: true,
            DsfrInput: true,
            DsfrSelect: true,
          },
        },
      })

      expect(wrapper.text()).toContain(
        'Pensez à conserver une copie de tous les documents pour vos archives.'
      )
      const listeActions = wrapper.findComponent({ name: 'ListeActions' })
      const actions = listeActions.props('actions') as any[]
      expect(actions.some((a) => a.id === 'copie_archives')).toBe(false)
    })

    it('affiche l’encart Statut La Poste en cas de succès', () => {
      const wrapper = mount(NotificationStep, {
        props: {
          suivi: makeSuivi('1A00915820380', {
            laposte_statut_code: 'DI1',
            laposte_statut_libelle: 'Votre courrier a été distribué.',
            laposte_statut_date: '2026-10-16T10:00:00Z',
            laposte_est_final: true,
            ar_statut: 'distribue',
          }),
          lettreInfoUrl: '/api/lettre-info/1',
          constatationId: 1,
        },
        global: {
          stubs: defaultStubs,
        },
      })

      const box = wrapper.find('[data-testid="laposte-status-box"]')
      expect(box.exists()).toBe(true)
      expect(box.text()).toContain('Suivi automatique La Poste')
      expect(box.text()).toContain('Votre courrier a été distribué.')
      expect(box.text()).toContain('16/10/2026')
    })

    it.each([
      [
        'format_invalide',
        'Format de numéro non reconnu par La Poste (11 à 15 caractères attendus).',
      ],
      [
        'introuvable',
        'Suivi non disponible pour le moment (envoi récent, de plus de 60 jours ou numéro à vérifier).',
      ],
      [
        'indisponible',
        'Service La Poste momentanément indisponible, réessayez plus tard.',
      ],
    ])('affiche le message pédagogique pour l’erreur %s', (errorCode, expectedMessage) => {
      const wrapper = mount(NotificationStep, {
        props: {
          suivi: makeSuivi('1A00915820380', {
            laposte_est_final: true,
            laposte_erreur: errorCode,
          }),
          lettreInfoUrl: '/api/lettre-info/1',
          constatationId: 1,
        },
        global: {
          stubs: defaultStubs,
        },
      })

      const errEl = wrapper.find('[data-testid="laposte-error"]')
      expect(errEl.exists()).toBe(true)
      expect(errEl.text()).toContain(expectedMessage)
    })

    it('déclenche refreshLaPosteTracking avec force: true au clic sur Actualiser et informe des champs modifiés', async () => {
      const suiviStore = useSuiviStore()
      const spy = vi.spyOn(suiviStore, 'refreshLaPosteTracking').mockResolvedValue({
        laposte_statut_code: 'DI1',
        laposte_statut_libelle: 'Distribué au destinataire',
        laposte_est_final: true,
        laposte_erreur: '',
        ar_statut: 'distribue',
        ar_presentation_date: '2026-12-04',
        ar_recu: true,
      })

      const suivi = makeSuivi('1A00915820380', {
        laposte_est_final: true,
        ar_statut: 'refuse',
        ar_presentation_date: '2026-11-10',
      })
      const wrapper = mount(NotificationStep, {
        props: {
          suivi,
          lettreInfoUrl: '/api/lettre-info/1',
          constatationId: 42,
        },
        global: {
          stubs: defaultStubs,
        },
      })

      const btn = wrapper.find('[data-testid="laposte-refresh-btn"]')
      expect(btn.exists()).toBe(true)
      await btn.trigger('click')
      await flushPromises()

      expect(spy).toHaveBeenCalledWith(42, { force: true })
      expect(suivi.ar_statut).toBe('distribue')
      expect(suivi.ar_presentation_date).toBe('2026-12-04')
      expect(wrapper.find('[data-testid="laposte-status-info"]').text()).toContain(
        'Distribué au destinataire'
      )
      const updatedInfo = wrapper.find('[data-testid="laposte-updated-info"]')
      expect(updatedInfo.exists()).toBe(true)
      expect(updatedInfo.text()).toContain("statut de l'accusé réception")
      expect(updatedInfo.text()).toContain('date de présentation')
    })

    it('permet de remettre le statut ar_statut à non sélectionné et affiche l’aide contextuelle', async () => {
      const suivi = makeSuivi('')
      const wrapper = mount(NotificationStep, {
        props: {
          suivi,
          lettreInfoUrl: '/api/lettre-info/1',
          constatationId: 1,
        },
        global: {
          stubs: defaultStubs,
        },
      })

      const select = wrapper.find('[data-testid="ar-statut-select"]')
      expect(select.exists()).toBe(true)
      const options = select.findAll('option').map((o) => ({
        text: o.text(),
        value: o.attributes('value'),
        disabled: o.attributes('disabled') !== undefined,
      }))
      expect(options).toEqual([
        { text: 'Non sélectionné', value: '', disabled: false },
        { text: 'Distribué', value: 'distribue', disabled: false },
        { text: 'Refusé', value: 'refuse', disabled: false },
        { text: 'Non réclamé', value: 'non_reclame', disabled: false },
        { text: 'NPAI', value: 'npai', disabled: false },
      ])
      expect(wrapper.find('[data-testid="ar-statut-hint"]').exists()).toBe(false)

      const expectedHints: Record<string, string> = {
        distribue: 'Remis au destinataire au 1er passage ou retiré au guichet',
        refuse: 'Le destinataire a refusé le pli lors de la présentation',
        non_reclame:
          "Pli avisé mais non retiré au bureau de poste dans le délai imparti (retourné à l'expéditeur)",
        npai: "N'habite pas à l'adresse indiquée, ou adresse incorrecte / incomplète",
      }

      for (const [statut, expectedHint] of Object.entries(expectedHints)) {
        await wrapper.setProps({ suivi: makeSuivi('', { ar_statut: statut }) })
        const hint = wrapper.find('[data-testid="ar-statut-hint"]')
        expect(hint.exists()).toBe(true)
        expect(hint.text()).toBe(expectedHint)
      }
    })
  })
})
