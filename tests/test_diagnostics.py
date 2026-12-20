from decimal import Decimal
import unittest
from liquiditywatch.diagnostics import surplus_diagnostics

class DiagnosticsTest(unittest.TestCase):
    def test_proxy_not_certified(self):
        r=surplus_diagnostics({"2026-04-01":(Decimal(5000),Decimal(1000),Decimal(2000),None),
                               "2026-04-02":(Decimal(8000),Decimal(2000),Decimal(4000),Decimal(1000))})
        self.assertEqual(r[0]["conditional_proxy_trillion_uzs"],"4")
        self.assertEqual(r[0]["blank_provision_days"],1)
        self.assertFalse(r[0]["validated"])
