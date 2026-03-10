import React, { useEffect } from 'react'
import { Toaster } from 'react-hot-toast'
import Header from './components/Header.jsx'
import LeftPanel from './components/LeftPanel.jsx'
import DocumentViewer from './components/DocumentViewer.jsx'
import RightPanel from './components/RightPanel.jsx'
import SelectionToolbar from './components/SelectionToolbar.jsx'
import styles from './styles/App.module.css'
import { checkApiHealth } from './api/wdocApi.js'
import { useWdocStore } from './store/useWdocStore.js'
import toast from 'react-hot-toast'

export default function App() {
  const setStatus = useWdocStore(s => s.setStatus)

  useEffect(() => {
    checkApiHealth().then(({ available, mode }) => {
      if (!available) {
        toast('API backend non détectée — mode démo activé', {
          icon: 'ℹ️',
          style: { background: '#0f0f0f', color: '#f5f3ee', fontSize: '12px' },
          duration: 5000,
        })
      } else if (mode === 'mock') {
        toast('Connecté en mode mock (sans clé API Anthropic)', {
          icon: '⚠️',
          style: { background: '#0f0f0f', color: '#f5f3ee', fontSize: '12px' },
        })
      }
    })
  }, [])

  return (
    <div className={styles.app}>
      <Toaster
        position="bottom-right"
        toastOptions={{
          style: { fontFamily: 'DM Sans, sans-serif', fontSize: '13px' },
        }}
      />
      <Header />
      <div className={styles.body}>
        <LeftPanel />
        <DocumentViewer />
        <RightPanel />
      </div>
      <SelectionToolbar />
    </div>
  )
}
