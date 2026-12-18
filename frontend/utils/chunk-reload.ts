import type { Router } from 'vue-router'

const CHUNK_RELOAD_KEY = 'vite_chunk_reload_at'
const CHUNK_RELOAD_COOLDOWN_MS = 10000

export const CHUNK_ERROR_MESSAGES = [
  'Failed to fetch dynamically imported module',
  'error loading dynamically imported module',
  'Importing a module script failed',
  'Unable to preload CSS',
  "Couldn't resolve component",
]

/**
 * Reloads the page once when a Vite hashed JS/CSS chunk fails to load
 * (typically after a new deployment while a tab is still open on an older version).
 *
 * A sessionStorage cooldown prevents infinite reload loops if the failure is
 * caused by a network outage or a client-side blocker.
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
 * Attaches automatic recovery for Vite preload errors (`vite:preloadError`)
 * and Vue Router dynamic import errors.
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
