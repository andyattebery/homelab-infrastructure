"""Stands in for Scrutiny behind Traefik, on 127.0.0.1:8080.

While /run/scrutiny-up doesn't exist, it answers everything as Traefik does while Scrutiny's container isn't up: 404, with the
words "404 page not found". Once it exists, it answers as Scrutiny. /run/fake-scrutiny.log gets a line for each request.
"""

import http.server
import json
import os


class Handler(http.server.BaseHTTPRequestHandler):
    def reply(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        status, answer = 404, b"404 page not found\n"
        if os.path.exists("/run/scrutiny-up"):
            request = f"{self.command} {self.path}"
            if request == "GET /api/health":
                status, answer = 200, {"success": True}
            elif request == "POST /api/devices/register":
                status, answer = 200, {"success": True, "data": json.loads(body)["data"]}
            elif self.path.startswith("/api/device/") and self.path.endswith("/smart"):
                status, answer = 200, {"success": True}
        if isinstance(answer, dict):
            answer = json.dumps(answer).encode()
        with open("/run/fake-scrutiny.log", "a") as log:
            log.write(f"{self.command} {self.path} {status}\n")
        self.send_response(status)
        self.send_header("Content-Length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)

    do_GET = do_POST = reply

    def log_message(self, *args):
        pass


http.server.ThreadingHTTPServer(("127.0.0.1", 8080), Handler).serve_forever()
