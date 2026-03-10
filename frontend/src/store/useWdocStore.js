/**
 * Wdoc.ai — Store global (Zustand)
 * Gère l'état de la session, du document et des sélections.
 */
import { create } from 'zustand'

export const useWdocStore = create((set, get) => ({

  // ── Session ──────────────────────────────────────────────────────────────
  sessionId: null,
  filename: null,
  integrityHash: null,
  docStats: null,      // { total_paragraphs, total_tables, total_chars }

  setSession: (data) => set({
    sessionId: data.session_id,
    filename: data.filename,
    integrityHash: data.integrity_hash,
    docStats: {
      total_paragraphs: data.total_paragraphs,
      total_tables: data.total_tables,
      total_chars: data.total_chars,
    },
  }),

  clearSession: () => set({
    sessionId: null,
    filename: null,
    integrityHash: null,
    docStats: null,
    elements: [],
    selectedIds: new Set(),
    outputId: null,
    lastIntegrityResult: null,
  }),

  // ── Éléments du document ─────────────────────────────────────────────────
  elements: [],
  setElements: (elements) => set({ elements }),

  updateElementStyle: (id, newStyle) => set((state) => ({
    elements: state.elements.map(el =>
      el.id === id ? { ...el, style: newStyle } : el
    ),
  })),

  // ── Sélection ────────────────────────────────────────────────────────────
  selectedIds: new Set(),

  toggleSelection: (id) => set((state) => {
    const next = new Set(state.selectedIds)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    return { selectedIds: next }
  }),

  clearSelection: () => set({ selectedIds: new Set() }),

  selectRange: (fromId, toId) => set((state) => {
    const ids = state.elements.map(e => e.id)
    const from = ids.indexOf(fromId)
    const to = ids.indexOf(toId)
    if (from === -1 || to === -1) return {}
    const [start, end] = from < to ? [from, to] : [to, from]
    const next = new Set(state.selectedIds)
    for (let i = start; i <= end; i++) next.add(ids[i])
    return { selectedIds: next }
  }),

  // ── Résultat du formatage ─────────────────────────────────────────────────
  outputId: null,
  lastIntegrityResult: null,
  lastStats: null,

  setFormatResult: (data) => set({
    outputId: data.output_id,
    lastIntegrityResult: data.integrity_verified,
    lastStats: {
      instructions_applied: data.instructions_applied,
      tokens_used: data.tokens_used,
    },
  }),

  // ── UI State ──────────────────────────────────────────────────────────────
  status: 'idle',   // idle | uploading | analyzing | formatting | done | error
  setStatus: (status) => set({ status }),

  activePanel: 'prompt',  // prompt | structure | integrity
  setActivePanel: (panel) => set({ activePanel: panel }),

}))
