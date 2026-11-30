function extractFromUnknown(value: unknown): string {
  if (value === null || value === undefined) return ''

  if (typeof value === 'string') {
    const trimmed = value.trim()
    if (!trimmed) return ''

    // Avoid surfacing raw HTML error pages (e.g., Django 500 HTML or proxy page)
    if (/^<(?:!doctype|html)\b/i.test(trimmed)) {
      return ''
    }

    if (trimmed.startsWith('{') || trimmed.startsWith('[')) {
      try {
        const parsed = JSON.parse(trimmed)
        const extracted = extractFromUnknown(parsed)
        if (extracted) return extracted
      } catch {
        // Not valid JSON, fall back to raw text
      }
    }

    return trimmed
  }

  if (value instanceof Error) {
    const withBody = value as Error & { responseBody?: unknown }
    if (withBody.responseBody !== undefined) {
      const fromBody = extractFromUnknown(withBody.responseBody)
      if (fromBody) return fromBody
    }
    return extractFromUnknown(value.message)
  }

  if (Array.isArray(value)) {
    const items = value
      .map((item) => extractFromUnknown(item))
      .filter(Boolean)
    return items.join(' — ')
  }

  if (typeof value === 'object') {
    const obj = value as Record<string, unknown>

    for (const key of ['responseBody', 'error', 'detail', 'message']) {
      if (obj[key] !== undefined && obj[key] !== null) {
        const extracted = extractFromUnknown(obj[key])
        if (extracted) return extracted
      }
    }

    const fieldMessages: string[] = []
    for (const [key, rawVal] of Object.entries(obj)) {
      if (key === 'status' || key === 'statusCode' || key === 'code') continue
      const msg = extractFromUnknown(rawVal)
      if (!msg) continue
      if (key === 'non_field_errors') {
        fieldMessages.push(msg)
      } else {
        fieldMessages.push(`${key} : ${msg}`)
      }
    }
    return fieldMessages.join(' — ')
  }

  return ''
}

/**
 * Extracts a human-readable error message from DRF responses, strings,
 * `{ error }`, `{ detail }`, field validation dictionaries, or `Error` instances.
 */
export function extractApiErrorMessage(
  error: unknown,
  fallback = 'Une erreur est survenue.'
): string {
  const extracted = extractFromUnknown(error)
  return extracted || fallback
}

/**
 * Contextualizes HTTP/network errors returned during chatbot streaming exchanges.
 */
export function formatChatErrorMessage(error: unknown, fallbackStatus?: number | null): string {
  const errObj = error as { statusCode?: number; status?: number } | null | undefined
  const statusCode = errObj?.statusCode ?? errObj?.status ?? fallbackStatus ?? null

  if (statusCode === 401 || statusCode === 403) {
    return "Votre session a expiré ou l'accès à l'assistant est refusé. Veuillez vous reconnecter via ProConnect."
  }

  if (statusCode === 429) {
    return 'Vous avez envoyé trop de messages en peu de temps. Veuillez patienter quelques instants avant de réessayer.'
  }

  if (statusCode === 400) {
    return extractApiErrorMessage(
      error,
      "Votre message n'a pas pu être traité. Vérifiez son contenu et sa longueur (2 000 caractères max)."
    )
  }

  if (statusCode !== null && statusCode >= 500) {
    return "Le service d'assistance rencontre une erreur temporaire. Veuillez réessayer dans quelques instants."
  }

  return extractApiErrorMessage(
    error,
    "Une erreur est survenue lors de l'échange. Veuillez réessayer."
  )
}
