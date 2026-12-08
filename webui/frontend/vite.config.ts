import { defineConfig } from 'vite';
import { resolve } from 'node:path';

export default defineConfig({
  server: {
    // Docker Desktop bind mounts on Windows may not emit file change events.
    watch: { usePolling: true, interval: 250 },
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
