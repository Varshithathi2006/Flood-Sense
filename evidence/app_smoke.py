"""Loopback HTTP check against ./start.command, using a validation image only."""
from contextlib import closing
import io
import sys
from pathlib import Path
from http.client import HTTPConnection
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Response
from docx import Document
sys.path[:0] = [".", "tests"]
from test_exports import read_pdf

def check(path, expected=200, **kwargs):
    with closing(EnvironBuilder(path=path, method="POST" if kwargs else "GET", **kwargs)) as builder:
        env = builder.get_environ()
        conn = HTTPConnection("127.0.0.1", 5051, timeout=90)
        headers = {"Content-Type":env["CONTENT_TYPE"]} if env.get("CONTENT_TYPE") else {}
        conn.request(env["REQUEST_METHOD"], path, env["wsgi.input"].read(), headers)
        raw = conn.getresponse()
        res = Response(raw.read(), status=raw.status, headers=raw.getheaders())
        conn.close()
    print(path, res.status_code)
    assert res.status_code == expected
    return res


assert "Scene review" in check("/").get_data(as_text=True)
assert "export_" in check("/workspace.js").get_data(as_text=True)
check("/workspace.css")
check("/index.html")
check("/v1/reports", 401)
assert len(check("/api/knowledge_base").get_json()["documents"]) == 9
samples = check("/api/samples").get_json()["samples"]
sample = next(row for row in samples if row["id"] == "10169")
image = check(sample["image_url"]).data
assert image.startswith(b"\xff\xd8")
for via in ["sample", "upload"]:
    args = (dict(data={"model":"skip", "sample_id":sample["id"]}) if via=="sample" else
            dict(data={"model":"skip", "input_type":"photo", "image":(io.BytesIO(image),"masked-view.jpg")}))
    data = check("/api/analyze", **args).get_json()
    assert data["model_used"] == "skip" and data["fallback_reason"] is None
    assert data["overlay_base64"].startswith("data:image/png;base64,")
    scene = data["visual"]["scene"]
    detector = data["visual"]["detections"]
    assert detector["status"] == "ok" and "boat" in detector["classes"]
    assert scene["depth"] == "relative_scene_proximity"
    assert scene["severity"] == scene["confidence"] == "unavailable"
    assert data["sitrep_report"]["severity_classification"]["severity_score"] is None
    print(via, sample["id"], data["model_used"], "no fallback", scene, "boxes", len(detector["items"]))
payload = {k:data[k] for k in ("model_used","model_requested","fallback_reason","visual","sitrep_report","retrieved_protocols")}
assert len(payload["retrieved_protocols"]) == 3
for ext in ("pdf", "docx"):
    raw = check("/api/export_"+ext, json=payload).data
    if ext == "docx":
        doc = Document(io.BytesIO(raw))
        assert doc.tables[0].cell(1, 2).text == "unavailable"
        text = " ".join(p.text for p in doc.paragraphs)
    else:
        text = read_pdf(raw)
    assert "MODERATE" not in text
    flat = "".join(text.split())
    for token in ["Method used skip", "Severity unavailable", "Confidence unavailable"]:
        assert "".join(token.split()) in flat
    for row in payload["retrieved_protocols"]:
        for key in ["citation_tag", "url", "source_doc", "section", "content"]:
            assert "".join(row[key].split()) in flat, (ext,key)
        print(ext, row["citation_tag"], row["source_doc"], row["section"], "text and URL OK")
    Path(".local/sample-10169."+ext).write_bytes(raw)
print("PASS")
