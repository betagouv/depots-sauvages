<template>
  <div class="fr-callout fr-mt-4w fr-mb-2w">
    <h4 class="fr-callout__title fr-h6">Vous ne pouvez pas aller au bout ?</h4>
    <p class="fr-callout__text fr-text--md">Erreur, doublon, auteur décédé…</p>
    <DsfrButton secondary @click="emit('cloturer')">Clôturer le dossier avant la fin</DsfrButton>
  </div>
</template>

<script setup lang="ts">
import { DsfrButton } from '@gouvminint/vue-dsfr'

const emit = defineEmits<{ (e: 'cloturer'): void }>()
</script>
