import base64
import io
import re
import unittest
import zlib
from unittest.mock import patch
from docx import Document
from dashboard.server import app
from PIL import Image


def read_pdf(raw):
    """Read the ASCII text operators in these ReportLab test files only."""
    assert raw.startswith(b"%PDF")
    parts = []
    for stream in re.findall(rb"\bstream\r?\n(.*?)endstream", raw, re.S):
        data = zlib.decompress(base64.a85decode(stream.strip(), adobe=True))
        parts.extend(re.findall(rb"\((.*?)\) Tj", data))
    return b" ".join(parts).decode("latin1")


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def documents(self, data):
        for fmt in ("docx", "pdf"):
            with self.client.post("/api/export_"+fmt, json=data) as r:
                self.assertEqual(r.status_code, 200)
                if fmt == "docx":
                    doc = Document(io.BytesIO(r.data))
                    self.assertEqual(doc.tables[0].cell(1, 2).text, "unavailable")
                    yield " ".join(p.text for p in doc.paragraphs)
                else:
                    yield read_pdf(r.data)

    def test_absent_and_unsupported_severity(self):
        for report in ({"report_id":"missing"}, {"severity_classification":{
                "severity_tier":"MODERATE", "severity_score":0.0, "triage_summary":"MODERATE"}}):
            for text in self.documents({"sitrep_report": report}):
                self.assertIn("Severity unavailable", text)
                self.assertIn("Confidence unavailable", text)
                self.assertNotIn("MODERATE", text)
                self.assertNotIn("0.0", text)

    @patch.dict("os.environ", FIELD_DEPTH="", FIELD_YOLO="")
    def test_api_and_passages(self):
        buf = io.BytesIO()
        Image.new("RGB", (64, 64), "blue").save(buf, "PNG")
        buf.seek(0)
        data = self.client.post("/api/analyze", data={"model":"classical","image":(buf,"test.png")}).json
        self.assertIsNone(data["damage_metrics"]["damage_summary"]["damage_severity_score"])
        self.assertEqual(data["damage_metrics"]["damage_summary"]["severity_label"], "unavailable")
        self.assertIsNone(data["sitrep_report"]["severity_classification"]["severity_score"])
        self.assertEqual(data["visual"]["scene"]["confidence"], "unavailable")
        self.assertTrue(data["retrieved_protocols"])
        for text in self.documents(data):
            self.assertIn("Severity unavailable", text)
            for row in data["retrieved_protocols"]:
                self.assertIn(row["citation_tag"], text)
                self.assertIn(row["source_doc"], text)
                self.assertIn(row["content"], text)
        data["retrieved_protocols"][0]["content"] = "unrelated"
        for fmt in ("docx", "pdf"):
            self.assertEqual(self.client.post("/api/export_"+fmt, json=data).status_code, 422)
