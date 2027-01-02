import json
from decimal import Decimal
import os
import unittest
from pathlib import Path
from zipfile import ZipFile
from field.uav import labels, ROOT, SOURCE, SPLITS, members, decode, sha, verify
from field.detect import NAMES


class Labels(unittest.TestCase):
    def test_rounding(self):
        line = b"1 0.990807 0.520556 0.018387 0.066296"
        out, count = labels(line)
        self.assertEqual(count, 1)
        self.assertEqual(out, b"1 0.990807 0.520556 0.018385999 0.066295999\n")
        self.assertEqual(labels(out), (out, 0))

    def test_original_and_right_boundary(self):
        # Independent exact decimal edge oracle. Width changes twice as fast as the edge.
        cases = [
            ("0.018385", "0.9999995", 0),
            ("0.018386", "1.0000000", 0),
            ("0.018387", "1.0000005", 1),
            ("0.018388", "1.0000010", 1),
            ("0.018389", "1.0000015", None),
        ]
        for width, edge, expected in cases:
            with self.subTest(width=width):
                row = f"1 0.990807 0.520556 {width} 0.066296".encode()
                self.assertEqual(Decimal("0.990807") + Decimal(width)/2, Decimal(edge))
                if expected is None:
                    with self.assertRaisesRegex(ValueError, "out of bounds"):
                        labels(row)
                    continue
                output, changed = labels(row)
                self.assertEqual(changed, expected)
                if not changed:
                    self.assertEqual(output, row + b"\n")
                else:
                    self.assertEqual(output, b"1 0.990807 0.520556 0.018385999 0.066295999\n")

    def test_each_edge(self):
        for x, y in [("0.009193", "0.5"), ("0.990807", "0.5"),
                     ("0.5", "0.009193"), ("0.5", "0.990807")]:
            for size, expected in [("0.018385", 0), ("0.018386", 0),
                                   ("0.018387", 1), ("0.018388", 1), ("0.018389", None)]:
                with self.subTest(x=x, y=y, size=size):
                    row = f"0 {x} {y} {size} {size}".encode()
                    if expected is None:
                        with self.assertRaisesRegex(ValueError, "out of bounds"):
                            labels(row)
                    else:
                        result, changed = labels(row)
                        self.assertEqual(changed, expected)
                        _, cx, cy, w, h = map(Decimal, result.decode().split())
                        self.assertEqual((cx, cy), (Decimal(x), Decimal(y)))
                        self.assertTrue(0 <= cx-w/2 < cx+w/2 <= 1)
                        self.assertTrue(0 <= cy-h/2 < cy+h/2 <= 1)

    def test_unchanged(self):
        valid = b"0 0.5 0.5 1 1\n"
        self.assertEqual(labels(valid), (valid, 0))

    def test_invalid(self):
        for row in ("", "0 .4 .4 .1", "0 .4 .4 .2 .2\n0 .4 .4 .2 .2", "2 .4 .4 .1 .1",
                    "0 NaN .4 .1 .1", "0 .5 .5 -1 .2", "0 .5 .5 .1 0", "0 .9 .5 .21 .1",
                    "1 .5 .5 inf .2", "1 .0000000001 .5 .000001 .1"):
            with self.subTest(row=row), self.assertRaises(ValueError):
                labels(row.encode())

    def test_splits(self):
        self.assertEqual(sorted(n for v in SPLITS.values() for n in v), list(range(1, 12)))
        self.assertEqual(NAMES, ["person", "car", "truck", "bus", "motorcycle", "bicycle", "boat"])


@unittest.skipUnless(os.getenv("RUN_KIOS") == "1", "needs local KIOS archives")
class LocalRGB(unittest.TestCase):
    def test_every_pair(self):
        report = json.loads(Path("evidence/uav.json").read_text())
        self.assertEqual(verify(), report["splits"])
        rows = {r["image"]: r for r in report["pairs"]}
        with ZipFile(SOURCE/"YOLO.zip") as z:
            for split, seqs in SPLITS.items():
                for seq in seqs:
                    prefix = (SOURCE/f"{seq:04}.part").read_bytes()
                    self.assertEqual(sha(prefix), report["sequences"][str(seq)]["prefix_sha256"])
                    for path, raw in members(prefix, seq):
                        pair = rows.pop(path)
                        self.assertEqual(pair["split"], split)
                        self.assertEqual(sha(raw), pair["image_sha256"])
                        self.assertEqual(sha(decode(raw).tobytes()), pair["rgb_sha256"])
                        key = f"YOLO/{seq:02}D/{Path(path).stem}.txt"
                        self.assertEqual(pair["label"], key)
                        source = z.read(key)
                        self.assertEqual(sha(source), pair["source_label_sha256"])
                        out, changed = labels(source)
                        self.assertEqual(changed, pair["adjusted"])
                        self.assertEqual(sha(out), pair["label_sha256"])
                        for a, b in zip(source.splitlines(), out.splitlines(), strict=True):
                            before, after = list(map(float, a.split())), list(map(float, b.split()))
                            self.assertEqual(before[:3], after[:3])
                            for i in (3, 4):
                                self.assertTrue(0 <= before[i]-after[i] < 2e-6)
        self.assertFalse(rows)
