import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

const proxy = {
  '/api': {
    target: process.env.BACKEND_INTERNAL_URL ?? 'http://127.0.0.1:28000',
    changeOrigin: true,
    // Gửi X-Forwarded-Host: log backend biết khách vào qua localhost, Wi-Fi hay Radmin.
    xfwd: true,
  },
};

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 15173,
    strictPort: true,
    // Compose dùng backend:18000; chạy trên host dùng cổng 28000.
    proxy,
  },
  preview: { proxy },
});
