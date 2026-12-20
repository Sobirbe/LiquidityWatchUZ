import unittest
from liquiditywatch.historical_pages import sample_pages

class HistoricalPagesTest(unittest.TestCase):
    def test_strata(self):
        pages=sample_pages(730,20)
        self.assertEqual(pages,sample_pages(730,20))
        self.assertTrue(2<=pages[0]<=12)
        self.assertTrue(13<=pages[1]<=24)
        self.assertTrue(25<=pages[2]<=35)
        with self.assertRaises(ValueError): sample_pages(20,10)
