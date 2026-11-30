<template>
  <div
    class="fr-tabs__panel fr-tabs__panel--selected chatbot-config-panel"
    role="tabpanel"
    tabindex="0"
  >
    <div class="bo-header-row fr-mb-3w">
      <div class="bo-header-row__title">
        <h2 class="fr-h3 fr-mb-1v">
          <span
            class="fr-icon-chat-3-line fr-text-title--blue-france fr-mr-1w"
            aria-hidden="true"
          ></span>
          Configuration de l’Assistant IA (Chatbot)
        </h2>
        <p class="fr-text--sm fr-text-mention--grey fr-mb-0">
          Personnalisez le fournisseur LLM, le modèle, la clé d'API et le prompt système officiel
          sans avoir à redémarrer les conteneurs ou modifier les fichiers d’environnement.
        </p>
      </div>

      <div class="bo-header-row__actions">
        <button
          v-if="hasUnsavedChanges"
          type="button"
          class="fr-btn fr-btn--secondary fr-btn--sm"
          :disabled="isSaving || isLoading"
          @click="resetChanges"
        >
          <span class="fr-icon-arrow-go-back-line fr-mr-1w" aria-hidden="true"></span>
          Annuler
        </button>
        <button
          type="button"
          class="fr-btn fr-btn--primary fr-btn--sm"
          :class="{ 'fr-btn--secondary': !hasUnsavedChanges }"
          :disabled="isSaving || isLoading || !hasUnsavedChanges"
          @click="saveConfig"
        >
          <span
            :class="isSaving ? 'fr-icon-refresh-line' : 'fr-icon-checkbox-circle-line'"
            class="fr-mr-1w"
            aria-hidden="true"
          ></span>
          {{
            isSaving
              ? 'Enregistrement...'
              : hasUnsavedChanges
                ? 'Enregistrer les modifications'
                : 'À jour'
          }}
        </button>
      </div>
    </div>

    <div v-if="successMessage" class="fr-alert fr-alert--success fr-mb-3w" role="status">
      <p>{{ successMessage }}</p>
    </div>

    <div v-if="errorMessage" class="fr-alert fr-alert--error fr-mb-3w" role="alert">
      <p>{{ errorMessage }}</p>
    </div>

    <div v-if="isLoading" class="fr-py-4w config-loading" role="status" aria-live="polite">
      <p class="fr-text--lead">Chargement de la configuration du Chatbot...</p>
    </div>

    <div v-else class="fr-grid-row fr-grid-row--gutters">
      <!-- Section 1 : Paramètres du Modèle & API -->
      <div class="fr-col-12 fr-col-lg-5 fr-mb-3w">
        <div class="fr-card fr-p-3w bo-rule-card config-card">
          <h3 class="fr-h4 fr-mb-2w">
            <span
              class="fr-icon-settings-5-line fr-mr-1w fr-text-title--blue-france"
              aria-hidden="true"
            ></span>
            Moteur d’inférence LLM
          </h3>

          <div class="fr-select-group fr-mb-2w">
            <label class="fr-label" for="chatbot-provider">
              Fournisseur d'IA
              <span class="fr-hint-text">Plateforme hébergeant l'API du modèle</span>
            </label>
            <select
              id="chatbot-provider"
              v-model="form.provider"
              class="fr-select"
              @change="onProviderChange"
            >
              <option
                v-for="preset in CHATBOT_PROVIDER_OPTIONS"
                :key="preset.value"
                :value="preset.value"
              >
                {{ preset.label }}
              </option>
            </select>
          </div>

          <div class="fr-input-group fr-mb-2w" v-if="form.provider !== 'mock'">
            <label class="fr-label" for="chatbot-model">
              Modèle
              <span class="fr-hint-text">
                Nom technique du modèle (ex: deepseek/deepseek-v4-flash-latest)
              </span>
            </label>
            <input
              id="chatbot-model"
              v-model="form.model"
              type="text"
              class="fr-input"
              :placeholder="suggestedModelPlaceholder"
            />
          </div>

          <div class="fr-input-group fr-mb-2w" v-if="form.provider !== 'mock'">
            <label class="fr-label" for="chatbot-base-url">
              URL de base (Base URL)
              <span class="fr-hint-text">URL du point d'entrée de l'API OpenAI-compatible</span>
            </label>
            <input
              id="chatbot-base-url"
              v-model="form.base_url"
              type="text"
              class="fr-input"
              :placeholder="suggestedBaseUrlPlaceholder"
            />
            <div class="fr-mt-1w">
              <span class="fr-text--xs fr-text-mention--grey fr-mr-1w">Exemples fréquents :</span>
              <div class="config-url-hints">
                <button
                  v-for="hint in CHATBOT_PROVIDER_URL_HINTS"
                  :key="hint.label"
                  type="button"
                  class="fr-badge fr-badge--sm fr-badge--info fr-badge--no-icon config-badge-btn"
                  :title="hint.title"
                  @click="setBaseUrl(hint.url)"
                >
                  {{ hint.label }}
                </button>
              </div>
            </div>
          </div>

          <div class="fr-input-group fr-mb-2w" v-if="form.provider !== 'mock'">
            <label class="fr-label" for="chatbot-api-key">
              Clé d'API
              <span class="fr-hint-text">
                <template v-if="clearApiKeyFlag">
                  La clé d'API enregistrée sera supprimée lors de l'enregistrement.
                </template>
                <template v-else-if="initialConfig?.has_api_key">
                  Une clé est active (<strong>{{ initialConfig.api_key_masked }}</strong>).
                  Renseignez ce champ uniquement pour la remplacer.
                </template>
                <template v-else>Aucune clé enregistrée en base.</template>
              </span>
            </label>
            <div class="config-api-key-row">
              <input
                id="chatbot-api-key"
                v-model="form.api_key"
                :type="showApiKey ? 'text' : 'password'"
                class="fr-input"
                placeholder="Nouvelle clé d'API (laisser vide pour ne pas modifier)"
                autocomplete="off"
                @input="onApiKeyInput"
              />
              <button
                type="button"
                class="fr-btn fr-btn--secondary fr-btn--sm"
                aria-label="Afficher la clé d’API"
                :aria-pressed="showApiKey"
                :title="showApiKey ? 'Masquer la clé' : 'Afficher la clé'"
                @click="showApiKey = !showApiKey"
              >
                <span
                  :class="showApiKey ? 'fr-icon-eye-off-line' : 'fr-icon-eye-line'"
                  aria-hidden="true"
                ></span>
              </button>
            </div>
            <div v-if="initialConfig?.has_api_key && !clearApiKeyFlag" class="fr-mt-1w">
              <button
                type="button"
                class="fr-btn fr-btn--tertiary-no-outline fr-btn--sm fr-text--xs config-danger-btn"
                @click="showClearKeyConfirm = true"
              >
                <span class="fr-icon-delete-line fr-mr-1v" aria-hidden="true"></span>
                Effacer la clé d'API enregistrée
              </button>
            </div>
            <div v-else-if="clearApiKeyFlag" class="fr-mt-1w">
              <button
                type="button"
                class="fr-btn fr-btn--tertiary-no-outline fr-btn--sm fr-text--xs"
                @click="clearApiKeyFlag = false"
              >
                Annuler la suppression de la clé
              </button>
            </div>
          </div>

          <div class="fr-input-group fr-mb-2w" v-if="form.provider !== 'mock'">
            <label class="fr-label" for="chatbot-timeout">
              Timeout (secondes)
              <span class="fr-hint-text">
                Délai d'attente maximum d'une réponse de l'API LLM (5 à 25 secondes, défaut : 25s)
              </span>
            </label>
            <input
              id="chatbot-timeout"
              v-model.number="form.timeout"
              type="number"
              min="5"
              max="25"
              class="fr-input"
            />
          </div>

          <div class="fr-mt-3w" v-if="form.provider !== 'mock'">
            <button
              type="button"
              class="fr-btn fr-btn--secondary fr-btn--sm config-test-btn"
              :disabled="isTestingConnection || isSaving"
              @click="handleTestConnection"
            >
              <span
                :class="isTestingConnection ? 'fr-icon-refresh-line' : 'fr-icon-checkbox-circle-line'"
                class="fr-mr-1w"
                aria-hidden="true"
              ></span>
              {{
                isTestingConnection
                  ? 'Test de connexion en cours...'
                  : 'Tester la connexion à l’API'
              }}
            </button>
          </div>

          <div v-if="testResult" class="fr-mt-2w">
            <div v-if="testResult.success" class="fr-alert fr-alert--success fr-alert--sm" role="status">
              <p class="fr-text--xs fr-mb-0">
                <strong>Connexion réussie !</strong> {{ testResult.message }}
              </p>
              <p
                v-if="testResult.sample_reply"
                class="fr-text--xs fr-mt-1v fr-mb-0 fr-text-mention--grey"
              >
                Réponse du modèle : <em>"{{ testResult.sample_reply }}"</em>
              </p>
            </div>
            <div v-else class="fr-alert fr-alert--error fr-alert--sm" role="alert">
              <p class="fr-text--xs fr-mb-0">
                <strong>Échec du test :</strong> {{ testResult.error }}
              </p>
            </div>
          </div>

          <div v-if="form.provider === 'mock'" class="fr-alert fr-alert--info fr-alert--sm fr-mt-2w">
            <p>
              En mode <strong>Mock</strong>, les réponses sont simulées localement en streaming avec
              génération de propositions de constatation réalistes, sans consommer de crédit d'API
              externe.
            </p>
          </div>
        </div>
      </div>

      <!-- Section 2 : Prompt Système -->
      <div class="fr-col-12 fr-col-lg-7 fr-mb-3w">
        <div class="fr-card fr-p-3w bo-rule-card config-card config-card--column">
          <div class="config-header-inline fr-mb-2w">
            <h3 class="fr-h4 fr-mb-0">
              <span
                class="fr-icon-quote-line fr-mr-1w fr-text-title--blue-france"
                aria-hidden="true"
              ></span>
              Prompt Système
            </h3>
            <button
              type="button"
              class="fr-btn fr-btn--secondary fr-btn--sm"
              @click="restoreDefaultPrompt"
            >
              <span class="fr-icon-refresh-line fr-mr-1w" aria-hidden="true"></span>
              Restaurer prompt initial
            </button>
          </div>

          <p class="fr-text--sm fr-text-mention--grey fr-mb-2w">
            Consignes directes transmises au LLM à chaque message. Définit le périmètre juridique
            (Code de l'environnement, Zero-PII, directives opérationnelles maires/agents).
          </p>

          <div class="fr-input-group config-field-grow fr-mb-0">
            <label class="fr-label fr-sr-only" for="chatbot-system-prompt">Prompt Système</label>
            <textarea
              id="chatbot-system-prompt"
              v-model="form.system_prompt"
              class="fr-input prompt-textarea"
              rows="22"
              placeholder="Contenu du prompt système..."
            ></textarea>
          </div>

          <div class="fr-mt-2w config-footer-bar">
            <span class="fr-text--xs fr-text-mention--grey">
              {{ (form.system_prompt || '').length }} caractères
            </span>
            <span class="fr-badge fr-badge--sm fr-badge--info">
              RAG &amp; Contexte de session injectés automatiquement
            </span>
          </div>
        </div>
      </div>
    </div>

    <ConfirmModal
      :opened="showClearKeyConfirm"
      title="Effacer la clé d’API ?"
      message="Voulez-vous vraiment effacer la clé d’API configurée en base ? La suppression prendra effet lors de l'enregistrement."
      confirm-button-label="Oui, effacer"
      cancel-button-label="Annuler"
      :is-danger="true"
      @close="showClearKeyConfirm = false"
      @confirm="confirmClearApiKey"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import ConfirmModal from '@/components/shared/ConfirmModal.vue'
import {
  CHATBOT_PROVIDER_OPTIONS,
  CHATBOT_PROVIDER_PRESETS,
  CHATBOT_PROVIDER_URL_HINTS,
  type ChatbotProviderId,
} from '@/constants/chatbotProviders'
import {
  getChatbotConfig,
  testChatbotConnection,
  updateChatbotConfig,
  type ChatbotConfigData,
  type ChatbotTestConnectionResponse,
} from '@/services/api'
import { extractApiErrorMessage } from '@/utils/apiErrors'

const isLoading = ref(true)
const isSaving = ref(false)
const isTestingConnection = ref(false)
const showApiKey = ref(false)
const showClearKeyConfirm = ref(false)
const successMessage = ref('')
const errorMessage = ref('')
const clearApiKeyFlag = ref(false)
const testResult = ref<ChatbotTestConnectionResponse | null>(null)

const initialConfig = ref<ChatbotConfigData | null>(null)

const MIN_TIMEOUT = 5
const MAX_TIMEOUT = 25
const DEFAULT_TIMEOUT = 25

const normalizeTimeout = (value: unknown): number => {
  const num = Number(value)
  if (!Number.isFinite(num) || value === '' || value === null || value === undefined) {
    return DEFAULT_TIMEOUT
  }
  return Math.min(MAX_TIMEOUT, Math.max(MIN_TIMEOUT, Math.round(num)))
}

const form = reactive({
  provider: 'mock' as ChatbotProviderId | string,
  model: '',
  base_url: '',
  api_key: '',
  timeout: DEFAULT_TIMEOUT,
  system_prompt: '',
})

const currentPreset = computed(
  () => CHATBOT_PROVIDER_PRESETS[form.provider as ChatbotProviderId] ?? CHATBOT_PROVIDER_PRESETS.custom
)

const suggestedModelPlaceholder = computed(() => currentPreset.value.modelPlaceholder)
const suggestedBaseUrlPlaceholder = computed(() => currentPreset.value.baseUrlPlaceholder)

const initialEffectivePrompt = computed(() => {
  if (!initialConfig.value) return ''
  return initialConfig.value.system_prompt || initialConfig.value.default_system_prompt || ''
})

const hasUnsavedChanges = computed(() => {
  if (!initialConfig.value) return false
  return (
    form.provider !== initialConfig.value.provider ||
    form.model !== (initialConfig.value.model || '') ||
    form.base_url !== (initialConfig.value.base_url || '') ||
    normalizeTimeout(form.timeout) !== normalizeTimeout(initialConfig.value.timeout) ||
    form.system_prompt !== initialEffectivePrompt.value ||
    Boolean(form.api_key.trim()) ||
    clearApiKeyFlag.value
  )
})

const syncFormFromConfig = (config: ChatbotConfigData, fallbackToDefaultPrompt = false) => {
  form.provider = config.provider || 'mock'
  form.model = config.model || ''
  form.base_url = config.base_url || ''
  form.api_key = ''
  form.timeout = normalizeTimeout(config.timeout)
  form.system_prompt = fallbackToDefaultPrompt
    ? config.system_prompt || config.default_system_prompt || ''
    : config.system_prompt || config.default_system_prompt || ''
  clearApiKeyFlag.value = false
  showApiKey.value = false
}

const onApiKeyInput = () => {
  if (form.api_key.trim() && clearApiKeyFlag.value) {
    clearApiKeyFlag.value = false
  }
}

const setBaseUrl = (url: string) => {
  form.base_url = url
}

const KNOWN_PRESET_MODELS = new Set(
  Object.values(CHATBOT_PROVIDER_PRESETS)
    .map((p) => p.defaultModel)
    .filter(Boolean)
)

const KNOWN_PRESET_URLS = new Set(
  Object.values(CHATBOT_PROVIDER_PRESETS)
    .map((p) => p.defaultBaseUrl)
    .filter(Boolean)
)

const onProviderChange = () => {
  testResult.value = null
  const preset = CHATBOT_PROVIDER_PRESETS[form.provider as ChatbotProviderId]
  if (!preset) return

  if (preset.value === 'openrouter' || preset.value === 'mistral' || preset.value === 'albert') {
    form.model = preset.defaultModel
    form.base_url = preset.defaultBaseUrl
  } else if (preset.value === 'custom') {
    if (KNOWN_PRESET_MODELS.has(form.model)) form.model = ''
    if (KNOWN_PRESET_URLS.has(form.base_url)) form.base_url = ''
  }
}

const handleTestConnection = async () => {
  isTestingConnection.value = true
  testResult.value = null
  errorMessage.value = ''

  try {
    const payload: Partial<ChatbotConfigData> = {
      provider: form.provider,
      model: form.model.trim(),
      base_url: form.base_url.trim(),
      timeout: normalizeTimeout(form.timeout),
    }
    if (form.api_key.trim()) {
      payload.api_key = form.api_key.trim()
    } else if (clearApiKeyFlag.value) {
      testResult.value = {
        success: false,
        error: 'La clé API enregistrée est marquée pour suppression. Saisissez une nouvelle clé ou annulez la suppression avant de tester.',
      }
      return
    }

    const res = await testChatbotConnection(payload)
    testResult.value = res
  } catch (err: unknown) {
    testResult.value = {
      success: false,
      error: extractApiErrorMessage(err, 'Erreur lors du test de connexion.'),
    }
  } finally {
    isTestingConnection.value = false
  }
}

const restoreDefaultPrompt = () => {
  if (initialConfig.value?.default_system_prompt) {
    form.system_prompt = initialConfig.value.default_system_prompt
  }
}

const confirmClearApiKey = () => {
  form.api_key = ''
  clearApiKeyFlag.value = true
  showClearKeyConfirm.value = false
}

const loadConfig = async () => {
  isLoading.value = true
  errorMessage.value = ''
  try {
    const data = await getChatbotConfig()
    initialConfig.value = data
    syncFormFromConfig(data, true)
  } catch (err: unknown) {
    errorMessage.value = extractApiErrorMessage(
      err,
      'Erreur lors du chargement de la configuration du Chatbot.'
    )
  } finally {
    isLoading.value = false
  }
}

const resetChanges = () => {
  if (!initialConfig.value) return
  syncFormFromConfig(initialConfig.value)
  successMessage.value = ''
  errorMessage.value = ''
}

const saveConfig = async () => {
  isSaving.value = true
  successMessage.value = ''
  errorMessage.value = ''

  try {
    const payload: Partial<ChatbotConfigData> & { clear_api_key?: boolean } = {
      provider: form.provider,
      model: form.model.trim(),
      base_url: form.base_url.trim(),
      timeout: normalizeTimeout(form.timeout),
      system_prompt: form.system_prompt,
    }

    if (form.api_key.trim()) {
      payload.api_key = form.api_key.trim()
    } else if (clearApiKeyFlag.value) {
      payload.clear_api_key = true
    }

    const updated = await updateChatbotConfig(payload)
    initialConfig.value = updated
    syncFormFromConfig(updated)
    successMessage.value = 'La configuration du Chatbot a été enregistrée avec succès.'
  } catch (err: unknown) {
    errorMessage.value = extractApiErrorMessage(
      err,
      'Erreur lors de la sauvegarde de la configuration.'
    )
  } finally {
    isSaving.value = false
  }
}

onMounted(() => {
  loadConfig()
})
</script>

<style scoped>
.prompt-textarea {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono',
    'Courier New', monospace;
  font-size: 0.85rem;
  line-height: 1.5;
  resize: vertical;
  flex-grow: 1;
}

.bo-rule-card {
  background-color: var(--background-default-grey);
  border: 1px solid var(--border-default-grey);
  border-radius: 4px;
}

.bo-header-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 1rem;
}

.bo-header-row__actions {
  display: flex;
  gap: 0.75rem;
  flex-shrink: 0;
}

.config-loading {
  text-align: center;
}

.config-card {
  height: 100%;
}

.config-card--column {
  display: flex;
  flex-direction: column;
}

.config-header-inline,
.config-footer-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.config-field-grow {
  display: flex;
  flex-direction: column;
  flex-grow: 1;
}

.config-url-hints {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  margin-top: 0.25rem;
}

.config-badge-btn {
  cursor: pointer;
  border: none;
}

.config-api-key-row {
  display: flex;
  gap: 0.5rem;
}

.config-danger-btn {
  color: var(--text-default-error);
  padding: 0;
}

.config-test-btn {
  width: 100%;
  justify-content: center;
}
</style>
