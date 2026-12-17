"""Unit tests for databricks_app.py, the server that runs both sites in one Databricks App.

Starts the server on a free local port and checks its routes, the health-plan address
rewrite, the security headers and that it refuses paths outside the two sites.
Run: python -m unittest testing/test_databricks_app.py   (or python testing/run_unit_tests.py)
"""
import http.client
import json
import os
import sys
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import databricks_app  # noqa: E402


class DatabricksAppTest(unittest.TestCase):
    """UT-S tests: one server for the whole class."""

    @classmethod
    def setUpClass(cls):
        class QuietHandler(databricks_app.Handler):
            def log_message(self, fmt, *args):
                pass  # keep the test output to results only

        cls.server = databricks_app.http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path, headers=None):
        """GET a path; return (status, headers, body text)."""
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("GET", path, headers=headers or {})
        response = conn.getresponse()
        body = response.read().decode("utf-8", "replace")
        conn.close()
        return response.status, response, body

    def test_s01_root_redirects_to_clinic(self):
        status, response, _ = self.get("/")
        self.assertEqual(status, 302)
        self.assertEqual(response.getheader("Location"), "/clinic/")

    def test_s02_both_sites_load(self):
        status, _, body = self.get("/clinic/")
        self.assertEqual(status, 200)
        self.assertIn("Cedar Hollow", body)
        self.assertIn("images/ambient-visit.svg", body)
        status, _, body = self.get("/plan/")
        self.assertEqual(status, 200)
        self.assertIn("Cedar Hollow Health Plan", body)

    def test_s03_image_is_served_as_svg(self):
        status, response, _ = self.get("/clinic/images/ambient-visit.svg")
        self.assertEqual(status, 200)
        self.assertEqual(response.getheader("Content-Type"), "image/svg+xml")

    def test_s04_health_plan_address_is_rewritten_behind_databricks(self):
        headers = {"X-Forwarded-Host": "demo-app.aws.databricksapps.com", "X-Forwarded-Proto": "https"}
        _, _, body = self.get("/clinic/agent-manifest.json", headers)
        manifest = json.loads(body)
        self.assertNotIn("localhost:8081", body)
        self.assertIn("https://demo-app.aws.databricksapps.com", json.dumps(manifest))
        _, _, network = self.get("/clinic/agentic_clinic.network.json", headers)
        self.assertIn("https://demo-app.aws.databricksapps.com/plan/cedar_hollow_health_plan", network)
        self.assertNotIn("localhost:8081", network)

    def test_s05_health_plan_files_are_not_rewritten(self):
        _, _, body = self.get("/plan/agent-manifest.json", {"X-Forwarded-Host": "demo-app.aws.databricksapps.com"})
        self.assertNotIn("databricksapps", body)

    def test_s06_public_json_allows_other_sites(self):
        _, response, _ = self.get("/clinic/agent-manifest.json")
        self.assertEqual(response.getheader("Access-Control-Allow-Origin"), "*")

    def test_s07_sandbox_worker_has_its_lockdown_policy(self):
        status, response, _ = self.get("/clinic/runtime/sandbox-worker.js")
        self.assertEqual(status, 200)
        self.assertIn("connect-src 'none'", response.getheader("Content-Security-Policy") or "")

    def test_s08_paths_outside_the_sites_are_refused(self):
        for path in ("/clinic/../databricks_app.py", "/clinic/%2e%2e/app.yaml", "/plan/..%2f..%2fetc/passwd", "/testing/test_data.json", "/.git/config"):
            status, _, body = self.get(path)
            self.assertIn(status, (403, 404), path)
            self.assertNotIn("import http.server", body)

    def test_s09_missing_file_is_404(self):
        status, _, _ = self.get("/clinic/no-such-file.js")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
