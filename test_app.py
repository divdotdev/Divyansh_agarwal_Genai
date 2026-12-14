import json
import os
import unittest
from pathlib import Path

from starlette.testclient import TestClient

from app import app


class WebsiteTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, base_url="http://localhost")
        self.addCleanup(self.client.close)

    def test_chat_only(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertNotRegex(page.text.lower(), r"assessment|passed|exact_match")
        for file in ["report.html", "assessment.json", "results.json", "assigned.pdf"]:
            self.assertEqual(self.client.get("/" + file).status_code, 404)
        self.assertEqual(self.client.post("/ask", json={"question": " "}).status_code, 400)

    @unittest.skipUnless(Path(os.getenv("PDF_PATH", "assigned.pdf")).is_file(), "Manual required")
    def test_chat(self):
        for case in json.loads(Path("assessment.json").read_text()):
            response = self.client.post("/ask", json={"question": case["question"]})
            self.assertEqual(response.json(), {"answer": case["expected"], "sources": case["pages"]})
