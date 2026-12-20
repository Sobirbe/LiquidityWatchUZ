from datetime import date
from pathlib import Path
import unittest
from liquiditywatch.policy import PATTERN,parse_policy
from liquiditywatch.policy_workbook import locate

class PolicyTest(unittest.TestCase):
    def test_interval_pattern(self):
        self.assertEqual(PATTERN.fullmatch("  25.09.2018 - …    16").groups(),("25.09.2018","…","16"))
        self.assertIsNone(PATTERN.fullmatch("26.09.2018 16"))
        with self.assertRaises(ValueError): parse_policy("Table 3.1 Period of validity Policy rate",date(2023,12,31))
    def test_link(self):
        self.assertEqual(locate(b'<a href="/upload/rate.xlsx">Policy rate dynamics</a>'),"https://cbu.uz/upload/rate.xlsx")
        with self.assertRaises(ValueError): locate(b'<a href="https://example.com/rate.xlsx">Policy rate</a>')
