import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useConstatationStore } from '@/stores/constatation'
import { useUserStore } from '@/stores/user'
import {
  NatureTerrainOptions,
  TypeDepotOptions,
  type Constatation,
  type NatureTerrain,
  type TypeDepot,
} from '@/types/constatation'

export interface ChatbotDraftInput {
  commune?: unknown
  localisationDepot?: unknown
  volumeM3?: unknown
  typesDepot?: unknown
  natureTerrain?: unknown
  auteurIdentifie?: unknown
  precisionsDepot?: unknown
}

export interface MappedChatbotDraft {
  commune?: string
  localisationDepot?: string
  volumeM3?: number
  typesDepot: TypeDepot[]
  natureTerrain: NatureTerrain[]
  auteurIdentifie?: boolean
  precisionsDepot?: string
}

function normalizeText(value: string): string {
  return value
    .trim()
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
}

const VALID_NATURE_TERRAIN = new Map<string, NatureTerrain>(
  NatureTerrainOptions.map((opt) => [normalizeText(opt.value), opt.value])
)

const VALID_TYPES_DEPOT = new Map<string, TypeDepot>(
  TypeDepotOptions.map((opt) => [normalizeText(opt.value), opt.value])
)

const TYPE_DEPOT_SYNONYMS: Array<[string[], TypeDepot]> = [
  [['amiante', 'fibrociment'], 'Amiante'],
  [['carrelage', 'faience'], 'Carrelage'],
  [['automobile', 'voiture', 'vhu', 'epave'], 'Déchets automobiles'],
  [['construction', 'chantier', 'btp'], 'Déchets de construction'],
  [['electrique', 'electronique', 'deee', 'd3e'], 'Déchets électriques et électroniques'],
  [['medicaux', 'medical', 'dasri'], 'Déchets médicaux'],
  [['dechets verts', 'dechet vert', 'vegetaux', 'branchage', 'tonte'], 'Déchets verts'],
  [['electromenager', 'frigo', 'refrigerateur', 'lave-linge'], 'Électroménager'],
  [['encombrant', 'meuble', 'mobilier', 'matelas'], 'Encombrants'],
  [['emballage', 'carton'], 'Emballages et cartons'],
  [['gravat', 'beton', 'demolition'], 'Gravats'],
  [['huile', 'vidange'], 'Huiles'],
  [['ordure', 'menager', 'sac poubelle'], 'Ordures ménagères'],
  [['peinture', 'essence', 'solvant', 'hydrocarbure'], 'Peintures et essences'],
  [['pneu', 'pneumatique'], 'Pneus'],
  [['textile', 'vetement'], 'Textiles'],
  [['tuile'], 'Tuiles'],
  [['autre'], 'Autre'],
]

function mapSingleNatureTerrain(raw: unknown): NatureTerrain | null {
  if (typeof raw !== 'string') return null
  const norm = normalizeText(raw)
  if (!norm) return null

  const exact = VALID_NATURE_TERRAIN.get(norm)
  if (exact) return exact

  if (
    norm.includes('sais pas') ||
    norm === 'inconnu' ||
    norm === 'indetermine' ||
    norm === 'nsp'
  ) {
    return 'Je ne sais pas'
  }
  if (norm.includes('foret') || (norm.includes('domanial') && !norm.includes('domaine public'))) {
    return 'Forêt domaniale'
  }
  if (norm.includes('prive')) {
    return 'Terrain privé'
  }
  if (
    norm.includes('public') ||
    norm.includes('voirie') ||
    norm.includes('communal') ||
    norm.includes('voie')
  ) {
    return 'Terrain public'
  }
  return null
}

function mapSingleTypeDepot(raw: unknown): TypeDepot | null {
  if (typeof raw !== 'string') return null
  const norm = normalizeText(raw)
  if (!norm) return null

  const exact = VALID_TYPES_DEPOT.get(norm)
  if (exact) return exact

  for (const [keywords, target] of TYPE_DEPOT_SYNONYMS) {
    if (keywords.some((kw) => norm.includes(kw))) {
      return target
    }
  }
  return null
}

function toStringArray(raw: unknown): unknown[] {
  if (Array.isArray(raw)) return raw
  if (typeof raw === 'string' && raw.trim()) return [raw]
  return []
}

/**
 * Normalizes and filters an AI `propose_constatation_draft` tool payload
 * against canonical frontend options (`NatureTerrainOptions`, `TypeDepotOptions`).
 */
