"""Opt-in pilot case workflow. Disabled unless distinct access keys and a DB path are configured.

Case evidence is self-reported and unverified. No rescue dispatch or emergency
notification is performed. Images, contact details and tracking secrets are not
persisted. A production installation requires managed identity and durable storage.
"""
import datetime as dt
import hashlib
import hmac
import math
import os
import secrets
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from flask import Blueprint, jsonify, request

pilot = Blueprint("pilot", __name__, url_prefix="/api/pilot")
STATES = {"unreviewed", "reviewed", "needs_information", "closed"}
TRANSITIONS = {
    "unreviewed": {"reviewed", "needs_information", "closed"},
    "needs_information": {"reviewed", "closed"},
    "reviewed": {"needs_information", "closed"},
    "closed": set(),
}

def settings():
    intake = os.environ.get("FLOODSENSE_PILOT_INTAKE_KEY", "")
    reviewer = os.environ.get("FLOODSENSE_PILOT_REVIEW_KEY", "")
    path = os.environ.get("FLOODSENSE_PILOT_DB", "")
    if not path or len(intake) < 32 or len(reviewer) < 32 or hmac.compare_digest(intake.encode(),reviewer.encode()):
        return None
    return intake, reviewer, path

def token():
    header = request.headers.get("Authorization", "")
    return header[7:] if header.startswith("Bearer ") and len(header) <= 520 else ""

def has(key):
    return bool(token()) and hmac.compare_digest(token().encode(), key.encode())

def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

@contextmanager
def database(path):
    parent = Path(path).resolve().parent
    if not parent.is_dir():
        raise RuntimeError("Pilot database directory must be provisioned.")
    con = sqlite3.connect(path, timeout=5)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript("""
          CREATE TABLE IF NOT EXISTS cases(
            id TEXT PRIMARY KEY, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            place TEXT NOT NULL, summary TEXT NOT NULL, latitude REAL, longitude REAL,
            model TEXT NOT NULL, coverage REAL, status TEXT NOT NULL, tracking_hash TEXT NOT NULL
          );
          CREATE TABLE IF NOT EXISTS reviews(
            id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id),
            created_at TEXT NOT NULL, old_status TEXT NOT NULL, new_status TEXT NOT NULL,
            note TEXT NOT NULL
          );
        """)
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

def row_public(row):
    return {k: row[k] for k in row.keys() if k != "tracking_hash"}

def string(payload,key,limit,required=False):
    value=payload.get(key,"")
    if not isinstance(value,str) or len(value)>limit or (required and not value.strip()):
        raise ValueError(f"{key} must be text of at most {limit} characters.")
    return value.strip()

def coord(payload,key,low,high):
    v=payload.get(key)
    if v is None: return None
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not low<=v<=high:
        raise ValueError(f"Invalid {key}.")
    return round(v,3)

def body():
    if (request.content_length or 0)>8192:
        raise ValueError("Case request exceeds 8 KB.")
    value=request.get_json(silent=True)
    if not isinstance(value,dict): raise ValueError("A JSON object is required.")
    return value

@pilot.get("/status")
def status():
    return jsonify(enabled=settings() is not None, purpose="Authorized research pilot only; no emergency dispatch.",
                   storage="configured SQLite path" if settings() else "disabled")

@pilot.post("/cases")
def create_case():
    config=settings()
    if not config: return jsonify(error="Pilot intake is disabled."),503
    if not has(config[0]): return jsonify(error="Intake authorization required."),401
    try:
        p=body()
        place=string(p,"place",120,True); summary=string(p,"summary",1200,True)
        model=string(p,"model",80); coverage=coord(p,"coverage",0,100)
        lat=coord(p,"latitude",-90,90); lon=coord(p,"longitude",-180,180)
        if (lat is None)!=(lon is None): raise ValueError("Provide both coordinates or neither.")
        if lat is not None and p.get("location_consent") is not True: raise ValueError("Location consent required.")
    except ValueError as error: return jsonify(error=str(error)),400
    case_id=uuid.uuid4().hex; tracking=secrets.token_urlsafe(32); time=now()
    with database(config[2]) as con:
        con.execute("INSERT INTO cases VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (case_id,time,time,place,summary,lat,lon,model,coverage,"unreviewed",digest(tracking)))
    return jsonify(id=case_id,tracking_token=tracking,status="unreviewed",note="Unverified research case; no emergency dispatch."),201

@pilot.get("/cases")
def list_cases():
    config=settings()
    if not config: return jsonify(error="Pilot review is disabled."),503
    if not has(config[1]): return jsonify(error="Reviewer authorization required."),401
    with database(config[2]) as con:
        rows=con.execute("SELECT * FROM cases ORDER BY created_at DESC LIMIT 100").fetchall()
    return jsonify(cases=[row_public(row) for row in rows],limit=100)

@pilot.get("/cases/<case_id>")
def read_case(case_id):
    config=settings()
    if not config: return jsonify(error="Pilot tracking is disabled."),503
    if not token(): return jsonify(error="Tracking authorization required."),401
    with database(config[2]) as con:
        row=con.execute("SELECT * FROM cases WHERE id=?",(case_id,)).fetchone()
        if not row or not (has(config[1]) or hmac.compare_digest(digest(token()),row["tracking_hash"])):
            return jsonify(error="Case not found or not authorized."),404
        data=row_public(row)
        # Review notes are accessible only to reviewers.
        if has(config[1]):
            data["history"]=[dict(r) for r in con.execute("SELECT created_at,old_status,new_status,note FROM reviews WHERE case_id=? ORDER BY id",(case_id,))]
    return jsonify(data)

@pilot.patch("/cases/<case_id>")
def review_case(case_id):
    config=settings()
    if not config: return jsonify(error="Pilot review is disabled."),503
    if not has(config[1]): return jsonify(error="Reviewer authorization required."),401
    try:
        p=body(); new=string(p,"status",40,True); note=string(p,"note",1200,True)
        if new not in STATES: raise ValueError("Unknown status.")
    except ValueError as e: return jsonify(error=str(e)),400
    with database(config[2]) as con:
        con.execute("BEGIN IMMEDIATE")
        row=con.execute("SELECT status FROM cases WHERE id=?",(case_id,)).fetchone()
        if not row: return jsonify(error="Case not found."),404
        old=row["status"]
        if new not in TRANSITIONS[old]: return jsonify(error="Invalid case status transition."),409
        t=now()
        con.execute("UPDATE cases SET status=?,updated_at=? WHERE id=?",(new,t,case_id))
        con.execute("INSERT INTO reviews(case_id,created_at,old_status,new_status,note) VALUES (?,?,?,?,?)",(case_id,t,old,new,note))
    return jsonify(id=case_id,status=new)

@pilot.errorhandler(sqlite3.Error)
@pilot.errorhandler(RuntimeError)
def storage_error(_error):
    return jsonify(error="Pilot storage is unavailable. The case was not confirmed saved."),503
