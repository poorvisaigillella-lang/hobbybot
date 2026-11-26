import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// During development, any request to /api is forwarded to the FastAPI server,
// so the frontend can call "/api/..." without hardcoding the backend URL.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Pre-bundle all dependencies on startup so React is never loaded twice.
  optimizeDeps: {
    include: ['react', 'react-dom', 'react-dom/client', 'react-router-dom', 'axios', 'lucide-react'],
  },
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
})
