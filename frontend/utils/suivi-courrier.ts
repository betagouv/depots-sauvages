import dayjs from 'dayjs'
import type { SuiviProcedure } from '../stores/suivi-procedure'
import { calculateContradictoire } from './procedure'

export type SituationCourrier =
  'en_acheminement' | 'en_garde' | 'distribue' | 'non_reclame' | 'refuse' | 'npai'

export type ModeSaisie = 'laposte' | 'manuel'

export interface BadgeCourrier {
  type: 'new' | 'success' | 'info' | 'warning' | 'error'
  label: string
}

const LAPOSTE_HISTORY_DAYS = 60

const HELD_CODES = ['MD3', 'AG1']

export const STATUT_LABELS: Record<string, string> = {
  distribue: 'Distribué',
  refuse: 'Refusé',
  non_reclame: 'Non réclamé',
  npai: 'Adresse incorrecte',
}

export const BADGES: Record<SituationCourrier, BadgeCourrier> = {
  en_acheminement: { type: 'new', label: "En cours d'acheminement" },
  en_garde: { type: 'new', label: 'En garde à La Poste' },
  distribue: { type: 'success', label: 'Distribué' },
  non_reclame: { type: 'info', label: 'Non réclamé' },
  refuse: { type: 'info', label: 'Refusé' },
  npai: { type: 'warning', label: 'Adresse incorrecte' },
}

type SuiviCourrier = Pick<SuiviProcedure, 'ar_statut' | 'ar_presentation_date'> &
  Partial<SuiviProcedure>

export const isCourrierEnGarde = (suivi: Partial<SuiviProcedure>) =>
  !suivi.laposte_est_final && HELD_CODES.includes(suivi.laposte_statut_code ?? '')

export const hasLaPosteInfo = (suivi: Partial<SuiviProcedure>) =>
  Boolean(suivi.numero_suivi_lettre?.trim() && suivi.laposte_statut_code)

export const isOlderThanHistory = (date?: string | null) =>
  Boolean(date) && dayjs().diff(dayjs(date), 'day') >= LAPOSTE_HISTORY_DAYS

export const isSuiviEnCours = (suivi: Partial<SuiviProcedure>) =>
  Boolean(
    suivi.laposte_statut_code &&
      !suivi.laposte_est_final &&
      !isOlderThanHistory(suivi.lettre_envoyee_date)
  )

/** La Poste will never tell what happened next. */
export const isSuiviInterrompu = (suivi: SuiviCourrier) =>
  hasLaPosteInfo(suivi) &&
  !suivi.laposte_est_final &&
  (suivi.laposte_erreur === 'introuvable' || isOlderThanHistory(suivi.lettre_envoyee_date))

/**
 * What La Poste gives is never editable, even out of its 60-day history: removing the number is
 * the only way to take over. Manual input is kept when the final event has no readable reason.
 */
export const getModeSaisie = (suivi: SuiviCourrier): ModeSaisie => {
  if (!hasLaPosteInfo(suivi)) return 'manuel'
  if (!suivi.laposte_est_final) return 'laposte'
  const complete =
    suivi.ar_statut === 'npai' || Boolean(suivi.ar_statut && suivi.ar_presentation_date)
  return complete ? 'laposte' : 'manuel'
}

export const getSituationCourrier = (suivi: SuiviCourrier): SituationCourrier | null => {
  if (suivi.ar_statut in BADGES) return suivi.ar_statut as SituationCourrier
  if (!hasLaPosteInfo(suivi) || suivi.laposte_est_final) return null
  return isCourrierEnGarde(suivi) ? 'en_garde' : 'en_acheminement'
}

export const formatShortDate = (date?: string | null) => (date ? dayjs(date).format('DD/MM/YYYY') : '')

