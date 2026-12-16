<template>
  <DsfrModal :opened="opened" :title="titre" :actions="actions" size="lg" @close="emit('close')">
    <template v-if="!cloture">
      <p>
        Le dossier sera archivé à son étape actuelle. Vous pourrez toujours le consulter ou le
        rouvrir.
      </p>

      <DsfrAlert v-if="afficherRappelLettre" type="warning" small class="fr-mb-3w">
        <p>
          La lettre d'information a déjà été envoyée. Pensez à informer l'auteur présumé de l'abandon
          de la procédure, avec le
          <a
            href="https://fichiers.numerique.gouv.fr/explorer/items/files/25afb89c-abbe-434c-b498-596c12eb60bd"
            target="_blank"
            rel="noopener noreferrer"
            title="Modèle de notification d'abandon - nouvelle fenêtre"
            >modèle de notification d'abandon</a
          >.
        </p>
      </DsfrAlert>

      <DsfrRadioButtonSet
        v-model="motif"
        name="motif-cloture-anticipee"
        legend="Pour quel motif ? (obligatoire)"
        :options="options"
        :error-message="erreurMotif"
        @update:model-value="erreurMotif = ''"
      />

      <DsfrInputGroup
        v-model="precisions"
        is-textarea
        label="Précisions (facultatif)"
        label-visible
        hint="Visibles uniquement par votre collectivité et l'équipe Stop dépôt sauvage. N'indiquez pas d'information de santé."
        rows="2"
        maxlength="1000"
      />

      <DsfrAlert v-if="erreur" type="error" small class="fr-mt-2w" role="alert">
        <p>{{ erreur }}</p>
      </DsfrAlert>
    </template>

    <div v-else role="status">
      <DsfrAlert type="success" small class="fr-mb-3w">
        <p>La procédure #{{ constatationId }} a bien été clôturée et archivée.</p>
      </DsfrAlert>
      <p>
        Motif : <strong>{{ getMotifClotureLabel(motif) }}</strong>
      </p>
      <p>
        Pour la retrouver dans « Mes procédures », activez « Afficher les dossiers clôturés ». Ses
        documents restent disponibles.
      </p>
    </div>
  </DsfrModal>
</template>

<script setup lang="ts">
import { DsfrAlert, DsfrInputGroup, DsfrModal, DsfrRadioButtonSet } from '@gouvminint/vue-dsfr'
import { computed, ref, watch } from 'vue'
import { MOTIFS_CLOTURE_ANTICIPEE, getMotifClotureLabel } from '../../utils/cloture-anticipee'

const props = defineProps<{
  opened: boolean
  cloture: boolean
  constatationId: number | string
  lettreEnvoyee?: boolean
  enCours?: boolean
  erreur?: string
}>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'confirmer', cloture: { motif: string; precisions: string }): void
  (e: 'mes-procedures'): void
}>()

const motif = ref('')
const precisions = ref('')
const erreurMotif = ref('')

const options = MOTIFS_CLOTURE_ANTICIPEE.map((option) => ({
  ...option,
  id: `motif-cloture-${option.value}`,
}))

watch(
  () => props.opened,
  (opened) => {
    if (!opened || props.cloture) return
    motif.value = ''
    precisions.value = ''
    erreurMotif.value = ''
  }
)

const titre = computed(() =>
  props.cloture ? 'La procédure est clôturée et archivée' : 'Clôturer le dossier avant la fin'
)

const afficherRappelLettre = computed(
  () => props.lettreEnvoyee && motif.value !== 'auteur_decede'
)

const confirmer = () => {
  if (props.enCours) return
  if (!motif.value) {
    erreurMotif.value = 'Choisissez un motif pour clôturer le dossier.'
    return
  }
  emit('confirmer', { motif: motif.value, precisions: precisions.value.trim() })
}

const actions = computed(() =>
  props.cloture
    ? [
        { label: 'Voir le dossier clôturé', onClick: () => emit('close') },
        {
          label: 'Retour à « Mes procédures »',
          secondary: true,
          onClick: () => emit('mes-procedures'),
        },
      ]
    : [
        { label: 'Clôturer et archiver', onClick: confirmer },
        { label: 'Annuler', secondary: true, onClick: () => emit('close') },
      ]
)
</script>
