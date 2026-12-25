from decimal import Decimal as D
import unittest
from liquiditywatch.monthly_audit import daily_comparison, find_pdf

class MonthlyAuditTest(unittest.TestCase):
    def test_diagnostic_does_not_treat_missing_as_zero(self):
        monthly={"2024-01-01":(D(10),D(12),D(5)),"2024-02-01":(D(2),D(12),D(5))}
        daily={"2024-01-03":(D(4),None,D(6),None)}
        result=daily_comparison(monthly,daily)
        self.assertEqual(result["results"][0]["daily_reported_sum_bn_uzs"],"10")
        self.assertFalse(result["results"][0]["validated"])
        self.assertEqual(result["results"][0]["blank_cells"],2)
        self.assertIsNone(result["results"][1]["daily_reported_sum_bn_uzs"])
        self.assertEqual(result["status_counts"],{"match":1,"unavailable":1})
    def test_only_official_pdf(self):
        page=b'<a href="/upload/a.pdf">Download</a><a href="/upload/a.pdf">Duplicate</a><a href="https://untrusted.test/a.pdf">Other</a>'
        self.assertEqual(find_pdf(page,"https://cbu.uz/en/statistics/buleten/1/"),"https://cbu.uz/upload/a.pdf")
        with self.assertRaises(ValueError):
            find_pdf(b'<a href="https://untrusted.test/a.pdf">Other</a>',"https://cbu.uz/en/statistics/buleten/1/")
