from calendar import month_name
from decimal import Decimal
import unittest
from liquiditywatch.bulletin import parse

class BulletinTest(unittest.TestCase):
    def test_complete_and_incomplete(self):
        table="Table 4.1.1\nInterbank deposit operations\n"
        for year in (2017,2018):
            table+=f"{year}  12  3  x\n"
            for month in month_name[1:]:
                table+=f"{month}  1 200,5  13,0  2 500,2\n"
        rows=parse(table,2018)
        self.assertEqual(len(rows),24)
        self.assertEqual(rows["2017-01-01"],(Decimal("1200.5"),Decimal("13.0"),Decimal("2500.2")))
        with self.assertRaises(ValueError):
            parse(table.rsplit("December",1)[0],2018)

    def test_2022_single_year_edition(self):
        table="Table 4.1.1\nInterbank deposit operations\n2022  123  3  x\n"
        for month in month_name[1:]:
            table+=f"{month}  1 200,5  13,0  2 500,2\n"
        self.assertEqual(len(parse(table,2022)),12)
        with self.assertRaises(ValueError): parse(table,2023)
