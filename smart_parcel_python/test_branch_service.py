"""Offline protocol tests. No network access, no partner credentials."""
import base64
import io
import json
import os
import unittest
from unittest.mock import patch

import branch_service as service
import shippop
from check_sandbox import sample


def form():
    example = sample()
    return {"from": example["from"], "to": example["to"], "weight": 1000,
            "height": 10, "length": 20, "width": 15, "cod_amount": 0}


class Counter(unittest.TestCase):
    def setUp(self):
        flags = {"SHIPPOP_API_KEY": "fixture-value", "SHIPPOP_EMAIL": "unit@example.invalid",
                 "SHIPPOP_ENABLE_READONLY": "1", "SHIPPOP_ENABLE_WRITES": "1"}
        self.enterContext(patch.dict(os.environ, flags, clear=True))
        self.send = self.enterContext(patch("shippop._send"))
        self.member = {"status": True, "data": {"information": {"email": flags["SHIPPOP_EMAIL"]}}}
        self.price = {"status": True, "data": [{"FLE": {"available": True, "price": "40.50",
                                                         "courier_code": "FLE"}}]}
        self.order = {"purchase_id": "123", "tracking_code": "TEST_ONLY", "courier_code": "FLE",
                      "courier_tracking_code": "TEST_COURIER"}
        self.booking = {"action": "book", "parcel": form(), "id": "a"*32, "cost": 4050, "courier_code": "FLE"}

    def test_disabled_without_secrets_or_write_flag(self):
        for name in ("SHIPPOP_EMAIL", "SHIPPOP_API_KEY", "SHIPPOP_ENABLE_WRITES"):
            with patch.dict(os.environ, {name: ""}), self.assertRaises(shippop.SandboxError):
                service.dispatch(self.booking)
        self.send.assert_not_called()

    def test_minimal_quote_and_cod_unverified(self):
        self.send.side_effect = [self.member, self.price, self.member, self.price]
        data = form()
        data["from"]["name"] = "DO_NOT_FORWARD"
        result = service.dispatch({"action":"quote","parcel":data})
        self.assertEqual(result["rates"][0]["cost"], 4050)
        self.assertNotIn(b"DO_NOT_FORWARD", self.send.call_args.args[0].data)
        data["cod_amount"] = 100
        self.assertEqual(service.dispatch({"action":"quote","parcel":data})["rates"], [])

    def test_changed_price_stops_booking(self):
        self.send.side_effect = [self.member, self.price]
        with self.assertRaisesRegex(shippop.SandboxError, "price_changed"):
            service.dispatch(dict(self.booking, cost=4000))
        self.assertEqual(self.send.call_count, 2)

    def test_member_mismatch_stops_before_booking(self):
        self.send.return_value = {"status": True, "data":{"information":{"email":"other@example.invalid"}}}
        with self.assertRaises(shippop.SandboxError):
            service.dispatch(self.booking)
        self.assertEqual(self.send.call_count, 1)

    def test_book_confirm_and_tracking(self):
        row = dict(self.order, status=True)
        self.send.side_effect = [self.member, self.price,
            {"status":True, "purchase_id":123, "total_price":"40.50", "data":{"0":row}},
            self.member, {"status":True, "result":[row]}, dict(row, order_status="shipping")]
        self.assertEqual(service.dispatch(self.booking)["cost"], 4050)
        payload = json.loads(self.send.call_args.args[0].data)
        self.assertEqual(payload["force_confirm"], 0)
        self.assertEqual(service.dispatch({"action":"confirm","order":self.order}),
                         {"courier_tracking_code":"TEST_COURIER"})
        self.assertEqual(service.dispatch({"action":"track","order":self.order}), {"order_status":"shipping"})
        for call in self.send.call_args_list:
            self.assertTrue(call.args[0].full_url.startswith("https://mkpservice.shippop.dev/"))

    def test_mismatch_and_ambiguous_response(self):
        row = dict(self.order, status=True, courier_tracking_code="ANOTHER")
        self.send.side_effect = [dict(row,order_status="shipping"), self.member,
                                 {"status": True, "result":[row,row]}]
        for action in ("track", "confirm"):
            with self.assertRaises(shippop.SandboxError):
                service.dispatch({"action":action,"order":self.order})

    def test_pdf_geometry_and_warning(self):
        from pypdf import PdfReader, PdfWriter
        writer = PdfWriter()
        from pypdf.generic import DecodedStreamObject
        page = writer.add_blank_page(width=460, height=300)
        # Exercise an actual, rotated drawing stream. Blank pages hid a pypdf 7 error.
        stream_data = DecodedStreamObject()
        stream_data.set_data(b"q 0 0 0 rg 20 30 80 100 re f Q")
        page.replace_contents(stream_data)
        page.rotate(90)
        stream = io.BytesIO()
        writer.write(stream)
        self.send.return_value = {"status":True, "pdf":base64.b64encode(stream.getvalue()).decode()}
        result = service.dispatch({"action":"label","order":self.order})
        self.assertEqual(json.loads(self.send.call_args.args[0].data)["size"], "sticker4x6")
        paper = PdfReader(io.BytesIO(base64.b64decode(result["pdf"]))).pages[0]
        self.assertEqual((paper.mediabox.width, paper.mediabox.height), (288,432))
        self.assertIn("SANDBOX", paper.extract_text())
        self.assertIn(b"80 100 re", paper.get_contents().get_data())

    def test_malformed_pdf(self):
        self.send.return_value = {"status":True, "pdf":"not a PDF"}
        with self.assertRaises(shippop.SandboxError):
            service.dispatch({"action":"label","order":self.order})
