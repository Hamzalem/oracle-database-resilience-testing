import unittest

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from backend.observability import (
    configure_observability,
    BUSINESS_ROUTES,
    HTTP_STATUS_GROUPS
)


class HTTPMetricsTests(unittest.TestCase):

    def setUp(self):
        app = FastAPI()

        self.fail = False

        @app.get("/inventory")
        def inventory():
            if self.fail:
                raise HTTPException(status_code=503)
            return []

        self.registry = configure_observability(app)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def counter(self, status, handler="/inventory", method="GET"):
        return self.registry.get_sample_value(
            "http_requests_total",
            {
                "handler": handler,
                "method": method,
                "status": status
            }
        )

    def test_initial_counters(self):
        for handler, method in BUSINESS_ROUTES:
            for status in HTTP_STATUS_GROUPS:
                self.assertEqual(
                    self.counter(status, handler, method), 0
                )

    def test_successful_request(self):
        self.assertEqual(
            self.client.get("/inventory").status_code, 200
        )

        self.assertEqual(self.counter("2xx"), 1)
        self.assertEqual(self.counter("5xx"), 0)

    def test_failed_request(self):
        self.fail = True

        self.assertEqual(
            self.client.get("/inventory").status_code, 503
        )

        self.assertEqual(self.counter("5xx"), 1)
        self.assertEqual(self.counter("2xx"), 0)

    def test_recovery(self):
        self.fail = True
        self.client.get("/inventory")

        self.fail = False
        self.client.get("/inventory")

        self.assertEqual(self.counter("5xx"), 1)
        self.assertEqual(self.counter("2xx"), 1)

    def test_metrics_endpoint(self):
        response = self.client.get("/metrics")

        self.assertEqual(response.status_code, 200)
        self.assertIn("http_requests_total", response.text)
        self.assertIn("http_request_duration_seconds", response.text)


if __name__ == "__main__":
    unittest.main()
