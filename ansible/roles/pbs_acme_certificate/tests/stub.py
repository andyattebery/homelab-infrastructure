#!/usr/bin/env python3
"""Stands in for Proxmox Backup Server's API while a command runs: stub.py <command>...

The command finds it at $STUB_URL, and its exit code is the stub's. The plugins and certificates are lists in plugins.json and
certificates.json in $STUB_DIR, the plugins' text in the clear, as PBS returns it. Every request goes to calls.log there, as its method
and path. A text in the file refuse is the error that every write ends with.
"""
import base64
import json
import os
import subprocess
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LOGIN = "PBSAPIToken=automation@pbs!token:test-pbs-secret"
state = Path(os.environ["STUB_DIR"])


def read(what):
    return json.loads((state / f"{what}.json").read_text())


def save(what, entries):
    (state / f"{what}.json").write_text(json.dumps(entries))


def answer(call, login, body):
    """The status, and the data that PBS would wrap or the text of its error."""
    if login != LOGIN:
        return 401, "authentication failed - invalid credentials"
    if not call.startswith("GET ") and (refusal := (state / "refuse").read_text()):
        return 400, refusal
    text = base64.b64decode(body.get("data", "")).decode()
    if call == "GET /config/acme/account":
        return 200, [{"name": "default"}]
    if call == "GET /config/acme/plugins":
        return 200, read("plugins")
    if call == "POST /config/acme/plugins":
        save("plugins", [*read("plugins"), {"plugin": body["id"], "type": body["type"], "api": body["api"], "data": text}])
        return 200, None
    if call == "PUT /config/acme/plugins/cloudflare":
        save("plugins", [{**plugin, "data": text} if plugin["plugin"] == "cloudflare" else plugin for plugin in read("plugins")])
        return 200, None
    if call == "GET /nodes/pbs-a/config":
        return 200, {"acmedomain0": "domain=pbs-a.example.test,plugin=cloudflare"}
    if call == "GET /nodes/pbs-a/certificates/info":
        return 200, read("certificates")
    if call == "POST /nodes/pbs-a/certificates/acme/certificate":
        save("certificates", [{"filename": "proxy.pem", "issuer": "C = US, O = Let's Encrypt, CN = YR1"}])
        return 200, "UPID:pbs-a:acme-new-cert"
    return 404, f"stub: unexpected call: {call}"


class Handler(BaseHTTPRequestHandler):
    def respond(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        call = f"{self.command} {self.path}"
        with (state / "calls.log").open("a") as log:
            log.write(call + "\n")
        status, data = answer(call, self.headers["Authorization"], dict(urllib.parse.parse_qsl(body)))
        text = (json.dumps({"data": data}) if status == 200 else data).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)

    do_GET = do_POST = do_PUT = respond

    def log_message(self, *args):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
sys.exit(subprocess.run(sys.argv[1:], env={**os.environ, "STUB_URL": f"http://127.0.0.1:{server.server_port}"}).returncode)
