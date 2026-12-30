import { defineConfig } from 'vite';

const target = process.env.GEARBOX_API_URL || 'http://127.0.0.1:8000';
const proxy = Object.fromEntries(['/api', '/health'].map((prefix) => [prefix, { target, changeOrigin: true }]));

export default defineConfig({
  server: { proxy },
  preview: { proxy },
});
