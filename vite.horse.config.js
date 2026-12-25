import { defineConfig } from 'vite';

// Serves only the horse page, at the root of its own port. It keeps its own cache so that it can run beside `npm run dev`.
export default defineConfig({
  cacheDir: 'node_modules/.vite-horse',
  server: { host: '0.0.0.0', port: 5175, strictPort: true, allowedHosts: true },
  optimizeDeps: { entries: ['horse.html'] },
  plugins: [
    {
      name: 'horse-at-root',
      configureServer(server) {
        server.middlewares.use((request, _response, next) => {
          request.url = request.url.replace(/^\/(index\.html)?(?=\?|$)/, '/horse.html');
          next();
        });
      },
    },
  ],
});