export function mapToolDraftToConstatation(rawInput: unknown): MappedChatbotDraft {
  const input = (rawInput && typeof rawInput === 'object' ? rawInput : {}) as ChatbotDraftInput

  const mapped: MappedChatbotDraft = {
    typesDepot: [],
    natureTerrain: [],
  }

  if (typeof input.commune === 'string' && input.commune.trim()) {
    mapped.commune = input.commune.trim()
  }

  if (typeof input.localisationDepot === 'string' && input.localisationDepot.trim()) {
    mapped.localisationDepot = input.localisationDepot.trim()
  }

  if (typeof input.precisionsDepot === 'string' && input.precisionsDepot.trim()) {
    mapped.precisionsDepot = input.precisionsDepot.trim()
  }

  if (typeof input.auteurIdentifie === 'boolean') {
    mapped.auteurIdentifie = input.auteurIdentifie
  }

  const rawVolM3 =
    typeof input.volumeM3 === 'number'
      ? input.volumeM3
      : typeof input.volumeM3 === 'string' && input.volumeM3.trim()
        ? Number(input.volumeM3)
        : NaN
  if (Number.isFinite(rawVolM3) && rawVolM3 > 0) {
    mapped.volumeM3 = rawVolM3
  }

  const typesSet = new Set<TypeDepot>()
  for (const item of toStringArray(input.typesDepot)) {
    const normalized = mapSingleTypeDepot(item)
    if (normalized) typesSet.add(normalized)
  }
  mapped.typesDepot = Array.from(typesSet)

  const terrainSet = new Set<NatureTerrain>()
  for (const item of toStringArray(input.natureTerrain)) {
    const normalized = mapSingleNatureTerrain(item)
    if (normalized) terrainSet.add(normalized)
  }
  mapped.natureTerrain = Array.from(terrainSet)

  return mapped
}

function hasFilledVolumeM3(val: unknown): boolean {
  if (val === null || val === undefined) return false
  const str = String(val).trim()
  if (!str) return false
  return !Number.isNaN(Number(str))
}

/**
 * Merges a normalized chatbot draft onto `formData` without overwriting any field
 * already filled by the user (including `volumeM3`).
 */
export function applyMappedDraftToConstatation(
  formData: Constatation,
  mapped: MappedChatbotDraft,
  options?: { forceVolume?: boolean }
): void {
  if (mapped.commune && !formData.commune) {
    formData.commune = mapped.commune
  }

  if (mapped.localisationDepot && !formData.localisationDepot) {
    formData.localisationDepot = mapped.localisationDepot
  }

  const existingVolume = hasFilledVolumeM3(formData.volumeM3)
  if (typeof mapped.volumeM3 === 'number' && (!existingVolume || options?.forceVolume)) {
    formData.volumeM3 = mapped.volumeM3
    formData.volumeDepot = '' as any
  }

  if (mapped.typesDepot.length > 0) {
    const existingTypes = new Set(formData.typesDepot || [])
    mapped.typesDepot.forEach((t) => existingTypes.add(t))
    formData.typesDepot = Array.from(existingTypes)
  }

  if (mapped.natureTerrain.length > 0) {
    const existingTerrain = new Set(formData.natureTerrain || [])
    mapped.natureTerrain.forEach((t) => existingTerrain.add(t))
    formData.natureTerrain = Array.from(existingTerrain)
  }

  if (mapped.precisionsDepot) {
    if (!formData.precisionsDepot) {
      formData.precisionsDepot = mapped.precisionsDepot
    } else if (!formData.precisionsDepot.includes(mapped.precisionsDepot)) {
      formData.precisionsDepot = `${formData.precisionsDepot}\n${mapped.precisionsDepot}`.trim()
    }
  }

  if (typeof mapped.auteurIdentifie === 'boolean' && formData.auteurIdentifie === null) {
    formData.auteurIdentifie = mapped.auteurIdentifie
  }
}

