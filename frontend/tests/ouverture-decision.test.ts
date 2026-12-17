import dayjs from 'dayjs'
import { describe, expect, it } from 'vitest'
import {
  createEmptySuivi,
  isSuiviStepUnlocked,
  type SuiviProcedure,
} from '../stores/suivi-procedure'
import { getModeSaisie } from '../utils/suivi-courrier'

const ilYA = (jours: number) => dayjs().subtract(jours, 'day').format('YYYY-MM-DD')

const makeSuivi = (overrides: Partial<SuiviProcedure> = {}): SuiviProcedure => ({
  ...createEmptySuivi(),
  preuves_fournies: true,
  constatation_signee: true,
  lettre_signe: true,
  lettre_envoyee: true,
  lettre_envoyee_date: ilYA(20),
  numero_suivi_lettre: '1A00915820380',
  ar_recu: true,
  ...overrides,
})

const decisionOuverte = (overrides: Partial<SuiviProcedure>) =>
  isSuiviStepUnlocked(makeSuivi(overrides), 3, { auteurIdentifie: true })

const FINAL = { laposte_statut_code: 'DI1', laposte_est_final: true }

describe('Ouverture de « Décider des poursuites »', () => {
  it.each(['distribue', 'refuse', 'non_reclame'])(
    'statut %s : ouverte au lendemain de la fin du délai seulement',
    (ar_statut) => {
      expect(decisionOuverte({ ...FINAL, ar_statut, ar_presentation_date: ilYA(10) })).toBe(false)
      expect(decisionOuverte({ ...FINAL, ar_statut, ar_presentation_date: ilYA(11) })).toBe(true)
    }
  )

  it('adresse incorrecte : ouverte sans délai, même si une ancienne date subsiste', () => {
    expect(decisionOuverte({ ar_statut: 'npai' })).toBe(true)
    expect(decisionOuverte({ ar_statut: 'npai', ar_presentation_date: ilYA(2) })).toBe(true)
  })

  it('attend l’accusé de réception', () => {
    expect(
      decisionOuverte({
        ...FINAL,
        ar_statut: 'distribue',
        ar_presentation_date: ilYA(15),
        ar_recu: false,
      })
    ).toBe(false)
    expect(decisionOuverte({ ar_statut: 'npai', ar_recu: false })).toBe(false)
  })

  it('ne bloque pas si La Poste ne donne pas la date d’envoi', () => {
    expect(
      decisionOuverte({
        ...FINAL,
        ar_statut: 'distribue',
        ar_presentation_date: ilYA(15),
        lettre_envoyee_date: null,
      })
    ).toBe(true)
  })

  it('ne referme pas une décision déjà prise', () => {
    expect(
      decisionOuverte({
        ar_statut: 'distribue',
        ar_presentation_date: ilYA(2),
        decision_poursuite: 'sanction',
      })
    ).toBe(true)
  })

  it('attend La Poste même si l’accusé est déjà coché', () => {
    const enGarde = { laposte_statut_code: 'AG1', lettre_envoyee_date: ilYA(7) }
    expect(getModeSaisie(makeSuivi({ ...enGarde, ar_recu: false }))).toBe('laposte')
    expect(getModeSaisie(makeSuivi(enGarde))).toBe('laposte')
    expect(decisionOuverte(enGarde)).toBe(false)
  })
})
