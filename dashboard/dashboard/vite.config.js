import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The React app calls /api/... and Vite forwards it to the Flask API,
// so no CORS setup is needed.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': 'http://127.0.0.1:5001' },
  },
})
