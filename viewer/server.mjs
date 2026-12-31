import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const PORT = Number(process.env.PORT || 4173);
const HOST = '0.0.0.0';

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.glb': 'model/gltf-binary',
  '.gltf': 'model/gltf+json',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
};

const MOUNTS = [
  ['/vendor/three/build/', path.join(__dirname, 'node_modules/three/build')],
  ['/vendor/three/addons/', path.join(__dirname, 'node_modules/three/examples/jsm')],
  ['/assets/', path.join(ROOT, 'assets')],
  ['/renders/', path.join(ROOT, 'renders')],
];

function resolveFile(urlPath) {
  const clean = decodeURIComponent(urlPath.split('?')[0]);
  if (clean === '/' || clean === '/index.html') {
    return path.join(__dirname, 'index.html');
  }
  if (clean === '/fight' || clean === '/fight/') {
    return path.join(__dirname, 'fight.html');
  }
  if (clean === '/knight' || clean === '/knight/') {
    return path.join(__dirname, 'knight.html');
  }
  for (const [prefix, dir] of MOUNTS) {
    if (clean.startsWith(prefix)) {
      const rel = clean.slice(prefix.length);
      const target = path.resolve(dir, rel);
      if (target === dir || target.startsWith(dir + path.sep)) {
        return target;
      }
      return null;
    }
  }
  // Serve static files directly from viewer/
  const viewerTarget = path.resolve(__dirname, clean.replace(/^\/+/, ''));
  if (viewerTarget.startsWith(__dirname + path.sep)) {
    return viewerTarget;
  }
  return null;
}

const server = http.createServer((req, res) => {
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET, HEAD, OPTIONS');
  res.setHeader('Cache-Control', 'no-cache');

  if (req.method === 'OPTIONS') {
    res.writeHead(204);
    res.end();
    return;
  }
  if (req.method !== 'GET' && req.method !== 'HEAD') {
    res.writeHead(405);
    res.end('Method Not Allowed');
    return;
  }

  const filePath = resolveFile(req.url || '/');
  if (!filePath) {
    res.writeHead(403);
    res.end('Forbidden');
    return;
  }

  fs.stat(filePath, (err, stat) => {
    if (err || !stat.isFile()) {
      res.writeHead(404);
      res.end('Not Found');
      return;
    }
    const ext = path.extname(filePath).toLowerCase();
    res.writeHead(200, {
      'Content-Type': MIME[ext] || 'application/octet-stream',
      'Content-Length': stat.size,
    });
    if (req.method === 'HEAD') {
      res.end();
      return;
    }
    fs.createReadStream(filePath).pipe(res);
  });
});

server.listen(PORT, HOST, () => {
  console.log(`3D Human Viewer listening on http://${HOST}:${PORT}`);
});
