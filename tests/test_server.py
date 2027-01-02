import io
import unittest
from unittest.mock import patch
from PIL import Image
from dashboard import server


def photo():
    f = io.BytesIO()
    Image.new("RGB", (40, 40), "blue").save(f, format="PNG")
    f.seek(0)
    return f, "fixture.png"


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.client = server.app.test_client()

    @patch.dict("os.environ", {"FIELD_DEPTH": "", "FIELD_YOLO": "", "DISABLE_HEAVY_CV": "1"})
    @patch.object(server, "segformer_instance", None)
    def test_actual(self):
        r = self.client.post("/api/analyze", data=dict(model="segformer", image=photo()))
        self.assertEqual(r.status_code, 200)
        data = r.json
        self.assertEqual(data["model_requested"], "segformer")
        self.assertEqual(data["model_used"], "classical")
        self.assertEqual(data["damage_metrics"]["model_used"], "classical")
        self.assertIn("disabled", data["fallback_reason"])
        self.assertEqual(data["visual"]["scene"]["severity"], "unavailable")
        self.assertEqual(data["damage_metrics"]["damage_summary"]["severity_label"], "unavailable")
        self.assertIsNone(data["damage_metrics"]["damage_summary"]["total_flood_area_m2"])
        self.assertIn("Method used classical", data["markdown_report"])
        from docx import Document
        result = self.client.post("/api/export_docx", json=data)
        self.assertIn("Method used classical", " ".join(p.text for p in Document(io.BytesIO(result.data)).paragraphs))
        result.close()
        data["sitrep_report"]["prioritized_actions"][0]["citation"] = "forged"
        self.assertEqual(self.client.post("/api/export_pdf", json=data).status_code, 422)

    @patch.object(server, "get_segformer", side_effect=RuntimeError)
    @patch.object(server, "segment_classical_multiclass", side_effect=RuntimeError)
    def test_none(self, *_):
        r = self.client.post("/api/analyze", data=dict(model="segformer", image=photo()))
        self.assertEqual(r.status_code, 503)
        self.assertIsNone(r.json["model_used"])
        self.assertNotIn("damage_metrics", r.json)
