import vue from '@vitejs/plugin-vue'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  const proxy = {
    '/api': env.VITE_DEV_API_TARGET || 'http://127.0.0.1:8000',
  }

  return { plugins: [vue()], server: { proxy }, preview: { proxy } }
})
