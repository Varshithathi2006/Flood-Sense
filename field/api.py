"""Local, separate Flask API for the native client. No default accounts."""
from contextlib import closing
from functools import wraps
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
from urllib.parse import parse_qs, urlsplit
import time

from flask import Flask, g, jsonify, request
import numpy as np
from PIL import Image, ImageOps
from werkzeug.security import check_password_hash
from field.depth import analyze
from field.guidance import sitrep


def infer(image):
    from dashboard.server import segment_classical_multiclass, extract_metrics_from_class_mask
    path = os.getenv("FIELD_SEGMENT")
    rgb = np.array(image.resize((512, 512), Image.Resampling.BILINEAR))
    if path:
        from field.runtime import skip_mask
        mask = skip_mask(image)
        method = "pilot skip decoder"
    else:
        _, mask = segment_classical_multiclass(rgb)
        method = "classical"
    metrics = extract_metrics_from_class_mask(mask)
    metrics["model_used"] = method
    visual = analyze(rgb, mask)
    # Only the predicted classes are persisted, never the original photo.
    import base64
    from dashboard.server import generate_color_overlay, CLASS_DISPLAY_COLORS, COLOR_PALETTE
    buf = io.BytesIO()
    Image.fromarray(generate_color_overlay(rgb, mask)).save(buf, format="PNG")
    legend = [dict(label=COLOR_PALETTE[i][0], color=color) for i, color in CLASS_DISPLAY_COLORS.items()
              if (mask == i).any()]
    return dict(model_used=method, visual=visual, grid=[512, 512], legend=legend,
                mask_uri="data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
                **sitrep(visual, metrics))


