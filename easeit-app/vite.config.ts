import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5180,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
  // 本地 `vite preview` 也把 /api 代理到后端，
  // 这样还原度截图能拿到真实训练数据（记录页要显示真实分数）。
  // 默认指向线上后端；本地跑后端时用 EASEIT_API_TARGET 覆盖。
  preview: {
    host: '127.0.0.1',
    port: 4173,
    proxy: {
      '/api': {
        target: process.env.EASEIT_API_TARGET || 'https://121.4.18.225',
        changeOrigin: true,
        secure: false,
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
})
