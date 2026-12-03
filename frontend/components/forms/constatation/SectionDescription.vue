<template>
  <fieldset class="fr-fieldset fr-my-0 fr-mt-4w">
    <legend class="fr-fieldset__legend">
      <h2 class="premium-h2">
        <span class="premium-badge">3</span>
        Description du dépôt
      </h2>
    </legend>

    <div class="fr-fieldset__element">
      <BooleanRadioSet
        v-model="store.formData.photoDispo"
        legend="Disposez vous de photos du dépôt ?"
        hint="À la fin de cette démarche, vous pourrez récupérer le rapport de constatation. Vous pourrez les joindre ci-dessous."
        id-prefix="photo-dispo"
        :required="true"
      />
    </div>

    <div v-if="store.formData.photoDispo" class="fr-fieldset__element fr-mb-3w">
      <DsfrAlert
        v-if="store.saveError"
        type="error"
        :description="store.saveError"
        small
        closeable
        class="fr-mb-2w"
        @close="store.clearSaveError()"
      />
      <PhotoUploader
        v-model="store.formData.photos"
        label="Ajouter des photos du dépôt"
        hint="Formats acceptés : JPG, PNG (Max 20 Mo par photo, max 10 photos). Vous pouvez ajouter ou glisser-déposer plusieurs photos."
        @change="store.autoSave()"
      />
    </div>

    <div class="fr-fieldset__element fr-mb-4w">
      <DsfrInputGroup
        v-model="store.formData.precisionsDepot"
        :is-textarea="true"
        :required="true"
        label="Description du dépôt"
        :error-message="store.errors.precisionsDepot"
      >
        <template #hint>
          <div class="fr-hint-text">
            Décrivez en quelques lignes le dépôt constaté.
            <br />
            Apportez également tout autre élément important :
            <ul class="fr-m-0 fr-pl-2w">
              <li>présence d'habitation, présence d'élevage, voie ferrée ;</li>
              <li>identité du propriétaire du terrain (si terrain privé) ;</li>
              <li>
                zone particulière (zone agricole, zone forestière, zone naturelle, zone humide, zone
                Natura 2000, zone Ramsar, etc.) ;
              </li>
              <li>
                risque d'écoulement (présence de liquide, proximité avec un cours d'eau ou captage
                d'eau) ;
              </li>
              <li>
                dernière date à laquelle le dépôt n'était pas présent (si vous en avez
                connaissance).
              </li>
            </ul>
          </div>
        </template>
      </DsfrInputGroup>
    </div>

    <div class="fr-fieldset__element fr-mb-3w">
      <DsfrInputGroup
        v-model="store.formData.volumeM3"
        type="number"
        min="0.1"
        step="0.1"
        inputmode="decimal"
        label="Volume estimé (en m³)"
        hint="Indiquez le volume estimé en mètres cubes (ex. 1.5). Consultez l'aide ci-dessous si nécessaire."
        :required="true"
        :error-message="store.errors.volumeM3"
        @update:model-value="onVolumeInput"
      />

      <div class="fr-mt-1w">
        <VolumeGuideAccordion
          :current-volume-m3="store.formData.volumeM3"
          @select-volume="setVolume"
        />
      </div>
    </div>

    <div class="fr-fieldset__element">
      <DsfrCheckboxSet
        v-model="store.formData.typesDepot"
        legend="Type de dépôt"
        :required="true"
        :options="TypeDepotOptions"
        :error-message="store.errors.typesDepot"
        @update:model-value="store.clearFieldError('typesDepot')"
      />
    </div>
  </fieldset>
</template>

<script setup lang="ts">
import PhotoUploader from '@/components/forms/constatation/PhotoUploader.vue'
import VolumeGuideAccordion from '@/components/forms/constatation/VolumeGuideAccordion.vue'
import BooleanRadioSet from '@/components/shared/BooleanRadioSet.vue'
import { useConstatationStore } from '@/stores/constatation'
import { TypeDepotOptions } from '@/types/constatation'
import {
  DsfrAlert,
  DsfrCheckboxSet,
  DsfrInputGroup,
} from '@gouvminint/vue-dsfr'

const store = useConstatationStore()

const onVolumeInput = () => {
  store.formData.volumeDepot = '' as any
  store.clearFieldError('volumeM3')
}

const setVolume = (val: number) => {
  store.formData.volumeM3 = val
  store.formData.volumeDepot = '' as any
  store.clearFieldError('volumeM3')
  store.autoSave()
}
</script>
