"""Isolated Sandbox fixtures. Never send credentials, create remote bookings or use live data."""

import json
import os
import unittest
from decimal import Decimal
from unittest.mock import patch

import orders
import shippop
from check_sandbox import sample

ENV = dict(
    SHIPPOP_API_KEY="unit-test-only",
    SHIPPOP_EMAIL="test@example.invalid",
    SHIPPOP_ENABLE_READONLY="1",
    SHIPPOP_ENABLE_WRITES="1",
)
ROW = dict(courier_code="EMST", tracking_code="SPFIXTURE")
ORDER = dict(ROW, purchase_id="500")
RATE = dict(available=True, courier_code="EMST", cost_thb="20")


class Validation(unittest.TestCase):
    def test_private_data_ignored(self):
        s = sample()
        s["from"].update(name="private", tel="private")
        s.update(api_key="private", force_confirm=1, cod_amount=99)
        body = orders.shipment(s)
        self.assertNotIn("private", json.dumps(body))
        self.assertNotIn("force_confirm", body)
        self.assertEqual(body["cod_amount"], 0)

    def test_reject_bad_data(self):
        for n in (-1, 0, True, 100001, "1000"):
            box = sample()
            box["parcel"]["weight"] = n
            with self.assertRaises(shippop.SandboxError):
                orders.shipment(box)
        for amount in ("10.005", "NaN", "1e2", "-0.01", True, "10000000"):
            with self.assertRaises(shippop.SandboxError):
                orders.money(amount)

    @patch.dict(os.environ, ENV)
    @patch("shippop._send")
    def test_explicit_rejection(self, send):
        send.return_value = dict(status=True, result=[dict(ROW, status=False)])
        with self.assertRaisesRegex(shippop.SandboxError, "courier_rejected"):
            shippop.confirm(ORDER)
        self.assertEqual(send.call_args.args[0].full_url, shippop.BASE_URL + "confirm/")

    @patch.dict(os.environ, ENV)
    @patch("shippop._send")
    def test_reconcile_matches_both_ids(self, send):
        for item in [
            dict(ROW, tracking_code="DIFFERENT"),
            dict(ROW, courier_code="FLE"),
        ]:
            send.return_value = dict(
                status=True, purchase_id=500, purchase_status="paid", data=[item]
            )
            with self.assertRaises(shippop.SandboxError):
                shippop.purchase(ORDER)

    @patch.dict(os.environ, ENV)
    @patch("shippop._send")
    def test_no_auto_confirmation(self, send):
        os.environ["SHIPPOP_ENABLE_WRITES"] = "0"
        with self.assertRaisesRegex(shippop.SandboxError, "writes_disabled"):
            shippop.confirm(ORDER)
        send.assert_not_called()


