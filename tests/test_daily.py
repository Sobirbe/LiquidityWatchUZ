import tempfile
import unittest
from pathlib import Path
from liquiditywatch.daily import parse, import_export, audit_display, MARKET_HEADERS

def fixture(rows):
    return ("<table><tr>"+"".join(f"<td>{v}</td>" for v in MARKET_HEADERS)+"</tr>"+ "".join("<tr>"+"".join(f"<td>{v}</td>" for v in row)+"</tr>" for row in rows)+"</table>").encode()

class DailyTests(unittest.TestCase):
    def test_quarantines_and_blanks(self):
        rows,issues=parse("interbank_repo",fixture([("03.01.2024","1","","",""),("03.01.2024","2","","",""),("04.01.2024","0","","",""),("16.01.1900","5","","","")]))
        self.assertEqual(list(rows),["2024-01-04"])
        self.assertEqual(rows["2024-01-04"][0],0)
        self.assertIsNone(rows["2024-01-04"][1])
        self.assertEqual(sum(i[0]=="quarantine" for i in issues),2)
    def test_audit(self):
        with tempfile.TemporaryDirectory() as root:
            data=fixture([("04.01.2024","1","","","")])
            import_export(root,"interbank_repo",data)
            self.assertEqual(audit_display(root,"interbank_repo",data,data,1),1)
            with self.assertRaises(ValueError):
                audit_display(root,"interbank_repo",fixture([("04.01.2024","2","","","")]),data,1)
    def test_wrong_table(self):
        with self.assertRaises(ValueError):
            parse("uzonia",fixture([("04.01.2024","1","","","")]))
