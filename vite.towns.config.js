import { defineConfig } from 'vite';

// Serves only the towns page, at the root of its own port. It keeps its own cache so that it can run beside `npm run dev`.
export default defineConfig({
  cacheDir: 'node_modules/.vite-towns',
  server: { host: '0.0.0.0', port: 5177, strictPort: true, allowedHosts: true },
  optimizeDeps: { entries: ['towns.html'] },
  plugins: [
    {
      name: 'towns-at-root',
      configureServer(server) {
        server.middlewares.use((request, _response, next) => {
          request.url = request.url.replace(/^\/(index\.html)?(?=\?|$)/, '/towns.html');
          next();
        });
      },
    },
  ],
});
