import { describe, expect, it } from 'vitest'
import { extractApiErrorMessage, formatChatErrorMessage } from '../utils/apiErrors'

describe('apiErrors', () => {
  describe('extractApiErrorMessage', () => {
    it('retourne le fallback pour une valeur vide', () => {
      expect(extractApiErrorMessage(null, 'Erreur par défaut')).toBe('Erreur par défaut')
      expect(extractApiErrorMessage('', 'Erreur par défaut')).toBe('Erreur par défaut')
    })

    it('extrait une chaîne brute et ignore les pages HTML', () => {
      expect(extractApiErrorMessage('Clé invalide')).toBe('Clé invalide')
      expect(extractApiErrorMessage('<!DOCTYPE html><html><body>500</body></html>', 'Fallback')).toBe(
        'Fallback'
      )
    })

    it('extrait { error }, { detail } et { message }', () => {
      expect(extractApiErrorMessage({ error: 'Erreur API' })).toBe('Erreur API')
      expect(extractApiErrorMessage({ detail: 'Non authentifié.' })).toBe('Non authentifié.')
      expect(extractApiErrorMessage({ message: 'Délai dépassé' })).toBe('Délai dépassé')
    })

    it('formate les dictionnaires de validation DRF et non_field_errors', () => {
      expect(
        extractApiErrorMessage({
          model: ['Ce champ est requis.'],
          timeout: ['Doit être >= 5.'],
        })
      ).toBe('model : Ce champ est requis. — timeout : Doit être >= 5.')

      expect(
        extractApiErrorMessage({
          non_field_errors: ['Configuration incohérente.'],
        })
      ).toBe('Configuration incohérente.')
    })

    it('gère les instances Error et les responseBody JSON', () => {
      expect(extractApiErrorMessage(new Error('Connexion refusée'))).toBe('Connexion refusée')

      const apiErr = Object.assign(new Error('Raw error'), {
        responseBody: JSON.stringify({ detail: 'Message trop long (max 2000).' }),
      })
      expect(extractApiErrorMessage(apiErr)).toBe('Message trop long (max 2000).')
    })
  })

  describe('formatChatErrorMessage', () => {
    it('contextualise les codes HTTP 401/403, 429, 400 et 500', () => {
      expect(formatChatErrorMessage(new Error('Unauthorized'), 401)).toContain('reconnecter')
      expect(formatChatErrorMessage(new Error('Forbidden'), 403)).toContain('reconnecter')
      expect(formatChatErrorMessage({ statusCode: 429, message: 'Throttled' })).toContain(
        'trop de messages'
      )
      expect(
        formatChatErrorMessage({
          statusCode: 400,
          responseBody: JSON.stringify({ detail: 'Votre message est trop long.' }),
        })
      ).toBe('Votre message est trop long.')
      expect(formatChatErrorMessage({ statusCode: 502 })).toContain('erreur temporaire')
    })
  })
})
