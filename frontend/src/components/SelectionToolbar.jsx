import React, { useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import toast from 'react-hot-toast'
import { useWdocStore } from '../store/useWdocStore.js'
import { formatSelection } from '../api/wdocApi.js'
import styles from './SelectionToolbar.module.css'

const STYLE_SHORTCUTS = [
  { label: 'Titre 1', style: 'Heading1' },
  { label: 'Titre 2', style: 'Heading2' },
  { label: 'Normal',  style: 'Normal' },
  { label: 'Citation', style: 'Quote' },
  { label: '⬛ Fort', style: 'IntenseQuote' },
]

export default function SelectionToolbar() {
  const { selectedIds, sessionId, clearSelection, updateElementStyle } = useWdocStore()
  const [showPrompt, setShowPrompt] = useState(false)
  const [promptText, setPromptText] = useState('')
  const [loading, setLoading] = useState(false)

  const isVisible = selectedIds.size > 0

  const applyStyle = async (style) => {
    if (!sessionId) {
      // Mode démo : mise à jour locale uniquement
      selectedIds.forEach(id => updateElementStyle(id, style))
      toast.success(`Style "${style}" appliqué`)
      clearSelection()
      return
    }

    setLoading(true)
    try {
      const ids = Array.from(selectedIds)
      await formatSelection(sessionId, ids, `Applique le style ${style}`, false)
      ids.forEach(id => updateElementStyle(id, style))
      toast.success(`Style "${style}" appliqué sur ${ids.length} élément(s)`)
      clearSelection()
    } catch (err) {
      toast.error('Erreur lors de la modification')
    } finally {
      setLoading(false)
    }
  }

  const sendPrompt = async () => {
    if (!promptText.trim()) return
    setLoading(true)
    try {
      if (sessionId) {
        await formatSelection(sessionId, Array.from(selectedIds), promptText, false)
      }
      toast.success(`Instruction envoyée : "${promptText.substring(0, 40)}…"`)
      setShowPrompt(false)
      setPromptText('')
      clearSelection()
    } catch (err) {
      toast.error('Erreur')
    } finally {
      setLoading(false)
    }
  }

  return (
    <AnimatePresence>
      {isVisible && (
        <motion.div
          className={styles.toolbar}
          initial={{ opacity: 0, y: 8, scale: 0.97 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 8, scale: 0.97 }}
          transition={{ duration: 0.15 }}
        >
          <span className={styles.count}>{selectedIds.size} para.</span>
          <div className={styles.divider} />

          {!showPrompt ? (
            <>
              {STYLE_SHORTCUTS.map(({ label, style }) => (
                <button
                  key={style}
                  className={styles.btn}
                  onClick={() => applyStyle(style)}
                  disabled={loading}
                >
                  {label}
                </button>
              ))}
              <div className={styles.divider} />
              <button
                className={`${styles.btn} ${styles.btnAi}`}
                onClick={() => setShowPrompt(true)}
              >
                ✦ IA
              </button>
            </>
          ) : (
            <div className={styles.promptRow}>
              <input
                autoFocus
                className={styles.promptInput}
                value={promptText}
                onChange={e => setPromptText(e.target.value)}
                placeholder="Instruction pour cette sélection…"
                onKeyDown={e => { if (e.key === 'Enter') sendPrompt(); if (e.key === 'Escape') setShowPrompt(false) }}
              />
              <button className={`${styles.btn} ${styles.btnAi}`} onClick={sendPrompt} disabled={loading}>
                Envoyer
              </button>
              <button className={styles.btn} onClick={() => setShowPrompt(false)}>✕</button>
            </div>
          )}
        </motion.div>
      )}
    </AnimatePresence>
  )
}
