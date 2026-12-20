from decimal import Decimal
import unittest
from liquiditywatch.history import reconcile_editions

class HistoryTest(unittest.TestCase):
    def test_conflicts_not_averaged(self):
        a=(Decimal("1"),Decimal("2"),Decimal("3"))
        b=(Decimal("1"),Decimal("2.1"),Decimal("3"))
        s=reconcile_editions({2019:{"2019-01-01":a},2020:{"2019-01-01":b,"2019-03-01":a}})
        self.assertEqual(s["overlap_match_cells"],2)
        self.assertEqual(s["overlap_conflict_cells"],1)
        self.assertEqual(s["missing_months"],["2019-02-01"])
        self.assertEqual(s["conflicts"][0]["series"],"weighted_rate_percent")
