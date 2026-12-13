import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import check_sandbox
import shippop


class PricelistTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "SHIPPOP_SANDBOX_API_KEY": "test-sandbox-key",
            "SHIPPOP_BASE_URL": shippop.BASE_URL.rstrip("/"),
            "SHIPPOP_MARKET_ID": "test-market",
            "SHIPPOP_EMAIL": "test@example.invalid",
        }
        self.enterContext(patch.dict(os.environ, self.config, clear=True))
        self.open = self.enterContext(patch("urllib.request.OpenerDirector.open"))
        self.rows = [
            {code: {"courier_code": code, "available": True, "price": "26.00"}}
            for code in ("JNTP", "FLE", "EMST")
        ]

    def run_check(self, result):
        self.open.return_value = io.BytesIO(json.dumps(result).encode())
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            status = check_sandbox.main()
        for value in self.config.values():
            self.assertNotIn(value, output.getvalue())
        return status, output.getvalue()

    def test_only_one_scoped_request(self):
        os.environ["SHIPPOP_API_KEY"] = "legacy-test-key"
        os.environ["SHIPPOP_ENABLE_WRITES"] = "1"
        self.rows[1]["OTHER"] = {"available": True, "courier_code": "OTHER"}
        status, output = self.run_check({"status": True, "data": self.rows})
        self.assertEqual(status, 0)
        self.assertEqual(
            output.splitlines(),
            [
                "J&T JNTP available",
                "Flash FLE available",
                "Thailand Post EMS EMST available",
            ],
        )
        self.open.assert_called_once()
        request = self.open.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.full_url, shippop.BASE_URL + "pricelist/")
        body = json.loads(request.data)
        self.assertEqual(set(body), {"api_key", "data"})
        self.assertEqual(body["api_key"], self.config["SHIPPOP_SANDBOX_API_KEY"])
        self.assertEqual(
            body["data"],
            {
                str(i): {**check_sandbox.sample(), "courier_code": code, "showall": 0}
                for i, code in enumerate(("JNTP", "FLE", "EMST"))
            },
        )
        self.assertEqual(os.environ["SHIPPOP_ENABLE_WRITES"], "0")

    def test_missing_settings_fail_before_network_even_with_legacy_key(self):
        for name in self.config:
            with self.subTest(name=name), patch.dict(
                os.environ, {name: " ", "SHIPPOP_API_KEY": "old"}
            ):
                self.assertEqual(self.run_check({})[0], 1)
        self.open.assert_not_called()

    def test_only_allow_sandbox_origin(self):
        for url in (
            "https://example.invalid",
            shippop.BASE_URL + "booking/",
            "http://mkpservice.shippop.dev",
        ):
            with self.subTest(url=url), patch.dict(os.environ, SHIPPOP_BASE_URL=url):
                self.assertEqual(
                    self.run_check({}), (1, "pricelist FAIL invalid_sandbox_url\n")
                )
        self.open.assert_not_called()
        os.environ["SHIPPOP_BASE_URL"] = shippop.BASE_URL
        self.assertTrue(shippop.status()["secrets_configured"])
        for value in self.config.values():
            self.assertNotIn(value, str(shippop.status()))
        self.assertEqual(self.run_check({"status": True, "data": self.rows})[0], 0)

    def test_no_substitution_when_target_unavailable(self):
        data = {"0": [], "1": self.rows[1], "2": self.rows[0]}
        status, output = self.run_check({"status": True, "data": data})
        self.assertEqual(status, 1)
        self.assertIn("JNTP unavailable", output)
        self.assertIn("FLE available", output)
        self.assertIn("EMST unavailable", output)

    def test_bad_price_or_missing_row_fails(self):
        self.rows[0]["JNTP"]["price"] = "invalid"
        for data in (self.rows, self.rows[:1], None):
            self.assertEqual(self.run_check({"status": True, "data": data})[0], 1)

    def test_provider_and_exception_text_stay_private(self):
        message = " ".join(self.config.values())
        self.assertEqual(self.run_check({"status": False, "message": message})[0], 1)
        self.open.side_effect = RuntimeError(message)
        self.assertEqual(self.run_check({})[0], 1)
