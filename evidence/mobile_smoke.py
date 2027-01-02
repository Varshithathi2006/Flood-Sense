"""Real loopback mobile contract with an ephemeral database and one ephemeral fixture."""
import io
import json
import os
from pathlib import Path
import secrets
import tempfile
from threading import Thread
from http.client import HTTPConnection
from contextlib import closing
from werkzeug.security import generate_password_hash
from werkzeug.serving import make_server
from werkzeug.test import EnvironBuilder
from field.local import create_local


def send(path, expected, **kwargs):
    with closing(EnvironBuilder(path=path, **kwargs)) as builder:
        env = builder.get_environ()
        with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=90)) as conn:
            headers = dict(builder.headers)
            if "CONTENT_TYPE" in env:
                headers["Content-Type"] = env["CONTENT_TYPE"]
            conn.request(env["REQUEST_METHOD"], path, env["wsgi.input"].read(), headers)
            res = conn.getresponse()
            assert res.status == expected, res.status
            print(path, res.status)
            return json.loads(res.read() or b"{}")


with tempfile.TemporaryDirectory() as tmp:
    password = secrets.token_urlsafe()
    os.environ.update(FIELD_DB=tmp+"/temp.sqlite",
                      FIELD_USERS=json.dumps({"fixture":generate_password_hash(password)}))
    with make_server("127.0.0.1", 0, create_local()) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            auth = send("/v1/login", 200, method="POST", json=dict(username="fixture",password=password))
            headers = {"Authorization":"Bearer "+auth["token"], "Idempotency-Key":secrets.token_hex(16)}
            photo = next(Path(".local/FloodNet").glob("*/val/*/10169.jpg")).read_bytes()

            def upload():
                return send("/v1/reports", 200, method="POST", headers=headers,
                            data=dict(image=(io.BytesIO(photo),"photo.jpg"),latitude="0",longitude="0"))

            report = upload()
            assert report == upload()
            assert report["mask_uri"].startswith("data:image/png;base64,") and report["legend"]
            assert report["visual"]["detections"]["status"] == "ok"
            assert report["visual"]["scene"]["severity"] == "unavailable"
            assert report["visual"]["scene"]["depth"] == "relative_scene_proximity"
            assert report["model_used"] == "pilot skip decoder"
            assert len(report["incident_report"]["prioritized_actions"]) == 3
            assert send("/v1/reports", 200, headers=headers)["reports"] == [report]
            send("/v1/logout", 204, method="POST", headers=headers)
            send("/v1/reports", 401, headers=headers)
            print("PASS - fixture coordinates, pilot, mask, detector, scene depth, abstention, cited report, retry, history and logout")
        finally:
            server.shutdown()
