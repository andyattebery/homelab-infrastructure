"""Answers for DSM, Prometheus and Healthchecks in the role's test, on one port. The test writes the answers to /data.

/data/dsm.json          what DSM's /dashboard-services returns
/data/prometheus.json   {metric name: rows}, matched on the first name that occurs in the query
/data/pings             one line for each ping
"""

import http.server
import json
import urllib.parse


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        if url.path == "/dashboard-services":
            with open("/data/dsm.json") as file:
                self.answer(json.load(file))
        elif url.path == "/api/v1/query":
            query = urllib.parse.parse_qs(url.query)["query"][0]
            with open("/data/prometheus.json") as file:
                rows = next(rows for metric, rows in json.load(file).items() if metric in query)
            vector = [{"metric": labels, "value": [1797500000, str(value)]} for labels, value in rows]
            self.answer({"status": "success", "data": {"resultType": "vector", "result": vector}})
        elif url.path.startswith("/ping/"):
            with open("/data/pings", "a") as file:
                file.write(self.path + "\n")
            self.answer(b"OK", "text/plain")
        else:
            self.send_error(404)

    def answer(self, value, content_type="application/json"):
        body = value if isinstance(value, bytes) else json.dumps(value).encode()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *arguments):
        pass


http.server.ThreadingHTTPServer(("", 8000), Handler).serve_forever()
