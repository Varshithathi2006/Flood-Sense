"""Local YOLO adapter. No package or weight installation."""
import hashlib
import json
import os
import sys
from pathlib import Path
import numpy as np

NAMES = ["person", "car", "truck", "bus", "motorcycle", "bicycle", "boat"]


CONTACT_METHOD = "Unvalidated lower-third water overlap heuristic. No safety or immersion inference."


def flag(mask, name, score, box):
    """Tri-state contact screening. Coordinates use exclusive right/bottom edges."""
    if (name not in NAMES or not 0 <= score <= 1 or np.shape(box) != (4,)
            or not np.isfinite(box).all()):
        raise ValueError("invalid detection")
    item = dict(label=name, confidence=float(score), xyxy=list(map(float, box)),
                water_overlap=None, at_risk=None, contact_status="unavailable")
    if name == "boat":
        return dict(item, contact_status="not_applicable")
    if not isinstance(mask, np.ndarray) or mask.ndim != 2 or not mask.size:
        return item
    h, w = mask.shape
    x, y, r, b = np.clip(np.rint(box), 0, [w, h, w, h]).astype(int).tolist()
    if r <= x or b <= y:
        return item
    item["xyxy"] = [x, y, r, b]
    if score < .4 or box[3] > h:
        return item
    contact = mask[y + 2*(b-y)//3:b, x:r]
    if contact.size < 4 or not np.isin(contact, range(10)).all():
        return item
    overlap = float(np.isin(contact, [3, 5]).mean())
    return dict(item, water_overlap=overlap, at_risk=overlap >= .25,
                contact_status="possible_contact" if overlap >= .25 else "below_threshold")


def yolo(weights):
    path = Path(weights).resolve(strict=True)
    os.environ.update(YOLO_OFFLINE="true", YOLO_AUTOINSTALL="false", YOLO_VERBOSE="false")
    from ultralytics import YOLO
    return YOLO(str(path))


def boxes(rgb, weights):
    """Run on the API interpreter or pipe an RGB array to the isolated local worker."""
    import io
    import subprocess
    worker = Path(__file__).resolve().parents[1] / ".local/yolo-env/bin/python"
    if worker.is_file() and not os.path.samefile(worker.parent.parent, sys.prefix):
        buf = io.BytesIO()
        np.save(buf, rgb, allow_pickle=False)
        result = subprocess.run([str(worker), "-B", "-m", "field.yolo_worker",
                                 str(Path(weights).resolve(strict=True))],
                                cwd=worker.parents[3], input=buf.getvalue(), capture_output=True,
                                timeout=60, check=True)
        return json.loads(result.stdout)
    model = yolo(weights)
    result = model.predict(rgb[:, :, ::-1].copy(), conf=.25, device="cpu", save=False,
                           verbose=False)[0]
    return {"classes": [v for v in result.names.values() if v in NAMES],
            "boxes": [[result.names[int(i)], s, coords]
                      for *coords, s, i in result.boxes.data.cpu().tolist()
                      if result.names[int(i)] in NAMES]}


def detect(rgb, mask, weights):
    if not weights or not isinstance(rgb, np.ndarray) or rgb.ndim != 3 or rgb.shape[2] != 3:
        return {"status": "unavailable", "items": [], "contact_status": "unavailable"}
    raw = boxes(rgb, weights)
    if not isinstance(mask, np.ndarray) or rgb.shape[:2] != mask.shape:
        mask = None
    items = [flag(mask, name, score, coords) for name, score, coords in raw["boxes"]]
    eligible = [d for d in items if d["label"] != "boat"]
    assessed = sum(d["at_risk"] is not None for d in eligible)
    status = "unavailable" if not assessed else "partial" if assessed < len(eligible) else "heuristic"
    return {"status": "ok", "items": items, "classes": raw["classes"],
            "scope": "person and car only" if raw["classes"] == ["person", "car"] else "configured classes",
            "contact_method": CONTACT_METHOD, "contact_status": status,
            "weights_sha256": hashlib.sha256(Path(weights).read_bytes()).hexdigest()}


def dataset(root, names=NAMES):
    seen = set()
    cfg = dict(path=str(root.resolve()), names=list(names))
    for split in ("train", "val", "test"):
        cfg[split] = f"images/{split}"
        images = sorted((root / cfg[split]).glob("*.jpg"))
        if not images:
            raise ValueError("missing labeled JPG split: " + split)
        classes = set()
        for p in images:
            digest = hashlib.sha256(p.read_bytes()).digest()
            if digest in seen:
                raise ValueError("duplicate detection image")
            seen.add(digest)
            for line in (root / "labels" / split / (p.stem + ".txt")).read_text().splitlines():
                i, x, y, w, h = map(float, line.split())
                if i not in range(len(names)) or not (0 < w <= 1 and 0 < h <= 1 and
                        w/2 <= x <= 1-w/2 and h/2 <= y <= 1-h/2):
                    raise ValueError("invalid YOLO label")
                classes.add(i)
        if not {0}.issubset(classes) or not classes.intersection(range(1, 6)):
            raise ValueError("need people and vehicles in each split")
    return cfg


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--kios-rgb", action="store_true", help="Use only person and car labels")
    args = parser.parse_args()
    if args.kios_rgb:
        # Keep the paired evaluation separate. No implicit test pass on training.
        os.execv(sys.executable, [sys.executable, "-m", "field.pilot", "train"])
    root = Path(".local/detection")
    cfg = dataset(root)
    config = root / "data.yaml"
    config.write_text(json.dumps(cfg))
    model = yolo(".local/yolo11n.pt")
    model.train(data=str(config.resolve()), epochs=30, imgsz=640, seed=42, workers=0,
                project=str(root.resolve()), name="fit", amp=False, plots=False)
    best = yolo(model.trainer.best)
    scores = best.val(data=str(config.resolve()), split="test", plots=False, workers=0).box
    (root / "metrics.json").write_text(json.dumps(dict(precision=float(scores.mp),
        recall=float(scores.mr), map50=float(scores.map50), map50_95=float(scores.map)), indent=2))
