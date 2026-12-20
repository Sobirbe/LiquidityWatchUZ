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

    def test_workbook_cross_language_validation(self):
        import io
        from datetime import timedelta
        from openpyxl import Workbook
        from liquiditywatch.policy_workbook import read_intervals,SHEETS
        start=date(1994,5,2)
        wb=Workbook();wb.remove(wb.active)
        for name in sorted(SHEETS):
            ws=wb.create_sheet(name);ws.append(["Period","%"])
            for i in range(32):
                a=start+timedelta(days=i)
                token=a.strftime("%d.%m.%Y")
                ws.append([token+" — "+(token if i<31 else "..."),14])
        out=io.BytesIO();wb.save(out)
        rows,gaps=read_intervals(out.getvalue(),date(2026,12,20))
        self.assertEqual(len(rows),32);self.assertFalse(gaps)
        wb["policy rate"]["B2"]=15
        out=io.BytesIO();wb.save(out)
        with self.assertRaises(ValueError): read_intervals(out.getvalue(),date(2026,12,20))

    def test_disputed_dates_are_explicit(self):
        import sqlite3
        from decimal import Decimal
        from liquiditywatch.policy_workbook import compare_bulletin
        db=sqlite3.connect(":memory:")
        db.execute("CREATE TABLE policy_interval(source_id,start_date,end_date,rate_percent,raw_id)")
        db.execute("INSERT INTO policy_interval VALUES('bulletin_policy_2023','2023-01-01','2023-01-03','14',1)")
        days,conflicts=compare_bulletin(db,[(date(2023,1,1),date(2023,1,1),Decimal(14)),(date(2023,1,2),date(2023,1,3),Decimal(15))])
        self.assertEqual(days,1)
        self.assertEqual(conflicts,[('2023-01-02','2023-01-03','14','15')])
