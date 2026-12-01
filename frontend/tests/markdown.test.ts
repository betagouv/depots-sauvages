import { describe, expect, it, vi } from 'vitest'
import { handleMarkdownLinkClick, renderSafeMarkdown } from '../utils/markdown'
import { isInternalUrl } from '../vue-guillotine/utils/linkUtils.js'

describe('markdown utils', () => {
  describe('renderSafeMarkdown', () => {
    it('supprime le HTML dangereux (XSS) tout en conservant le Markdown valide', () => {
      const html = renderSafeMarkdown(
        'Texte **important**\n\n<script>alert(1)</script><img src=x onerror=alert(2)>'
      )
      expect(html).toContain('<strong>important</strong>')
      expect(html).not.toContain('<script')
      expect(html).not.toContain('onerror')
    })

    it('ajoute target="_blank" et rel="noopener noreferrer" sur les liens externes', () => {
      const html = renderSafeMarkdown('[Légifrance](https://www.legifrance.gouv.fr/codes)')
      expect(html).toContain('href="https://www.legifrance.gouv.fr/codes"')
      expect(html).toContain('target="_blank"')
      expect(html).toContain('rel="noopener noreferrer"')
      expect(html).toContain('nouvelle fenêtre')
    })

    it('normalise les liens internes de la plateforme sans target="_blank"', () => {
      const html = renderSafeMarkdown(
        '[Se préparer](https://stopdepotsauvage.beta.gouv.fr/se-preparer)'
      )
      expect(html).toContain('href="/se-preparer"')
      expect(html).not.toContain('target="_blank"')
      expect(html).not.toContain('rel="noopener noreferrer"')
    })

    it('bloque les injections XSS via attributs de liens (href/title) et contrôle /\\n/evil.com', () => {
      const container = document.createElement('div')

      container.innerHTML = renderSafeMarkdown(
        '[click](https://evil.com "><img src=x onerror=alert(1)>")'
      )
      expect(container.querySelector('img')).toBeNull()
      expect(container.querySelector('[onerror]')).toBeNull()

      container.innerHTML = renderSafeMarkdown(
        '<a href="https://evil.com" title="><svg onload=alert(1)>">click</a>'
      )
      expect(container.querySelector('svg')).toBeNull()
      expect(container.querySelector('[onload]')).toBeNull()

      expect(isInternalUrl('/\n/evil.com')).toBe(false)
      expect(isInternalUrl('/\t/evil.com')).toBe(false)
      expect(isInternalUrl('//evil.com')).toBe(false)
    })
  })

  describe('handleMarkdownLinkClick', () => {
    it('intercepte les liens internes pour naviguer via Vue Router sans fermer le drawer', () => {
      const push = vi.fn()
      const anchor = document.createElement('a')
      anchor.setAttribute('href', '/se-preparer')
      const span = document.createElement('span')
      anchor.appendChild(span)

      const event = new MouseEvent('click', { bubbles: true, cancelable: true, button: 0 })
      Object.defineProperty(event, 'target', { value: span })

      handleMarkdownLinkClick(event, { push } as any)

      expect(event.defaultPrevented).toBe(true)
      expect(push).toHaveBeenCalledWith('/se-preparer')
    })

    it('laisse passer les liens externes et les clics modifiés', () => {
      const push = vi.fn()
      const external = document.createElement('a')
      external.setAttribute('href', 'https://www.legifrance.gouv.fr')

      const externalEvent = new MouseEvent('click', { bubbles: true, cancelable: true, button: 0 })
      Object.defineProperty(externalEvent, 'target', { value: external })
      handleMarkdownLinkClick(externalEvent, { push } as any)
      expect(externalEvent.defaultPrevented).toBe(false)
      expect(push).not.toHaveBeenCalled()

      const internal = document.createElement('a')
      internal.setAttribute('href', '/se-preparer')
      const ctrlEvent = new MouseEvent('click', {
        bubbles: true,
        cancelable: true,
        button: 0,
        ctrlKey: true,
      })
      Object.defineProperty(ctrlEvent, 'target', { value: internal })
      handleMarkdownLinkClick(ctrlEvent, { push } as any)
      expect(ctrlEvent.defaultPrevented).toBe(false)
      expect(push).not.toHaveBeenCalled()
    })
  })
})
