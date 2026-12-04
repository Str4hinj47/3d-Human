#!/usr/bin/env python3
"""Static dev server for game/ with strict no-cache headers.

Why not `python3 -m http.server`? It sends no Cache-Control, so Chrome's regular
reload (F5) keeps heuristically-fresh JS/CSS while re-validating index.html —
a new HTML + stale JS pair then crashes boot on missing element ids.
Every response here is `no-store`, so a refresh always fetches the current files.

Usage: python3 serve.py [port]      (default 8080, binds 0.0.0.0)
"""
import http.server, os, socketserver, sys

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "game")


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def log_message(self, fmt, *args):  # keep the log short
        sys.stderr.write("%s %s\n" % (self.command, self.path.split("?")[0]))


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True


if __name__ == "__main__":
    with Server(("0.0.0.0", PORT), Handler) as httpd:
        print(f"serving {ROOT} on http://0.0.0.0:{PORT} (Cache-Control: no-store)", flush=True)
        httpd.serve_forever()
