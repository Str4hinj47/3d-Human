#!/usr/bin/env python3
"""Local server for the arcade (and the thing to run behind a reverse proxy, if you like).

    python3 portal/serve.py [port]          # default 8080, binds 0.0.0.0

    /            → portal/            (the site; clean URLs: /games → games.html)
    /game/       → dist/desktop/ if it exists, else game/   (the ad-free build the cabinets embed)
    anything else → 404 (no directory listings, nothing from the rest of the repository)
"""
import http.server, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "portal")
GAME_BUILD = os.path.join(ROOT, "dist", "desktop")
GAME_SRC = os.path.join(ROOT, "game")


class Handler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        p = path.split("?", 1)[0].split("#", 1)[0]
        if p.startswith("/game/"):
            base = GAME_BUILD if os.path.exists(os.path.join(GAME_BUILD, "index.html")) else GAME_SRC
            rel = os.path.normpath(p[len("/game/"):]).lstrip("/\\")
            return os.path.join(base, rel)
        if p.startswith("/media/"):
            return os.path.join(SITE, p.lstrip("/"))
        rel = os.path.normpath(p).lstrip("/\\")
        target = os.path.join(SITE, rel)
        if p.endswith("/"):
            target = os.path.join(target, "index.html")
        elif not os.path.splitext(target)[1] and os.path.exists(target + ".html"):
            target += ".html"
        return target

    def list_directory(self, path):
        self.send_error(404, "No listing here")

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    srv = http.server.ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"Open Late is open on http://0.0.0.0:{port}/  (site: portal/, game: {'dist/desktop' if os.path.exists(os.path.join(GAME_BUILD, 'index.html')) else 'game/'})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
