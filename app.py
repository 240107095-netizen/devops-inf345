"""Tiny notes service: GET /, GET /healthz, GET /notes, GET /metrics."""
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

NOTES = [
    {"id": 1, "text": "Learn Git"},
    {"id": 2, "text": "Write a CI pipeline"},
    {"id": 3, "text": "Ship a container"},
]

GREETING = os.environ.get("GREETING", "Hello from the notes service")

# Only ever goes up: how many requests were served.
REQUESTS = Counter("http_requests_total", "Requests served, by method, route and status code.",
                   ["method", "route", "code"])

# Durations sorted into buckets, so a percentile can be computed later, across Pods too.
DURATION = Histogram("http_request_duration_seconds", "Time to answer a request, in seconds.",
                     ["method", "route"])

# The route label comes from this small fixed set; any other path is "unmatched",
# so a scanner hitting random URLs cannot create new time series.
ROUTES = {"/", "/healthz", "/notes", "/metrics"}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, ctype="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        start = time.perf_counter()
        path = self.path.split("?", 1)[0]
        if path == "/":
            status, body, ctype = 200, json.dumps({"message": GREETING}), "application/json"
        elif path == "/healthz":
            status, body, ctype = 200, json.dumps({"status": "ok"}), "application/json"
        elif path == "/notes":
            status, body, ctype = 200, json.dumps(NOTES), "application/json"
        elif path == "/metrics":
            status, body, ctype = 200, generate_latest(), CONTENT_TYPE_LATEST
        else:
            status, body, ctype = 404, json.dumps({"error": "not found"}), "application/json"
        if isinstance(body, str):
            body = body.encode("utf-8")
        self._send(status, body, ctype)

        seconds = time.perf_counter() - start
        route = path if path in ROUTES else "unmatched"
        REQUESTS.labels("GET", route, str(status)).inc()
        DURATION.labels("GET", route).observe(seconds)
        print(json.dumps({"level": "info", "msg": "request", "method": "GET", "route": route,
                          "status": status, "duration_s": round(seconds, 4)}), flush=True)

    def log_message(self, fmt, *args):
        pass  # the JSON line above replaces the default access log


def make_server(port, host="0.0.0.0"):
    return ThreadingHTTPServer((host, port), Handler)


def main():
    port = int(os.environ.get("PORT", "8080"))
    make_server(port).serve_forever()


if __name__ == "__main__":
    main()
