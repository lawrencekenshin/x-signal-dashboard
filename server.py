#!/usr/bin/env python3
"""Tiny local server (stdlib only). Serves index.html + data.json on http://127.0.0.1:PORT (default 8788)."""
import http.server, os, sys, functools
PORT = int(os.environ.get("PORT", sys.argv[1] if len(sys.argv) > 1 else 8788))
HERE = os.path.dirname(os.path.abspath(__file__))
class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store"); super().end_headers()
    def log_message(self, *a): pass
if __name__ == "__main__":
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), functools.partial(H, directory=HERE))
    print(f"X Signal Dashboard on http://localhost:{PORT}", flush=True); srv.serve_forever()
