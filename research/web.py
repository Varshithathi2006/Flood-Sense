"""Research studio: independent of sign-in, using the same Flask deployment."""
import io,json,time,base64
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps
from flask import Blueprint, request, jsonify, send_from_directory
from research.data import CLASSES, read_mask, confusion, scores, DATASET_URL, DATASET_REVISION
from research.inference import available_models, segment, ROOT
from research.onnx_runtime import enabled as hosted_runtime
from damage_extraction.damage_extractor import CLASS_DISPLAY_COLORS

bp=Blueprint("research",__name__)
SAMPLES=ROOT/"samples"
SAMPLE_IDS=("10169","10815","6423","7434")
COLORS=[CLASS_DISPLAY_COLORS[i] for i in range(10)]

def png(array):
    b=io.BytesIO();Image.fromarray(array).save(b,format="PNG")
    return "data:image/png;base64,"+base64.b64encode(b.getvalue()).decode()

@bp.get("/research")
def studio():return send_from_directory(ROOT/"static","index.html")
@bp.get("/research/static/<path:name>")
def assets(name):return send_from_directory(ROOT/"static",name)
@bp.get("/research/sample/<name>")
def sample(name):
    if name not in [f"{id}{suffix}" for id in SAMPLE_IDS for suffix in [".jpg","_mask.png"]]:
        return jsonify(error="Sample not found"),404
    return send_from_directory(SAMPLES,name)
@bp.get("/research/api/info")
def info():
    reports={}
    for path in sorted((ROOT/"artifacts").glob("*metrics.json"))+sorted((ROOT/"artifacts").glob("*subset.json")):
        reports[path.stem]=json.loads(path.read_text())
    return jsonify(models=available_models(),classes=[{"id":i,"name":CLASSES[i],"color":"#%02x%02x%02x"%COLORS[i]} for i in range(10)],
        reports=reports,runtime={"mode":"onnx_cpu" if hosted_runtime() else "pytorch","max_megapixels":12 if hosted_runtime() else 36,"max_grid_side":640 if hosted_runtime() else 1536},dataset={"name":"FloodNet","source":DATASET_URL,"revision":DATASET_REVISION,"splits":{"train":1445,"validation":450,"test":448},"size":"256 × 192 compact mirror","note":"Publisher-provided splits and labels. Event independence and mirror preparation are not independently verified."})
@bp.post("/research/api/segment")
def analyze():
    model=request.form.get("model","compact")
    ready={m["id"]:m["ready"] for m in available_models()}
    if model not in ready:return jsonify(error="Unknown model"),400
    if not ready[model]:return jsonify(error="Selected model is unavailable; configure its checkpoint. No fallback was used."),503
    sample_id=request.form.get("sample_id")
    try:
        if sample_id:
            if sample_id not in SAMPLE_IDS:return jsonify(error="Sample not found"),404
            source=Image.open(SAMPLES/f"{sample_id}.jpg")
        elif "image" in request.files:source=Image.open(request.files["image"].stream)
        else:return jsonify(error="Choose an image or a sample"),400
        limit=12_000_000 if hosted_runtime() else 36_000_000
        if source.width*source.height>limit:return jsonify(error=f"Image exceeds {limit//1_000_000} megapixels"),400
        image=ImageOps.exif_transpose(source).convert("RGB"); source.close()
    except (OSError,ValueError,Image.DecompressionBombError):return jsonify(error="Unreadable or oversized image"),400
    t=time.perf_counter()
    try:
        mask,confidence,grid=segment(image,model,request.form.get("detail")=="true",request.form.get("tta")=="true")
    except Exception as e:
        return jsonify(error=f"Inference failed: {type(e).__name__}: {e}"),503
    if not np.isin(mask,range(10)).all():return jsonify(error="Invalid model output"),500
    counts=np.bincount(mask.ravel(),minlength=10)
    stats=[{"id":i,"name":CLASSES[i],"pixels":int(counts[i]),"percentage":round(100*counts[i]/mask.size,4)} for i in range(10)]
    gt=None;comparison=None;error_map=None
    if sample_id:
        gt=np.array(Image.fromarray(read_mask(SAMPLES/f"{sample_id}_mask.png")).resize((mask.shape[1],mask.shape[0]),Image.Resampling.NEAREST))
        comparison=scores(confusion(mask,gt)); comparison["note"]="Per-image agreement with bundled annotation; not independent model validation."
        error_map=np.zeros((*gt.shape,3),np.uint8);error_map[(gt<10)&(gt==mask)]=[17,153,111];error_map[(gt<10)&(gt!=mask)]=[239,68,68];error_map[gt==255]=[120,120,120]
    # Surface water may be permanent; pools are separate and never considered inundation.
    flood_related=int(counts[1]+counts[3]+counts[5]);n=mask.size
    uncertain=(confidence<.60) if confidence is not None else None
    colour=np.array(COLORS,dtype=np.uint8)[mask]
    payload={"model":model,"sample_id":sample_id,"image_dimensions":[image.width,image.height],"grid":grid,
      "latency_ms":round((time.perf_counter()-t)*1000),"classes":stats,
      "coverage":{"water_pct":100*counts[5]/n,"flooded_road_pct":100*counts[3]/n,"flooded_building_pct":100*counts[1]/n,"flood_water_proxy_pct":100*flood_related/n,"pool_pct":100*counts[8]/n},
      "confidence":{"mean":float(confidence.mean()) if confidence is not None else None,"low_confidence_pct":float(100*uncertain.mean()) if uncertain is not None else None,"threshold":.60,"note":"Maximum softmax score, not calibrated probability of correctness."},
      "comparison":comparison,"note":"Research only. Pixel coverage is not geographic area; water may be permanent; semantic masks cannot identify water depth, instance counts, structural safety or passable routes.",
      "artifacts":{"classes":png(mask),"overlay":png(colour),"water_proxy":png(np.isin(mask,[1,3,5]).astype(np.uint8)*255),"confidence":png((confidence*255).astype(np.uint8)) if confidence is not None else None,"error":png(error_map) if error_map is not None else None}}
    return jsonify(payload)
