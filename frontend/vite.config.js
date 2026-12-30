import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Dev: the React app calls /api/... and Vite proxies it to Django on :8000
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/media': { target: 'http://127.0.0.1:8000', changeOrigin: true },
    },
  },
  test: { environment: 'jsdom', globals: true },
});
