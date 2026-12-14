import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from reportlab.pdfgen.canvas import Canvas

import rag


class PipelineTest(unittest.TestCase):
    def test_retrieval_persistence_and_replacement(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.pdf"

            def write(color):
                canvas = Canvas(str(path))
                canvas.drawString(50, 700, "The entry gate opens at noon.")
                canvas.showPage()
                canvas.drawString(50, 700, f"The badge color is {color}.")
                canvas.save()

            write("amber")
            with patch.dict(os.environ, PDF_PATH=str(path), CHROMA_PATH=folder), patch.object(
                rag, "MANUAL_SHA256", hashlib.sha256(path.read_bytes()).hexdigest()
            ):
                question = "What is the badge color?"
                expected = {"answer": "The badge color is amber.", "sources": [2]}
                self.assertEqual(rag.answer(question), expected)
                rag.index.cache_clear()
                with patch.object(rag, "chunks", side_effect=AssertionError):
                    self.assertEqual(rag.answer(question), expected)
                self.assertEqual(rag.answer("What is the badge price?"),
                                 {"answer": "[not found]", "sources": []})
                write("green")
                with self.assertRaisesRegex(ValueError, "does not match"):
                    rag.answer(question)
                rag.index.cache_clear()

    @unittest.skipUnless(Path(os.getenv("PDF_PATH", "assigned.pdf")).is_file(), "Manual required")
    def test_unsupported_details(self):
        for question in [
            "lave policy for holidays",
            "maternity leave",
            "sick lave",
            "How much is the home-office ergonomic stipend?",
            "What is the home-office ergonomic stipend?",
            "Where is paternity leave taken?",
            "Who approves paternity leave?",
            "How many weeks of annual leave?",
            "What is the hotel cap for Tier-2 cities?",
        ]:
            with self.subTest(question=question):
                self.assertEqual(rag.answer(question), {"answer": "[not found]", "sources": []})

    @unittest.skipUnless(Path(os.getenv("PDF_PATH", "assigned.pdf")).is_file(), "Manual required")
    def test_short_and_misspelled_queries(self):
        for question, page in [
            ("lave policy", 39), ("patrnity lave", 39), ("paterniti leave", 39),
            ("hotel limt", 27), ("esop", 11), ("how many weeks paternity lave", 39),
        ]:
            with self.subTest(question=question):
                self.assertEqual(rag.answer(question)["sources"], [page])
