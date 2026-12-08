
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],

  build: {
    outDir: 'dist',
    assetsDir: 'assets',
    sourcemap: false,
    rollupOptions: {
      output: {
        manualChunks: {
          vendor: ['react', 'react-dom'],
          router: ['react-router-dom'],
        },
      },
    },
  },

  server: {
    port: 5173,
    host: '0.0.0.0',
    allowedHosts: true,
    cors: true,

    proxy: {
      '/ask': 'http://127.0.0.1:8010',
      '/health': 'http://127.0.0.1:8010',
      '/feedback': 'http://127.0.0.1:8010',
      '/chat/': 'http://127.0.0.1:8010',
      '/v2': 'http://127.0.0.1:8010',
      '/api': 'http://127.0.0.1:8010',
      '/auth': 'http://127.0.0.1:8010',
      '^/user/': 'http://127.0.0.1:8010',
      '^/guru/': 'http://127.0.0.1:8010',
    },
  },

  preview: {
    port: 4173,
    host: '0.0.0.0',
  },
})
