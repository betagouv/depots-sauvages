import DOMPurify from 'dompurify'
import { marked } from 'marked'
import type { Router } from 'vue-router'
import {
  cleanHtmlLinks,
  isInternalUrl,
  normalizeLinkHref,
} from '@/vue-guillotine/utils/linkUtils.js'

/**
 * Parses Markdown to HTML, normalizes internal/external links (adding
 * `rel="noopener noreferrer"` and RGAA `title` on external links),
 * and sanitizes with DOMPurify to prevent XSS.
 */
export function renderSafeMarkdown(content?: string | null): string {
  if (!content || typeof content !== 'string') return ''

  const rawHtml = marked.parse(content, { breaks: true, gfm: true }) as string
  const sanitized = DOMPurify.sanitize(rawHtml, {
    ADD_ATTR: ['target'],
    ALLOW_DATA_ATTR: false,
    ALLOW_ARIA_ATTR: false,
    FORBID_TAGS: ['img', 'form', 'input', 'textarea', 'select', 'button', 'style', 'svg', 'math'],
  })

  return cleanHtmlLinks(sanitized)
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
