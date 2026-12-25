import { defineConfig } from 'vite';

export default defineConfig({
  base: './',
  server: { host: '0.0.0.0', port: 5173, allowedHosts: true, forwardConsole: { unhandledErrors: true, logLevels: ['error'] } }, // the browser's errors show in this server's log
  preview: { host: '0.0.0.0', port: 4173, allowedHosts: true },
  build: { chunkSizeWarningLimit: 900, rolldownOptions: { input: ['index.html', 'people.html', 'characters.html'] } },
});
