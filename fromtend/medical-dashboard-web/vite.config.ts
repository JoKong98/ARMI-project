import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: 'https://k14a208.p.ssafy.io',
        changeOrigin: true,
        secure: false,
      },
      '/ws': {
        target: 'https://k14a208.p.ssafy.io',
        changeOrigin: true,
        secure: false,
        ws: true,
      },
    },
  },
})
