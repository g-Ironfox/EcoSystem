import { defineConfig } from 'vite';
import { resolve } from 'node:path';

export default defineConfig({
  server: {
    proxy: {
      '/api': process.env.VITE_API_PROXY_TARGET ?? 'http://localhost:8000',
      '/ws': { target: (process.env.VITE_API_PROXY_TARGET ?? 'http://localhost:8000').replace('http', 'ws'), ws: true },
    },
  },
  build: {
    rollupOptions: {
      input: {
        game: resolve(__dirname, 'index.html'),
        admin: resolve(__dirname, 'admin.html'),
        editor: resolve(__dirname, 'editor.html'),
      },
    },
  },
});
