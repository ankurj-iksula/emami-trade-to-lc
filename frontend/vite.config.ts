// Purpose: Vite build config for the Trade to LC web app (React + Tailwind v4).
// Scope: dev server proxies /api to the Django backend so the live API mode works locally.
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import { fileURLToPath, URL } from 'node:url';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: {
    port: 5173,
    proxy: { '/api': { target: process.env.VITE_BACKEND_URL ?? 'http://localhost:8000', changeOrigin: true } },
  },
  build: {
    rollupOptions: {
      output: { manualChunks: { echarts: ['echarts'], aggrid: ['ag-grid-community', 'ag-grid-react'] } },
    },
  },
});
