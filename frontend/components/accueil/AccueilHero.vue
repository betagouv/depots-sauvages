<template>
  <div class="premium-hero-wrapper">
    <div class="fr-container fr-py-6w">
      <div class="fr-grid-row fr-grid-row--gutters fr-grid-row--middle">
        <div class="fr-col-12 fr-col-md-6 premium-hero-text">
          <h1 class="fr-h1 fr-mt-0 fr-mb-2w text-balance">
            Agir contre les dépôts sauvages dans votre collectivité
          </h1>
          <p class="fr-text fr-text--lead fr-mb-3w">
            Comprendre comment agir, sécuriser vos procédures et sanctionner les auteurs de dépôts
            sauvages.
          </p>
          <ul class="fr-p-0 fr-mt-2w fr-mb-0 unstyled-list">
            <li class="fr-mb-2v fr-display-flex">
              <span
                class="fr-icon-checkbox-circle-fill fr-text-default--success fr-mr-1w"
                aria-hidden="true"
              ></span>
              <span><strong>Accompagnement pas à pas</strong></span>
            </li>
            <li class="fr-mb-2v fr-display-flex">
              <span
                class="fr-icon-checkbox-circle-fill fr-text-default--success fr-mr-1w"
                aria-hidden="true"
              ></span>
              <span><strong>Procédure juridiquement sécurisée</strong></span>
            </li>
            <li class="fr-mb-2v fr-display-flex">
              <span
                class="fr-icon-checkbox-circle-fill fr-text-default--success fr-mr-1w"
                aria-hidden="true"
              ></span>
              <span><strong>Dispositif gratuit</strong> proposé par la Gendarmerie nationale</span>
            </li>
          </ul>
          <p v-if="video.src" class="fr-mt-3w fr-mb-0">
            <a
              :href="`#${video.anchorId}`"
              class="fr-link fr-icon-play-circle-line fr-link--icon-left"
              @click.prevent="goToVideo"
            >
              Voir la présentation en vidéo ({{ video.duration }})
            </a>
          </p>
        </div>

        <div class="fr-col-12 fr-col-md-6">
          <DsfrPicture
            class="premium-rounded-image"
            legend="Constatation d'un dépôt sauvage par la police municipale"
            ratio="16x9"
            size="medium"
            src="/static/depot-de-dechet-sauvage-image-accueil.webp"
            title="Constatation d'un dépôt sauvage par la police municipale"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { PRESENTATION_VIDEO as video } from '@/constants/presentation-video'
import { trackEvent } from '@/services/matomo'
import { smoothScrollTo } from '@/utils/scroll'
import { DsfrPicture } from '@gouvminint/vue-dsfr'

// Scrolls without changing the route: a hash navigation would count as an extra page view.
const goToVideo = () => {
  trackEvent('Accueil', 'Clic voir la vidéo', 'Haut de page')
  const element = document.getElementById(video.anchorId)
  if (element) {
    smoothScrollTo(element)
    element.focus({ preventScroll: true })
  }
}
</script>

<style scoped>
.premium-hero-wrapper {
  background: linear-gradient(
    180deg,
    var(--background-alt-blue-france) 0%,
    var(--background-default-grey) 100%
  );
}

.text-balance {
  text-wrap: balance;
}

.unstyled-list {
  list-style: none;
}
</style>
