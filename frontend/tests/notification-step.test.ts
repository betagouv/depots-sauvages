import { flushPromises, mount } from '@vue/test-utils'
import dayjs from 'dayjs'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { reactive } from 'vue'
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
      DsfrAlert: {
        props: ['title', 'type'],
        template: '<div :data-type="type">{{ title }} <slot /></div>',
      },
      DsfrButton: true,
      DsfrInput: {
        props: ['modelValue'],
        emits: ['update:modelValue'],
        template:
          `<input :value="modelValue" @input="$emit('update:modelValue', $event.target.value)" />`,
      },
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
            DsfrInput: {
        props: ['modelValue'],
        emits: ['update:modelValue'],
        template:
          `<input :value="modelValue" @input="$emit('update:modelValue', $event.target.value)" />`,
      },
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

    const mountStep = (suivi: SuiviProcedure) =>
      mount(NotificationStep, {
        props: { suivi, lettreInfoUrl: '/api/lettre-info/1', constatationId: 42 },
        global: { stubs: defaultStubs },
      })
    const daysAgo = (days: number) => dayjs().subtract(days, 'day').format('YYYY-MM-DD')
    const display = (date: string, days = 0) => dayjs(date).add(days, 'day').format('DD/MM/YYYY')

    it('affiche les informations de La Poste en lecture seule', () => {
      const start = daysAgo(3)
      const wrapper = mountStep(
        makeSuivi('1A00915820380', {
          laposte_statut_code: 'DI1',
          laposte_est_final: true,
          ar_statut: 'distribue',
          ar_presentation_date: start,
        })
      )
      expect(wrapper.find('[data-testid="suivi-lecture"]').text()).toContain(display(start))
      expect(wrapper.find('[data-testid="suivi-saisie"]').exists()).toBe(false)
      const period = wrapper.find('[data-testid="contradictoire"]').text()
      expect(period).toContain(`se termine le ${display(start, 10)}`)
      expect(period).toContain(`à partir du ${display(start, 11)}`)
    })

    it('n’annonce aucun délai pendant la garde', () => {
      const wrapper = mountStep(
        makeSuivi('1A00915820380', {
          lettre_envoyee_date: daysAgo(7),
          laposte_statut_code: 'AG1',
        })
      )
      expect(wrapper.find('[data-testid="suivi-statut"]').text()).toContain('En garde à La Poste')
      expect(wrapper.find('[data-testid="suivi-lecture"]').text()).toContain('Pas encore connue')
      const period = wrapper.find('[data-testid="contradictoire"]').text()
      expect(period).toContain("n'a pas encore démarré")
      expect(period).not.toMatch(/\d{2}\/\d{2}\/\d{4}/)
    })

    it.each([
      [10, 'se termine le'],
      [11, 'est terminé depuis le'],
    ])('au jour J+%i, le délai %s', (days, expected) => {
      const wrapper = mountStep(
        makeSuivi('', { ar_statut: 'distribue', ar_presentation_date: daysAgo(days) })
      )
      expect(wrapper.find('[data-testid="contradictoire"]').text()).toContain(expected)
    })

    it.each([
      ['format_invalide', 'Numéro de suivi non reconnu'],
      ['introuvable', 'La Poste ne trouve pas ce numéro'],
      ['indisponible', 'La Poste ne répond pas'],
    ])('explique l’erreur %s et laisse la saisie manuelle', (errorCode, expectedMessage) => {
      const wrapper = mountStep(makeSuivi('1A00915820380', { laposte_erreur: errorCode }))
      expect(wrapper.find('[data-testid="laposte-error"]').text()).toContain(expectedMessage)
      expect(wrapper.find('[data-testid="suivi-saisie"]').exists()).toBe(true)
    })

    it.each([
      [{ laposte_statut_code: 'DI1', laposte_est_final: true, ar_statut: 'distribue', ar_presentation_date: daysAgo(70) }, false],
      [{ laposte_statut_code: 'AG1' }, true],
    ])('après 60 jours, n’ouvre jamais la saisie manuelle', (overrides, interrompu) => {
      const wrapper = mountStep(
        makeSuivi('1A00915820380', { lettre_envoyee_date: daysAgo(75), ...overrides })
      )
      expect(wrapper.find('[data-testid="suivi-lecture"]').exists()).toBe(true)
      expect(wrapper.find('[data-testid="suivi-saisie"]').exists()).toBe(false)
      expect(wrapper.text().includes("indiqués sur l'accusé de réception")).toBe(interrompu)
    })

    it.each([
      ['vidé', ''],
      ['remplacé', '1A00915820399'],
    ])('efface les informations quand on quitte le champ %s, sans toucher à l’accusé', async (_, nouveauNumero) => {
      const suivi = reactive(
        makeSuivi('1A00915820380', {
          laposte_statut_code: 'RE1',
          laposte_est_final: true,
          ar_statut: 'npai',
          ar_recu: true,
        })
      )
      const wrapper = mountStep(suivi)
      const champ = wrapper.find('input[placeholder^="ex. :"]')

      await champ.setValue(nouveauNumero)
      expect(suivi.numero_suivi_lettre).toBe('1A00915820380')
      expect(suivi.ar_statut).toBe('npai')

      await champ.trigger('blur')
      await flushPromises()
      expect(suivi.numero_suivi_lettre).toBe(nouveauNumero)
      expect(suivi.ar_statut).toBe('')
      expect(suivi.ar_recu).toBe(true)
      expect(wrapper.find('[data-testid="suivi-saisie"]').exists()).toBe(true)
    })

    it('ne perd rien si le numéro est retapé à l’identique', async () => {
      const suivi = reactive(
        makeSuivi('1A00915820380', {
          laposte_statut_code: 'DI1',
          laposte_est_final: true,
          ar_statut: 'distribue',
          ar_presentation_date: daysAgo(70),
        })
      )
      const champ = mountStep(suivi).find('input[placeholder^="ex. :"]')
      await champ.setValue('')
      await champ.setValue('1A00915820380')
      await champ.trigger('blur')
      await flushPromises()
      expect(suivi.ar_statut).toBe('distribue')
    })

    it('remplace la saisie par la réponse de La Poste et annonce le résultat', async () => {
      const suiviStore = useSuiviStore()
      const spy = vi.spyOn(suiviStore, 'refreshLaPosteTracking').mockResolvedValue({
        laposte_statut_code: 'DI1',
        laposte_est_final: true,
        ar_statut: 'distribue',
        ar_presentation_date: '2026-12-04',
      })
      const suivi = reactive(
        makeSuivi('1A00915820380', {
          laposte_est_final: true,
          ar_statut: 'refuse',
          ar_presentation_date: '2026-11-10',
        })
      )
      const wrapper = mountStep(suivi)
      await wrapper.find('[data-testid="laposte-refresh-btn"]').trigger('click')
      await flushPromises()

      expect(spy).toHaveBeenCalledWith(42, { force: true })
      expect(suivi.ar_statut).toBe('distribue')
      expect(suivi.ar_presentation_date).toBe('2026-12-04')
      expect(suivi.ar_recu).toBe(false)
      expect(wrapper.find('[role="status"]').text()).toBe('Suivi actualisé : Distribué.')
    })

    it.each([
      ['distribue', 'Date de remise ou de retrait'],
      ['refuse', 'Date du refus'],
      ['non_reclame', 'Date de première présentation'],
    ])('précise la date attendue pour le statut %s', (statut, expectedHint) => {
      const wrapper = mountStep(makeSuivi('', { ar_statut: statut }))
      expect(wrapper.find('[data-testid="date-debut-aide"]').text()).toContain(expectedHint)
    })

    it('masque la date de début quand l’adresse est incorrecte', () => {
      const wrapper = mountStep(makeSuivi('', { ar_statut: 'npai' }))
      expect(wrapper.find('[data-testid="date-debut-aide"]').exists()).toBe(false)
      expect(wrapper.find('[data-testid="contradictoire"]').text()).toContain(
        'recherchez une autre adresse'
      )
    })
  })
})
