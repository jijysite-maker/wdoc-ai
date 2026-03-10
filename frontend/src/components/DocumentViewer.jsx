import React, { useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useWdocStore } from '../store/useWdocStore.js'
import styles from './DocumentViewer.module.css'

// Mapping style → classes CSS typographiques
const STYLE_CLASSES = {
  Title:          styles.styleTitle,
  Subtitle:       styles.styleSubtitle,
  Heading1:       styles.styleHeading1,
  Heading2:       styles.styleHeading2,
  Heading3:       styles.styleHeading3,
  Normal:         styles.styleNormal,
  BodyText:       styles.styleNormal,
  Quote:          styles.styleQuote,
  IntenseQuote:   styles.styleIntenseQuote,
  Caption:        styles.styleCaption,
  ListParagraph:  styles.styleList,
  ListBullet:     styles.styleList,
  TABLE:          styles.styleTable,
}

function ParagraphBlock({ elem, isSelected, onClick }) {
  const styleClass = STYLE_CLASSES[elem.style] || styles.styleNormal

  return (
    <motion.div
      layout
      className={`
        ${styles.block}
        ${elem.is_frozen ? styles.blockFrozen : styles.blockEditable}
        ${isSelected ? styles.blockSelected : ''}
      `}
      onClick={elem.is_frozen ? undefined : onClick}
      title={elem.is_frozen ? 'Élément gelé (champ ou tableau)' : undefined}
    >
      <div className={styleClass}>
        {elem.text_preview}
        {elem.text_preview?.length >= 200 && <span className={styles.ellipsis}>…</span>}
      </div>

      {/* Badge style au survol */}
      {!elem.is_frozen && (
        <span className={styles.styleBadge}>
          {elem.style || 'Normal'}
        </span>
      )}

      {/* Indicateur gelé */}
      {elem.is_frozen && (
        <span className={styles.frozenBadge}>🔒</span>
      )}
    </motion.div>
  )
}

function TableBlock({ elem }) {
  return (
    <div className={`${styles.block} ${styles.blockFrozen}`}>
      <div className={styles.styleTable}>
        {elem.text_preview}
        <span className={styles.frozenBadge}>🔒</span>
      </div>
    </div>
  )
}

export default function DocumentViewer() {
  const { elements, selectedIds, toggleSelection, clearSelection, sessionId } = useWdocStore()
  const viewerRef = useRef(null)

  // Fermer la sélection au clic en dehors
  useEffect(() => {
    const handler = (e) => {
      if (!e.target.closest('[data-para-block]')) {
        clearSelection()
      }
    }
    document.addEventListener('click', handler)
    return () => document.removeEventListener('click', handler)
  }, [clearSelection])

  // Raccourci clavier Escape
  useEffect(() => {
    const handler = (e) => { if (e.key === 'Escape') clearSelection() }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [clearSelection])

  return (
    <main className={styles.viewer} ref={viewerRef}>
      <div className={styles.page}>

        {/* État vide */}
        <AnimatePresence>
          {!sessionId && (
            <motion.div
              className={styles.emptyState}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
            >
              <span className={styles.emptyIcon}>✦</span>
              <div className={styles.emptyTitle}>Studio Wdoc</div>
              <div className={styles.emptySub}>Importez un document .docx pour commencer</div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Document */}
        <AnimatePresence>
          {sessionId && elements.length === 0 && (
            <motion.div className={styles.loading} initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
              {Array.from({ length: 8 }).map((_, i) => (
                <div
                  key={i}
                  className={styles.skeleton}
                  style={{ width: `${75 + Math.random() * 25}%`, height: i % 4 === 0 ? 24 : 14, marginBottom: 12 }}
                />
              ))}
            </motion.div>
          )}
        </AnimatePresence>

        {elements.map((elem) => {
          const isSelected = selectedIds.has(elem.id)

          if (elem.type === 'table') {
            return <TableBlock key={elem.id} elem={elem} />
          }

          return (
            <ParagraphBlock
              key={elem.id}
              elem={elem}
              isSelected={isSelected}
              onClick={(e) => {
                e.stopPropagation()
                if (e.shiftKey && selectedIds.size > 0) {
                  const lastId = Array.from(selectedIds).at(-1)
                  useWdocStore.getState().selectRange(lastId, elem.id)
                } else {
                  toggleSelection(elem.id)
                }
              }}
              data-para-block
            />
          )
        })}

        {/* Pied de page */}
        {elements.length > 0 && (
          <div className={styles.pageFooter}>
            <span>{elements.filter(e => e.type === 'paragraph').length} paragraphes</span>
            {selectedIds.size > 0 && (
              <span className={styles.selectionCount}>{selectedIds.size} sélectionné(s)</span>
            )}
          </div>
        )}

      </div>
    </main>
  )
}
