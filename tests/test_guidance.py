import unittest
from field.guidance import *


class GuidanceTests(unittest.TestCase):
    def test_abstain(self):
        self.assertEqual(retrieve("volcanology"), [])

    def test_forgery(self):
        rows = retrieve("car")
        self.assertEqual(rows[0]["citation_tag"], "[MH-212]")
        a = actions(rows)[0]
        self.assertTrue(faithful(a, rows))
        self.assertFalse(faithful(a, []))
        a["action_details"] = "unsupported"
        self.assertFalse(faithful(a, rows))
