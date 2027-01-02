"""Paired two-class scoring after the validation selection file is written."""
import json
import numpy as np
from field.pilot import WEIGHTS, BASE_SHA, BEST, RUN, ROOT, NAMES, sha, offline, verify, Path

IOUS = np.arange(50, 100, 5) / 100
CONF = .25


def match(pred, truth):
    """Score-ranked, class-specific, one-to-one matches for each IoU threshold."""
    tp = np.zeros((len(pred), len(IOUS)), dtype=bool)
    if not len(pred) or not len(truth):
        return tp
    p = pred[:, None, :4]
    g = truth[None, :, :4]
    inter = np.maximum(0, np.minimum(p[..., 2:], g[..., 2:]) -
                       np.maximum(p[..., :2], g[..., :2])).prod(-1)
    union = (p[..., 2:] - p[..., :2]).prod(-1) + (g[..., 2:] - g[..., :2]).prod(-1) - inter
    iou = np.where(pred[:, None, 5] == truth[None, :, 4], inter / union.clip(1e-12), 0)
    ranked = np.argsort(-pred[:, 4], kind="stable")
    for j, cutoff in enumerate(IOUS):
        available = iou.copy()
        for i in ranked:
            target = available[i].argmax()
            if available[i, target] >= cutoff:
                tp[i, j] = True
                available[:, target] = 0
    return tp


def score(weights, paths, source_ids):
    from field.detect import yolo
    from ultralytics.utils.metrics import ap_per_class
    model = yolo(weights)
    if [model.names[c] for c in source_ids] != NAMES:
        raise ValueError("class map mismatch")
    matches, preds, targets, image_counts = [], [], [], []
    for path in paths:
        res = model.predict(str(path), device="cpu", imgsz=640, rect=False, conf=.001,
                            iou=.7, classes=source_ids, max_det=300, verbose=False, save=False)[0]
        if res.orig_shape != (1080, 1920) or Path(res.path).resolve() != path.resolve():
            raise ValueError("wrong frame")
        boxes = res.boxes.data.cpu().numpy().astype(float)
        boxes[:, 5] = [source_ids.index(int(c)) for c in boxes[:, 5]]
        ann = np.loadtxt(ROOT/"labels/test"/(path.stem+".txt"), ndmin=2)
        c, x, y, w, h = ann.T
        truth = np.stack([(x-w/2)*1920, (y-h/2)*1080, (x+w/2)*1920, (y+h/2)*1080, c], 1)
        matches.append(match(boxes, truth))
        preds.append(boxes)
        targets.append(c)
        image_counts.append(len(boxes))
    tp, pred, gt = map(np.concatenate, (matches, preds, targets))
    stats = ap_per_class(tp, pred[:, 4], pred[:, 5], gt, plot=False, names=dict(enumerate(NAMES)))
    ap, classes = stats[5:7]
    if list(classes) != [0, 1]:
        raise ValueError("missing test class")
    by_class = {}
    for i, name in enumerate(NAMES):
        keep = (pred[:, 5] == i) & (pred[:, 4] >= CONF)
        hits = int(tp[keep, 0].sum())
        total, actual = int(keep.sum()), int((gt == i).sum())
        by_class[name] = dict(ground_truth=actual, tp=hits, fp=total-hits, fn=actual-hits,
                              precision=hits/total if total else None, recall=hits/actual,
                              ap50=float(ap[i, 0]), ap50_95=float(ap[i].mean()),
                              ap_by_iou=ap[i].tolist())
    return dict(sha256=sha(weights.read_bytes()), class_ids=source_ids, per_class=by_class,
                map50=float(ap[:, 0].mean()), map50_95=float(ap.mean()),
                frames_at_cap=image_counts.count(300))


if __name__ == "__main__":
    selection = json.loads((RUN/"selection.json").read_text())
    if (selection["sha256"] != sha(BEST.read_bytes()) or sha(WEIGHTS.read_bytes()) != BASE_SHA
            or selection["data_manifest"] != sha(Path("evidence/uav.json").read_bytes())):
        raise ValueError("checkpoint or manifest changed")
    counts = verify()
    paths = sorted((ROOT/"images/test").glob("*.jpg"))
    if len(paths) != counts["test"]["images"]:
        raise ValueError("test split changed")
    offline()
    report = dict(selection=selection, images=len(paths), confidence=CONF,
                  iou_thresholds=IOUS.tolist(), ids=[p.stem for p in paths],
                  pretrained=score(WEIGHTS, paths, [0, 2]), selected=score(BEST, paths, [0, 1]))
    (RUN/"comparison.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
