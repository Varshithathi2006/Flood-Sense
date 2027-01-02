import unittest
from unittest.mock import patch
from field.detect import *


class RiskTests(unittest.TestCase):
    def test_contact(self):
        mask = np.zeros((9, 9), int)
        mask[-3:] = 5
        self.assertTrue(flag(mask, "person", .8, [-1, 0, 9, 9])["at_risk"])
        self.assertIsNone(flag(mask, "person", .8, [-1, 0, 9, 12])["at_risk"])
        self.assertFalse(flag(mask, "car", .8, [0, 0, 5, 5])["at_risk"])
        self.assertIsNone(flag(mask, "boat", .8, [0, 0, 9, 9])["at_risk"])
        mask[:] = 8
        self.assertFalse(flag(mask, "car", .9, [1, 1, 6, 6])["at_risk"])

    def test_unavailable(self):
        self.assertEqual(detect(None, None, None)["status"], "unavailable")
        with self.assertRaises(ValueError):
            dataset(Path("missing"))

    def test_thresholds_and_missing_evidence(self):
        mask = np.zeros((3, 4), int)
        box = [0, 0, 4, 3]
        for code in [3, 5]:
            mask[2, 1] = code
            result = flag(mask, "person", .4, box)
            self.assertEqual(result["water_overlap"], .25)
            self.assertTrue(result["at_risk"])
            self.assertIsNone(flag(mask, "person", .3999, box)["at_risk"])
        mask[2, 1] = 1
        self.assertFalse(flag(mask, "person", .9, box)["at_risk"])
        mask[2, 1] = 255
        for missing in (mask, None, mask * np.nan, np.zeros((0, 0))):
            self.assertIsNone(flag(missing, "person", .9, box)["at_risk"])
        for bad_box in ([0, 0, 1, 1], [0, 0, 0, 3], [7, 7, 8, 8]):
            self.assertIsNone(flag(np.ones((3, 4))*5, "car", .9, bad_box)["at_risk"])
        with self.assertRaises(ValueError):
            flag(mask, "person", .9, [0, np.nan, 4, 3])

    @patch("field.detect.boxes")
    def test_partial_and_misaligned(self, mocked):
        mocked.return_value = dict(classes=["person", "car"], boxes=[
            ["person", .9, [0, 0, 4, 3]], ["car", .3, [0, 0, 4, 3]]])
        rgb = np.zeros((3, 4, 3), dtype=np.uint8)
        self.assertEqual(detect(rgb, np.zeros((4, 3)), __file__)["contact_status"], "unavailable")
        r = detect(rgb, np.zeros((3, 4)), __file__)
        self.assertEqual(r["contact_status"], "partial")
        self.assertEqual([i["at_risk"] for i in r["items"]], [False, None])

    @unittest.skipUnless(os.getenv("RUN_LOCAL_YOLO") == "1", "requires isolated weights")
    def test_local_field_integration(self):
        from PIL import Image
        from field.api import infer
        from field.pilot import BEST, ROOT, RUN
        image = sorted((ROOT/"images/train").glob("*.jpg"))[0]
        with Image.open(image) as im, patch.dict(os.environ, FIELD_SEGMENT="", FIELD_DEPTH="",
                FIELD_YOLO=str(BEST), FIELD_VALIDATED_YOLO_SHA256=""):
            result = infer(im.convert("RGB"))
        visual = result["visual"]
        d = visual["detections"]
        self.assertEqual(d["weights_sha256"], json.loads((RUN/"selection.json").read_text())["sha256"])
        self.assertEqual(d["classes"], ["person", "car"])
        self.assertTrue(d["items"])
        self.assertFalse(d["references_validated"])
        self.assertEqual(visual["scene"]["severity"], "unavailable")
        self.assertIn("Unvalidated contact heuristic", result["markdown_rendered"])
        self.assertIn(d["contact_status"], ["partial", "heuristic"])