def create_app():
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
    users = json.loads(os.getenv("FIELD_USERS", "{}"))
    dsn = os.getenv("FIELD_DATABASE_URL", "").strip()
    db = Path(os.getenv("FIELD_DB", ".local/field.sqlite"))
    if dsn:
        parts = urlsplit(dsn)
        query = parse_qs(parts.query)
        if (parts.scheme not in ("postgres", "postgresql") or not parts.hostname
                or query.get("sslmode", [""])[0] not in ("require", "verify-ca", "verify-full")):
            raise ValueError("FIELD_DATABASE_URL must be PostgreSQL with TLS enabled")

        def connect():
            try:
                import psycopg
            except ImportError as exc:
                raise RuntimeError("PostgreSQL mode requires the approved psycopg[binary] package") from exc
            return psycopg.connect(dsn, connect_timeout=5, application_name="floodsense-field-api")
    else:
        db.parent.mkdir(parents=True, exist_ok=True)

        def connect():
            return sqlite3.connect(db, timeout=10)

    schema = (
        "CREATE TABLE IF NOT EXISTS sessions(digest TEXT PRIMARY KEY, owner TEXT, expires BIGINT)",
        "CREATE TABLE IF NOT EXISTS reports(owner TEXT, id TEXT, digest TEXT, body TEXT, created_at BIGINT NOT NULL DEFAULT 0, PRIMARY KEY(owner,id))",
    )
    with closing(connect()) as con, con:
        if dsn:
            for statement in schema:
                con.execute(statement)
            con.execute("ALTER TABLE reports ADD COLUMN IF NOT EXISTS created_at BIGINT NOT NULL DEFAULT 0")
        else:
            con.executescript(";".join(schema))
            columns={row[1] for row in con.execute("PRAGMA table_info(reports)").fetchall()}
            if "created_at" not in columns:
                con.execute("ALTER TABLE reports ADD COLUMN created_at INTEGER NOT NULL DEFAULT 0")
                con.execute("UPDATE reports SET created_at=rowid WHERE created_at=0")

    def execute(sql, *args):
        statement = sql.replace("INSERT OR IGNORE INTO reports", "INSERT INTO reports")
        if statement.startswith("INSERT INTO reports"):
            statement += " ON CONFLICT (owner,id) DO NOTHING"
        if dsn:
            statement = statement.replace("?", "%s")
        with closing(connect()) as con, con:
            return con.execute(statement, args).fetchall()

    def protected(fn):
        @wraps(fn)
        def check(*args, **kwargs):
            auth = request.headers.get("Authorization", "")
            if not auth.startswith("Bearer "):
                return jsonify(error="Login required"), 401
            g.digest = hashlib.sha256(auth[7:].encode()).hexdigest()
            row = execute("SELECT owner FROM sessions WHERE digest=? AND expires>?", g.digest, time.time())
            if not row or row[0][0] not in users:
                return jsonify(error="Login required"), 401
            g.owner = row[0][0]
            return fn(*args, **kwargs)
        return check

    @app.after_request
    def private(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/healthz")
    def health():
        try:
            execute("SELECT 1")
        except Exception:
            app.logger.error("Health check failed")
            return jsonify(status="unavailable"), 503
        return jsonify(status="ok"), 200

    @app.post("/v1/login")
    def login():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify(error="JSON required"), 400
        owner, password = data.get("username"), data.get("password")
        if not users:
            return jsonify(error="No accounts configured"), 503
        if not (isinstance(owner, str) and re.fullmatch("[a-zA-Z0-9_-]{1,64}", owner)
                and isinstance(password, str) and 0 < len(password) <= 512
                and check_password_hash(users.get(owner, next(iter(users.values()))), password)
                and owner in users):
            return jsonify(error="Invalid credentials"), 401
        token = secrets.token_urlsafe(32)
        execute("DELETE FROM sessions WHERE expires<=?", time.time())
        execute("INSERT INTO sessions VALUES (?,?,?)", hashlib.sha256(token.encode()).hexdigest(),
                owner, int(time.time())+3600)
        return jsonify(token=token, owner=owner, expires_in=3600)

    @app.post("/v1/logout")
    @protected
    def logout():
        execute("DELETE FROM sessions WHERE digest=?", g.digest)
        return "", 204

    @app.get("/v1/reports")
    @protected
    def history():
        return jsonify(reports=[json.loads(r[0]) for r in execute(
            "SELECT body FROM reports WHERE owner=? ORDER BY created_at DESC, id DESC", g.owner)])

    @app.get("/v1/reports/<key>")
    @protected
    def get_report(key):
        rows = execute("SELECT body FROM reports WHERE owner=? AND id=?", g.owner, key)
        return jsonify(json.loads(rows[0][0])) if rows else (jsonify(error="Missing"), 404)

    @app.post("/v1/reports")
    @protected
    def upload():
        key = request.headers.get("Idempotency-Key", "")
        if not re.fullmatch("[A-Za-z0-9_-]{16,80}", key):
            return jsonify(error="Upload ID required"), 400
        try:
            lat, lon = (float(request.form[k]) for k in ("latitude", "longitude"))
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError
            raw = request.files["image"].read()
            with Image.open(io.BytesIO(raw), formats=["JPEG", "PNG"]) as im:
                if im.width * im.height > 20000000:
                    raise ValueError
                photo = ImageOps.exif_transpose(im).convert("RGB")
        except (KeyError, ValueError, OSError, Image.DecompressionBombError):
            return jsonify(error="Valid location and JPEG/PNG required"), 400
        digest = hashlib.sha256(raw + json.dumps([lat, lon]).encode()).hexdigest()
        lookup = "SELECT digest, body FROM reports WHERE owner=? AND id=?"
        rows = execute(lookup, g.owner, key)
        if not rows:
            try:
                result = infer(photo)
            except Exception:
                app.logger.exception("Analysis unavailable")
                return jsonify(error="Analysis unavailable"), 503
            result.update(id=key, latitude=lat, longitude=lon)
            execute("INSERT OR IGNORE INTO reports(owner,id,digest,body,created_at) VALUES (?,?,?,?,?)",
                    g.owner, key, digest, json.dumps(result), int(time.time()))
        prior, body = execute(lookup, g.owner, key)[0]
        if digest != prior:
            return jsonify(error="Upload ID already used for different content"), 409
        return jsonify(json.loads(body))

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5051)
