"""Within-frame relative proximity only. No physical depth or calibration."""
from functools import lru_cache
import numpy as np
from PIL import Image


@lru_cache(maxsize=1)
def model_at(path):
    from transformers import DepthAnythingForDepthEstimation
    return DepthAnythingForDepthEstimation.from_pretrained(
        path, local_files_only=True, use_safetensors=True).eval()


def relative(rgb, path):
    import torch
    from torch.nn.functional import interpolate
    # Depth Anything V2 Small DPT preprocessing for square field input.
    if rgb.shape[0] != rgb.shape[1]:
        raise ValueError("expected square model input")
    image = Image.fromarray(rgb).resize((518, 518), Image.Resampling.BICUBIC)
    x = torch.tensor(np.array(image), dtype=torch.float32) / 255
    x = (x - torch.tensor([.485, .456, .406])) / torch.tensor([.229, .224, .225])
    with torch.inference_mode():
        pred = model_at(path)(pixel_values=x.permute(2, 0, 1)[None]).predicted_depth
        raw = interpolate(pred[:, None], size=rgb.shape[:2], mode="bicubic", align_corners=False)
    raw = raw[0, 0].numpy()
    lo, hi = np.percentile(raw, [2, 98])
    if not np.isfinite(raw).all() or hi-lo < 1e-6:
        return None
    return ((raw-lo)/(hi-lo)).clip(0, 1)


def severity(mask, detections, proximity=None):
    result = dict(depth="unavailable", severity="unavailable", confidence="unavailable",
                  references=[], median_water_proximity=None, water_fraction=None,
                  method="Unvalidated heuristic. Relative scene proximity only. No water depth or operational advice.")
    if mask is None or mask.ndim != 2 or not mask.size or not np.isin(mask, range(10)).all():
        return result
    water = np.isin(mask, [3, 5])
    result["water_fraction"] = float(water.mean())
    if (proximity is None or proximity.shape != mask.shape or not np.isfinite(proximity).all()
            or proximity.min() < 0 or proximity.max() > 1 or np.ptp(proximity) < 1e-6):
        return result
    result["depth"] = "relative_scene_proximity"
    if water.sum() < 16 or (~water).sum() < 16:
        return result
    result["median_water_proximity"] = float(np.median(proximity[water]))
    if not detections or detections.get("status") != "ok" or not detections.get("references_validated"):
        return result
    for d in detections["items"]:
        if not d["at_risk"] or not .8 <= d["confidence"] <= 1 or d["label"] == "boat":
            continue
        x, y, r, b = d["xyxy"]
        if not (0 <= x < r <= mask.shape[1] and 0 <= y < b <= mask.shape[0] and min(r-x,b-y) >= 8):
            continue
        patch = proximity[y:b, x:r]
        wet = water[y:b, x:r]
        if wet.sum() >= 8 and (~wet).sum() >= 8:
            delta = abs(float(np.median(patch[wet])-np.median(patch[~wet])))
            if delta <= .15:
                result["references"].append({"label": d["label"], "relative_gap": delta})
    if result["references"]:
        result.update(severity="high" if water.mean() >= .3 else "elevated", confidence="limited")
    return result


def analyze(rgb, mask):
    from field.detect import detect
    import os
    import logging
    try:
        objects = detect(rgb, mask, os.getenv("FIELD_YOLO"))
        objects["references_validated"] = os.getenv("FIELD_VALIDATED_YOLO_SHA256", "") == model_hash()
    except Exception:
        logging.exception("Detector unavailable")
        objects = {"status": "unavailable", "items": []}
    path = os.getenv("FIELD_DEPTH")
    try:
        proximity = relative(rgb, path) if path else None
    except Exception:
        logging.exception("Depth unavailable")
        proximity = None
    return {"detections": objects, "scene": severity(mask, objects, proximity)}


def model_hash():
    import os
    import hashlib
    from pathlib import Path
    weights = os.getenv("FIELD_YOLO")
    return hashlib.sha256(Path(weights).read_bytes()).hexdigest() if weights else None
