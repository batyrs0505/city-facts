from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import time

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

cities = {
    "almaty": "Almaty is the largest city in Kazakhstan.",
    "astana": "Astana is the capital of Kazakhstan.",
    "shymkent": "Shymkent is one of the oldest cities in Kazakhstan.",
    "london": "London is the capital of the United Kingdom.",
    "tokyo": "Tokyo is the capital of Japan.",
    "paris": "Paris is the capital of France."
}

REQUESTS = Counter("http_requests_total", "Requests served, by method, route and status code.",
                   ["method", "route", "code"])

DURATION = Histogram("http_request_duration_seconds", "Time to answer a request, in seconds.",
                     ["method", "route"])

ROUTES = {"/", "/healthz", "/metrics"}


class RequestHandler(BaseHTTPRequestHandler):

    def reply(self, status_code, body, content_type):
        self.send_response(status_code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        return status_code

    def send_json(self, status_code, data):
        return self.reply(status_code, json.dumps(data).encode(), "application/json")

    def do_GET(self):
        start = time.perf_counter()
        route = "unmatched"

        if self.path == "/":
            route = "/"
            greeting = os.environ.get("GREETING", "hello")
            code = self.send_json(200, {"message": "City Facts API", "greeting": greeting})

        elif self.path == "/healthz":
            route = "/healthz"
            code = self.send_json(200, {"status": "ok"})

        elif self.path == "/metrics":
            route = "/metrics"
            code = self.reply(200, generate_latest(), CONTENT_TYPE_LATEST)

        elif self.path.startswith("/city/"):
            route = "/city/{city}"
            city_name = self.path[6:].lower()
            if city_name not in cities:
                code = self.send_json(404, {"error": "City not found"})
            else:
                code = self.send_json(200, {
                    "city": city_name.title(),
                    "fact": cities[city_name]
                })

        else:
            code = self.send_json(404, {"error": "Not found"})

        seconds = time.perf_counter() - start
        REQUESTS.labels("GET", route, str(code)).inc()
        DURATION.labels("GET", route).observe(seconds)
        print(json.dumps({"level": "info", "msg": "request", "method": "GET", "route": route,
                          "status": code, "duration_s": round(seconds, 4)}), flush=True)

    def log_message(self, *args):
        pass


port = int(os.environ.get("PORT", 8080))

server = HTTPServer(("0.0.0.0", port), RequestHandler)

print(f"Server running on port {port}")

server.serve_forever()
