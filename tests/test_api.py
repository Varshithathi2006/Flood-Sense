import io
import json
import os
import secrets
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from werkzeug.security import generate_password_hash
from field.api import create_app


class AuthTests(unittest.TestCase):
    def test_disabled(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ,
                FIELD_USERS="{}", FIELD_DB=directory+"/db"):
            self.assertEqual(create_app().test_client().post("/v1/login", json={}).status_code, 503)
            client = create_app().test_client()
            self.assertEqual(client.get("/healthz").json, {"status": "ok"})

    def test_postgres_requires_tls_without_logging_dsn(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ,
                FIELD_USERS="{}", FIELD_DB=directory+"/db",
                FIELD_DATABASE_URL="postgresql://user:secret@db.example/app?sslmode=disable"):
            with self.assertRaisesRegex(ValueError,"TLS enabled") as error:
                create_app()
            self.assertNotIn("secret",str(error.exception))

    def test_postgres_query_adapter_with_stub_driver(self):
        import sqlite3
        import sys
        class Driver:
            def __init__(self, path):
                self.anchor=sqlite3.connect(path,uri=True,check_same_thread=False)
            def connect(self, dsn, **kw):
                outer=self
                class Connection:
                    def __init__(self): self.inner=sqlite3.connect(dsnpath,uri=True,check_same_thread=False)
                    def __enter__(self): return self
                    def __exit__(self,*args): self.inner.commit()
                    def execute(self,sql,args=()):
                        if "ADD COLUMN IF NOT EXISTS" in sql: return None
                        return self.inner.execute(sql.replace("%s","?"),args)
                    def close(self): self.inner.close()
                dsnpath=outer.path
                return Connection()
        with tempfile.TemporaryDirectory() as directory:
            driver=Driver("file:"+directory+"/pg-test?mode=memory&cache=shared")
            driver.path="file:"+directory+"/pg-test?mode=memory&cache=shared"
            password=secrets.token_urlsafe()
            users=json.dumps({"tester":generate_password_hash(password)})
            with patch.dict(os.environ,FIELD_USERS=users,
                            FIELD_DATABASE_URL="postgresql://stub:secret@db.example/app?sslmode=require"),                  patch.dict(sys.modules,{"psycopg":driver}):
                client=create_app().test_client()
                self.assertEqual(client.get("/healthz").status_code,200)
                auth=client.post("/v1/login",json={"username":"tester","password":password})
                self.assertEqual(auth.status_code,200)
                header={"Authorization":"Bearer "+auth.json["token"]}
                self.assertEqual(client.get("/v1/reports",headers=header).json,{"reports":[]})
        driver.anchor.close()

    def test_replay_owner_and_expiry(self):
        passwords = {u: secrets.token_urlsafe() for u in ("one", "two")}
        users = json.dumps({u: generate_password_hash(p) for u, p in passwords.items()})
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ,
                FIELD_DB=directory+"/db", FIELD_USERS=users, FIELD_YOLO="", FIELD_SEGMENT="", FIELD_DEPTH=""):
            c = create_app().test_client()
            self.assertEqual(c.get("/v1/reports").status_code, 401)
            self.assertEqual(c.post("/v1/login", json=dict(username="one", password="")).status_code, 401)
            key = secrets.token_hex(16)

            def headers(u):
                token = c.post("/v1/login", json=dict(username=u, password=passwords[u])).json["token"]
                return {"Authorization": "Bearer "+token, "Idempotency-Key": key}

            a, b = headers("one"), headers("two")

            def send(h, latitude=5):
                f = io.BytesIO()
                Image.new("RGB", (48, 48), "green").save(f, format="PNG")
                f.seek(0)
                return c.post("/v1/reports", headers=h, data=dict(
                    latitude=str(latitude), longitude="1", image=(f, "test.png")))

            self.assertEqual(send(a, "nan").status_code, 400)
            first = send(a)
            self.assertEqual(first.status_code, 200)
            c = create_app().test_client()
            self.assertEqual(send(a).json, first.json)
            self.assertEqual(len(c.get("/v1/reports", headers=a).json["reports"]), 1)
            self.assertEqual(send(a, 6).status_code, 409)
            self.assertEqual(c.get("/v1/reports", headers=b).json["reports"], [])
            self.assertEqual(c.get("/v1/reports/"+key, headers=b).status_code, 404)
            self.assertEqual(send(b, 7).status_code, 200)
            self.assertEqual(c.post("/v1/logout", headers=a).status_code, 204)
            self.assertEqual(c.get("/v1/reports", headers=a).status_code, 401)
            with patch("field.api.time.time", return_value=10**11):
                self.assertEqual(c.get("/v1/reports", headers=b).status_code, 401)
