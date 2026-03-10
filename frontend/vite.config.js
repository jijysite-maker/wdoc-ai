import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',  // Requis pour Docker
    port: 5173,
    proxy: {
      // Proxy l'API pour éviter les problèmes CORS en dev
      '/api': {
        target: 'http://api:8000',  // Nom du service Docker
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
  define: {
    'import.meta.env.VITE_API_BASE': JSON.stringify(
      process.env.VITE_API_BASE || 'http://localhost:8000'
    ),
  },
})
