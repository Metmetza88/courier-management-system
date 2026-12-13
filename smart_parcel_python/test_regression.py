import unittest
from unittest.mock import Mock, patch
from skill_ops import tracking, pricing, address, analytics, ocr, money

class RegressionTests(unittest.TestCase):
    def test_tracking_denied_before_lookup(self):
        lookup=Mock()
        with self.assertRaises(PermissionError):
            tracking("ABC123",lookup)
        lookup.assert_not_called()
    def test_invalid_tracking(self):
        lookup=Mock()
        with self.assertRaises(ValueError):
            tracking("../bad",lookup,True)
        lookup.assert_not_called()
    def test_missing_status(self):
        with self.assertRaises(ValueError):
            tracking("ABC123",lambda n:{},True)
    def test_no_rates(self):
        self.assertEqual(pricing({},lambda p:[]),[])
    def test_decimal_sort(self):
        self.assertEqual(pricing({},lambda p:[{"cost_thb":"10.01"},{"cost_thb":"9.99"}])[0]["cost_thb"],"9.99")
    def test_thai_digits(self):
        result=address("ผู้รับ: ทดสอบ\n๐๘๑๒๓๔๕๖๗๘\n๓๑๑๕๐")
        self.assertEqual(result["phone"],"0812345678")
        self.assertEqual(result["postal_code"],"31150")
        self.assertTrue(result["requires_review"])
    def test_ambiguous_address(self):
        self.assertIsNone(address("31150 10100")["postal_code"])
    @patch("skill_ops.subprocess.run")
    def test_ocr_adapter(self,run):
        run.return_value.stdout="ผู้รับ: ทดสอบ\n31150".encode()
        self.assertEqual(ocr("fixture.png")["postal_code"],"31150")
        self.assertEqual(run.call_args.kwargs["timeout"],30)
    def test_analytics_denied(self):
        with self.assertRaises(PermissionError):
            analytics([])
    def test_incomplete_and_alert(self):
        result=analytics([{"id":1,"status":"overdue","cod_due":"100"}],True)
        self.assertEqual(result["incomplete_orders"],1)
        self.assertEqual(result["alerts"],[{"id":1,"type":"overdue"}])
    def test_negative_profit(self):
        self.assertEqual(analytics([{"id":1,"cod_due":0,"revenue":"10","cost":"20"}],True)["known_profit"],"-10")
    def test_invalid_money(self):
        for value in ("NaN","Infinity","-1"):
            with self.assertRaises(ValueError):
                money(value)
