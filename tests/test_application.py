import os
import tempfile
import unittest
from unittest.mock import patch
from werkzeug.test import Client
from field.local import create_local


class AppTests(unittest.TestCase):
    def test_routes(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, FIELD_DB=temp+"/db", FIELD_USERS="{}"):
            client = Client(create_local())
            url = "http://127.0.0.1:5051"
            for path, marker in [("/", b"Scene review"), ("/theme.css", b"--forest:#103e2d"), ("/workspace.js", b"export_"),
                                 ("/workspace.css", b"#mask"), ("/index.html", b"FloodSense")]:
                with client.get(path, base_url=url) as r:
                    self.assertEqual(r.status_code, 200)
                    self.assertIn(marker, r.data)
                    self.assertNotIn("Access-Control-Allow-Origin", r.headers)
            docs = client.get("/api/knowledge_base", base_url=url).json["documents"]
            self.assertEqual(len(docs), 9)
            self.assertTrue(all("https://" in row["full_text"] for row in docs))
            self.assertEqual(client.get("/v1/reports", base_url=url).status_code, 401)
            self.assertEqual(client.get("/", base_url="http://invalid.example:5051").status_code, 403)
            self.assertEqual(client.post("/api/analyze", base_url=url,
                                         headers={"Origin":"https://invalid.example"}).status_code, 403)
