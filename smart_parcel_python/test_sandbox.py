import unittest, io, json
from unittest.mock import patch, Mock
import shippop

class SandboxTests(unittest.TestCase):
    def test_disabled(self):
        with patch.dict("os.environ",{},clear=True):
            with self.assertRaises(RuntimeError):
                shippop.quote({})
    def test_status_redacted(self):
        with patch.dict("os.environ",{"SHIPPOP_API_KEY":"synthetic-secret","SHIPPOP_EMAIL":"test@example.invalid"},clear=True):
            self.assertNotIn("synthetic-secret",str(shippop.status()))
            self.assertFalse(shippop.status()["ready"])
    def test_quote_fixture(self):
        opener=Mock()
        opener.open.return_value=io.BytesIO(json.dumps({"status":True,"data":[{"FLE":{"available":True,"courier_code":"FLE","price":"20.50"},"X":{"available":False}}]}).encode())
        with patch.dict("os.environ",{"SHIPPOP_API_KEY":"synthetic-secret","SHIPPOP_ENABLE_READONLY":"1"},clear=True):
            self.assertEqual(shippop.quote({},opener=opener)[0]["cost_thb"],"20.50")
        self.assertEqual(opener.open.call_args.args[0].full_url,"https://mkpservice.shippop.dev/pricelist/")
    def test_redirect_denied(self):
        self.assertIsNone(shippop.NoRedirect().redirect_request(None,None,302,None,None,"https://example.invalid"))
