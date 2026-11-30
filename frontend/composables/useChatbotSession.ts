import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useChat } from '@ai-sdk/vue'
import { DefaultChatTransport } from 'ai'
import {
  CHAT_CONV_ID_KEY_PREFIX,
  CHAT_FEEDBACK_KEY_PREFIX,
  CHAT_STORAGE_KEY_PREFIX,
  LEGACY_CHAT_STORAGE_KEYS,
  MAX_USER_MESSAGE_CHARS,
  getQuickPrompts,
  getWelcomeMessage,
} from '@/constants/chatbotPrompts'
import { API_URL, getCSRFToken, sendChatbotFeedback, type UserInfo } from '@/services/api'
import { useConstatationStore } from '@/stores/constatation'
import { useUserStore } from '@/stores/user'
import { formatChatErrorMessage } from '@/utils/apiErrors'
import { computeDynamicFollowUps } from '@/utils/chatbotFollowUps'

function fnv1aHash(input: string): string {
  let hash = 0x811c9dc5
  for (let i = 0; i < input.length; i++) {
    hash ^= input.charCodeAt(i)
    hash = Math.imul(hash, 0x01000193)
  }
  return (hash >>> 0).toString(36)
}

/**
 * Returns a deterministic, non-PII storage key scoped to the authenticated user.
 */
export function getChatbotUserKey(userInfo: UserInfo | null | undefined): string | null {
  if (!userInfo?.is_authenticated) return null
  const identity =
    userInfo.email?.trim().toLowerCase() ||
    [userInfo.first_name, userInfo.last_name, userInfo.team_id]
      .filter((p) => p !== null && p !== undefined && String(p).trim() !== '')
      .join('_')
      .trim()
      .toLowerCase() ||
    'authenticated'
  return `u_${fnv1aHash(identity)}`
}

function safeGetItem(key: string): string | null {
  try {
    return typeof localStorage !== 'undefined' ? localStorage.getItem(key) : null
  } catch {
    return null
  }
}

function safeSetItem(key: string, value: string): void {
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(key, value)
    }
  } catch {
    // Ignore storage quota or private-mode restrictions
  }
}

function safeRemoveItem(key: string): void {
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.removeItem(key)
    }
  } catch {
    // Ignore storage errors
  }
}

