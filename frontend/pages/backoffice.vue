<template>
  <div class="fr-container fr-py-5w">
    <div class="fr-grid-row fr-grid-row--middle fr-mb-4w">
      <div class="fr-col">
        <h1
          class="fr-h1"
          style="margin-bottom: 0.5rem; display: flex; align-items: center; gap: 0.75rem"
        >
          <span class="fr-icon-settings-5-line fr-text-title--blue-france" aria-hidden="true"></span>
          Back-office de Pilotage
        </h1>
      </div>
    </div>
    <div class="fr-tabs" style="box-shadow: none">
      <ul class="fr-tabs__list" role="tablist">
        <li role="presentation">
          <button
            class="fr-tabs__tab"
            :aria-selected="currentTab === 'dashboard'"
            role="tab"
            @click="router.push({ path: '/tableau-de-bord', query: route.query })"
          >
            <span class="fr-icon-dashboard-line fr-mr-1w" aria-hidden="true"></span>
            Tableau de bord
          </button>
        </li>
        <li role="presentation">
          <button
            class="fr-tabs__tab"
            :aria-selected="currentTab === 'list'"
            role="tab"
            @click="router.push({ path: '/procedures-liste', query: route.query })"
          >
            <span class="fr-icon-list-unordered fr-mr-1w" aria-hidden="true"></span>
            Procédures
          </button>
        </li>
        <li role="presentation">
          <button
            class="fr-tabs__tab"
            :aria-selected="currentTab === 'detail'"
            role="tab"
            @click="
              router.push({
                path: selectedProcedureId
                  ? `/procedure-detail/${selectedProcedureId}`
                  : '/procedure-detail',
                query: route.query,
              })
            "
          >
            <span class="fr-icon-file-text-line fr-mr-1w" aria-hidden="true"></span>
            Détail procédure {{ selectedProcedureId ? `#${selectedProcedureId}` : '' }}
          </button>
        </li>
        <li role="presentation">
          <button
            class="fr-tabs__tab"
            :aria-selected="currentTab === 'users'"
            role="tab"
            @click="router.push({ path: '/utilisateurs-liste', query: route.query })"
          >
            <span class="fr-icon-user-line fr-mr-1w" aria-hidden="true"></span>
            Utilisateurs
          </button>
        </li>
        <li role="presentation">
          <button
            class="fr-tabs__tab"
            :aria-selected="currentTab === 'proconnect'"
            role="tab"
            @click="router.push({ path: '/proconnect-acces', query: route.query })"
          >
            <span class="fr-icon-lock-line fr-mr-1w" aria-hidden="true"></span>
            Accès ProConnect
          </button>
        </li>
        <li role="presentation">
          <button
            class="fr-tabs__tab"
            :aria-selected="currentTab === 'chatbot'"
            role="tab"
            @click="router.push({ path: '/chatbot-config', query: route.query })"
          >
            <span class="fr-icon-settings-5-line fr-mr-1w" aria-hidden="true"></span>
            Config Chatbot
          </button>
        </li>
        <li role="presentation">
          <button
            class="fr-tabs__tab"
            :aria-selected="currentTab === 'chatbot-conversations'"
            role="tab"
            @click="router.push({ path: '/chatbot-conversations', query: route.query })"
          >
            <span class="fr-icon-chat-3-line fr-mr-1w" aria-hidden="true"></span>
            Conversations Chatbot
          </button>
        </li>
      </ul>
      <DashboardTab v-if="currentTab === 'dashboard'" />

      <ProceduresTab v-if="currentTab === 'list'" @view-detail="viewDetail" />

      <DetailTab v-if="currentTab === 'detail'" :selectedProcedureId="selectedProcedureId" />

      <UsersTab v-if="currentTab === 'users'" />

      <ProConnectConfigTab v-if="currentTab === 'proconnect'" />

      <ChatbotConfigTab v-if="currentTab === 'chatbot'" />

      <ChatbotConversationsTab v-if="currentTab === 'chatbot-conversations'" />
    </div>
  </div>
</template>


<script setup lang="ts">
import ChatbotConfigTab from '@/components/backoffice/ChatbotConfigTab.vue'
import ChatbotConversationsTab from '@/components/backoffice/ChatbotConversationsTab.vue'
import DashboardTab from '@/components/backoffice/DashboardTab.vue'
import DetailTab from '@/components/backoffice/DetailTab.vue'
import ProConnectConfigTab from '@/components/backoffice/ProConnectConfigTab.vue'
import ProceduresTab from '@/components/backoffice/ProceduresTab.vue'
import UsersTab from '@/components/backoffice/UsersTab.vue'

import { useBackofficeStore } from '@/stores/backoffice'
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const store = useBackofficeStore()
const route = useRoute()
const router = useRouter()

const currentTab = computed(() => (route.meta.tab as string) || 'dashboard')
const selectedProcedureId = computed(() => {
  const id = route.params.procedureId
  return id ? parseInt(id as string, 10) : null
})

watch(
  currentTab,
  async (tab) => {
    if (tab === 'dashboard') {
      await store.fetchDashboardStats()
    } else if (tab === 'list' || tab === 'detail') {
      await store.fetchProcedures()
    }
  },
  { immediate: true }
)

const viewDetail = (id: number) => {
  router.push({
    path: `/procedure-detail/${id}`,
    query: route.query,
  })
}
</script>

<style>
@import '@/styles/backoffice.css';
</style>
