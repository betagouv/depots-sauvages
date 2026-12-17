import dayjs from 'dayjs'
import type { SuiviProcedure } from '../stores/suivi-procedure'
import { LA_POSTE_SUIVI_BASE_URL } from '../services/config'

export interface ContradictoireInfo {
  dateFin: string | null
  dateDecision: string | null
  joursRestants: number
  isExpired: boolean
}

/**
 * Calculates contradictory period details. The start day does not count and the 10th day
 * still belongs to the author, so a decision is possible from the 11th day only.
 * @param debut start date of the contradictory period (ISO string)
 */
export const calculateContradictoire = (debut: string | null | undefined): ContradictoireInfo => {
  if (!debut) {
    return { dateFin: null, dateDecision: null, joursRestants: 0, isExpired: false }
  }
  const fin = dayjs(debut).add(10, 'day').startOf('day')
  const joursRestants = fin.diff(dayjs().startOf('day'), 'day')
  return {
    dateFin: fin.format('DD/MM/YYYY'),
    dateDecision: fin.add(1, 'day').format('DD/MM/YYYY'),
    joursRestants,
    isExpired: joursRestants < 0,
  }
}

/** "recherche_adresse" only pauses the procedure: a new letter starts the notification again. */
export const isDecisionPrise = (suivi: Partial<SuiviProcedure>) =>
  ['sanction', 'abandon'].includes(suivi.decision_poursuite ?? '')

/** No contradictory period without notification: an incorrect address never holds the decision. */
export const isContradictoireEnCours = (suivi: Partial<SuiviProcedure>) =>
  suivi.ar_statut !== 'npai' &&
  Boolean(suivi.ar_presentation_date) &&
  !calculateContradictoire(suivi.ar_presentation_date).isExpired

export const buildLaPosteSuiviUrl = (
  numeroSuivi: string | null | undefined,
  baseUrl: string = LA_POSTE_SUIVI_BASE_URL
): string => {
  const numero = (numeroSuivi || '').replace(/\s/g, '').toUpperCase()
  return numero ? `${baseUrl}?code=${encodeURIComponent(numero)}` : ''
}