@unittest.skipUnless(
    os.getenv("PARCEL_DB_NAME") == "parcel_integration_test",
    "requires isolated MariaDB test schema",
)
class Database(unittest.TestCase):
    def setUp(self):
        from backend import connect

        self.conn = connect()
        self.addCleanup(self.conn.close)
        self.db = self.conn.cursor()
        self.db.execute("DELETE FROM shippop_orders")
        self.db.execute("DELETE FROM shippop_quotes")
        self.db.execute(
            "SELECT emp_id,email,branch_id FROM employee WHERE is_deleted=0 AND branch_id>0 ORDER BY emp_id"
        )
        self.staff, self.other = self.db.fetchall()[:2]
        self.branch = self.staff["branch_id"]
        env = patch.dict(os.environ, ENV)
        env.start()
        self.addCleanup(env.stop)
        self.api = patch(
            "orders.shippop._send", side_effect=AssertionError("no live calls")
        )
        self.api.start()
        self.addCleanup(self.api.stop)
        self.mocks = {}
        for method, value in dict(
            member=True,
            services=[RATE],
            quote=[RATE],
            book=dict(
                purchase_id="500",
                tracking_code="SPFIXTURE",
                cost_thb="21.50",
                prepaid=False,
            ),
            confirm=dict(courier_tracking_code="TEST"),
            track=dict(order_status="shipping", courier_tracking_code="TEST"),
            purchase=dict(purchase_status="paid", courier_tracking_code=None),
        ).items():
            mock = patch("shippop." + method, return_value=value)
            self.mocks[method] = mock.start()
            self.addCleanup(mock.stop)
        self.ref = self.run_action("quote", shipment=sample())["ref"]
        self.input = dict(
            shipment=sample(),
            ref=self.ref,
            courier_code="EMST",
            sale="35.50",
            service_fee="5",
            discount="1",
        )

    def run_action(self, action, staff=None, **kwargs):
        staff = staff or self.staff
        return orders.dispatch(
            self.db,
            staff["emp_id"],
            staff["email"],
            dict(branch_id=self.branch, action=action, **kwargs),
        )

    def test_active_staff_can_check_membership_without_write_access(self):
        with patch.dict(os.environ, {"SHIPPOP_ENABLE_WRITES": "0"}):
            self.assertEqual(self.run_action("member"), {"verified": True})
        self.mocks["member"].assert_called_once()
        self.mocks["book"].assert_not_called()

    def test_branch_boundary(self):
        self.run_action("book", **self.input)
        self.assertEqual(len(self.run_action("dashboard")["branches"]), 1)
        self.assertFalse(self.run_action("dashboard", self.other)["orders"])
        for action in ("member", "label", "track", "confirm", "quote"):
            with self.assertRaisesRegex(shippop.SandboxError, "forbidden"):
                self.run_action(action, self.other, ref=self.ref)
        self.mocks["track"].assert_not_called()

    def test_rate_ownership(self):
        modified = sample()
        modified["parcel"]["weight"] = 2000
        for change in [
            dict(shipment=modified),
            dict(courier_code="JNTP"),
            dict(discount="41"),
        ]:
            with self.assertRaises(shippop.SandboxError):
                self.run_action("book", **(self.input | change))
        self.mocks["quote"].return_value = [dict(RATE, cost_thb="30")]
        with self.assertRaisesRegex(shippop.SandboxError, "price_changed"):
            self.run_action("book", **self.input)
        self.mocks["book"].assert_not_called()

    def test_revenue_and_replays(self):
        self.run_action("book", **self.input)
        self.assertEqual(self.run_action("dashboard")["branches"][0]["shipments"], 0)
        with self.assertRaisesRegex(shippop.SandboxError, "duplicate"):
            self.run_action("book", **self.input)
        self.mocks["book"].assert_called_once()
        with self.assertRaisesRegex(shippop.SandboxError, "invalid_state"):
            self.run_action("confirm", ref=self.ref, accepted_cost="20.00")
        self.run_action("confirm", ref=self.ref, accepted_cost="21.50")
        with self.assertRaises(shippop.SandboxError):
            self.run_action("confirm", ref=self.ref, accepted_cost="21.50")
        self.mocks["confirm"].assert_called_once()
        self.run_action("track", ref=self.ref)
        report = self.run_action("dashboard")
        self.assertEqual(report["orders"][0]["order_status"], "shipping")
        self.assertEqual(report["branches"][0]["profit"], Decimal("18"))
        self.assertEqual(report["branches"][0]["revenue"], Decimal("39.50"))

    def test_paid_despite_timeout(self):
        self.run_action("book", **self.input)
        self.mocks["confirm"].side_effect = shippop.SandboxError("transport")
        self.assertEqual(
            self.run_action("confirm", ref=self.ref, accepted_cost="21.50")["phase"],
            "confirmed",
        )
        self.mocks["confirm"].assert_called_once()
        self.mocks["purchase"].assert_called_once()
        self.assertIsNone(
            self.run_action("dashboard")["orders"][0]["courier_tracking_code"]
        )

    def test_unknown_then_unpaid(self):
        self.run_action("book", **self.input)
        self.mocks["confirm"].side_effect = shippop.SandboxError("transport")
        self.mocks["purchase"].side_effect = shippop.SandboxError("transport")
        with self.assertRaisesRegex(shippop.SandboxError, "confirm_unknown"):
            self.run_action("confirm", ref=self.ref, accepted_cost="21.50")
        with self.assertRaisesRegex(shippop.SandboxError, "invalid_state"):
            self.run_action("confirm", ref=self.ref, accepted_cost="21.50")
        self.mocks["purchase"].side_effect = None
        self.mocks["purchase"].return_value = dict(
            purchase_status="unpaid", courier_tracking_code=None
        )
        self.assertEqual(self.run_action("reconcile", ref=self.ref)["phase"], "booked")
        self.mocks["confirm"].assert_called_once()

    def test_booking_timeout(self):
        self.mocks["book"].side_effect = shippop.SandboxError("transport")
        with self.assertRaisesRegex(shippop.SandboxError, "transport"):
            self.run_action("book", **self.input)
        self.assertEqual(
            self.run_action("dashboard")["orders"][0]["phase"], "booking_unknown"
        )
        self.assertEqual(self.run_action("dashboard")["branches"][0]["shipments"], 0)
