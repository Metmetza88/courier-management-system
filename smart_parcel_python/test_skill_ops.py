import unittest
from skill_ops import tracking, pricing, address, analytics
class Skills(unittest.TestCase):
    def test_tracking(self):
        self.assertEqual(tracking("ABC123", lambda n: {"status":"delivered"}, True)["status"], "delivered")
        with self.assertRaises(PermissionError):
            tracking("ABC123", lambda n: {}, False)
    def test_price(self):
        self.assertEqual(pricing({}, lambda p: [{"cost_thb":"20"},{"cost_thb":"9"}])[0]["cost_thb"], "9")
    def test_address(self):
        self.assertEqual(address("ชื่อ: สมชาย\n๐๘๑๒๓๔๕๖๗๘\n31150")["postal_code"], "31150")
        self.assertTrue(address("")["requires_review"])
    def test_analytics(self):
        r=analytics([{"id":1,"status":"returned","cod_due":"100","revenue":"30","cost":"20"}], True)
        self.assertEqual(r["known_profit"], "10")
        self.assertEqual(r["known_cod_due"], "100")
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            analytics([{"id":1},{"id":1}], True)
