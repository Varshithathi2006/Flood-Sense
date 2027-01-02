import unittest
from field.segment import *


class SegmentTests(unittest.TestCase):
    def test_ignore_and_union(self):
        r = metrics(torch.tensor([0, 1, 1]), torch.tensor([0, 0, 255]))
        self.assertEqual((r["miou"], r["accuracy"]), (.25, .5))
        self.assertIsNone(r["iou"]["tree"])

    def test_gradient(self):
        for skip in (False, True):
            z = Segmenter(skip)(torch.ones(2, 3, 16, 16))
            loss = objective(z, torch.zeros(2, 16, 16, dtype=torch.long))
            loss.backward()
            self.assertTrue(torch.isfinite(loss))

    def test_split(self):
        self.assertEqual({k: len(v) for k, v in manifest().items()}, dict(train=28, val=12, test=24))