function generateConversationId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `conv_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
}

function readStoredMessages(userKey: string | null): any[] | undefined {
  if (!userKey) return undefined
  const raw = safeGetItem(`${CHAT_STORAGE_KEY_PREFIX}_${userKey}`)
  if (!raw) return undefined
  try {
    const parsed = JSON.parse(raw)
    if (Array.isArray(parsed) && parsed.length > 0) {
      return parsed
    }
  } catch (e) {
    console.warn('Could not restore chat history:', e)
  }
  return undefined
}

function readStoredFeedback(userKey: string | null): Record<string, 'up' | 'down'> {
  if (!userKey) return {}
  const raw = safeGetItem(`${CHAT_FEEDBACK_KEY_PREFIX}_${userKey}`)
  if (!raw) return {}
  try {
    const parsed = JSON.parse(raw)
    if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
      const clean: Record<string, 'up' | 'down'> = {}
      for (const [k, v] of Object.entries(parsed)) {
        if (v === 'up' || v === 'down') {
          clean[k] = v
        }
      }
      return clean
    }
  } catch {
    // Ignore corrupted storage
  }
  return {}
}

function readOrCreateConvId(userKey: string | null): string {
  if (!userKey) return ''
  const key = `${CHAT_CONV_ID_KEY_PREFIX}_${userKey}`
  const existing = safeGetItem(key)
  if (existing) return existing
  const created = generateConversationId()
  safeSetItem(key, created)
  return created
}

export function getMessageText(message: any): string {
  let text = ''
  if (typeof message?.content === 'string') {
    text = message.content
  } else if (Array.isArray(message?.parts)) {
    text = message.parts
      .filter((p: any) => p.type === 'text')
      .map((p: any) => p.text)
      .join('')
  }
  // Clean residual technical tags from vLLM / DeepSeek tool-calls
  if (text) {
    text = text
      .replace(/<\|[A-Z0-9_]+\|[^>]*>/gi, '')
      .replace(/<\/\|[A-Z0-9_]+\|[^>]*>/gi, '')
      .trim()
  }
  return text
}

export function getToolCalls(message: any): any[] {
  const tools: any[] = []
  if (Array.isArray(message?.parts)) {
    for (const part of message.parts) {
      if (part.type === 'tool-input-available' || part.type?.startsWith('tool-')) {
        const resolvedName =
          part.toolName ||
          (part.type?.startsWith('tool-') ? part.type.replace(/^tool-/, '') : '')
        tools.push({
          ...part,
          toolName: resolvedName,
        })
      }
    }
  }
  return tools
}

export function isMessageAskingVolume(message: any): boolean {
  if (message?.role !== 'assistant') return false
  if (getToolCalls(message).length > 0) return false
  const text = getMessageText(message).toLowerCase()
  if (!text) return false

  const hasVolumeTerm =
    text.includes('volume') ||
    text.includes('m³') ||
    text.includes('m3') ||
    text.includes('mètre cube') ||
    text.includes('mètres cubes')

  const hasEstimationOrQuestion =
    text.includes('estim') ||
    text.includes('évalu') ||
    text.includes('quantité') ||
    text.includes('combien') ||
    text.includes('préciser') ||
    text.includes('indiquer') ||
    text.includes('taille') ||
    text.includes('?')

  return hasVolumeTerm && hasEstimationOrQuestion
}

export function useChatbotSession() {
  const route = useRoute()
  const constatationStore = useConstatationStore()
  const userStore = useUserStore()

  // Remove legacy unscoped keys to avoid cross-agent history leaks on shared machines
  for (const legacyKey of LEGACY_CHAT_STORAGE_KEYS) {
    safeRemoveItem(legacyKey)
  }

  const userKey = computed(() => getChatbotUserKey(userStore.userInfo))
  const inputMessage = ref('')
  const copiedMessageId = ref<string | null>(null)
  const lastHttpStatus = ref<number | null>(null)

  const conversationId = ref<string>(readOrCreateConvId(userKey.value))
  const feedbackMap = ref<Record<string, 'up' | 'down'>>(readStoredFeedback(userKey.value))

  const getSafeStoreContext = () => {
    const data = constatationStore.formData
    if (!data) return null
    const ctx: Record<string, any> = {}
    if (data.commune) ctx.commune = data.commune
    if (data.localisationDepot) ctx.localisationDepot = data.localisationDepot
    if (typeof data.volumeM3 === 'number') ctx.volumeM3 = data.volumeM3
    else if (data.volumeDepot) ctx.volumeDepot = data.volumeDepot
    if (Array.isArray(data.typesDepot) && data.typesDepot.length > 0) {
      ctx.typesDepot = data.typesDepot
    }
    if (Array.isArray(data.natureTerrain) && data.natureTerrain.length > 0) {
      ctx.natureTerrain = data.natureTerrain
    }
    if (typeof data.auteurIdentifie === 'boolean') ctx.auteurIdentifie = data.auteurIdentifie
    if (data.precisionsDepot) ctx.precisionsDepot = data.precisionsDepot
    return Object.keys(ctx).length > 0 ? ctx : null
  }

  const persistConversationId = (id: string) => {
    if (!userKey.value || !id) return
    safeSetItem(`${CHAT_CONV_ID_KEY_PREFIX}_${userKey.value}`, id)
  }

  const persistFeedback = (map: Record<string, 'up' | 'down'>) => {
    if (!userKey.value) return
    const key = `${CHAT_FEEDBACK_KEY_PREFIX}_${userKey.value}`
    if (Object.keys(map).length > 0) {
      safeSetItem(key, JSON.stringify(map))
    } else {
      safeRemoveItem(key)
    }
  }

  const transport = new DefaultChatTransport({
    api: `${API_URL}/chatbot/chat/`,
    credentials: 'include',
    headers: () => {
      const csrfToken = getCSRFToken()
      return csrfToken ? { 'X-CSRFToken': csrfToken } : {}
    },
    body: () => ({
      conversationId: conversationId.value,
      context: {
        conversationId: conversationId.value,
        currentPath: route.fullPath,
        formContext: getSafeStoreContext(),
      },
    }),
    fetch: async (input, init) => {
      const response = await fetch(input, init)
      lastHttpStatus.value = response.status
      const serverConvId = response.headers.get('X-Conversation-Id')
      if (serverConvId && serverConvId !== conversationId.value) {
        conversationId.value = serverConvId
        persistConversationId(serverConvId)
      }
      return response
    },
  })

  const { messages, status, error, sendMessage, stop, clearError } = useChat({
    transport,
    messages: readStoredMessages(userKey.value),
  })

  const isBusy = computed(() => status.value === 'streaming' || status.value === 'submitted')

  const chatErrorMessage = computed<string | null>(() => {
    if (!error.value) return null
    return formatChatErrorMessage(error.value, lastHttpStatus.value)
  })

  let isHydratingSession = false
  const feedbackRequestSeq = new Map<string, number>()

  watch(userKey, (nextKey, prevKey) => {
    if (nextKey === prevKey) return
    isHydratingSession = true
    try {
      stop()
      clearError()
      lastHttpStatus.value = null
      inputMessage.value = ''
      copiedMessageId.value = null
      feedbackRequestSeq.clear()
      if (!nextKey) {
        messages.value = []
        feedbackMap.value = {}
        conversationId.value = ''
      } else {
        conversationId.value = readOrCreateConvId(nextKey)
        messages.value = readStoredMessages(nextKey) ?? []
        feedbackMap.value = readStoredFeedback(nextKey)
      }
    } finally {
      isHydratingSession = false
    }
  })

  watch(
    messages,
    (newMessages) => {
      if (isHydratingSession || !userKey.value) return
      const key = `${CHAT_STORAGE_KEY_PREFIX}_${userKey.value}`
      if (newMessages && newMessages.length > 0) {
        safeSetItem(key, JSON.stringify(newMessages))
      } else {
        safeRemoveItem(key)
      }
    },
    { flush: 'sync' }
  )

  const clearChat = (onClearDrafts?: () => void) => {
    stop()
    clearError()
    lastHttpStatus.value = null
    messages.value = []
    feedbackMap.value = {}
    onClearDrafts?.()

    if (userKey.value) {
      safeRemoveItem(`${CHAT_STORAGE_KEY_PREFIX}_${userKey.value}`)
      safeRemoveItem(`${CHAT_FEEDBACK_KEY_PREFIX}_${userKey.value}`)
      conversationId.value = generateConversationId()
      persistConversationId(conversationId.value)
    } else {
      conversationId.value = ''
    }
  }

  const isLastAssistantMessage = (message: any): boolean => {
    for (let i = messages.value.length - 1; i >= 0; i--) {
      if (messages.value[i].role === 'assistant') {
        return messages.value[i].id === message?.id
      }
    }
    return false
  }

  const copyMessageContent = async (message: any) => {
    const text = getMessageText(message)
    if (!text) return
    try {
      await navigator.clipboard.writeText(text)
      copiedMessageId.value = message.id
      setTimeout(() => {
        if (copiedMessageId.value === message.id) {
          copiedMessageId.value = null
        }
      }, 2000)
    } catch (e) {
      console.warn('Clipboard write failed:', e)
    }
  }

  const toggleFeedback = async (messageId: string, type: 'up' | 'down') => {
    const activeConvId = conversationId.value
    if (!activeConvId) return

    const previousValue = feedbackMap.value[messageId]
    const nextVal = previousValue === type ? '' : type
    const reqToken = (feedbackRequestSeq.get(messageId) ?? 0) + 1
    feedbackRequestSeq.set(messageId, reqToken)

    const updatedMap = { ...feedbackMap.value }
    if (!nextVal) {
      delete updatedMap[messageId]
    } else {
      updatedMap[messageId] = nextVal
    }
    feedbackMap.value = updatedMap
    persistFeedback(updatedMap)

    try {
      await sendChatbotFeedback({
        conversationId: activeConvId,
        messageId,
        feedback: nextVal,
      })
    } catch (e) {
      console.warn('Could not record feedback to server:', e)
      if (
        conversationId.value !== activeConvId ||
        feedbackRequestSeq.get(messageId) !== reqToken
      ) {
        return
      }
      const rollbackMap = { ...feedbackMap.value }
      if (previousValue) {
        rollbackMap[messageId] = previousValue
      } else {
        delete rollbackMap[messageId]
      }
      feedbackMap.value = rollbackMap
      persistFeedback(rollbackMap)
    }
  }

  const dynamicFollowUps = computed<string[]>(() => {
    if (messages.value.length === 0) return []
    const lastAssistant = [...messages.value].reverse().find((m) => m.role === 'assistant')
    if (!lastAssistant) return []
    if (getToolCalls(lastAssistant).length > 0) return []

    return computeDynamicFollowUps(
      messages.value.map((m) => ({
        role: m.role,
        text: getMessageText(m),
      }))
    )
  })

  const proceduresCount = computed(() => userStore.userInfo?.procedures_count ?? 0)
  const welcomeMessage = computed(() => getWelcomeMessage(route.path, proceduresCount.value))
  const quickPrompts = computed(() => getQuickPrompts(route.path, proceduresCount.value))

  const handleSubmitMessage = (onAfterSend?: () => void) => {
    const text = inputMessage.value.trim()
    if (!text || isBusy.value || text.length > MAX_USER_MESSAGE_CHARS) return

    inputMessage.value = ''
    lastHttpStatus.value = null
    clearError()
    sendMessage({ text })
    onAfterSend?.()
  }

  const sendQuickPrompt = (prompt: string, onAfterSend?: () => void) => {
    if (isBusy.value) return
    inputMessage.value = prompt
    handleSubmitMessage(onAfterSend)
  }

  return {
    messages,
    status,
    error,
    isBusy,
    chatErrorMessage,
    inputMessage,
    conversationId,
    copiedMessageId,
    feedbackMap,
    dynamicFollowUps,
    welcomeMessage,
    quickPrompts,
    clearChat,
    stopStreaming: stop,
    isLastAssistantMessage,
    copyMessageContent,
    toggleFeedback,
    handleSubmitMessage,
    sendQuickPrompt,
  }
}
