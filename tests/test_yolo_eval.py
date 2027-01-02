import unittest
import numpy as np
from field.compare_yolo import match


class Matching(unittest.TestCase):
    def test_priority_and_class(self):
        truth = np.array([[0, 0, 10, 10, 0]])
        pred = np.array([[0, 0, 10, 10, .6, 0], [0, 0, 5, 10, .8, 0], [0, 0, 10, 10, .9, 1]])
        tp = match(pred, truth)
        self.assertEqual(tp.sum(axis=1).tolist(), [9, 1, 0])
        self.assertEqual(tp.sum(axis=0).tolist(), [1]*10)
        self.assertTrue(tp[1, 0])

    def test_empty(self):
        self.assertEqual(match(np.empty((0, 6)), np.empty((0, 5))).shape, (0, 10))