export function useChatbotDraft() {
  const router = useRouter()
  const route = useRoute()
  const constatationStore = useConstatationStore()
  const userStore = useUserStore()

  const isApplyingDraft = ref(false)
  const appliedDraftsMap = ref<Record<string, boolean>>({})
  const draftVolumeOverrides = ref<Record<string, number>>({})
  const isVolumeModalOpen = ref(false)
  const volumeModalDraftTarget = ref<Record<string, any> | null>(null)
  const volumeModalDraftToolCallId = ref<string | null>(null)

  const isOnConstatationForm = computed(() => {
    const p = route.path
    return p === '/constatation' || p.startsWith('/constatation/')
  })

  const currentVolumeForModal = computed<number | null>(() => {
    if (
      volumeModalDraftToolCallId.value &&
      typeof draftVolumeOverrides.value[volumeModalDraftToolCallId.value] === 'number'
    ) {
      return draftVolumeOverrides.value[volumeModalDraftToolCallId.value]
    }
    if (
      volumeModalDraftTarget.value &&
      typeof volumeModalDraftTarget.value.volumeM3 === 'number'
    ) {
      return volumeModalDraftTarget.value.volumeM3
    }
    return null
  })

  const openVolumeModalForChat = () => {
    volumeModalDraftTarget.value = null
    volumeModalDraftToolCallId.value = null
    isVolumeModalOpen.value = true
  }

  const openVolumeModalForDraft = (draftInput: Record<string, any>, toolCallId?: string) => {
    volumeModalDraftTarget.value = draftInput
    volumeModalDraftToolCallId.value = toolCallId ?? null
    isVolumeModalOpen.value = true
  }

  const closeVolumeModal = () => {
    isVolumeModalOpen.value = false
    volumeModalDraftTarget.value = null
    volumeModalDraftToolCallId.value = null
  }

  const onVolumeSelectedFromModal = (
    val: number,
    label: string,
    onChatVolumeSelected?: (message: string) => void
  ) => {
    if (volumeModalDraftTarget.value || volumeModalDraftToolCallId.value) {
      if (volumeModalDraftToolCallId.value) {
        draftVolumeOverrides.value = {
          ...draftVolumeOverrides.value,
          [volumeModalDraftToolCallId.value]: val,
        }
        if (appliedDraftsMap.value[volumeModalDraftToolCallId.value]) {
          appliedDraftsMap.value = {
            ...appliedDraftsMap.value,
            [volumeModalDraftToolCallId.value]: false,
          }
        }
      }
      if (volumeModalDraftTarget.value) {
        volumeModalDraftTarget.value.volumeM3 = val
      }
      volumeModalDraftTarget.value = null
      volumeModalDraftToolCallId.value = null
    } else {
      onChatVolumeSelected?.(`Le volume estimé du dépôt est d'environ ${val} m³ (${label}).`)
    }
    isVolumeModalOpen.value = false
  }

  const resetAppliedDrafts = () => {
    appliedDraftsMap.value = {}
    draftVolumeOverrides.value = {}
  }

  const applyDraftAndRedirect = async (
    inputData: unknown,
    toolCallId?: string,
    onBeforeNavigate?: () => void
  ) => {
    if (!inputData || isApplyingDraft.value) return
    isApplyingDraft.value = true

    try {
      const mapped = mapToolDraftToConstatation(inputData)
      const alreadyOnForm = isOnConstatationForm.value

      // Outside /constatation, always start a brand-new dossier instead of merging into a stale store.
      if (!alreadyOnForm) {
        constatationStore.resetStore()
        constatationStore.markPendingChatbotDraft()
      }

      const hasVolumeOverride = Boolean(
        toolCallId && typeof draftVolumeOverrides.value[toolCallId] === 'number'
      )
      applyMappedDraftToConstatation(constatationStore.formData, mapped, {
        forceVolume: hasVolumeOverride,
      })

      if (toolCallId) {
        appliedDraftsMap.value = {
          ...appliedDraftsMap.value,
          [toolCallId]: true,
        }
      }

      if (alreadyOnForm) {
        if (userStore.isAuthenticated && constatationStore.formData.commune) {
          try {
            await constatationStore.autoSave()
          } catch (err) {
            console.warn('Auto-save encountered an error while updating form from chat:', err)
          }
        }
      } else {
        let targetPath = '/constatation'
        if (userStore.isAuthenticated && constatationStore.formData.commune) {
          try {
            const savedDraft = await constatationStore.autoSave()
            if (savedDraft?.id) {
              targetPath = `/constatation/${savedDraft.id}`
            } else if (constatationStore.saveError) {
              console.warn(
                'Auto-save of draft before redirect failed, clearing saveError before navigation:',
                constatationStore.saveError
              )
              constatationStore.clearSaveError()
            }
          } catch (err) {
            console.warn(
              'Auto-save of draft before redirect encountered an error, proceeding to form:',
              err
            )
            if (constatationStore.saveError) {
              constatationStore.clearSaveError()
            }
          }
        }

        onBeforeNavigate?.()
        await router.push(targetPath)
      }
    } finally {
      isApplyingDraft.value = false
    }
  }

  return {
    isOnConstatationForm,
    isApplyingDraft,
    appliedDraftsMap,
    draftVolumeOverrides,
    isVolumeModalOpen,
    currentVolumeForModal,
    openVolumeModalForChat,
    openVolumeModalForDraft,
    closeVolumeModal,
    onVolumeSelectedFromModal,
    resetAppliedDrafts,
    applyDraftAndRedirect,
  }
}
