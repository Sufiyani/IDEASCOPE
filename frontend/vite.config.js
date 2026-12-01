import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The app always calls the API at /api (e.g. axios baseURL '/api').
// - production: Caddy passes /api/* to the API container (deploy/Caddyfile)
// - development: this proxy does the same; inside docker compose the API is
//   http://api:8000, on the laptop without docker it is http://localhost:8000
const apiTarget = process.env.VITE_API_PROXY || 'http://localhost:8000';

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy: {
      '/api': {
        target: apiTarget,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
});
