import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main


class InsightHubApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        main.active_dataframe = None
        main.active_filename = None

    def test_serves_custom_web_app_and_security_headers(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("InsightHub", response.text)
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")

    def test_health_reports_models_and_configuration_status(self):
        with patch.object(main, "list_indexed_documents", return_value=["policy.txt"]):
            response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["document_count"], 1)
        self.assertTrue(response.json()["models"])

    def test_dataset_upload_returns_profile_and_preview(self):
        response = self.client.post(
            "/api/data/upload",
            files={
                "file": (
                    "sales.csv",
                    b"team,revenue\nSales,120\nSupport,80\n",
                    "text/csv",
                )
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result["filename"], "sales.csv")
        self.assertEqual(result["rows"], 2)
        self.assertEqual(result["columns_count"], 2)
        self.assertEqual(len(result["preview"]), 2)

    def test_data_question_requires_a_dataset(self):
        response = self.client.post(
            "/api/data/ask",
            json={"question": "Summarize the data"},
        )

        self.assertEqual(response.status_code, 409)

    def test_document_endpoint_rejects_dataset_file_type(self):
        response = self.client.post(
            "/api/documents/index",
            files=[
                (
                    "files",
                    ("sales.csv", b"team,revenue\nSales,120\n", "text/csv"),
                )
            ],
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Unsupported document type", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
