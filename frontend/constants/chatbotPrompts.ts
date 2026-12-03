export const MAX_USER_MESSAGE_CHARS = 2000

export const CHAT_STORAGE_KEY_PREFIX = 'stopdepotsauvage_chatbot_history_v1'
export const CHAT_CONV_ID_KEY_PREFIX = 'stopdepotsauvage_chatbot_conversation_id_v1'
export const CHAT_FEEDBACK_KEY_PREFIX = 'stopdepotsauvage_chatbot_feedback_v1'

export const LEGACY_CHAT_STORAGE_KEYS = [
  'protectenvi_chatbot_history_v1',
  'protectenvi_chatbot_conversation_id_v1',
] as const

export function getWelcomeMessage(path: string, proceduresCount: number): string {
  if (path.includes('suivi-procedure')) {
    return "Bonjour ! J'ai chargé le contexte de votre dossier en cours. Que souhaitez-vous vérifier (délais contradictoires, modèle de courrier, amende) ?"
  }
  if (path.includes('constatation')) {
    return "Bonjour ! Je reste ouvert à vos côtés pendant votre constatation pour lever vos doutes ponctuels (photos, preuves, volume, terrain public/privé)."
  }
  if (path.includes('se-preparer') || proceduresCount === 0) {
    return "Bonjour ! Je vous aide à préparer votre commune avant un premier cas, à vérifier si une situation est éligible ou à identifier un auteur."
  }
  return "Bonjour ! Je suis à vos côtés pour qualifier vos situations, sécuriser vos procédures et évaluer les amendes administratives."
}

export function getQuickPrompts(path: string, proceduresCount: number): string[] {
  if (path.includes('suivi-procedure')) {
    return [
      'Quelle est la prochaine étape à réaliser sur ce dossier ?',
      'Comment calculer le montant de l’amende administrative ?',
      'Mon courrier est revenu en pli non réclamé : que faire ?',
    ]
  }

  if (path.includes('constatation')) {
    return [
      'Des photos prises avec mon téléphone suffisent-elles ?',
      'Comment estimer le volume des déchets (m³) ?',
      'Quelle différence entre domaine public et terrain privé ?',
    ]
  }

  if (path.includes('se-preparer') || proceduresCount === 0) {
    return [
      'Comment identifier l’auteur d’un dépôt (indices, caméras, témoignage) ?',
      'Comment préparer ma commune avant d’avoir un premier cas ?',
      'Mon cas est-il éligible à la procédure administrative ?',
      'Qui est habilité à constater et signer le rapport ?',
    ]
  }

  return [
    'Comment identifier l’auteur d’un dépôt (indices, témoignage, plaque d’immatriculation) ?',
    'Artisan ou propriétaire : qui est responsable du dépôt ?',
    'Où en sont mes dossiers et quelles sont les priorités ?',
  ]
}
