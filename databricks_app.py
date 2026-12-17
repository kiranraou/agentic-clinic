"""Serve both demo sites from one Databricks App (or locally), with the partner link set up.

    /         -> redirects to /clinic/
    /clinic/  -> agentic_clinic/  (Cedar Hollow Family Clinic)
    /plan/    -> health_plan/     (Cedar Hollow Health Plan)

The clinic's files name the health plan at http://localhost:8081 for local testing. This
server rewrites that address, as it serves the clinic's text files, to this app's own
address plus /plan, so the clinic's agent can call the health plan inside one Databricks App.
Both sites then share one origin, so the runtime shows no consent card for the partner
call here; on the public hosts (two host names) it does.

Run locally:  python databricks_app.py 8090   then open http://127.0.0.1:8090/
Databricks:   app.yaml runs it; Databricks Apps sets DATABRICKS_APP_PORT.
"""
import http.server
import mimetypes
import os
import posixpath
import socket
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.abspath(__file__))
SITES = {"clinic": os.path.join(ROOT, "agentic_clinic"), "plan": os.path.join(ROOT, "health_plan")}
LOCAL_PLAN = "http://localhost:8081"
REWRITE_TYPES = (".json", ".html", ".js", ".hocon")
TYPES = {".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
         ".html": "text/html; charset=utf-8", ".css": "text/css", ".svg": "image/svg+xml",
         ".hocon": "text/plain; charset=utf-8", ".txt": "text/plain; charset=utf-8", ".md": "text/plain; charset=utf-8"}
SANDBOX_CSP = "default-src 'none'; script-src blob:; connect-src 'none'; worker-src 'none'"


class Handler(http.server.BaseHTTPRequestHandler):
    """Serves the two sites' static files, read-only, with the headers the spec needs."""

    def origin(self):
        """This app's origin as the visitor's browser sees it, behind the Databricks proxy or not."""
        host = self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or "127.0.0.1"
        host = host.split(",")[0].strip()
        proto = self.headers.get("X-Forwarded-Proto")
        if not proto:
            proto = "https" if self.headers.get("X-Forwarded-Host") else "http"
        return f"{proto.split(',')[0].strip()}://{host}"

    def send(self, status, body=b"", content_type="text/plain; charset=utf-8", extra=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path in ("", "/"):
            self.send(302, b"", extra={"Location": "/clinic/"})
            return
        parts = path.lstrip("/").split("/", 1)
        site = parts[0]
        if site not in SITES:
            self.send(404, b"Not found. Open /clinic/ or /plan/.")
            return
        if len(parts) == 1:
            self.send(302, b"", extra={"Location": f"/{site}/"})
            return
        rel = posixpath.normpath(urllib.parse.unquote(parts[1]) or "index.html")
        if rel in (".", "") or parts[1].endswith("/"):
            rel = posixpath.join(rel if rel != "." else "", "index.html")
        if rel.startswith("..") or os.path.isabs(rel):
            self.send(403, b"Forbidden")
            return
        full = os.path.join(SITES[site], *rel.split("/"))
        if not os.path.realpath(full).startswith(os.path.realpath(SITES[site]) + os.sep) or not os.path.isfile(full):
            self.send(404, b"Not found")
            return
        ext = os.path.splitext(full)[1].lower()
        with open(full, "rb") as handle:
            body = handle.read()
        if site == "clinic" and ext in REWRITE_TYPES:
            body = body.replace(LOCAL_PLAN.encode(), (self.origin() + "/plan").encode())
            # allowed_peers holds an origin, which has no path.
            body = body.replace(f'"{self.origin()}/plan"'.encode(), f'"{self.origin()}"'.encode())
            # The runtime names a partner tool after the URL's whole path, here plan_<network>.
            body = body.replace(b"ask cedar_hollow_health_plan", b"ask plan_cedar_hollow_health_plan")
        content_type = TYPES.get(ext) or mimetypes.guess_type(full)[0] or "application/octet-stream"
        extra = {"Content-Security-Policy": SANDBOX_CSP} if rel == "runtime/sandbox-worker.js" else None
        self.send(200, body, content_type, extra)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.command, self.path))


class DualStackServer(http.server.ThreadingHTTPServer):
    """Listens on IPv6 and IPv4 where the computer allows it."""

    address_family = socket.AF_INET6

    def server_bind(self):
        try:
            self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        except (AttributeError, OSError):
            pass
        super().server_bind()


def main():
    port = int((sys.argv[1] if len(sys.argv) > 1 else None) or os.environ.get("DATABRICKS_APP_PORT") or os.environ.get("PORT") or 8000)
    try:
        server = DualStackServer(("::", port), Handler)
    except OSError:
        server = http.server.ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"Serving the clinic at /clinic/ and the health plan at /plan/ on port {port}. Press Ctrl+C to stop.")
    server.serve_forever()


if __name__ == "__main__":
    main()
