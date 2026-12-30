"""Exercise real Flask routes and SQLite storage with synthetic, non-personal case data."""
from dashboard.server import app
from pathlib import Path
import sqlite3

def test_pilot_disabled(monkeypatch):
    monkeypatch.delenv("FLOODSENSE_PILOT_DB",raising=False)
    client=app.test_client()
    assert client.get("/api/pilot/status").json["enabled"] is False
    assert client.post("/api/pilot/cases",json={}).status_code==503

def test_authorized_case_workflow(tmp_path,monkeypatch):
    intake="i"*40; review="r"*40
    monkeypatch.setenv("FLOODSENSE_PILOT_INTAKE_KEY",intake)
    monkeypatch.setenv("FLOODSENSE_PILOT_REVIEW_KEY",review)
    path=tmp_path/"cases.db"; monkeypatch.setenv("FLOODSENSE_PILOT_DB",str(path))
    cli=app.test_client()
    auth=lambda key:{"Authorization":f"Bearer {key}"}
    p={"place":"Synthetic district","summary":"Synthetic water observation","coverage":31.2,"model":"b2"}
    assert cli.get("/api/pilot/status").json["enabled"]
    assert cli.post("/api/pilot/cases",json=p).status_code==401
    assert cli.post("/api/pilot/cases",json={**p,"latitude":13,"longitude":80},headers=auth(intake)).status_code==400
    assert cli.post("/api/pilot/cases",json={**p,"coverage":101},headers=auth(intake)).status_code==400
    r=cli.post("/api/pilot/cases",json=p,headers=auth(intake))
    assert r.status_code==201, r.json
    case=r.json; path_url="/api/pilot/cases/"+case["id"]
    assert cli.get("/api/pilot/cases",headers=auth(intake)).status_code==401
    assert cli.get(path_url,headers=auth("wrong")).status_code==404
    tracked=cli.get(path_url,headers=auth(case["tracking_token"])).json
    assert tracked["summary"]==p["summary"] and "tracking_hash" not in tracked and "history" not in tracked
    assert cli.patch(path_url,json={"status":"reviewed","note":"checked"},headers=auth(case["tracking_token"])).status_code==401
    assert cli.patch(path_url,json={"status":"reviewed","note":"checked"},headers=auth(review)).status_code==200
    assert cli.patch(path_url,json={"status":"unreviewed","note":"bad"},headers=auth(review)).status_code==409
    rows=app.test_client().get("/api/pilot/cases",headers=auth(review)).json["cases"]
    assert rows[0]["status"]=="reviewed"
    details=cli.get(path_url,headers=auth(review)).json
    assert details["history"][0]["old_status"]=="unreviewed"
    assert details["history"][0]["new_status"]=="reviewed"
    with sqlite3.connect(path) as sql:
        value=sql.execute("SELECT tracking_hash FROM cases").fetchone()[0]
        assert value != case["tracking_token"] and len(value)==64
    assert cli.get(path_url,headers=auth(review)).headers["Cache-Control"]=="no-store"
    assert "PATCH" in cli.options(path_url).headers["Access-Control-Allow-Methods"]
