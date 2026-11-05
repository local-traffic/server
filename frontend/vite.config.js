import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const DJANGO_URL = 'http://localhost:8000'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 3000,
    proxy: Object.fromEntries(['/api', '/_allauth', '/accounts', '/admin'].map((path) => [path, DJANGO_URL]))
  },
  build: { chunkSizeWarningLimit: 1500 }
})
