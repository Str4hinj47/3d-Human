import { defineConfig } from 'vite';

// Serves only the king's castle page, at the root of its own port. It keeps its own cache so that it can run beside `npm run dev`.
export default defineConfig({
  cacheDir: 'node_modules/.vite-king',
  server: { host: '0.0.0.0', port: 5176, strictPort: true, allowedHosts: true },
  optimizeDeps: { entries: ['king.html'] },
  plugins: [
    {
      name: 'king-at-root',
      configureServer(server) {
        server.middlewares.use((request, _response, next) => {
          request.url = request.url.replace(/^\/(index\.html)?(?=\?|$)/, '/king.html');
          next();
        });
      },
    },
  ],
});
