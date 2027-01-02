import io
import json
import os
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch
from werkzeug.security import generate_password_hash
from field.phone import build, check_pair, preview_app

HOST = "192.168.23.42"
PHONE = "192.168.23.43"
URL = "http://" + HOST + ":8081"


class PhoneTests(unittest.TestCase):
    def test_bytecode_rejected(self):
        from field.phone import javascript_bundle
        with tempfile.TemporaryDirectory() as folder:
            for name in ("ios.hbc", "renamed.js"):
                path = Path(folder) / name
                path.write_bytes(bytes.fromhex("c61fbc03c103191f0000"))
                with self.assertRaises(ValueError):
                    javascript_bundle(path)

    def test_platform_validation(self):
        with self.assertRaises(ValueError):
            build(Path("."), HOST, platform="../unsupported")

    def test_subnet_restrictions(self):
        mask = "255.255.255.0"
        self.assertEqual(check_pair(HOST, mask, PHONE), PHONE)
        for ip in (HOST, "192.168.24.43", "192.168.23.255", "192.168.23.0", "8.8.8.8", "::1"):
            with self.assertRaises(ValueError):
                check_pair(HOST, mask, ip)
        with self.assertRaises(ValueError):
            check_pair("8.8.8.1",mask,"8.8.8.2")

    def test_reject_other_clients(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ):
            client = preview_app(Path(d),HOST,PHONE,"disabled",b"{}",b"fixture").test_client()
            source = dict(REMOTE_ADDR=PHONE)
            for path in ("/", "/v1/reports", "/phone.bundle", "/sample.jpg"):
                self.assertEqual(client.get(path, base_url=URL, environ_base=dict(
                    REMOTE_ADDR="192.168.23.44"), headers={"X-Forwarded-For":PHONE}).status_code,403)
                self.assertEqual(client.get(path, base_url="http://bad.example:8081",environ_base=source).status_code,403)
                self.assertEqual(client.get(path, base_url=URL,environ_base=source,
                    headers={"Origin":"https://bad.example"}).status_code,403)
            with client.get("/theme.css",base_url=URL,environ_base=source) as response:
                self.assertEqual(response.data,Path("dashboard/theme.css").read_bytes())
            for path in ("/try", "/try.js"):
                with client.get(path,base_url=URL,environ_base=source) as r:
                    self.assertEqual(r.status_code,200)
                    self.assertIn(b"FloodSense",r.data)
                self.assertEqual(client.get(path,base_url=URL).status_code,403)
            self.assertEqual(client.post("/v1/login",base_url=URL,environ_base=source,
                headers={"Origin":URL},json={}).status_code,401)
            for path in ("/api/status", "/workspace.html", "/debugger-ui", "/index.html"):
                self.assertEqual(client.get(path, base_url=URL, environ_base=source).status_code,404)

    @unittest.skipUnless(os.getenv("RUN_PHONE")=="1","requires cached models and iOS export")
    def test_expo_to_report(self):
        self.check_platform("ios")

    @unittest.skipUnless(os.getenv("RUN_PHONE")=="1","requires cached models and Android export")
    def test_android_to_report(self):
        self.check_platform("android")

    def check_platform(self, platform):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ):
            directory = Path(d)
            manifest, bundle = build(directory, HOST, platform=platform)
            pwd = secrets.token_urlsafe()
            self.assertNotIn(pwd.encode(),bundle)
            app = preview_app(directory,HOST,PHONE,generate_password_hash(pwd),manifest,bundle)
            c = app.test_client()

            def call(path, **kw):
                return c.open(path,base_url=URL,environ_base=dict(REMOTE_ADDR=PHONE),**kw)

            data = call("/",headers={"Expo-Platform":platform}).json
            other = "android" if platform == "ios" else "ios"
            self.assertEqual(call("/",headers={"Expo-Platform":other}).status_code,400)
            self.assertEqual(call("/phone.bundle?platform="+other).status_code,400)
            self.assertIn("platform="+platform+"&",data["launchAsset"]["url"])
            self.assertEqual(call(data["launchAsset"]["url"][len(URL):]).data,bundle)
            self.assertIn(b"build=configurable-server",bundle)
            self.assertEqual(data["runtimeVersion"],"exposdk:58.0.0")
            self.assertEqual(data["extra"]["expoClient"]["sdkVersion"], "58.0.0")
            self.assertNotIn("_internal",data["extra"]["expoClient"])
            self.assertTrue(data["launchAsset"]["url"].startswith(URL+"/phone.bundle?"))
            self.assertIn(manifest,call("/",headers={"Accept":"multipart/mixed"}).data)
            self.assertEqual(call("/phone.bundle").data,bundle)
            self.assertEqual(call("/check").status_code,200)
            self.assertEqual(call("/v1/preview-ready").status_code,204)
            self.assertEqual(call("/v1/reports").status_code,401)
            self.assertEqual(call("/v1/login",method="POST",json=dict(username="preview",password="bad")).status_code,401)
            auth = call("/v1/login",method="POST",json=dict(username="preview",password=pwd)).json
            headers = {"Authorization":"Bearer "+auth["token"],"Idempotency-Key":secrets.token_hex(16)}
            with call("/sample.jpg") as sample:
                photo = sample.data
            self.assertTrue(photo.startswith(b"\xff\xd8"))
            def upload():
                with call("/v1/reports",method="POST",headers=headers,data={
                    "image":(io.BytesIO(photo),"photo.jpg"),"latitude":"0","longitude":"0"}) as response:
                    response.request.input_stream.close()
                    return response.json
            # Serialize the validation JPEG through the installed Expo SDK encoder.
            import subprocess
            wire = subprocess.run(["node","mobile/encode-fixture.cjs"], input=photo,
                                  capture_output=True, check=True, timeout=10).stdout
            with call("/v1/reports",method="POST",headers=headers,data=wire,
                      content_type="multipart/form-data; boundary=FloodSenseFixture") as response:
                response.request.input_stream.close()
                self.assertEqual(response.status_code,200)
                result = response.json
            import base64
            demo = call("/sample-mask.png")
            self.assertEqual(demo.status_code, 200)
            self.assertEqual(demo.data, base64.b64decode(result["mask_uri"].split(",")[1]))
            self.assertEqual(result["model_used"],"pilot skip decoder")
            self.assertEqual(result["visual"]["scene"]["depth"],"relative_scene_proximity")
            self.assertEqual(result["visual"]["scene"]["severity"],"unavailable")
            self.assertEqual(result["visual"]["detections"]["status"],"ok")
            self.assertTrue(result["mask_uri"].startswith("data:image/png;base64,"))
            self.assertEqual(len(result["incident_report"]["prioritized_actions"]),3)
            self.assertEqual(upload(),result)
            self.assertEqual(call("/v1/reports",headers=headers).json["reports"],[result])
            self.assertEqual(call("/v1/logout",method="POST",headers=headers).status_code,204)
            self.assertEqual(call("/v1/reports",headers=headers).status_code,401)
