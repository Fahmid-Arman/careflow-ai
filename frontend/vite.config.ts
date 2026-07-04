/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      // Keep SPA development same-origin with the Django backend so session
      // cookies and CSRF work without any CORS configuration. changeOrigin is
      // false on purpose: the forwarded Host header stays the browser origin
      // (localhost:5173), so Django's CSRF origin check treats API calls as
      // same-origin and no CSRF_TRUSTED_ORIGINS entry is required.
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: false,
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/setupTests.ts',
    css: false,
  },
})
