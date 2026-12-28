from datetime import date,timedelta
import unittest
from liquiditywatch.daily import SOURCES
from liquiditywatch.release import validate,HISTORICAL

class ReleaseTest(unittest.TestCase):
    def fixture(self):
        today=date(2026,12,20)
        points=[[(today-timedelta(days=i)).isoformat(),1] for i in reversed(range(500))]
        months=[[f"{y}-{m:02d}-01",1] for y in range(2017,2027) for m in range(1,7 if y==2026 else 13)]
        series={s+"/daily:"+n:{"points":points.copy()} for s,(_,_,names,_) in SOURCES.items() for n in names}
        series.update({k:{"points":months.copy()} for k in HISTORICAL})
        return {"series":series,"policy":{"intervals":[["2025-03-24","2026-12-20",14]]},"concentration":[{"quarter":"2026-Q3"}]}
    def test_valid(self):
        self.assertTrue(validate(self.fixture(),today=date(2026,12,20)))
    def test_declared_first_release_fallback(self):
        data=self.fixture()
        for key in HISTORICAL: data["series"][key]["points"]=data["series"][key]["points"][:84]
        data["release"]={"history":{"last":"2023-12-01","distinct_months":84,"workbook":{"status":"unavailable"}}}
        self.assertTrue(validate(data,today=date(2026,12,20)))
        with self.assertRaises(ValueError): validate(data,previous=self.fixture(),today=date(2026,12,20))
        del data["release"]["history"]["workbook"]
        with self.assertRaises(ValueError): validate(data,today=date(2026,12,20))
    def test_no_partial_or_regressing_release(self):
        data=self.fixture();key=next(iter(data["series"]));del data["series"][key]
        with self.assertRaises(ValueError): validate(data,today=date(2026,12,20))
        data=self.fixture();data["series"][key]["points"][-1][0]="2026-12-19"
        with self.assertRaises(ValueError): validate(data,today=date(2026,12,20))
    def test_coverage_schema_and_key_regressions_rejected(self):
        import copy
        previous=self.fixture()
        previous["quarterly_reviews"]=[{"quarter":"2026-Q3","indicator":"structural_liquidity",
            "measure_type":"quarterly_average_stock","unit":"trillion_uzs","value":87.3,
            "source":"https://cbu.uz/example.pdf#page=4"}]
        # One dropped daily observation is a coverage regression (B07).
        data=copy.deepcopy(previous);key=next(iter(data["series"]))
        data["series"][key]["points"]=data["series"][key]["points"][1:]
        with self.assertRaises(ValueError): validate(data,previous=previous,today=date(2026,12,20))
        # Removed concentration quarter / quarterly-review key.
        data=copy.deepcopy(previous);data["concentration"]=[{"quarter":"2026-Q2"}]
        with self.assertRaises(ValueError): validate(data,previous=previous,today=date(2026,12,20))
        data=copy.deepcopy(previous);data["quarterly_reviews"]=[]
        with self.assertRaises(ValueError): validate(data,previous=previous,today=date(2026,12,20))
        # Schema regression in either direction.
        data=copy.deepcopy(previous);data["release"]={"schema":2}
        with self.assertRaises(ValueError): validate(data,previous=previous,today=date(2026,12,20))
        newer=copy.deepcopy(previous);newer["release"]={"schema":2}
        with self.assertRaises(ValueError):
            validate(copy.deepcopy(previous),previous=newer,today=date(2026,12,20))

class WorkbookHistoryTest(unittest.TestCase):
    def fixture(self, missing=False, spaced=False):
        from calendar import month_name
        from io import BytesIO
        from openpyxl import Workbook
        wb=Workbook();s=wb.active;s.title="4.1.1"
        for row in [("IV. FINANCIAL MARKETS",),("4.1. Interbank money market",),(None,None,None,"Table 4.1.1"),
                    ("Interbank deposit operations in national currency",),
                    ("Period","Interbank deposits",None,"Balance of deposits at the end of period, billions of UZS"),
                    (None,"volume,\nbillions of UZS","Weighted average interest rates, percent"),(1,2,3,4)]:
            s.append(row)
            if spaced: s.append([None])
        for y in range(2020,2027):
            s.append((y,12,12,"x"))
            for m in range(1,7 if y==2026 else 13):
                s.append((month_name[m],None if missing and y==2026 and m==6 else 100.04,14.123,90.01))
        buf=BytesIO();wb.save(buf);return buf.getvalue()
    def test_workbook_coverage_and_rounding(self):
        from decimal import Decimal
        from liquiditywatch.history import read_workbook,workbook_audit
        rows=read_workbook(self.fixture(spaced=True))
        self.assertEqual(len(rows),78)
        self.assertEqual(max(rows),"2026-06-01")
        prior={2020:{"2020-01-01":tuple(map(Decimal,("100.0","14.12","90.50")))}}
        audit,insert=workbook_audit(prior,rows)
        self.assertEqual(audit["rounding_compatible_cells"],2)
        self.assertEqual(audit["conflict_cells"],1)
        self.assertEqual(audit["new_months"],77)
        self.assertEqual(len(insert),77*3+1)
    def test_workbook_missing_value_rejected(self):
        from liquiditywatch.history import read_workbook
        with self.assertRaises(ValueError): read_workbook(self.fixture(missing=True))

class ReleaseResilienceTest(unittest.TestCase):
    """cbu.uz transport failure rebuilds from baseline; breaks stay loud."""
    def run_build(self,error,baseline):
        import http.client
        from unittest import mock
        import liquiditywatch.release as release
        calls={}
        def fake_baseline(output,base,sha,exc):
            calls["exc"]=exc; return "rebuilt"
        with mock.patch.object(release,"read_previous",return_value=(baseline,"0"*64)), \
             mock.patch.object(release,"_build_live",side_effect=error), \
             mock.patch.object(release,"_build_from_baseline",fake_baseline):
            return release.build("root","out","prev.json"),calls
    def test_transport_failure_rebuilds_from_baseline(self):
        import http.client
        result,calls=self.run_build(
            http.client.RemoteDisconnected("cbu.uz dropped"),
            {"release":{"release_id":"lw-base"}})
        self.assertEqual(result,"rebuilt")
        self.assertIsInstance(calls["exc"],http.client.RemoteDisconnected)
    def test_validation_break_still_fails(self):
        with self.assertRaises(ValueError):
            self.run_build(ValueError("sample mismatch"),
                           {"release":{"release_id":"lw-base"}})
    def test_transport_without_baseline_still_fails(self):
        import http.client
        with self.assertRaises(http.client.RemoteDisconnected):
            self.run_build(http.client.RemoteDisconnected("down"),None)
    def test_source_unavailable_error_is_transport(self):
        from liquiditywatch.bulletin_discovery import (
            SourceUnavailableError,is_source_unavailable)
        self.assertTrue(is_source_unavailable(SourceUnavailableError("x")))
        self.assertFalse(is_source_unavailable(ValueError("x")))
