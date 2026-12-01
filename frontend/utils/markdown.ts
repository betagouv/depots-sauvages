import createDOMPurify from 'dompurify'
import { marked } from 'marked'
import type { Router } from 'vue-router'
import {
  NEW_WINDOW_MENTION,
  isInternalUrl,
  normalizeLinkHref,
} from '@/vue-guillotine/utils/linkUtils.js'

let markdownPurifier: ReturnType<typeof createDOMPurify> | null = null

function getMarkdownPurifier() {
  if (markdownPurifier) return markdownPurifier
  const purifier = typeof window !== 'undefined' ? createDOMPurify(window) : createDOMPurify
  purifier.addHook('afterSanitizeAttributes', (node) => {
    if (node.tagName === 'A') {
      const href = node.getAttribute('href') || ''
      if (isInternalUrl(href)) {
        node.removeAttribute('target')
        node.removeAttribute('rel')
        if (href) {
          node.setAttribute('href', normalizeLinkHref(href))
        }
      } else if (href) {
        node.setAttribute('target', '_blank')
        node.setAttribute('rel', 'noopener noreferrer')
        // RGAA 13.1: opening a new window must be explicitly announced in the link title.
        const existingTitle = node.getAttribute('title') || ''
        if (!existingTitle) {
          node.setAttribute('title', NEW_WINDOW_MENTION)
        } else if (!existingTitle.includes(NEW_WINDOW_MENTION)) {
          node.setAttribute('title', `${existingTitle} - ${NEW_WINDOW_MENTION}`)
        }
      }
    }
  })
  markdownPurifier = purifier
  return purifier
}

/**
 * Parses Markdown to HTML, normalizes internal/external links (adding
 * `rel="noopener noreferrer"` and RGAA `title` on external links) safely
 * inside a DOMPurify hook, and sanitizes the result to prevent XSS.
 */
export function renderSafeMarkdown(content?: string | null): string {
  if (!content || typeof content !== 'string') return ''

  const rawHtml = marked.parse(content, { breaks: true, gfm: true }) as string
  return getMarkdownPurifier().sanitize(rawHtml, {
    ADD_ATTR: ['target'],
    ALLOW_DATA_ATTR: false,
    ALLOW_ARIA_ATTR: false,
    FORBID_TAGS: ['img', 'form', 'input', 'textarea', 'select', 'button', 'style', 'svg', 'math'],
  })
}

/**
 * Intercepts clicks on internal links inside rendered Markdown to perform
 * SPA navigation without closing the assistant drawer or reloading the page.
 */
export function handleMarkdownLinkClick(event: MouseEvent, router?: Router | null): void {
  if (event.defaultPrevented || event.button !== 0) return
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return

  const target = event.target as HTMLElement | null
  const link = target?.closest?.('a[href]')
  if (!link) return

  const href = link.getAttribute('href')
  if (!href || !router) return

  if (
    isInternalUrl(href) &&
    !href.startsWith('#') &&
    !href.startsWith('mailto:') &&
    !href.startsWith('tel:')
  ) {
    event.preventDefault()
    router.push(normalizeLinkHref(href))
  }
}
