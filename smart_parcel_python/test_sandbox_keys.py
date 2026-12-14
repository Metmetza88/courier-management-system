"""Exercise both Sandbox key names without credentials or requests to SHIPPOP."""
import base64
import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

import check_sandbox
import orders
import shippop


class SandboxKeys(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.transport = self.enterContext(patch("urllib.request.OpenerDirector.open"))

    def check(self, response):
        self.transport.return_value = io.BytesIO(json.dumps(response).encode())
        output = io.StringIO()
        with redirect_stdout(output):
            exit_code = check_sandbox.main(prices_only=True)
        return exit_code, output.getvalue()

    def test_single_request_for_both_key_names(self):
        for preferred, legacy in (("fixture-a", ""), ("", "fixture-b"), ("fixture-a", "fixture-b")):
            self.transport.reset_mock()
            os.environ.update(SHIPPOP_SANDBOX_API_KEY=preferred, SHIPPOP_API_KEY=legacy,
                              SHIPPOP_ENABLE_WRITES="1", SHIPPOP_BASE_URL=shippop.BASE_URL.rstrip("/"))
            code, output = self.check({"status": True, "data": [{"FLE": {
                "courier_code": "FLE", "available": True, "price": "42.60",
            }, "JNTP": {"courier_code": "JNTP", "available": False}}]})
            self.assertEqual(code, 0)
            self.transport.assert_called_once()
            request = self.transport.call_args.args[0]
            self.assertEqual(request.full_url, "https://mkpservice.shippop.dev/pricelist/")
            self.assertEqual(request.get_method(), "POST")
            self.assertEqual(json.loads(request.data), {
                "api_key": preferred or legacy,
                "data": {"0": {**check_sandbox.sample(), "showall": 1}},
            })
            self.assertEqual(os.environ["SHIPPOP_ENABLE_WRITES"], "0")
            self.assertIn("FLE available", output)
            self.assertIn("JNTP unavailable", output)
            self.assertIn("SPX no_validated_rate", output)
            self.assertNotIn("42.60", output)
            self.assertNotIn("fixture-", output)

    def test_invalid_sandbox_url_or_absent_key_never_opens_network(self):
        self.assertEqual(self.check({})[0], 1)
        os.environ["SHIPPOP_SANDBOX_API_KEY"] = "fixture-a"
        for invalid in ("https://example.invalid", shippop.BASE_URL + "booking/", "http://mkpservice.shippop.dev"):
            os.environ["SHIPPOP_BASE_URL"] = invalid
            self.assertFalse(shippop.price_configured())
            self.assertEqual(self.check({})[0], 1)
        self.transport.assert_not_called()

    def test_rejected_key_does_not_retry_or_print_response(self):
        os.environ.update(SHIPPOP_SANDBOX_API_KEY="fixture-a", SHIPPOP_API_KEY="fixture-b")
        code, output = self.check({"status": False, "message": "invalid api key private-detail"})
        self.assertEqual(code, 1)
        self.assertIn("invalid_key", output)
        self.assertNotIn("private-detail", output)
        self.transport.assert_called_once()

    def test_empty_rates_do_not_pass(self):
        os.environ["SHIPPOP_SANDBOX_API_KEY"] = "fixture-a"
        code, output = self.check({"status": True, "data": [[]]})
        self.assertEqual(code, 1)
        self.assertNotIn("OK", output)

    def test_price_access_is_distinct_from_membership_and_write_access(self):
        os.environ.update(SHIPPOP_SANDBOX_API_KEY="fixture-a", SHIPPOP_ENABLE_READONLY="1")
        dashboard = orders.dashboard(Mock(), 1)
        self.assertTrue(dashboard["reads"])
        self.assertFalse(dashboard["writes"])
        self.assertFalse(shippop.status()["secrets_configured"])
        os.environ["SHIPPOP_EMAIL"] = "fixture@example.invalid"
        self.assertTrue(shippop.status()["secrets_configured"])
        self.assertFalse(shippop.status()["ready"])
        self.assertNotIn("fixture", str(shippop.status()))
        self.transport.assert_not_called()

    def test_block_echo_of_sandbox_key_in_label(self):
        os.environ.update(SHIPPOP_SANDBOX_API_KEY="fixture-a", SHIPPOP_ENABLE_READONLY="1")
        response = {"status": True, "pdf": base64.b64encode(b"%PDF-1.4\nfixture-a\n%%EOF").decode()}
        self.transport.return_value = io.BytesIO(json.dumps(response).encode())
        with self.assertRaisesRegex(shippop.SandboxError, "invalid_response"):
            shippop.label({"purchase_id": "fixture", "tracking_code": "fixture"})
