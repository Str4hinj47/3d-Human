import { defineConfig } from 'vite';

// Serves only the characters page, at the root of its own port. It keeps its own cache so that it can run beside `npm run dev`.
export default defineConfig({
  cacheDir: 'node_modules/.vite-characters',
  server: { host: '0.0.0.0', port: 5174, strictPort: true, allowedHosts: true },
  optimizeDeps: { entries: ['characters.html'] },
  plugins: [
    {
      name: 'characters-at-root',
      configureServer(server) {
        server.middlewares.use((request, _response, next) => {
          request.url = request.url.replace(/^\/(index\.html)?(?=\?|$)/, '/characters.html');
          next();
        });
      },
    },
  ],
});
