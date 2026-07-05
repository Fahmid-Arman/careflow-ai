/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Where the dev-server proxy sends /api requests. Local development talks to
// a host-run backend; Docker Compose overrides this with http://backend:8000.
const apiProxyTarget = process.env.VITE_API_PROXY_TARGET ?? 'http://127.0.0.1:8000'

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
        target: apiProxyTarget,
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
