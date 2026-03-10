import React from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useWdocStore } from '../store/useWdocStore.js'
import { getDownloadUrl } from '../api/wdocApi.js'
import styles from './Header.module.css'

const STATUS_CONFIG = {
  idle:       { label: 'PRÊT',       cls: styles.statusIdle },
  uploading:  { label: 'CHARGEMENT…', cls: styles.statusProcessing },
  analyzing:  { label: 'ANALYSE…',   cls: styles.statusProcessing },
  formatting: { label: 'IA EN COURS…', cls: styles.statusProcessing },
  done:       { label: 'FORMATÉ',    cls: styles.statusSuccess },
  error:      { label: 'ERREUR',     cls: styles.statusError },
}

export default function Header() {
  const { filename, status, outputId, lastIntegrityResult } = useWdocStore()
  const config = STATUS_CONFIG[status] || STATUS_CONFIG.idle

  return (
    <header className={styles.header}>
      {/* Logo */}
      <div className={styles.logo}>
        <span className={styles.logoText}>Wdoc</span>
        <span className={styles.logoDot}>.</span>
        <span className={styles.logoText}>ai</span>
        <span className={styles.logoSub}>Studio</span>
      </div>

      <div className={styles.divider} />

      {/* Fichier actif */}
      <span className={styles.filename}>
        {filename || 'Aucun document chargé'}
      </span>

      {/* Actions droite */}
      <div className={styles.actions}>
        {/* Badge intégrité */}
        <AnimatePresence>
          {lastIntegrityResult !== null && (
            <motion.div
              className={`${styles.integrityBadge} ${lastIntegrityResult ? styles.integrityPass : styles.integrityFail}`}
              initial={{ opacity: 0, x: 10 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0 }}
            >
              {lastIntegrityResult ? '● Intégrité vérifiée' : '● Violation détectée'}
            </motion.div>
          )}
        </AnimatePresence>

        {/* Status pill */}
        <div className={`${styles.statusPill} ${config.cls}`}>
          {config.label}
        </div>

        {/* Download */}
        <a
          href={outputId ? getDownloadUrl(outputId) : '#'}
          download="document_formatted.docx"
          className={`${styles.downloadBtn} ${outputId ? styles.downloadActive : styles.downloadDisabled}`}
          onClick={e => !outputId && e.preventDefault()}
          aria-disabled={!outputId}
        >
          ↓ Télécharger
        </a>
      </div>
    </header>
  )
}
