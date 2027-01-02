"""Optional local integration. No live HTTP, persistent users or external providers."""
import os
import json
import tempfile
import secrets
import unittest
from unittest.mock import patch
from pathlib import Path


@unittest.skipUnless(os.getenv("RUN_LOCAL_MODELS") == "1", "requires cached model assets")
class LocalTests(unittest.TestCase):
    def test_pretrained(self):
        import torch
        from werkzeug.security import generate_password_hash
        from field.api import create_app
        torch.set_num_threads(4)
        secret = secrets.token_urlsafe()
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
                FIELD_DEPTH=".local/depth", FIELD_YOLO="", FIELD_SEGMENT=".local/skip.pt",
                FIELD_DB=tmp+"/db", FIELD_USERS=json.dumps({"fixture": generate_password_hash(secret)})):
            c = create_app().test_client()
            token = c.post("/v1/login", json=dict(username="fixture", password=secret)).json["token"]
            path = next(Path(".local/FloodNet").glob("*/train/*/6431.jpg"))
            with path.open("rb") as f:
                r = c.post("/v1/reports", headers={"Authorization": "Bearer "+token,
                           "Idempotency-Key": secrets.token_hex(16)},
                           data=dict(image=(f, "photo.jpg"), latitude="0", longitude="0"))
            self.addCleanup(r.close)
            self.addCleanup(r.request.input_stream.close)
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json["model_used"], "pilot skip decoder")
            scene = r.json["visual"]["scene"]
            self.assertEqual(scene["depth"], "relative_scene_proximity")
            self.assertEqual(scene["confidence"], "unavailable")
            self.assertEqual(scene["severity"], "unavailable")
            self.assertEqual(r.json["visual"]["detections"]["status"], "unavailable")
            self.assertIn("Draft SITREP", r.json["markdown_rendered"])
