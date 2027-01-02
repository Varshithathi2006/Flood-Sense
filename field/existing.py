"""Evaluate existing repository models directly, without server fallbacks."""
import importlib
import os
import sys
import zipfile
from xml.etree import ElementTree
from field.segment import CACHE, SIZE, COLOR_PALETTE, data, manifest, metrics
import json
import torch
import numpy as np
from PIL import Image


def check_palette():
    path = CACHE / "FloodNet/ColorMasks-FloodNetv1/ColorPalette-Values.xlsx"
    with zipfile.ZipFile(path) as archive:
        strings = [s.text for s in ElementTree.fromstring(archive.read("xl/sharedStrings.xml")).iterfind(".//{*}t")]
        rows = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml")).findall(".//{*}row")
        actual = [[strings[int(c.text)] for c in row.findall(".//{*}v")] for row in rows]
        if actual != [[name, str(rgb)] for name, rgb in COLOR_PALETTE.values()]:
            raise ValueError("palette mismatch")


def evaluate(fn, pairs, y):
    preds = []
    for pair in pairs:
        with Image.open(CACHE / next(iter(pair))) as im:
            x = np.array(im.convert("RGB").resize((512, 512), Image.Resampling.BILINEAR))
        _, mask = fn(x)
        if mask.shape != (512, 512) or not np.isin(mask, list(COLOR_PALETTE)).all():
            raise ValueError("invalid class output")
        preds.append(np.array(Image.fromarray(mask.astype("uint8")).resize((SIZE, SIZE), Image.Resampling.NEAREST)))
    return metrics(torch.tensor(np.stack(preds), dtype=torch.long), y)


if __name__ == "__main__":
    os.environ["HF_HUB_OFFLINE"] = "1"
    torch.set_num_threads(4)
    sys.path.insert(0, "models_benchmark")
    check_palette()
    report = json.loads((CACHE / "pilot.json").read_text())
    if report["splits"] != manifest():
        raise ValueError("changed manifest")
    pairs = report["splits"]["test"]
    _, y = data(pairs)
    for module in ("01_classical_thresholding", "05_segformer"):
        try:
            m = importlib.import_module("models_benchmark." + module)
            fn = (m.segment_classical_multiclass if module.startswith("01") else
                  m.SegFormerSegmenter(str(CACHE / "ade"), "cpu").segment_image)
            result = {"test": evaluate(fn, pairs, y)}
        except Exception as error:
            result = {"unavailable": str(error)}
            print(module, result)
        report["results"][module] = result
    (CACHE / "comparison.json").write_text(json.dumps(report, indent=2) + "\n")
