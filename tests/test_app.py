"""Regression tests for the hosted API and edge-case validation."""
import io
import unittest
from datetime import datetime, timedelta

from app import MAX_UPLOAD_BYTES, MAX_UPLOAD_ROWS, app


class APITests(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()

    def _csv_payload(self, rows=200, *, invalid_every=0, duplicate_every=0):
        start = datetime(2026, 1, 1)
        lines = ["timestamp,consumption_kw"]
        for index in range(rows):
            timestamp = start + timedelta(hours=index)
            value = 0.5 + (index % 7) / 10
            if invalid_every and index % invalid_every == 0:
                timestamp_text = "not-a-date"
            else:
                timestamp_text = timestamp.isoformat()
            lines.append(f"{timestamp_text},{value}")
            if duplicate_every and index and index % duplicate_every == 0:
                lines.append(f"{timestamp_text},{value}")
        return "\n".join(lines).encode("utf-8")

    def test_health(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "ok")
        self.assertGreater(response.json["observations"], 1000)

    def test_summary(self):
        payload = self.client.get("/api/summary")
        self.assertEqual(payload.status_code, 200)
        self.assertGreater(payload.json["observations"], 1000)
        self.assertGreaterEqual(len(payload.json["history"]), 168)
        self.assertTrue(payload.json["metrics"])
        self.assertTrue(payload.json["predictions"])

    def test_forecast_valid_horizon(self):
        response = self.client.post("/api/forecast", json={"horizon": 6})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json["forecast"]), 6)
        self.assertTrue(all(row["predicted_kw"] >= 0 for row in response.json["forecast"]))

    def test_forecast_rejects_unsupported_horizon(self):
        response = self.client.post("/api/forecast", json={"horizon": 25})
        self.assertEqual(response.status_code, 400)

    def test_forecast_rejects_boolean_horizon(self):
        response = self.client.post("/api/forecast", json={"horizon": True})
        self.assertEqual(response.status_code, 400)

    def test_forecast_rejects_string_horizon(self):
        response = self.client.post("/api/forecast", json={"horizon": "24"})
        self.assertEqual(response.status_code, 400)

    def test_forecast_requires_json_object(self):
        response = self.client.post("/api/forecast", data="not-json")
        self.assertEqual(response.status_code, 400)

    def test_upload_requires_file(self):
        response = self.client.post("/api/upload", data={})
        self.assertEqual(response.status_code, 400)

    def test_upload_requires_csv_extension(self):
        response = self.client.post(
            "/api/upload",
            data={"file": (io.BytesIO(b"a,b\n1,2\n"), "data.txt")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 400)

    def test_upload_rejects_missing_columns(self):
        response = self.client.post(
            "/api/upload",
            data={
                "file": (
                    io.BytesIO(b"city,usage\nA,1\nB,2\n"),
                    "data.csv",
                )
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 400)

    def test_upload_rejects_too_few_valid_rows(self):
        response = self.client.post(
            "/api/upload",
            data={"file": (io.BytesIO(self._csv_payload(rows=25)), "data.csv")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 400)

    def test_upload_returns_safe_preview_and_deduplicates(self):
        payload = self._csv_payload(rows=205, duplicate_every=50)
        response = self.client.post(
            "/api/upload",
            data={"file": (io.BytesIO(payload), "data.csv")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.json["valid_rows"], 200)
        self.assertGreater(response.json["duplicates_or_invalid"], 0)
        self.assertLessEqual(len(response.json["preview"]), 8)
        self.assertEqual(response.json["preview"][0]["consumption_kw"], 0.5)
        self.assertIn("not persisted", response.json["note"])

    def test_upload_filters_invalid_rows(self):
        payload = self._csv_payload(rows=215, invalid_every=10)
        response = self.client.post(
            "/api/upload",
            data={"file": (io.BytesIO(payload), "data.csv")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 400)
        self.assertLess(response.json["valid_rows"], 200)

    def test_upload_limits_are_configured(self):
        self.assertEqual(app.config["MAX_CONTENT_LENGTH"], MAX_UPLOAD_BYTES)
        self.assertGreater(MAX_UPLOAD_ROWS, 0)

    def test_unknown_api_route_returns_json_404(self):
        response = self.client.get("/api/not-a-real-route")
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.json)

    def test_homepage_contains_developer_credit(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Developed by Mohammad Tashfeen", response.data)


if __name__ == "__main__":
    unittest.main()
