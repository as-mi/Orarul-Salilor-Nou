import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const backend = process.env.BACKEND_URL ?? 'http://localhost:8347'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      // xfwd: proxy-ul adaugă IP-ul vizitatorului în X-Forwarded-For (limitarea sesizărilor)
      '/api': { target: backend, changeOrigin: true, xfwd: true },
      '/auth': { target: backend, changeOrigin: true },
    },
  },
})
