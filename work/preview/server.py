#!/usr/bin/env python3
"""Static live-preview server for the Neymar 3D animation deliverables.

Serves / -> work/preview/index.html and all other paths from work/,
with byte-range support for smooth MP4 seeking.
"""
import mimetypes
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # /home/user/3d-Human/work
mimetypes.add_type('video/mp4', '.mp4')
mimetypes.add_type('model/gltf-binary', '.glb')
mimetypes.add_type('application/octet-stream', '.blend')


class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        path = path.split('?', 1)[0].split('#', 1)[0]
        if path in ('/', '/index.html'):
            return str(ROOT / 'preview' / 'index.html')
        rel = path.lstrip('/')
        return str(ROOT / rel)

    def send_head(self):
        path = self.translate_path(self.path)
        if not os.path.isfile(path):
            return super().send_head()
        try:
            f = open(path, 'rb')
        except OSError:
            self.send_error(404, 'File not found')
            return None
        fs = os.fstat(f.fileno())
        size = fs.st_size
        ctype = self.guess_type(path)
        rng = self.headers.get('Range')
        if rng and rng.startswith('bytes='):
            spec = rng.split('=', 1)[1]
            start_s, _, end_s = spec.partition('-')
            start = int(start_s) if start_s else 0
            end = int(end_s) if end_s else size - 1
            end = min(end, size - 1)
            if start > end or start >= size:
                f.close()
                self.send_error(416, 'Range Not Satisfiable')
                return None
            self.send_response(206)
            self.send_header('Content-Type', ctype)
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
            self.send_header('Content-Length', str(end - start + 1))
            self.end_headers()
            f.seek(start)
            self._range_end = end
        else:
            self.send_response(200)
            self.send_header('Content-Type', ctype)
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Content-Length', str(size))
            self.end_headers()
            self._range_end = size - 1
        return f

    def copyfile(self, source, outputfile):
        remaining = self._range_end - source.tell() + 1
        while remaining > 0:
            chunk = source.read(min(64 * 1024, remaining))
            if not chunk:
                break
            outputfile.write(chunk)
            remaining -= len(chunk)

    def log_message(self, fmt, *args):
        if '/f000' not in self.path and 'Range' not in fmt:
            super().log_message(fmt, *args)


if __name__ == '__main__':
    port = int(os.environ.get('PORT', '8080'))
    server = ThreadingHTTPServer(('0.0.0.0', port), Handler)
    print(f'Live preview on http://0.0.0.0:{port}/', flush=True)
    server.serve_forever()
