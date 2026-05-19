import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    strictPort: true,
    // dev 期间把 /api 转给后端,生产 (Electron) 由前端代码直接拼绝对地址
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:7621',
        changeOrigin: true,
      },
    },
  },
  // Electron 加载本地 file:// 资源时,asset 路径必须是相对的
  base: './',
  build: {
    outDir: 'dist',
    emptyOutDir: true,
    target: 'es2020',
    sourcemap: false,
  },
})
