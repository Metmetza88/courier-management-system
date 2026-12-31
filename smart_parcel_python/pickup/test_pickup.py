import base64
import datetime as dt
import hmac
import http.server
import json
import os
import secrets
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import Mock, patch

from core import (
    Carrier,
    connect,
    crc,
    fee,
    haversine,
    init,
    now,
    promptpay,
    quote,
    slots,
    validate,
)
from messaging import flush, identity, signed
from pickup_orders import booking, change, orders
from richmenu import menu
from server import Handler

shop = (15.3, 103.29)


def fixture(db):
    cfg = db.execute("select * from settings").fetchone()
    return {
        "sender": "ทดสอบ",
        "phone": "0800000000",
        "address": "ตัวอย่าง",
        "receiver": "ทดสอบ",
        "mobile": "0800000001",
        "destination": "ที่อยู่สมมติ",
        "province": "บุรีรัมย์",
        "district": "สตึก",
        "sub": "สตึก",
        "zip": "31150",
        "kind": "เสื้อผ้า",
        "delivery": "home",
        "weight": "1",
        "width": 10,
        "height": 10,
        "length": 10,
        "count": 1,
        "value": 50,
        "cod": 0,
        "lat": shop[0],
        "lng": shop[1],
        "key": secrets.token_hex(12),
        "when": slots(cfg, now())[0],
        "method": "cash",
        "carrier": "J&T",
        "total": 3500,
        "consent": True,
    }


