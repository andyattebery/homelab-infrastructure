"""A stand-in for the one call of Healthchecks' API that the pause script makes: POST /api/v3/checks/<uuid>/pause.

    KEY=<the right key> fake-healthchecks.py <file for the calls>

It prints its port. Each good call is a line in the file.
"""
import http.server
import os
import sys

CALLS, KEY = sys.argv[1], os.environ["KEY"]


class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        status = 401 if self.headers.get("X-Api-Key") != KEY else 404 if "gone" in self.path else 200
        if status == 200:
            with open(CALLS, "a") as f:
                f.write(self.path + "\n")
        self.send_response(status)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *_):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
print(server.server_port, flush=True)
server.serve_forever()
