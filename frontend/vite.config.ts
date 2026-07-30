import { fileURLToPath, URL } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  build: {
    // Not the default "assets": when the backend serves this build from one
    // port, /assets/* is already a client route (a car's detail page), and the
    // bundle directory would shadow it.
    assetsDir: 'static',
  },
  server: {
    port: 5173,
    // Proxying keeps the SPA same-origin with the API in development, so the
    // session cookie is sent as a first-party cookie exactly as it will be in
    // the built app. Talking to :8000 directly would make it cross-site.
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
