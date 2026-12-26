import io
import numpy as np
from PIL import Image
from unittest.mock import patch
from dashboard import server
from research import web
from research.data import confusion, scores, read_mask
from research.inference import starts

def test_class_iou_ignores_invalid_pixels():
    gt=np.array([[0,9,255],[5,1,2]])
    pred=np.array([[0,9,6],[9,1,2]])
    result=scores(confusion(pred,gt))
    assert result["valid_pixels"]==5
    assert result["pixel_accuracy"]==.8
    assert result["per_class"][9]["iou"]==.5

def test_tiles_cover_full_grid():
    for length in (100,512,513,1024,1536):
        cover=np.zeros(length,dtype=bool)
        for start in starts(length,512,384):cover[start:start+512]=True
        assert cover.all()

def test_studio_info_and_real_sample():
    c=server.app.test_client()
    assert c.get("/research").status_code==200
    info=c.get("/research/api/info").get_json()
    assert len(info["classes"])==10
    assert c.get("/research/sample/10169.jpg").status_code==200
    assert c.get("/research/sample/invalid.jpg").status_code==404

def test_flood_proxy_excludes_grass_and_pools():
    mock=np.array([[5,9,8],[1,3,0]],dtype=np.uint8)
    with patch.object(web,"segment",return_value=(mock,None,{"width":3,"height":2})):
        r=server.app.test_client().post("/research/api/segment",data={"sample_id":"10169","model":"classical"})
    assert r.status_code==200
    data=r.get_json()
    assert data["coverage"]["flood_water_proxy_pct"]==50
    assert data["coverage"]["pool_pct"]==100/6
    assert data["classes"][9]["pixels"]==1
    assert data["comparison"]["valid_pixels"]==6

def test_no_silent_fallback():
    with patch.object(web,"available_models",return_value=[{"id":"segformer","ready":False}]):
        response=server.app.test_client().post("/research/api/segment",data={"model":"segformer","sample_id":"10169"})
    assert response.status_code==503

def test_gpu_model_not_ready_without_completed_artifacts(tmp_path, monkeypatch):
    from research import inference
    monkeypatch.setattr(inference, "B2", tmp_path/"segformer_b2.pt")
    monkeypatch.setattr(inference, "B2_REPORT", tmp_path/"segformer_b2_metrics.json")
    assert not next(m for m in inference.available_models() if m["id"]=="b2")["ready"]
    inference.B2.write_bytes(b"test fixture")
    inference.B2_REPORT.write_text('{"status":"Training; validation only"}')
    assert not inference.b2_ready()

def test_legacy_research_model_identity(monkeypatch):
    monkeypatch.setenv("FLOODSENSE_RESEARCH_MODEL","b2")
    assert server.research_model_id()=="b2"
    assert "SegFormer-B2" in server.research_checkpoint_display_name()

def test_gpu_compatibility_parameter_mapping():
    from research.model_compat import v5_to_v4_key
    assert v5_to_v4_key("segformer.stages.1.patch_embeddings.proj.weight")=="segformer.encoder.patch_embeddings.1.proj.weight"
    assert v5_to_v4_key("segformer.stages.2.blocks.3.attention.q_proj.bias")=="segformer.encoder.block.2.3.attention.self.query.bias"
    assert v5_to_v4_key("decode_head.linear_projections.3.proj.weight")=="decode_head.linear_c.3.proj.weight"

def test_research_model_auto_selection(monkeypatch):
    from research import inference
    monkeypatch.delenv("FLOODSENSE_RESEARCH_MODEL",raising=False)
    monkeypatch.setattr(inference,"b2_ready",lambda:True)
    assert server.research_model_id()=="b2"
    monkeypatch.setattr(inference,"b2_ready",lambda:False)
    assert server.research_model_id()=="b0"


def test_unhydrated_lfs_checkpoint_rejected(tmp_path):
    from research.inference import _checkpoint_ready
    pointer=tmp_path / "model.pt"
    pointer.write_text("version https://git-lfs.github.com/spec/v1\noid sha256:" + "a"*64 + "\nsize 109551889\n")
    assert not _checkpoint_ready(pointer)
    pointer.write_bytes(b"PK" + b"0"*2048)
    assert _checkpoint_ready(pointer)
