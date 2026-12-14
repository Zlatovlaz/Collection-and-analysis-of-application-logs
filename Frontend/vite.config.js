import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const token = process.env.LOG_TOKEN || env.LOG_TOKEN;

  return {
    plugins: [react()],
    server: {
      proxy: {
        '/api': {
          target: process.env.API_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: true,
          configure: (proxy) => {
            proxy.on('proxyReq', (proxyReq) => {
              if (token) proxyReq.setHeader('Authorization', `Bearer ${token}`);
            });
          }
        },
        '/health': {
          target: process.env.API_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: true
        }
      }
    }
  };
});