export const getMessageStatut = (suivi: SuiviCourrier): string => {
  if (isSuiviInterrompu(suivi)) {
    return "C'est la dernière information connue : La Poste ne suit plus ce courrier."
  }
  const date = suivi.ar_presentation_date ? ` le ${formatShortDate(suivi.ar_presentation_date)}` : ''
  switch (getSituationCourrier(suivi)) {
    case 'en_acheminement':
      return "Le courrier est en route. Vous n'avez rien à faire pour le moment."
    case 'en_garde':
      return "Le courrier n'a pas encore été retiré. La Poste le conserve 15 jours."
    case 'distribue':
      return `Le courrier a été remis${date}.`
    case 'non_reclame':
      return "Le courrier n'a pas été retiré. Il sera retourné à l'adresse d'expédition."
    case 'refuse':
      return `Le destinataire a refusé le courrier${date}.`
    case 'npai':
      return "Le courrier n'a pas pu être remis : l'adresse est incorrecte ou incomplète."
    default:
      return ''
  }
}

export interface InfoContradictoire {
  type: 'info' | 'success' | 'warning'
  titre: string
  message: string
}

const PAS_DEMARRE = "Le délai de contradictoire n'a pas encore démarré."

const getMessagePasDemarre = (suivi: SuiviCourrier): string => {
  if (suivi.ar_statut)
    return 'Renseignez la date de début du contradictoire pour calculer le délai.'
  if (isSuiviInterrompu(suivi)) {
    return "Pour calculer le délai, saisissez manuellement le statut et la date indiqués sur l'accusé de réception."
  }
  const manualOnly = hasLaPosteInfo(suivi)
    ? getModeSaisie(suivi) === 'manuel'
    : Boolean(suivi.laposte_erreur)
  if (manualOnly) {
    return 'Renseignez manuellement le statut et la date de début pour calculer le délai.'
  }
  switch (getSituationCourrier(suivi)) {
    case 'en_garde':
      return "Le courrier n'a pas encore été retiré : le délai de contradictoire de 10 jours ne peut pas encore démarrer. S'il est retiré, le délai partira du jour du retrait. Sinon, il sera compté depuis la première présentation."
    case 'en_acheminement':
      return 'Il démarrera selon le sort du courrier : remis, refusé ou non réclamé.'
    default:
      return "Renseignez le numéro de suivi, ou le statut de l'accusé de réception et la date de début, pour calculer le délai."
  }
}

export const getInfoContradictoire = (suivi: SuiviCourrier): InfoContradictoire => {
  if (suivi.ar_statut === 'npai') {
    return {
      type: 'warning',
      titre: PAS_DEMARRE,
      message:
        "Le délai de contradictoire ne peut pas commencer sans notification à l'auteur. Si c'est possible, recherchez une autre adresse, puis renvoyez une lettre d'information en recommandé.",
    }
  }
  if (!suivi.ar_statut || !suivi.ar_presentation_date) {
    return { type: 'info', titre: PAS_DEMARRE, message: getMessagePasDemarre(suivi) }
  }
  const { dateFin, dateDecision, isExpired } = calculateContradictoire(suivi.ar_presentation_date)
  const messages: Record<string, string> = {
    distribue: `L'auteur présumé peut apporter ses observations jusqu'au ${dateFin} inclus. Vous pouvez décider de la suite à partir du ${dateDecision}.`,
    non_reclame: `Le délai est compté depuis la première présentation, le ${formatShortDate(suivi.ar_presentation_date)}. Par précaution, attendez le retour de l'accusé de réception avant de décider des poursuites et conservez-le pour preuve.`,
    refuse: `Le refus n'arrête pas la procédure : le délai de 10 jours court jusqu'au ${dateFin} inclus. Vous pouvez décider de la suite à partir du ${dateDecision}.`,
  }
  return {
    type: isExpired ? 'success' : 'info',
    titre: isExpired
      ? `Le délai de contradictoire est terminé depuis le ${dateFin}. Vous pouvez décider de la suite.`
      : `Le délai de contradictoire se termine le ${dateFin}.`,
    message: messages[suivi.ar_statut] ?? '',
  }
}
