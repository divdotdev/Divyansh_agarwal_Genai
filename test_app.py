import json
import os
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


@unittest.skipUnless(Path(os.getenv("PDF_PATH", "assigned.pdf")).is_file(), "Manual required")
class WebsiteTest(unittest.TestCase):
    def test_chat(self):
        app = AppTest.from_file("app.py", default_timeout=60).run()
        cases = json.loads(Path("assessment.json").read_text())
        for i, case in enumerate(cases, 1):
            app.button(key=f"q{i}").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["history"][-1], (
                case["question"], {"answer": case["expected"], "sources": case["pages"]}))
        app.chat_input[0].set_value(cases[1]["question"]).run()
        self.assertEqual(len(app.session_state["history"]), 6)
        app.sidebar.button[0].click().run()
        self.assertEqual(app.session_state["history"], [])
