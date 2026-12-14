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

            with patch.dict(os.environ, PDF_PATH=str(path), CHROMA_PATH=folder):
                write("amber")
                question = "What is the badge color?"
                expected = {"answer": "The badge color is amber.", "sources": [2]}
                self.assertEqual(rag.answer(question), expected)
                rag.index.cache_clear()
                with patch.object(rag, "chunks", side_effect=AssertionError):
                    self.assertEqual(rag.answer(question), expected)
                self.assertEqual(rag.answer("What is the badge price?"),
                                 {"answer": "[not found]", "sources": []})
                write("green")
                self.assertEqual(rag.answer(question)["answer"], "The badge color is green.")
                rag.index.cache_clear()