class TestPickup(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = root.name + "/test.sqlite"
        self.db = connect(self.path)
        self.addCleanup(self.db.close)
        init(self.db, "mock")
        init(self.db, "mock")
        self.db.execute("insert into customers(uid,display) values('a','demo')")
        self.db.commit()
        self.d = fixture(self.db)

    def book(self):
        with self.db:
            return booking(self.db, "a", self.d, "mock", shop)["ref"]

    def change(self, uid, action, **kw):
        with self.db:
            return change(self.db, uid, self.ref, dict(action=action, **kw), "mock")

    def test_geo(self):
        self.assertAlmostEqual(haversine(0, 0, 0, 1), 111.1949, 3)
        cfg = self.db.execute("select * from settings").fetchone()
        self.assertEqual(fee(3, 1, cfg), 0)
        self.assertEqual(fee(3.0001, 1, cfg), 4000)
        self.assertEqual(fee(2, 1, dict(cfg) | {"minimum": 2}), 2000)
        self.assertEqual(fee(3, 1, dict(cfg) | {"radius": 2}), 3000)

    def test_crc(self):
        self.assertEqual(crc("123456789"), "29B1")
        self.assertEqual(
            promptpay("0812345678", 12345),
            "00020101021229370016A0000006770101110113006681234567853037645406123.455802TH6304B5E2",
        )
        self.assertIn("0213", promptpay("1234567890123", 500))
        with self.assertRaises(ValueError):
            promptpay("12", 0)

    def test_adapter(self):
        api = Mock()
        a = Carrier("sandbox", api)
        p = validate(self.d)
        rate = {"carrier": "J&T", "eta": "1–3"}
        self.assertEqual(
            a.get_rate(p, rate, [{"cost_thb": "41.25", "courier_code": "JNT"}])[0], 4125
        )
        a.create_shipment(p, "JNT", "EXTEST")
        self.assertNotIn(p["address"], str(api.book.call_args))
        api.track.return_value = {"order_status": "DELIVERED"}
        self.assertEqual(a.track({}), "DELIVERED")
        self.assertTrue(a.cancel({}))
        with self.assertRaises(ValueError):
            a.cancel({"tracking_code": "abc"})

    def test_calendar(self):
        cfg = dict(self.db.execute("select * from settings").fetchone())
        cfg["holidays"] = "2026-01-02"
        self.assertTrue(
            slots(cfg, dt.datetime(2026, 1, 1, 18))[0].startswith("2026-01-03")
        )

    def test_partner(self):
        self.db.execute("insert into partner_stores values('B',15.4,103.29,10,'')")
        p = validate(self.d | {"lat": 15.4, "coupon": "TEST"})
        row = quote(self.db, p, "a", "mock", shop)["J&T"]
        self.assertEqual(
            (row["store"], row["total"], row["commission"]), ("B", 3000, 350)
        )

    def test_reject(self):
        for bad in [
            {"total": 1},
            {"consent": False},
            {"kind": "อาวุธ"},
            {"zip": "10000"},
            {"phone": "1"},
            {"weight": "NaN"},
            {"count": -1},
            {"lat": 999},
        ]:
            with self.db, self.assertRaises(ValueError):
                booking(self.db, "a", self.d | bad, "mock", shop)

    def test_duplicate_and_capacity(self):
        self.db.execute("update settings set capacity=1")
        self.db.commit()
        self.ref = self.book()
        self.assertEqual(self.book(), self.ref)
        self.d["key"] = secrets.token_hex(12)
        with self.assertRaises(ValueError):
            self.book()
        self.assertEqual(orders(self.db, "b"), [])
        with self.assertRaises(ValueError):
            self.change("b", "cancel")
        self.change("a", "cancel")
        self.assertNotEqual(self.book(), self.ref)

    def test_concurrent_submit(self):
        import concurrent.futures
        import contextlib

        gate = threading.Barrier(2)

        def send(_):
            with contextlib.closing(connect(self.path)) as db, db:
                gate.wait(timeout=4)
                return booking(db, "a", self.d, "mock", shop)

        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            a, b = pool.map(send, range(2))
        self.assertEqual(a, b)
        self.assertEqual(len(orders(self.db, "a")), 1)
        self.assertEqual(
            self.db.execute("select count(*) from status_logs").fetchone()[0], 1
        )

    def test_edit_rollback(self):
        self.ref = self.book()
        self.d.update(key=secrets.token_hex(12), edit=self.ref, total=9999)
        with self.assertRaises(ValueError):
            self.book()
        self.assertEqual(orders(self.db, "a")[0]["status"], "new")
        self.d["total"] = 3500
        self.assertNotEqual(self.ref, self.book())
        self.assertEqual(
            self.db.execute(
                "select status from pickup_orders where ref=?", (self.ref,)
            ).fetchone()[0],
            "cancelled",
        )

    def test_dropoff(self):
        p = validate(self.d | {"lat": 15.4})
        q = quote(self.db, p, "a", "mock", shop)["Flash"]
        self.assertTrue(q["outside"])
        self.assertGreater(q["pickup"], 0)
        r = quote(self.db, p | {"delivery": "shop"}, "a", "mock", shop)["Flash"]
        self.assertEqual(r["total"], r["shipping"])
        self.assertFalse(r["free"])

    def test_lifecycle(self):
        self.ref = self.book()
        with self.assertRaises(ValueError):
            self.change("a", "paid")
        self.change(None, "paid")
        for step in ("new", "accepted", "going", "collected"):
            self.change(None, "advance", expected=step)
        self.assertEqual(orders(self.db, "a")[0]["status"], "sent")
        self.assertEqual(
            self.db.execute("select count(*) from status_logs").fetchone()[0], 6
        )
        self.assertEqual(
            json.loads(
                self.db.execute("select body from outbox order by id").fetchone()[0]
            )["type"],
            "flex",
        )
        with (
            patch.dict(os.environ, LINE_CHANNEL_ACCESS_TOKEN="mock"),
            patch("messaging.call") as call,
        ):
            flush(self.db)
            self.assertTrue(call.called)

    def test_line(self):
        raw = b'{"events":[]}'
        s = base64.b64encode(hmac.digest(b"test", raw, "sha256")).decode()
        self.assertTrue(signed(raw, s, "test"))
        self.assertFalse(signed(raw + b" ", s, "test"))
        with (
            patch(
                "messaging.call",
                return_value={
                    "client_id": "wrong",
                    "expires_in": 20,
                    "scope": "profile",
                },
            ),
            self.assertRaises(PermissionError),
        ):
            identity("token", "right")
        self.assertEqual(len(menu("123-demo", "@test")["areas"]), 4)

    def test_http(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.cfg = ("mock", secrets.token_hex(24), shop)
        server.path = self.path
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def request(path, data=None, token="demo-a", signature=""):
            req = urllib.request.Request(
                "http://127.0.0.1:" + str(server.server_port) + path,
                data,
                {"Authorization": "Bearer " + token, "X-Line-Signature": signature},
            )
            try:
                with urllib.request.urlopen(req) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                return e.code, e.read()

        self.assertEqual(request("/api/staff/list")[0], 401)
        self.assertEqual(request("/../.env")[0], 404)
        raw = b'{"destination":"bot","events":[]}'
        with patch.dict(os.environ, LINE_CHANNEL_SECRET="key", LINE_BOT_ID="bot"):
            self.assertEqual(request("/line/webhook", raw)[0], 403)
            self.assertEqual(
                request(
                    "/line/webhook",
                    raw,
                    signature=base64.b64encode(
                        hmac.digest(b"key", raw, "sha256")
                    ).decode(),
                )[0],
                200,
            )
        ref = json.loads(
            request("/api/order", json.dumps(self.d | {"method": "qr"}).encode())[1]
        )["ref"]
        slip = open_png()
        self.assertEqual(request("/api/upload?ref=" + ref, slip, "demo-b")[0], 400)
        self.assertEqual(request("/api/upload?ref=" + ref, b"bad")[0], 400)
        self.assertEqual(request("/api/upload?ref=" + ref, slip)[0], 200)
        self.assertEqual(request("/api/staff/slip?ref=" + ref)[0], 401)
        self.assertEqual(
            request("/api/staff/slip?ref=" + ref, token=server.cfg[1])[1], slip
        )


def open_png():
    from core import ROOT

    return (ROOT / "richmenu.png").read_bytes()


if __name__ == "__main__":
    unittest.main()
