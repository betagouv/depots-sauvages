export interface SimpleChatMessage {
  role: string
  text: string
}

/**
 * Computes up to 2 contextually relevant follow-up question chips
 * based on the latest exchange and full conversation history.
 *
 * Rules:
 * - Specific topics (vehicle/VHU/camera, artisan/mégot, private land, fine,
 *   contradictoire, preparation) take priority over generic identification.
 * - Never suggests "plaque d'immatriculation" unless a vehicle, camera or plate
 *   was mentioned in the exchange.
 * - Filters out both exact already-asked questions AND topics already answered
 *   in the conversation (e.g. smartphone photos, fine formula, ZPN).
 */
export function computeDynamicFollowUps(messages: SimpleChatMessage[]): string[] {
  const lastAssistant = [...messages].reverse().find((m) => m.role === 'assistant')
  if (!lastAssistant) return []

  const lastUser = [...messages].reverse().find((m) => m.role === 'user')
  const userText = lastUser ? lastUser.text.toLowerCase() : ''
  const assistantText = lastAssistant.text.toLowerCase()
  const combined = `${userText} ${assistantText}`

  const allConversation = messages.map((m) => m.text.toLowerCase()).join(' ')
  const askedQuestions = new Set(
    messages
      .filter((m) => m.role === 'user')
      .map((m) => m.text.trim().toLowerCase())
  )

  const isTopicAlreadyCovered = (candidate: string): boolean => {
    const c = candidate.toLowerCase()
    if (askedQuestions.has(c.trim())) return true
    if (
      c.includes('téléphone') &&
      (allConversation.includes('smartphone') ||
        (allConversation.includes('téléphone') && allConversation.includes('photo')))
    ) {
      return true
    }
    if (
      c.includes('formule de calcul') &&
      (allConversation.includes('250 €') || allConversation.includes('250€') || allConversation.includes('formule'))
    ) {
      return true
    }
    if (
      c.includes('police nationale') &&
      allConversation.includes('police nationale')
    ) {
      return true
    }
    if (
      c.includes('pli non réclamé') &&
      (allConversation.includes('pli avisé') || allConversation.includes('non réclamé'))
    ) {
      return true
    }
    return false
  }

  const pickFresh = (candidates: string[]) =>
    candidates.filter((q) => !isTopicAlreadyCovered(q)).slice(0, 2)

  // 0. Zero-PII refusal guard: never echo license plate suggestions after a PII refusal
  if (
    assistantText.includes('données personnelles') &&
    (assistantText.includes('ne peux pas') || assistantText.includes('confidenti'))
  ) {
    return pickFresh([
      'Quelles preuves joindre au rapport de constatation ?',
      'Comment se déroule le délai contradictoire de 10 jours ?',
    ])
  }

  // 1. Specific (user-driven): Vehicle / VHU / license plate / camera trap
  // Match on userText only so an assistant example ("indices, plaques...") does not trigger it
  if (
    userText.includes('véhicule') ||
    userText.includes('voiture') ||
    userText.includes('vhu') ||
    userText.includes('épave') ||
    userText.includes('carcasse') ||
    userText.includes('plaque') ||
    userText.includes('immatriculation') ||
    userText.includes('caméra') ||
    userText.includes('piège')
  ) {
    return pickFresh([
      'Comment obtenir l’identité du titulaire d’une plaque d’immatriculation ?',
      'Des photos prises avec mon téléphone suffisent-elles ?',
      'Comment appliquer le coefficient ×2 pour déchet dangereux ?',
    ])
  }

  // 2. Specific (user-driven): Contradictoire / délai asked explicitly by the user
  if (
    userText.includes('contradictoire') ||
    userText.includes('délai') ||
    userText.includes('mise en demeure') ||
    userText.includes('npai') ||
    userText.includes('pli avisé')
  ) {
    return pickFresh([
      'Que faire si le contrevenant ne répond pas après 10 jours ?',
      'Mon courrier est revenu en pli non réclamé : que faire ?',
      'Comment notifier l’amende au contrevenant ?',
    ])
  }

  // 2. Specific: Artisan / commanditaire / mégots
  if (
    combined.includes('artisan') ||
    combined.includes('commanditaire') ||
    combined.includes('mégot')
  ) {
    return pickFresh([
      'Des photos prises avec mon téléphone suffisent-elles ?',
      'Quelles preuves joindre au rapport de constatation ?',
      'Comment se déroule le délai contradictoire de 10 jours ?',
    ])
  }

  // 3. Specific: Private property
  if (combined.includes('propriété privée') || combined.includes('terrain privé')) {
    return pickFresh([
      'Le maire peut-il agir sur un terrain privé ?',
      'Faut-il mettre en demeure le propriétaire du terrain ?',
      'Quelles preuves joindre au rapport de constatation ?',
    ])
  }

  // 4. Specific: Fine / astreinte
  if (combined.includes('amende') || combined.includes('astreinte') || combined.includes('15 000')) {
    return pickFresh([
      'Comment notifier l’amende au contrevenant ?',
      'Quelle est la formule de calcul de l’amende ?',
      'Que faire si le contrevenant ne paie pas l’amende ?',
    ])
  }

  // 5. Specific: Contradictoire / mise en demeure / délai
  if (
    combined.includes('mise en demeure') ||
    combined.includes('contradictoire') ||
    combined.includes('délai')
  ) {
    return pickFresh([
      'Que faire si le contrevenant ne répond pas après 10 jours ?',
      'Mon courrier est revenu en pli non réclamé : que faire ?',
      'Comment notifier l’amende au contrevenant ?',
    ])
  }

  // 6. Specific: Commune preparation / habilitation
  if (
    combined.includes('habilit') ||
    combined.includes('délibération') ||
    combined.includes('préparer') ||
    combined.includes('commissionnement')
  ) {
    return pickFresh([
      'Qui signe le rapport et la lettre d’information ?',
      'Y a-t-il une différence entre zone Police nationale et Gendarmerie ?',
      'Comment identifier l’auteur d’un dépôt sauvage ?',
    ])
  }

  // 7. Generic identification / indices (NEVER suggests license plate here)
  if (
    combined.includes('témoignage') ||
    combined.includes('identifier') ||
    combined.includes('fouille') ||
    combined.includes('indice')
  ) {
    return pickFresh([
      'Des photos prises avec mon téléphone suffisent-elles ?',
      'Quelles preuves joindre au rapport de constatation ?',
      'Mon cas est-il éligible à la procédure administrative ?',
    ])
  }

  return pickFresh([
    'Comment identifier l’auteur d’un dépôt sauvage ?',
    'Qui est habilité à constater et signer le rapport ?',
  ])
}
