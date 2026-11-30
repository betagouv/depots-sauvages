export type ChatbotProviderId = 'mock' | 'openrouter' | 'mistral' | 'albert' | 'custom'

export interface ChatbotProviderPreset {
  value: ChatbotProviderId
  label: string
  defaultModel: string
  defaultBaseUrl: string
  modelPlaceholder: string
  baseUrlPlaceholder: string
}

export const CHATBOT_PROVIDER_PRESETS: Record<ChatbotProviderId, ChatbotProviderPreset> = {
  mock: {
    value: 'mock',
    label: "Mock (Simulateur local - sans coût d'API)",
    defaultModel: '',
    defaultBaseUrl: '',
    modelPlaceholder: '',
    baseUrlPlaceholder: '',
  },
  openrouter: {
    value: 'openrouter',
    label: 'OpenRouter (DeepSeek, Llama, Claude, etc.)',
    defaultModel: 'deepseek/deepseek-v4-flash-latest',
    defaultBaseUrl: 'https://openrouter.ai/api/v1',
    modelPlaceholder: 'ex: deepseek/deepseek-v4-flash-latest ou anthropic/claude-3.5-sonnet',
    baseUrlPlaceholder: 'https://openrouter.ai/api/v1 (défaut)',
  },
  mistral: {
    value: 'mistral',
    label: 'Mistral AI (Plateforme officielle)',
    defaultModel: 'mistral-large-latest',
    defaultBaseUrl: 'https://api.mistral.ai/v1',
    modelPlaceholder: 'ex: mistral-large-latest ou mistral-small-latest',
    baseUrlPlaceholder: 'https://api.mistral.ai/v1 (défaut)',
  },
  albert: {
    value: 'albert',
    label: 'Albert API (Étalab / DINUM - Souverain)',
    defaultModel: 'mistral-small-3-2-24b-instruct-2506',
    defaultBaseUrl: 'https://albert.api.etalab.gouv.fr/v1',
    modelPlaceholder: 'ex: mistral-small-3-2-24b-instruct-2506',
    baseUrlPlaceholder: 'https://albert.api.etalab.gouv.fr/v1 (défaut)',
  },
  custom: {
    value: 'custom',
    label: 'Compatible OpenAI personnalisé',
    defaultModel: '',
    defaultBaseUrl: '',
    modelPlaceholder: 'Nom du modèle',
    baseUrlPlaceholder: 'https://...',
  },
}

export const CHATBOT_PROVIDER_OPTIONS: ChatbotProviderPreset[] = [
  CHATBOT_PROVIDER_PRESETS.mock,
  CHATBOT_PROVIDER_PRESETS.openrouter,
  CHATBOT_PROVIDER_PRESETS.mistral,
  CHATBOT_PROVIDER_PRESETS.albert,
  CHATBOT_PROVIDER_PRESETS.custom,
]

export const CHATBOT_PROVIDER_URL_HINTS = [
  {
    label: 'OpenRouter',
    title: "Appliquer l'URL OpenRouter",
    url: CHATBOT_PROVIDER_PRESETS.openrouter.defaultBaseUrl,
  },
  {
    label: 'Albert (DINUM)',
    title: "Appliquer l'URL Albert (DINUM)",
    url: CHATBOT_PROVIDER_PRESETS.albert.defaultBaseUrl,
  },
  {
    label: 'Mistral AI',
    title: "Appliquer l'URL Mistral AI",
    url: CHATBOT_PROVIDER_PRESETS.mistral.defaultBaseUrl,
  },
] as const
