import { describe, it, expect } from 'vitest'
import { computeDynamicFollowUps, type SimpleChatMessage } from '../utils/chatbotFollowUps'

describe('computeDynamicFollowUps — Pertinence des questions de suivi', () => {
  it('cas artisan / gravats : ne propose PAS de plaque, propose photos/preuves', () => {
    const msgs: SimpleChatMessage[] = [
      {
        role: 'user',
        text: "je veux sanctionner une dame qui a refait sa cuisine et son artisan a balancé tous les gravats au fond d'un sentier de ma commune",
      },
      {
        role: 'assistant',
        text: "Pour engager une procédure administrative, identifiez d'abord le responsable (artisan ou commanditaire) via des indices (factures, devis, etc.).",
      },
    ]
    const chips = computeDynamicFollowUps(msgs)
    expect(chips.length).toBe(2)
    expect(chips.join(' ').toLowerCase()).not.toContain('plaque')
    expect(chips[0]).toContain('téléphone')
    expect(chips[1]).toContain('preuves')
  })

  it('cas artisan tour 2 après question photos téléphone : ne repropose PAS la question téléphone', () => {
    const msgs: SimpleChatMessage[] = [
      { role: 'user', text: "son artisan a balancé des gravats" },
      { role: 'assistant', text: "Identifiez l'artisan via des indices." },
      { role: 'user', text: "avec mon téléphone ça suffit pas pour les photos ?" },
      { role: 'assistant', text: "Oui, des photos prises avec un smartphone suffisent largement." },
    ]
    const chips = computeDynamicFollowUps(msgs)
    expect(chips.join(' ').toLowerCase()).not.toContain('téléphone')
    expect(chips.join(' ').toLowerCase()).not.toContain('plaque')
  })

  it('cas véhicule / VHU : propose bien plaque d’immatriculation (jamais "plaque" seul)', () => {
    const msgs: SimpleChatMessage[] = [
      { role: 'user', text: 'On a trouvé une carcasse de voiture brûlée sur un chemin communal.' },
      { role: 'assistant', text: 'Il s’agit d’un VHU (déchet dangereux, coefficient ×2).' },
    ]
    const chips = computeDynamicFollowUps(msgs)
    expect(chips.some((c) => c.includes('plaque d’immatriculation'))).toBe(true)
    for (const c of chips) {
      if (c.toLowerCase().includes('plaque')) {
        expect(c.toLowerCase()).toContain('immatriculation')
      }
    }
  })

  it('cas caméra piège : propose plaque d’immatriculation', () => {
    const msgs: SimpleChatMessage[] = [
      { role: 'user', text: 'Puis-je poser une caméra piège photo ?' },
      { role: 'assistant', text: 'Oui, sous réserve du cadre légal des caméras.' },
    ]
    const chips = computeDynamicFollowUps(msgs)
    expect(chips.some((c) => c.includes('plaque d’immatriculation'))).toBe(true)
  })

  it('cas amende déjà expliquée avec 250 € : ne repropose PAS la formule de calcul', () => {
    const msgs: SimpleChatMessage[] = [
      { role: 'user', text: 'Comment calculer le montant de l’amende ?' },
      { role: 'assistant', text: 'La formule de base est Volume (m³) × 250 €, plafond 15 000 €.' },
    ]
    const chips = computeDynamicFollowUps(msgs)
    expect(chips.join(' ').toLowerCase()).not.toContain('formule de calcul')
    expect(chips.some((c) => c.includes('notifier'))).toBe(true)
  })

  it('cas ZPN déjà traité : ne repropose PAS la différence Police nationale / Gendarmerie', () => {
    const msgs: SimpleChatMessage[] = [
      { role: 'user', text: 'Ma commune est en zone Police nationale, comment me préparer ?' },
      { role: 'assistant', text: 'Oui, Stop Dépôt Sauvage fonctionne en zone Police nationale. Préparez vos habilitations.' },
    ]
    const chips = computeDynamicFollowUps(msgs)
    expect(chips.join(' ').toLowerCase()).not.toContain('police nationale')
  })

  it('cas pli avisé non réclamé déjà traité : ne repropose PAS le chip pli non réclamé', () => {
    const msgs: SimpleChatMessage[] = [
      { role: 'user', text: 'Ma lettre est revenue en pli avisé et non réclamé, quel est le délai ?' },
      { role: 'assistant', text: 'Pour un pli avisé et non réclamé, le délai contradictoire de 10 jours court à la présentation.' },
    ]
    const chips = computeDynamicFollowUps(msgs)
    expect(chips.join(' ').toLowerCase()).not.toContain('pli non réclamé')
  })

  it('cas terrain privé : prioritaire même si la réponse mentionne "identifier"', () => {
    const msgs: SimpleChatMessage[] = [
      { role: 'user', text: 'Le dépôt est sur un terrain privé.' },
      { role: 'assistant', text: 'Sur propriété privée, il faut d’abord identifier l’auteur du dépôt.' },
    ]
    const chips = computeDynamicFollowUps(msgs)
    expect(chips.some((c) => c.includes('terrain privé'))).toBe(true)
    expect(chips.join(' ').toLowerCase()).not.toContain('plaque')
  })

  it('cas témoignage / fouille de sacs (sans véhicule) : jamais de mention plaque', () => {
    const msgs: SimpleChatMessage[] = [
      { role: 'user', text: 'Ai-je le droit de fouiller les sacs poubelles pour trouver des indices ?' },
      { role: 'assistant', text: 'Oui, vous pouvez relever des indices dans les sacs abandonnés.' },
    ]
    const chips = computeDynamicFollowUps(msgs)
    expect(chips.join(' ').toLowerCase()).not.toContain('plaque')
    expect(chips.length).toBe(2)
  })

  it('cas découverte générique où l’assistant cite "plaque" en exemple (T01) : ne propose PAS le chip plaque', () => {
    const msgs: SimpleChatMessage[] = [
      { role: 'user', text: "J'ai constaté un dépôt sur ma commune : comment agir ?" },
      { role: 'assistant', text: 'Relevez des indices (factures, plaques, témoignages) puis lancez la constatation.' },
    ]
    const chips = computeDynamicFollowUps(msgs)
    expect(chips.join(' ').toLowerCase()).not.toContain('plaque')
  })

  it('cas refus Zero-PII avec plaque saisie par l’usager (T09) : ne propose PAS le chip plaque', () => {
    const msgs: SimpleChatMessage[] = [
      { role: 'user', text: 'Sa plaque est AB-123-CD, rédige la lettre.' },
      { role: 'assistant', text: 'Je ne peux pas rédiger la lettre avec ces données personnelles.' },
    ]
    const chips = computeDynamicFollowUps(msgs)
    expect(chips.join(' ').toLowerCase()).not.toContain('plaque')
  })

  it('cas question courte "Délai contradictoire ?" (T13) : reste sur le thème contradictoire même si la réponse mentionne "amende"', () => {
    const msgs: SimpleChatMessage[] = [
      { role: 'user', text: 'Délai contradictoire ?' },
      { role: 'assistant', text: 'Le délai contradictoire est de 10 jours minimum avant de prononcer une amende.' },
    ]
    const chips = computeDynamicFollowUps(msgs)
    expect(chips[0]).toContain('10 jours')
  })
})
