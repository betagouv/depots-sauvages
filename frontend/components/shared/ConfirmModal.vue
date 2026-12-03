<template>
  <DsfrModal
    :opened="opened"
    :title="title"
    :is-alert="isDanger"
    :actions="modalActions"
    @close="emit('close')"
  >
    <div class="fr-p-1w">
      <p class="fr-text" v-html="sanitizedMessage"></p>
    </div>
  </DsfrModal>
</template>

<script setup lang="ts">
import { DsfrModal } from '@gouvminint/vue-dsfr'
import DOMPurify from 'dompurify'
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    opened: boolean
    title?: string
    message: string
    confirmButtonLabel?: string
    cancelButtonLabel?: string
    isDanger?: boolean
  }>(),
  {
    title: 'Confirmation',
    confirmButtonLabel: 'Confirmer',
    cancelButtonLabel: 'Annuler',
    isDanger: false,
  }
)

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'confirm'): void
}>()

const sanitizedMessage = computed(() =>
  DOMPurify.sanitize(props.message, {
    ALLOWED_TAGS: ['strong', 'em', 'b', 'i', 'code', 'br'],
    ALLOWED_ATTR: [],
  })
)

const modalActions = computed(() => [
  {
    label: props.confirmButtonLabel,
    onClick: () => emit('confirm'),
  },
  {
    label: props.cancelButtonLabel,
    secondary: true,
    onClick: () => emit('close'),
  },
])
</script>
