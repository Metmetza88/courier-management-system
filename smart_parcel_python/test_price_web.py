import io
import json
import os
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest.mock import patch

import price_web
import shippop


class PriceWebTests(unittest.TestCase):
    def setUp(self):
        self.env = {
            "SHIPPOP_SANDBOX_API_KEY": "private-fixture-key",
            "SHIPPOP_BASE_URL": shippop.BASE_URL,
            "SHIPPOP_EMAIL": "private@example.invalid",
            "SHIPPOP_MARKET_ID": "private-market",
            "SHIPPOP_ENABLE_READONLY": "1",
        }
        self.enterContext(patch.dict(os.environ, self.env, clear=True))
        self.opener = self.enterContext(patch("urllib.request.OpenerDirector.open"))
        self.payload = price_web.SAMPLES[0].copy()

    def start(self):
        server = self.enterContext(
            ThreadingHTTPServer(("127.0.0.1", 0), price_web.PriceHandler)
        )
        server.page = price_web.render(True)
        thread = Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        self.host = f"127.0.0.1:{server.server_port}"

    def request(self, path="/api/pricelist", origin=None, method="POST"):
        connection = HTTPConnection(self.host, timeout=3)
        self.addCleanup(connection.close)
        connection.request(
            method,
            path,
            json.dumps(self.payload) if method == "POST" else None,
            {
                "Content-Type": "application/json",
                "Origin": origin or "http://" + self.host,
            },
        )
        response = connection.getresponse()
        data = response.read().decode()
        for name in shippop.PRICE_SETTINGS:
            self.assertNotIn(self.env[name], data)
        return response.status, data

    def test_route_lookup_and_limits(self):
        self.assertEqual(price_web.parcel_for(self.payload), price_web.sample())
        for field, value in (
            ("origin", "00000"),
            ("end", -1),
            ("width", 0),
            ("height", 201),
            ("grams", True),
            ("grams", 50001),
            ("length", 2.5),
            ("start", 999999),
            ("courier_code", "other"),
            ("url", "https://example.invalid"),
        ):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                price_web.parcel_for({**self.payload, field: value})

    def test_only_prices_reach_browser(self):
        self.start()
        status, html = self.request("/", method="GET")
        self.assertEqual(status, 200)
        self.assertIn("เปรียบเทียบค่าจัดส่ง", html)
        self.payload = price_web.SAMPLES[1]
        self.opener.return_value = io.BytesIO(
            json.dumps(
                {
                    "status": True,
                    "message": "not for web",
                    "data": [
                        [],
                        {
                            "FLE": {
                                "courier_code": "FLE",
                                "price": "29.50",
                                "available": True,
                                "courier_name": "untrusted name",
                            }
                        },
                        {"EMST": {"courier_code": "EMST", "available": False}},
                    ],
                }
            ).encode()
        )
        status, result = self.request()
        self.assertEqual(status, 200)
        self.assertEqual(
            json.loads(result), {"JNTP": None, "FLE": "29.50", "EMST": None}
        )
        self.opener.assert_called_once()
        request = self.opener.call_args.args[0]
        self.assertEqual(request.full_url, shippop.BASE_URL + "pricelist/")
        rows = json.loads(request.data)["data"]
        self.assertEqual(
            [r["courier_code"] for r in rows.values()], ["JNTP", "FLE", "EMST"]
        )
        self.assertEqual(rows["0"]["to"]["province"], "เชียงใหม่")
        self.assertEqual(rows["1"]["parcel"]["weight"], 500)

    def test_endpoint_rejects_other_requests(self):
        self.start()
        for path in (
            "/booking/",
            "/confirm/",
            "/member/",
            "/api/pricelist?url=other",
            "/local-samples.json",
        ):
            self.assertEqual(self.request(path)[0], 404)
        self.assertEqual(self.request(origin="http://example.invalid")[0], 403)
        self.payload["width"] = -1
        self.assertEqual(self.request()[0], 400)
        self.payload["width"] = 12
        del os.environ["SHIPPOP_MARKET_ID"]
        self.assertEqual(self.request()[0], 503)
        self.opener.assert_not_called()

    def test_no_upstream_error_text(self):
        self.start()
        self.opener.side_effect = RuntimeError(str(self.env))
        self.assertEqual(self.request(), (502, "{}"))

    def test_batch_prices_stay_with_their_parcel(self):
        self.opener.return_value = io.BytesIO(
            json.dumps(
                {
                    "status": True,
                    "data": [
                        {
                            code: {
                                "available": True,
                                "courier_code": code,
                                "price": i + 1,
                            }
                        }
                        for i, code in enumerate(list(shippop.PRICE_CHECK) * 4)
                    ],
                }
            ).encode()
        )
        results = shippop.sandbox_prices(
            [price_web.parcel_for(row) for row in price_web.SAMPLES]
        )
        self.assertEqual([r["EMST"] for r in results], ["3", "6", "9", "12"])
        self.opener.assert_called_once()
