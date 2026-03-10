import React, { useCallback, useState } from 'react'
import { useDropzone } from 'react-dropzone'
import { motion } from 'framer-motion'
import toast from 'react-hot-toast'
import { useWdocStore } from '../store/useWdocStore.js'
import { uploadDocument, formatDocument, getDocumentElements } from '../api/wdocApi.js'
import styles from './LeftPanel.module.css'

const PRESETS = {
  juridique: {
    prompt: "Formate ce document comme un contrat juridique professionnel en droit français. Identifie clairement les articles (Heading1), sous-articles (Heading2), les définitions clés (IntenseQuote), le corps de texte en Normal.",
    context: "contrat juridique, droit des affaires français",
    icon: "⚖️",
    label: "Contrat juridique",
  },
  rapport: {
    prompt: "Structure ce document comme un rapport d'activité professionnel. Identifie le titre principal, les sections, les conclusions. Corps de texte aéré.",
    context: "rapport d'activité, document d'entreprise",
    icon: "📊",
    label: "Rapport d'activité",
  },
  academique: {
    prompt: "Applique une mise en page académique stricte : titre, introduction, développement avec niveaux de titres cohérents, conclusion. Style sobre et rigoureux.",
    context: "mémoire universitaire, thèse, document académique",
    icon: "🎓",
    label: "Document académique",
  },
  memo: {
    prompt: "Formate ce document comme une note interne professionnelle. Structure claire, hiérarchie lisible, points clés mis en valeur.",
    context: "mémo interne, note de service",
    icon: "📝",
    label: "Note interne",
  },
}

export default function LeftPanel() {
  const {
    sessionId, docStats, status,
    setSession, setElements, setStatus, setFormatResult,
  } = useWdocStore()

  const [prompt, setPrompt] = useState('')
  const [context, setContext] = useState('')
  const [confidence, setConfidence] = useState(0.7)

  const isLoaded = !!sessionId
  const isProcessing = ['uploading', 'analyzing', 'formatting'].includes(status)

  // ── Upload ──────────────────────────────────────────────────────────────
  const onDrop = useCallback(async (acceptedFiles) => {
    const file = acceptedFiles[0]
    if (!file) return
    if (!file.name.endsWith('.docx')) {
      toast.error('Seuls les fichiers .docx sont acceptés')
      return
    }

    setStatus('uploading')
    try {
      const data = await uploadDocument(file, (pct) => {
        // Possibilité d'afficher la progression ici
      })
      setSession(data)
      setStatus('analyzing')

      // Charger les éléments
      const elemsData = await getDocumentElements(data.session_id)
      setElements(elemsData.elements)
      setStatus('idle')
      toast.success(`${data.total_paragraphs} paragraphes analysés`)
    } catch (err) {
      setStatus('error')
      toast.error(err.response?.data?.detail || 'Erreur lors du chargement')
    }
  }, [setSession, setElements, setStatus])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'] },
    maxFiles: 1,
    disabled: isProcessing,
  })

  // ── Format ──────────────────────────────────────────────────────────────
  const handleFormat = async () => {
    if (!sessionId || isProcessing) return
    setStatus('formatting')
    try {
      const data = await formatDocument(sessionId, { prompt, context, confidence })
      setFormatResult(data)

      // Recharger les éléments avec les nouveaux styles
      const elemsData = await getDocumentElements(sessionId)
      setElements(elemsData.elements)

      setStatus('done')
      toast.success(
        `${data.instructions_applied} styles appliqués — intégrité ${data.integrity_verified ? '✅' : '❌'}`,
        { duration: 5000 }
      )
    } catch (err) {
      setStatus('error')
      toast.error(err.response?.data?.detail || 'Erreur lors du formatage')
    }
  }

  const applyPreset = (key) => {
    const preset = PRESETS[key]
    setPrompt(preset.prompt)
    setContext(preset.context)
  }

  return (
    <aside className={styles.panel}>

      {/* ── Upload ── */}
      <section className={styles.section}>
        <div className={styles.label}>Document source</div>

        {!isLoaded ? (
          <div
            {...getRootProps()}
            className={`${styles.dropzone} ${isDragActive ? styles.dropzoneActive : ''}`}
          >
            <input {...getInputProps()} />
            <span className={styles.dropIcon}>📄</span>
            <div className={styles.dropText}>
              <strong>Déposer un .docx</strong>
              ou cliquer pour parcourir
            </div>
          </div>
        ) : (
          <motion.div
            className={styles.docInfo}
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
          >
            {[
              ['Paragraphes', docStats?.total_paragraphs],
              ['Tables', docStats?.total_tables],
              ['Caractères', docStats?.total_chars?.toLocaleString()],
            ].map(([label, val]) => (
              <div className={styles.docStat} key={label}>
                <span>{label}</span>
                <span>{val ?? '—'}</span>
              </div>
            ))}
            <button
              className={styles.btnSecondary}
              onClick={() => { useWdocStore.getState().clearSession(); setStatus('idle') }}
              style={{ marginTop: 10 }}
            >
              ✕ Changer de document
            </button>
          </motion.div>
        )}
      </section>

      {/* ── Prompt ── */}
      <section className={styles.section}>
        <div className={styles.label}>Instruction de mise en page</div>
        <textarea
          className={styles.textarea}
          value={prompt}
          onChange={e => setPrompt(e.target.value)}
          placeholder="Ex: Formate ce document comme un contrat juridique professionnel…"
          rows={4}
          disabled={!isLoaded || isProcessing}
        />
        <div className={styles.contextRow}>
          <span>Contexte</span>
          <input
            type="text"
            className={styles.contextInput}
            value={context}
            onChange={e => setContext(e.target.value)}
            placeholder="contrat, rapport, thèse…"
            disabled={!isLoaded || isProcessing}
          />
        </div>

        <div className={styles.confidenceRow}>
          <span>Seuil IA</span>
          <div className={styles.sliderGroup}>
            <input
              type="range"
              min="0.5" max="1" step="0.05"
              value={confidence}
              onChange={e => setConfidence(parseFloat(e.target.value))}
              disabled={!isLoaded || isProcessing}
              className={styles.slider}
            />
            <span className={styles.sliderVal}>{Math.round(confidence * 100)}%</span>
          </div>
        </div>

        <button
          className={`${styles.btnPrimary} ${isProcessing ? styles.btnLoading : ''}`}
          onClick={handleFormat}
          disabled={!isLoaded || isProcessing}
        >
          {isProcessing ? '' : 'Mettre en page avec l\'IA'}
        </button>
      </section>

      {/* ── Presets ── */}
      <section className={styles.section}>
        <div className={styles.label}>Presets rapides</div>
        <div className={styles.presets}>
          {Object.entries(PRESETS).map(([key, preset]) => (
            <button
              key={key}
              className={styles.presetBtn}
              onClick={() => applyPreset(key)}
              disabled={!isLoaded || isProcessing}
            >
              <span>{preset.icon}</span>
              <span>{preset.label}</span>
            </button>
          ))}
        </div>
      </section>

    </aside>
  )
}
