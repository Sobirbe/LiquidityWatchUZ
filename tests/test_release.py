from datetime import date,timedelta
import unittest
from liquiditywatch.daily import SOURCES
from liquiditywatch.release import validate,HISTORICAL

class ReleaseTest(unittest.TestCase):
    def fixture(self):
        today=date(2026,12,20)
        points=[[(today-timedelta(days=i)).isoformat(),1] for i in reversed(range(500))]
        months=[[f"{y}-{m:02d}-01",1] for y in range(2017,2026) for m in range(1,10 if y==2025 else 13)]
        series={s+"/daily:"+n:{"points":points.copy()} for s,(_,_,names,_) in SOURCES.items() for n in names}
        series.update({k:{"points":months.copy()} for k in HISTORICAL})
        return {"series":series,"policy":{"intervals":[["2025-03-24","2026-12-20",14]]},"concentration":[{"quarter":"2026-Q3"}]}
    def test_valid(self):
        self.assertTrue(validate(self.fixture(),today=date(2026,12,20)))
    def test_no_partial_or_regressing_release(self):
        data=self.fixture();key=next(iter(data["series"]));del data["series"][key]
        with self.assertRaises(ValueError): validate(data,today=date(2026,12,20))
        data=self.fixture();data["series"][key]["points"][-1][0]="2026-12-19"
        with self.assertRaises(ValueError): validate(data,today=date(2026,12,20))
