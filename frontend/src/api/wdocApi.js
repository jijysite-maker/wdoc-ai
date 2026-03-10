/**
 * Wdoc.ai — Client API
 * Toutes les fonctions de communication avec le backend FastAPI.
 */
import axios from 'axios'

const BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

const client = axios.create({
  baseURL: BASE,
  timeout: 60_000,  // 60s pour les opérations IA
})

// Intercepteur : log des erreurs en développement
client.interceptors.response.use(
  (r) => r,
  (err) => {
    if (import.meta.env.DEV) {
      console.error('[Wdoc API Error]', err.response?.data || err.message)
    }
    return Promise.reject(err)
  }
)

// ── Endpoints ────────────────────────────────────────────────────────────────

/**
 * Upload d'un fichier .docx.
 * @param {File} file
 * @param {function} onProgress - callback(percent)
 * @returns {Promise<{session_id, filename, total_paragraphs, ...}>}
 */
export async function uploadDocument(file, onProgress) {
  const formData = new FormData()
  formData.append('file', file)

  const { data } = await client.post('/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (e) => {
      if (onProgress && e.total) {
        onProgress(Math.round((e.loaded * 100) / e.total))
      }
    },
  })
  return data
}

/**
 * Formate le document entier via l'IA.
 * @param {string} sessionId
 * @param {object} options - { prompt, context, confidence_threshold }
 * @returns {Promise<{output_id, success, integrity_verified, instructions_applied, tokens_used}>}
 */
export async function formatDocument(sessionId, options = {}) {
  const { data } = await client.post('/format', {
    session_id: sessionId,
    prompt: options.prompt || 'Formate ce document de manière professionnelle',
    context: options.context || 'document professionnel',
    confidence_threshold: options.confidence ?? 0.7,
  })
  return data
}

/**
 * Formate une sélection de paragraphes.
 * @param {string} sessionId
 * @param {string[]} paraIds
 * @param {string} instruction
 * @param {boolean} isContentEdit - opt-in pour modification de fond
 */
export async function formatSelection(sessionId, paraIds, instruction, isContentEdit = false) {
  const { data } = await client.post('/format/selection', {
    session_id: sessionId,
    para_ids: paraIds,
    instruction,
    is_content_edit: isContentEdit,
  })
  return data
}

/**
 * Récupère les éléments du document (paginé).
 * @param {string} sessionId
 * @param {number} limit
 * @param {number} offset
 */
export async function getDocumentElements(sessionId, limit = 100, offset = 0) {
  const { data } = await client.get(`/document/${sessionId}/elements`, {
    params: { limit, offset },
  })
  return data
}

/**
 * URL de téléchargement du fichier formaté.
 */
export function getDownloadUrl(outputId) {
  return `${BASE}/download/${outputId}`
}

/**
 * Supprime la session (RGPD).
 */
export async function deleteSession(sessionId) {
  const { data } = await client.delete(`/session/${sessionId}`)
  return data
}

/**
 * Vérifie que l'API est disponible.
 */
export async function checkApiHealth() {
  try {
    const { data } = await client.get('/', { timeout: 3000 })
    return { available: true, mode: data.mode }
  } catch {
    return { available: false, mode: 'offline' }
  }
}
