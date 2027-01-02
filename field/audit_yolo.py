"""Independently verify KIOS class order, source counts and paired run settings."""
from collections import Counter
import csv
import json
from pathlib import Path
from zipfile import ZipFile
from field.pilot import offline, BEST, WEIGHTS, RUN, ROOT, sha


def check():
    offline()
    import ultralytics
    from ultralytics import YOLO

    record = json.loads((RUN/"comparison.json").read_text())
    assert record["images"] == len(set(record["ids"])) == 61
    assert record["ids"] == sorted(p.stem for p in (ROOT/"images/test").glob("*.jpg"))
    with ZipFile(".local/rgb/YOLO.zip") as z:
        source = z.read("YOLO/obj.names").decode().splitlines()
        assert source == ["Human", "Car"]
        counts = Counter()
        for stem in record["ids"]:
            _, _, number, _, _, frame = stem.split("_")
            assert int(number) in (4, 5, 9, 10)
            txt = z.read(f"YOLO/{int(number):02}D/frame_{frame}.txt")
            counts.update(source[int(row.split()[0])] for row in txt.splitlines())
    coco_file = Path(ultralytics.__file__).parent/"cfg/datasets/coco.yaml"
    coco = coco_file.read_text().split("names:\n")[1].splitlines()
    assert [s.strip() for s in coco[:3]] == ["0: person", "1: bicycle", "2: car"]
    assert counts == {"Human": 903, "Car": 3206}
    history = list(csv.DictReader((RUN/"results.csv").open()))
    peak = max(history, key=lambda r: float(r["metrics/mAP50-95(B)"]))
    assert float(peak["metrics/mAP50-95(B)"]) == record["selection"]["best_fitness"]
    print("Validation peak", peak["epoch"], peak["metrics/mAP50-95(B)"])
    print("Original labels", counts)
    settings = []
    for key, path, classes in [("pretrained", WEIGHTS, [0, 2]), ("selected", BEST, [0, 1])]:
        model = YOLO(str(path))
        data = record[key]
        assert sha(path.read_bytes()) == data["sha256"]
        assert classes == data["class_ids"]
        assert [model.names[n] for n in classes] == ["person", "car"]
        if key == "pretrained":
            assert len(model.names) == 80 and model.names[1] == "bicycle"
        else:
            assert len(model.names) == 2
        # Inspect actual predictor options on a train frame only. No second test pass.
        sample = sorted((ROOT/"images/train").glob("*.jpg"))[0]
        model.predict(str(sample), device="cpu", imgsz=640, rect=False, conf=.001,
                      iou=.7, classes=classes, max_det=300, verbose=False, save=False)
        settings.append({k: getattr(model.predictor.args, k) for k in
                         ("imgsz", "device", "rect", "iou", "conf", "max_det", "agnostic_nms",
                          "augment", "quantize", "batch")})
        rows = list(data["per_class"].values())
        for cls, row in zip(source, rows, strict=True):
            assert counts[cls] == row["ground_truth"] == row["tp"]+row["fn"]
            assert row["precision"] == row["tp"]/(row["tp"]+row["fp"])
            assert row["recall"] == row["tp"]/counts[cls]
            assert abs(row["ap50_95"] - sum(row["ap_by_iou"])/10) < 1e-12
        for col in ("ap50", "ap50_95"):
            assert abs(sum(r[col] for r in rows)/2 - data["m"+col]) < 1e-12
        print(key, classes, "macro P/R/mAP50/mAP50-95", *[sum(r[k] for r in rows)/2 for k in
              ("precision", "recall", "ap50", "ap50_95")])
    assert settings[0] == settings[1]
    print("Both predictors", settings[0])


if __name__ == "__main__":
    check()
