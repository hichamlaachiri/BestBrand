import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const proxyConfig = {
  '/api': {
    target: 'http://127.0.0.1:5001',
    changeOrigin: true,
    secure: false
  },
  '/wp-json': {
    target: 'https://ghostwhite-chamois-737385.hostingersite.com',
    changeOrigin: true,
    secure: false,
    headers: {
      'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
  }
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  build: {
    target: 'es2020',
    cssCodeSplit: true,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('node_modules/react') || id.includes('node_modules/react-dom')) {
            return 'vendor-react';
          }
          if (id.includes('node_modules/lucide-react')) {
            return 'vendor-icons';
          }
        }
      }
    }
  },
  server: {
    port: 3000,
    strictPort: true,
    host: true,
    allowedHosts: true,
    proxy: proxyConfig
  },
  preview: {
    port: 3000,
    strictPort: true,
    host: true,
    allowedHosts: true,
    proxy: proxyConfig
  }
})
