#!/usr/bin/env python3
"""Static server for the preview, with the cache headers python -m http.server never sends.

`python -m http.server` answers every request with no Cache-Control at all. Browsers then fall
back to heuristic freshness and may re-use a cached index.html without asking - and since the
model URL (?v=NN) lives *inside* that html, a cached page pins an old model with it. That is a
real way for the delivered viewer to show a build from hours ago, so the page is served
no-store. The GLB gets no-store too: it is 18 MB, but being able to say "refresh and you will
have the current file" is worth more than the bandwidth at this stage of the review.

  python3 serve.py 8000 .
"""
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):  # noqa: N802
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    root = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
    os.chdir(root)
    print("serving %s on 0.0.0.0:%d (no-store)" % (root, port), flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
