import tailwindcss from '@tailwindcss/vite'
import { tanstackRouter } from '@tanstack/router-plugin/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [tanstackRouter({ target: 'react', autoCodeSplitting: true }), react(), tailwindcss()],
  build: {
    rollupOptions: {
      // The app, and the public page about Grafikomat: plain HTML that Caddy serves at /grafik-pracy.
      input: ['index.html', 'grafik-pracy.html'],
    },
  },
  server: {
    port: 5173,
    proxy: {
      // In development Vite forwards the API to Django, the same way Caddy does in Docker.
      '/api': { target: process.env.VITE_API_PROXY ?? 'http://localhost:8000', changeOrigin: false },
    },
  },
})
