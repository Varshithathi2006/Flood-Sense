"""Exact class-ID decoding and reproducible paired split loading."""
from pathlib import Path
import numpy as np
from PIL import Image
from models_benchmark.utils.dataset_loader import COLOR_PALETTE, rgb_mask_to_class_ids
CLASSES = [COLOR_PALETTE[i][0] for i in range(10)]
DATASET_URL = "https://huggingface.co/datasets/doantrongthai/floodnet"
DATASET_REVISION = "720ad46c990d6823018916f81b307504399b9cee"
DATASET_SHA256 = "fb5b7b70b03b6358830fb6a707c840bd845b75ce1948ba031cd5eba4f912db4e"

def read_mask(path):
    with Image.open(path) as im:
        if im.mode in ("L", "I", "I;16", "P"):
            a = np.asarray(im)
            return np.where((a >= 0) & (a < 10), a, 255).astype(np.uint8)
        return rgb_mask_to_class_ids(np.asarray(im.convert("RGB")))

def pairs(root, split):
    root = Path(root) / split
    image_dir, mask_dir = root / f"{split}-org-img", root / f"{split}-label-img"
    images = sorted(image_dir.glob("*.jpg"))
    masks = {p.stem.removesuffix("_lab"): p for p in mask_dir.glob("*.png")}
    if not images or {p.stem for p in images} != set(masks):
        raise ValueError(f"Missing or mismatched pairs in {split}")
    return [(p, masks[p.stem]) for p in images]

def confusion(pred, gt):
    pred, gt = np.asarray(pred), np.asarray(gt)
    if pred.shape != gt.shape or not np.isin(pred, range(10)).all():
        raise ValueError("Prediction must contain aligned class IDs 0–9")
    valid = (gt >= 0) & (gt < 10)
    return np.bincount((gt[valid].astype(np.int64)*10 + pred[valid]), minlength=100).reshape(10,10)

def scores(matrix):
    matrix = np.asarray(matrix, dtype=np.int64)
    tp = matrix.diagonal(); gt = matrix.sum(1); pred = matrix.sum(0); union = gt+pred-tp
    iou = [float(tp[i]/union[i]) if union[i] else None for i in range(10)]
    f1 = [float(2*tp[i]/(gt[i]+pred[i])) if gt[i]+pred[i] else None for i in range(10)]
    return {"miou": float(np.mean([i for i in iou if i is not None])) if union.any() else None,
        "macro_f1": float(np.mean([i for i in f1 if i is not None])) if union.any() else None,
        "pixel_accuracy": float(tp.sum()/matrix.sum()) if matrix.sum() else None,
        "valid_pixels": int(matrix.sum()), "per_class": [
        {"id":i,"name":CLASSES[i],"iou":iou[i],"f1":f1[i],"support":int(gt[i]),
        "precision":float(tp[i]/pred[i]) if pred[i] else None,
        "recall":float(tp[i]/gt[i]) if gt[i] else None} for i in range(10)],
        "confusion_matrix":matrix.tolist()}
