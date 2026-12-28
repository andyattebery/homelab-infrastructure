#!/usr/bin/env python3
"""A stand-in for the part of Healthchecks' API that the role healthchecks_checks uses. For the role's test only.

    fake-healthchecks.py <folder>

It listens on a free port of 127.0.0.1 and writes the number to <folder>/port. It keeps the checks in <folder>/checks.json
and adds a line to <folder>/calls.log for every request. While <folder>/refuse-pause exists it answers 500 to a pause.
Written after Healthchecks' API documentation and its hc/api/views.py: an update leaves a check's status alone, and pausing
a paused check changes nothing.
"""
import json
import sys
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

FOLDER = Path(sys.argv[1])
STORE = FOLDER / "checks.json"
CHANNEL = "11111111-1111-1111-1111-111111111111"


def load():
    return json.loads(STORE.read_text()) if STORE.exists() else []


def save(checks):
    STORE.write_text(json.dumps(checks, indent=1))


class Handler(BaseHTTPRequestHandler):
    def answer(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def note(self):
        with (FOLDER / "calls.log").open("a") as log:
            log.write(f"{self.command} {self.path}\n")

    def do_GET(self):
        self.note()
        path = self.path.rstrip("/")
        if path == "/api/v3/status":
            self.answer(200, {"ok": True})
        elif path == "/api/v3/checks":
            self.answer(200, {"checks": load()})
        elif path == "/api/v3/channels":
            self.answer(200, {"channels": [{"id": CHANNEL, "name": "made up", "kind": "po"}]})
        else:
            self.answer(404, {})

    def do_POST(self):
        self.note()
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length)) if length else {}
        checks = load()
        parts = self.path.strip("/").split("/")
        if parts == ["api", "v3", "checks"]:
            found = [c for c in checks if c["name"] == body.get("name")]
            check = found[0] if found else {"uuid": str(uuid.uuid4()), "status": "new"}
            check.update({k: v for k, v in body.items() if k not in ("unique", "channels")})
            if body.get("channels") == "*":
                check["channels"] = CHANNEL
            check["ping_url"] = f"http://127.0.0.1/ping/{check['uuid']}"
            if not found:
                checks.append(check)
            save(checks)
            self.answer(200 if found else 201, check)
        elif len(parts) == 5 and parts[:3] == ["api", "v3", "checks"] and parts[4] == "pause":
            found = [c for c in checks if c["uuid"] == parts[3]]
            if not found:
                self.answer(404, {})
            elif (FOLDER / "refuse-pause").exists():
                self.answer(500, {})
            else:
                found[0]["status"] = "paused"
                save(checks)
                self.answer(200, found[0])
        else:
            self.answer(404, {})

    def log_message(self, *args):
        pass


server = HTTPServer(("127.0.0.1", 0), Handler)
(FOLDER / "port").write_text(str(server.server_port))
server.serve_forever()
