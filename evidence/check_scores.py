"""Recalculate the segmentation table from the saved confusion matrices."""
import json
from math import isclose
from pathlib import Path

report = json.loads(Path("evidence/comparison.json").read_text())
assert {s: len(pairs) for s, pairs in report["splits"].items()} == dict(train=28, val=12, test=24)
supports = None
for key, row in report["results"].items():
    result = row["test"]
    matrix = result["confusion"]
    totals = list(map(sum, matrix))
    if supports is None:
        supports = totals
    assert totals == supports and sum(totals) == 614400
    accuracy = sum(r[i] for i, r in enumerate(matrix)) / sum(totals)
    assert isclose(accuracy, result["accuracy"])
    ious = []
    common = []
    for i, value in enumerate(result["iou"].values()):
        hits = matrix[i][i]
        union = totals[i] + sum(r[i] for r in matrix) - hits
        if not union:
            assert value is None
            continue
        assert isclose(value, hits / union)
        ious.append(hits / union)
        if totals[i]:
            common.append(hits / union)
    assert len(common) == 7
    assert isclose(sum(ious)/len(ious), result["miou"])
    print(key, "mIoU", result["miou"], "common mIoU", sum(common)/len(common), "accuracy", accuracy)
print("GT pixels by ID", supports)
