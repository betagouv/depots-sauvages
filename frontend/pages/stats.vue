<template>
  <div>
    <div class="fr-background-alt--blue-france fr-mb-6w fr-py-6w">
      <div class="fr-container">
        <h1 class="fr-h1 fr-mb-3w">Statistiques</h1>
        <p class="fr-text fr-text--lead fr-mb-0">
          Usage et impact de <strong>Stop Dépôt Sauvage</strong>, publiés en toute transparence.
        </p>
      </div>
    </div>

    <div class="fr-container fr-pb-8w">
      <div class="fr-grid-row">
        <div class="fr-col-12 fr-col-md-8">
          <p>
            Stop Dépôt Sauvage est un service numérique du réseau
            <a
              class="fr-link"
              href="https://beta.gouv.fr/"
              target="_blank"
              rel="noopener noreferrer"
              title="beta.gouv.fr - nouvelle fenêtre"
            >beta.gouv.fr</a>. Comme tous les services de ce réseau, il publie ses indicateurs d'usage et
            d'impact.
          </p>
          <p>
            Les chiffres ci-dessous sont calculés automatiquement à partir de données anonymisées et mis à
            jour plusieurs fois par jour.
          </p>
          <p class="fr-mb-4w">
            <a
              class="fr-link"
              :href="dashboardUrl"
              target="_blank"
              rel="noopener noreferrer"
              title="Ouvrir le tableau de bord des statistiques - nouvelle fenêtre"
            >Ouvrir le tableau de bord dans un nouvel onglet</a>
          </p>
        </div>
      </div>

      <iframe
        :src="embedUrl"
        title="Tableau de bord des statistiques de Stop Dépôt Sauvage"
        loading="lazy"
        width="100%"
        height="1800"
        frameborder="0"
        class="stats-dashboard"
      ></iframe>
    </div>
  </div>
</template>

<script setup lang="ts">
const dashboardUrl =
  'https://stopdepotsauvage-stats.osc-secnum-fr1.scalingo.io/public/dashboard/8cd29112-9497-4f0b-b8b7-1b481e2c46e5'
const embedUrl = `${dashboardUrl}#bordered=false&titled=false`
</script>

<style scoped>
.stats-dashboard {
  display: block;
  border: 0;
}
</style>
