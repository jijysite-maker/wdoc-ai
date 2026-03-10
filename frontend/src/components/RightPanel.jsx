import React from 'react'
import { useWdocStore } from '../store/useWdocStore.js'
import styles from './RightPanel.module.css'

const DOT_COLORS = {
  Title: '#0f0f0f', Subtitle: '#7a7269',
  Heading1: '#0f0f0f', Heading2: '#7a7269', Heading3: '#d4cfc4',
  Normal: 'transparent', Quote: '#c0392b', IntenseQuote: '#c0392b',
  TABLE: '#b5860d',
}

const INDENT = { Title: 0, Subtitle: 0, Heading1: 0, Heading2: 1, Heading3: 2 }

export default function RightPanel() {
  const { elements, integrityHash, lastIntegrityResult, lastStats } = useWdocStore()

  const structureItems = elements.filter(e =>
    ['Title', 'Subtitle', 'Heading1', 'Heading2', 'Heading3'].includes(e.style) ||
    e.type === 'table'
  )

  const scrollTo = (id) => {
    // Dans la version complète : synchronisation avec le viewer
    document.querySelector(`[data-id="${id}"]`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }

  return (
    <aside className={styles.panel}>

      {/* Structure */}
      <section className={styles.section}>
        <div className={styles.label}>Structure</div>
      </section>

      <div className={styles.tree}>
        {structureItems.length === 0 ? (
          <div className={styles.treeEmpty}>La structure apparaîtra ici</div>
        ) : (
          structureItems.map(elem => {
            const indent = INDENT[elem.style] ?? (elem.type === 'table' ? 1 : 2)
            const dot = DOT_COLORS[elem.style] || DOT_COLORS.TABLE
            const preview = elem.text_preview?.substring(0, 45) || ''

            return (
              <button
                key={elem.id}
                className={styles.treeItem}
                style={{ paddingLeft: 8 + indent * 14 }}
                onClick={() => scrollTo(elem.id)}
              >
                <span
                  className={styles.dot}
                  style={{
                    background: dot === 'transparent' ? 'transparent' : dot,
                    border: dot === 'transparent' ? '1px solid var(--rule)' : 'none',
                  }}
                />
                <span className={styles.treeText}>{preview}{preview.length >= 45 ? '…' : ''}</span>
              </button>
            )
          })
        )}
      </div>

      {/* Stats formatage */}
      {lastStats && (
        <section className={styles.section}>
          <div className={styles.label}>Dernière opération</div>
          <div className={styles.statRow}>
            <span>Styles appliqués</span>
            <span>{lastStats.instructions_applied}</span>
          </div>
          {lastStats.tokens_used > 0 && (
            <div className={styles.statRow}>
              <span>Tokens IA</span>
              <span>{lastStats.tokens_used.toLocaleString()}</span>
            </div>
          )}
        </section>
      )}

      {/* Intégrité */}
      <div className={styles.integrityPanel}>
        <div className={styles.label}>Bouclier d'intégrité SHA-256</div>

        {integrityHash ? (
          <div className={styles.hashDisplay}>
            <div style={{ color: 'var(--muted)', marginBottom: 4, fontSize: 9 }}>Hash source :</div>
            {integrityHash}
          </div>
        ) : (
          <div className={styles.hashDisplay}>En attente d'un document…</div>
        )}

        {lastIntegrityResult !== null && (
          <div className={`${styles.integrityResult} ${lastIntegrityResult ? styles.integrityPass : styles.integrityFail}`}>
            {lastIntegrityResult
              ? '✓ Texte identique au bit près'
              : '✗ Violation — opération annulée'
            }
          </div>
        )}
      </div>

    </aside>
  )
}
