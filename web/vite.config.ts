import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 15173,
    strictPort: true,
    // Proxy /api chỉ dùng cho dev server.
    proxy: {
      '/api': {
        // Compose dùng backend:18000; chạy Vite trên host dùng cổng 28000.
        target: process.env.BACKEND_INTERNAL_URL ?? 'http://localhost:28000',
        changeOrigin: true,
      },
    },
  },
});
