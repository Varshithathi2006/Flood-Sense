import unittest
from field.depth import *


class DepthTests(unittest.TestCase):
    def test_missing(self):
        r = severity(np.zeros((3, 3)), {"items": []})
        self.assertIsNone(r["median_water_proximity"])
        self.assertEqual(r["severity"], "unavailable")

    def test_agreement(self):
        mask = np.zeros((10, 10))
        mask[8:] = 5
        obj = dict(status="ok", references_validated=True, items=[dict(label="car", confidence=.9, at_risk=True, xyxy=[0, 0, 10, 10])])
        near = severity(mask, obj, np.linspace(.2, .3, 100).reshape(10, 10))
        far = severity(mask, obj, mask / 5)
        self.assertEqual((near["severity"], far["severity"]), ("elevated", "unavailable"))
        self.assertEqual(far["confidence"], "unavailable")
        obj["items"][0]["confidence"] = .4
        self.assertEqual(severity(mask, obj, mask / 50)["severity"], "unavailable")
        for invalid in (None, np.ones_like(mask), mask * np.nan, mask[:2]):
            self.assertEqual(severity(mask, obj, invalid)["depth"], "unavailable")
        obj["references_validated"] = False
        obj["items"][0]["confidence"] = .99
        self.assertEqual(severity(mask, obj, mask / 50)["confidence"], "unavailable")
