<template>
  <div v-if="video.src" class="fr-grid-row fr-grid-row--center fr-mb-6w">
    <div class="fr-col-12 fr-col-md-10 fr-col-lg-8">
      <figure
        :id="video.anchorId"
        class="fr-content-media fr-my-0"
        role="group"
        :aria-label="video.title"
        tabindex="-1"
      >
        <div class="fr-responsive-vid video-frame">
          <iframe
            class="fr-responsive-vid__player"
            :src="video.src"
            :title="`Vidéo : ${video.title}`"
            loading="lazy"
            allowfullscreen
            sandbox="allow-same-origin allow-scripts allow-popups"
          ></iframe>
        </div>
        <figcaption class="fr-content-media__caption">
          {{ video.title }} ({{ video.duration }})
        </figcaption>
      </figure>
      <DsfrAccordion
        v-if="video.transcript.length"
        title="Transcription de la vidéo"
        title-tag="h3"
        class="fr-mt-2w"
      >
        <p v-for="(entry, index) in video.transcript" :key="index">
          <strong v-if="entry.speaker">{{ entry.speaker }} : </strong>{{ entry.text }}
        </p>
      </DsfrAccordion>
    </div>
  </div>
</template>

<script setup lang="ts">
import { PRESENTATION_VIDEO as video } from '@/constants/presentation-video'
import { DsfrAccordion } from '@gouvminint/vue-dsfr'
</script>

<style scoped>
.video-frame {
  border-radius: 12px;
  overflow: hidden;
  background-color: var(--background-contrast-grey);
  box-shadow: var(--premium-shadow);
}
</style>
