import unittest
from liquiditywatch.concentration import load_concentration

class ConcentrationTest(unittest.TestCase):
    def test_quarters_and_evidence(self):
        rows=load_concentration()
        self.assertEqual(len(rows),7)
        self.assertEqual(rows[-1]["quarter"],"2026-Q3")
        self.assertEqual(rows[-1]["borrow_top3"],66)
        self.assertEqual(rows[-1]["lend_top3"],46)
        self.assertEqual(rows[-1]["borrow_top3"]-rows[-2]["borrow_top3"],-8)
        self.assertEqual(rows[-1]["lend_top3"]-rows[-2]["lend_top3"],-5)
