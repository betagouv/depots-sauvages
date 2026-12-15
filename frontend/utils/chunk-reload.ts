import type { Router } from 'vue-router'

const CHUNK_RELOAD_KEY = 'vite_chunk_reload_at'
const CHUNK_RELOAD_COOLDOWN_MS = 10000

const CHUNK_ERROR_MESSAGES = [
  'Failed to fetch dynamically imported module',
  'error loading dynamically imported module',
  'Importing a module script failed',
  'Unable to preload CSS',
]

/**
 * Recharge la page une seule fois lorsqu'un chunk JS/CSS hashé par Vite
 * devient introuvable (typiquement après un nouveau déploiement alors qu'un
 * onglet était déjà ouvert sur une ancienne version).
 *
 * Un cooldown en sessionStorage évite toute boucle de rechargement infinie
 * si l'erreur provient d'une coupure réseau ou d'un bloqueur côté client.
 */
export function reloadOnceOnChunkError(targetUrl?: string): boolean {
  try {
    const lastReload = Number(sessionStorage.getItem(CHUNK_RELOAD_KEY) || '0')
    if (Date.now() - lastReload < CHUNK_RELOAD_COOLDOWN_MS) {
      return false
    }
    sessionStorage.setItem(CHUNK_RELOAD_KEY, String(Date.now()))
  } catch {
    return false
  }
  if (targetUrl) {
    window.location.assign(targetUrl)
  } else {
    window.location.reload()
  }
  return true
}

export function isChunkLoadError(error: unknown): boolean {
  const message = error instanceof Error ? error.message : String((error as { message?: string })?.message || '')
  return CHUNK_ERROR_MESSAGES.some((pattern) => message.includes(pattern))
}

/**
 * Branche la récupération automatique sur les erreurs de préchargement Vite
 * (`vite:preloadError`) et les erreurs d'import dynamique Vue Router.
 */
export function initChunkErrorReload(router: Router): void {
  window.addEventListener('vite:preloadError', (event) => {
    if (reloadOnceOnChunkError()) {
      event.preventDefault()
    }
  })

  router.onError((error, to) => {
    if (isChunkLoadError(error)) {
      reloadOnceOnChunkError(to?.fullPath)
    }
  })
}
