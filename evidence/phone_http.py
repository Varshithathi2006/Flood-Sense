"""Exercise the phone preview on a loopback socket without publishing a LAN service."""
from contextlib import closing
from http.client import HTTPConnection
import json
from pathlib import Path
from urllib.parse import urlsplit
import subprocess
import secrets
import tempfile
from threading import Thread
from werkzeug.security import generate_password_hash
from werkzeug.serving import make_server
from field import phone
from field.phone import build, preview_app
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--platform", choices=["ios","android"], default="ios")
platform = parser.parse_args().platform
phone.PORT = 8083 if platform=="android" else 8081
authority = f"192.168.23.42:{phone.PORT}"

host = "192.168.23.42"  # header and compiled bundle fixture only
with tempfile.TemporaryDirectory() as tmp:
    data = Path(tmp)
    manifest, bundle = build(data, host, platform=platform)
    password = secrets.token_urlsafe()
    app = preview_app(data,host,"127.0.0.1",generate_password_hash(password),manifest,bundle)
    with make_server("127.0.0.1",0,app) as server:
        Thread(target=server.serve_forever,daemon=True).start()

        def get(path, expected, body=None, **extra):
            headers = {"Host":authority, **extra}
            with closing(HTTPConnection("127.0.0.1",server.server_port,timeout=10)) as conn:
                conn.request("POST" if body else "GET",path,body,headers)
                response = conn.getresponse()
                print(path,response.status)
                if path.startswith("/phone.bundle"):
                    assert response.getheader("Content-Type").startswith("application/javascript")
                assert response.status == expected
                return response.read()

        try:
            assert b"Open in Expo Go" in get("/check",200)
            config = json.loads(manifest)
            assert config["runtimeVersion"] == "exposdk:58.0.0"
            assert config["extra"]["expoClient"]["sdkVersion"] == "58.0.0"
            print("SDK",config["extra"]["expoClient"]["sdkVersion"],config["runtimeVersion"])
            assert b"FloodSense" in get("/try",200)
            assert b"Idempotency-Key" in get("/try.js",200)
            get("/v1/login",403,b"{}",Origin="http://foreign.example")
            assert manifest in get("/",200,Accept="multipart/mixed",**{"Expo-Platform":platform})
            asset = urlsplit(config["launchAsset"]["url"])
            assert asset.netloc == authority and "platform="+platform in asset.query
            served = get(asset.path+"?"+asset.query,200)
            assert served == bundle and served.decode("utf-8").strip()
            subprocess.run(["node","--check","-"],input=served,check=True,timeout=20,stderr=subprocess.DEVNULL)
            print("PASS actual manifest URL, JavaScript MIME, UTF-8 and Node syntax")
            get("/api/status",404)
            get("/check",403,Host="unrelated.example")
            get("/v1/reports",401)
            auth = json.loads(get("/v1/login",200,json.dumps(dict(username="preview",password=password)),
                                  **{"Content-Type":"application/json","Origin":"http://"+authority}))
            assert json.loads(get("/v1/reports",200,Authorization="Bearer "+auth["token"])) == {"reports":[]}
            print("PASS loopback only",platform,phone.PORT)
        finally:
            server.shutdown()
