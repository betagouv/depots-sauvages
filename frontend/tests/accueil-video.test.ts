import '@testing-library/jest-dom'
import { fireEvent, render, screen } from '@testing-library/vue'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { axe } from 'vitest-axe'
import AccueilHero from '../components/accueil/AccueilHero.vue'
import AccueilVideo from '../components/accueil/AccueilVideo.vue'
import { trackEvent } from '../services/matomo'

const { video } = vi.hoisted(() => ({
  video: {
    anchorId: 'video-presentation',
    src: '',
    title: 'Présentation du service',
    duration: '2 min',
    transcript: [] as { speaker?: string; text: string }[],
  },
}))

vi.mock('@/constants/presentation-video', () => ({ PRESENTATION_VIDEO: video }))
vi.mock('@/services/matomo', () => ({ trackEvent: vi.fn() }))

const SRC = 'https://tube.numerique.gouv.fr/videos/embed/abc?p2p=0'
const heroOptions = { global: { stubs: { DsfrPicture: true } } }

describe("Vidéo de présentation de l'accueil", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    video.src = SRC
    video.transcript = [{ speaker: 'Intervenant', text: 'Bonjour à tous.' }]
  })

  it('affiche le lecteur, sa légende et la transcription', async () => {
    const { container } = render(AccueilVideo)

    const player = screen.getByTitle('Vidéo : Présentation du service')
    expect(player).toHaveAttribute('src', SRC)
    expect(player).toHaveAttribute('allowfullscreen')
    expect(screen.getByText('Présentation du service (2 min)')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Transcription de la vidéo' })).toBeInTheDocument()
    expect(screen.getByText('Bonjour à tous.')).toBeInTheDocument()

    const results = await axe(container, { iframes: false })
    expect(results.violations).toHaveLength(0)
  })

  it("n'affiche ni la vidéo ni le lien tant qu'aucune adresse n'est configurée", () => {
    video.src = ''
    const { container } = render(AccueilVideo)
    render(AccueilHero, heroOptions)

    expect(container.querySelector('iframe')).toBeNull()
    expect(screen.queryByRole('link', { name: /vidéo/ })).toBeNull()
  })

  it('amène à la vidéo et mesure le clic depuis le haut de page', async () => {
    window.scrollTo = vi.fn() as any
    render(AccueilVideo)
    render(AccueilHero, heroOptions)

    await fireEvent.click(screen.getByRole('link', { name: 'Voir la présentation en vidéo (2 min)' }))

    expect(trackEvent).toHaveBeenCalledWith('Accueil', 'Clic voir la vidéo', 'Haut de page')
    expect(window.scrollTo).toHaveBeenCalled()
    expect(screen.getByRole('group', { name: 'Présentation du service' })).toHaveFocus()
  })
})
