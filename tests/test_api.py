import unittest
from unittest.mock import patch

import pandas as pd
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
        self.assertIn("THE INSIGHT PIPELINE", response.text)
        self.assertIn("signal-map", response.text)
        self.assertIn('id="page-briefing"', response.text)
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

    def test_briefing_requires_at_least_one_source(self):
        response = self.client.post(
            "/api/briefings/generate",
            json={"title": "Partner update", "objective": "Summarize partner status"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Choose at least one", response.json()["detail"])

    def test_briefing_requires_dataset_when_selected(self):
        response = self.client.post(
            "/api/briefings/generate",
            json={
                "title": "Partner update",
                "objective": "Summarize partner status",
                "include_dataset": True,
            },
        )

        self.assertEqual(response.status_code, 409)
        self.assertIn("Upload a dataset", response.json()["detail"])

    def test_briefing_requires_relevant_passages_for_selected_documents(self):
        with patch.object(main, "retrieve_documents", return_value=[]):
            response = self.client.post(
                "/api/briefings/generate",
                json={
                    "title": "Partner update",
                    "objective": "Summarize partner status",
                    "include_documents": True,
                },
            )

        self.assertEqual(response.status_code, 409)
        self.assertIn("No relevant document passages", response.json()["detail"])

    def test_briefing_combines_selected_document_and_dataset_evidence(self):
        main.active_dataframe = pd.DataFrame(
            {"partner": ["North Campus", "West Campus"], "status": ["Active", "Review"]}
        )
        main.active_filename = "partners.csv"
        passages = [{"source": "policy.pdf", "page": 2, "text": "Partners are reviewed annually."}]
        with patch.object(main, "retrieve_documents", return_value=passages):
            with patch.object(
                main,
                "_run_completion",
                return_value="## Executive summary\n\nReview the partners.",
            ) as completion:
                response = self.client.post(
                    "/api/briefings/generate",
                    json={
                        "title": "Partner readiness",
                        "objective": "Summarize partner status and review requirements",
                        "include_documents": True,
                        "include_dataset": True,
                    },
                )

        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result["title"], "Partner readiness")
        self.assertEqual(result["answer"], "## Executive summary\n\nReview the partners.")
        self.assertEqual(result["sources"], [{"source": "policy.pdf", "page": 2}])
        self.assertEqual(result["dataset"]["filename"], "partners.csv")
        self.assertEqual(result["dataset"]["rows"], 2)
        self.assertEqual(result["included"], {"documents": True, "dataset": True})
        context = completion.call_args.kwargs["context"]
        self.assertIn("=== DATASET EVIDENCE ===", context)
        self.assertIn("=== DOCUMENT EVIDENCE ===", context)
        self.assertIn("policy.pdf, page 2", context)
        self.assertEqual(completion.call_args.kwargs["mode"], "Briefing Studio")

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
