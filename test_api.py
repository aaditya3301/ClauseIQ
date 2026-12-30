from io import BytesIO
import unittest
from unittest.mock import patch

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfWriter

import config
from main import app

client = TestClient(app)
headers = {"Authorization": "Bearer " + "t"*40}


class Tests(unittest.TestCase):
    def setUp(self):
        settings = patch.multiple(config, PROVIDER="developer", TOKEN="t"*40, KEY="", HOSTS=set())
        settings.start()
        self.addCleanup(settings.stop)

    def upload(self, data=b"Cancellation requires thirty days notice.", filename="terms.txt",
               question="What notice is required for cancellation?"):
        return client.post("/api/v1/upload", params=dict(filename=filename, question=question),
                           content=data, headers=headers)

    def test_health(self):
        self.assertEqual(client.get("/health").json(), {"mode": "local", "status": "ready"})
        self.assertIn("ClauseIQ", client.get("/").text)

    def test_auth(self):
        self.assertEqual(client.post("/api/v1/upload?question=test").status_code, 401)
        with patch.object(config, "TOKEN", ""):
            self.assertEqual(self.upload().status_code, 503)

    def test_isolation(self):
        self.assertIn("thirty", self.upload().json()["answers"][0])
        self.assertEqual(self.upload(b"Payment due today").json()["sources"], [[]])

    def test_limits(self):
        self.assertEqual(self.upload(b"x"*(config.LIMIT+1)).status_code, 413)
        self.assertEqual(self.upload(question=" ").status_code, 422)
        self.assertEqual(self.upload(b"unknown", "file.pdf").status_code, 422)

    def test_docx_table(self):
        doc = Document()
        doc.add_table(rows=1, cols=1).cell(0, 0).text = "Cancellation notice: 14 days"
        buf = BytesIO()
        doc.save(buf)
        self.assertIn("14 days", self.upload(buf.getvalue(), "terms.docx").json()["answers"][0])

    def test_pdf(self):
        from pypdf.generic import DecodedStreamObject, NameObject
        pdf = PdfWriter()
        page = pdf.add_blank_page(300, 300)
        from pypdf.generic import DictionaryObject
        font = DictionaryObject({NameObject(k): NameObject(v) for k,v in (("/Type","/Font"), ("/Subtype","/Type1"), ("/BaseFont","/Helvetica"))})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 20 100 Td (Cancellation notice) Tj ET")
        page[NameObject("/Contents")] = stream
        buf = BytesIO()
        pdf.write(buf)
        result = self.upload(buf.getvalue(), "sample.pdf").json()
        self.assertIn("Page 1", result["sources"][0][0]["location"])

    def test_remote_disabled(self):
        result = client.post("/api/v1/query", headers=headers,
                             json={"documents": "https://example.org/p.pdf", "questions": ["why"]})
        self.assertEqual(result.status_code, 403)

    @patch("document_processor.download", return_value=(b"<p>Payment notice</p>", "terms.html"))
    def test_questions(self, download):
        result = client.post("/api/v1/query", headers=headers,
                             json={"documents": "https://example.org", "questions": ["payment", "tax"]})
        self.assertEqual(result.json()["answers"][0], "Payment notice")
        self.assertEqual(result.json()["sources"][1], [])

    @patch("llm_processor.call")
    def test_ai_contract(self, call):
        call.side_effect = [{"embeddings": [{"values": [3, 4]}] * 2},
                            {"candidates": [{"content": {"parts": [{"text": "Thirty days."}]}}]}]
        with patch.object(config, "KEY", "test"):
            self.assertEqual(self.upload().json()["answers"], ["Thirty days."])

    @patch("llm_processor.httpx.post")
    def test_gemini_protocol(self, post):
        post.return_value.json.side_effect = [
            {"embeddings": [{"values": [3, 4]}] * 2},
            {"candidates": [{"content": {"parts": [{"text": "30 days."}]}}]}]
        with patch.object(config, "KEY", "dummy"):
            self.assertEqual(self.upload().json()["answers"], ["30 days."])
        first, second = post.call_args_list
        self.assertTrue(first.args[0].endswith(":batchEmbedContents"))
        self.assertEqual(first.kwargs["headers"]["x-goog-api-key"], "dummy")
        self.assertEqual(len(first.kwargs["json"]["requests"]), 2)
        self.assertTrue(second.args[0].endswith(":generateContent"))
        self.assertNotIn("dummy", second.args[0])

    @patch("llm_processor.httpx.post")
    def test_vertex(self, post):
        post.return_value.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "Thirty days."}]}}]}
        with patch.multiple(config, PROVIDER="vertex", KEY="test"):
            result = self.upload(question="When may either party exit?")
        self.assertEqual(result.json()["answers"], ["Thirty days."])
        post.assert_called_once()
        self.assertTrue(post.call_args.args[0].startswith(
            "https://aiplatform.googleapis.com/v1/publishers/google/models/"))
