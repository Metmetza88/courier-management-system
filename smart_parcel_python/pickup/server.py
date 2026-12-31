"""รันจากโฟลเดอร์ pickup ด้วย Python 3.11 ขึ้นไป"""

import collections
import contextlib
import hmac
import http.server
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import threading
import time
import urllib.parse

from core import ROOT, connect, init, need, now, number, quote, shippop, slots, validate
from messaging import identity, signed, verify_slip, worker
from pickup_orders import booking, change, configure, orders, qr


def load():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    mode = os.getenv("MODE", "mock")
    need(mode in ("mock", "sandbox", "live"))
    token = os.getenv("STAFF_TOKEN") or (
        secrets.token_urlsafe(24) if mode == "mock" else ""
    )
    need(len(token) >= 24 and token.isascii())
    if mode == "live":
        need(os.getenv("RATES_CONFIRMED") == "1", "ตรวจสอบราคาและเงื่อนไขก่อนเปิดจริง")
        from core import promptpay

        promptpay(os.getenv("PROMPTPAY_ID", ""), 100)
    if mode != "mock":
        for k in [
            "LINE_CHANNEL_SECRET",
            "LINE_CHANNEL_ACCESS_TOKEN",
            "LINE_LOGIN_CHANNEL_ID",
            "LIFF_ID",
            "LINE_SHOP_ID",
            "LINE_BOT_ID",
            "SHOP_LAT",
            "SHOP_LNG",
            "SHOP_PHONE",
        ]:
            need(os.getenv(k), f"ต้องตั้งค่า {k}")
        need(
            os.getenv("LIFF_ID").split("-")[0] == os.getenv("LINE_LOGIN_CHANNEL_ID"),
            "LIFF ผิดช่อง",
        )
    shop = (
        number(os.getenv("SHOP_LAT") or "15.30", 5, 21, None),
        number(os.getenv("SHOP_LNG") or "103.29", 97, 106, None),
    )
    return mode, token, shop


limit = collections.Counter()
lock = threading.Lock()


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def reply(self, obj, status=200, mime="application/json"):
        raw = (
            obj
            if isinstance(obj, bytes)
            else json.dumps(obj, ensure_ascii=False).encode()
        )
        self.send_response(status)
        self.send_header(
            "Content-Type",
            mime + ("; charset=utf-8" if mime.startswith("text/") else ""),
        )
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        if mime == "application/pdf":
            self.send_header(
                "Content-Disposition", 'attachment; filename="sandbox-test.pdf"'
            )
        self.send_header("Referrer-Policy", "strict-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' https://static.line-scdn.net; connect-src 'self' https://*.line.me https://*.line-scdn.net https://*.line.biz; img-src 'self' data: blob: https://tile.openstreetmap.org; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        try:
            self.route()
        except PermissionError:
            self.reply({"error": "กรุณาเข้าสู่ระบบใหม่"}, 401)
        except sqlite3.IntegrityError:
            self.reply({"error": "พบรายการหรือสลิปซ้ำ"}, 409)
        except shippop.SandboxError:
            self.reply({"error": "ตรวจสอบการเชื่อมต่อ SHIPPOP Sandbox"}, 502)
        except (ValueError, TypeError, KeyError, IndexError, OverflowError) as e:
            msg = str(e)
            self.reply(
                {"error": msg if msg and "ก" <= msg[0] <= "๙" else "ตรวจสอบข้อมูลอีกครั้ง"},
                400,
            )
        except Exception:  # noqa: BLE001 - จำกัดข้อมูลตอบกลับเมื่อเกิดข้อผิดพลาด
            self.reply({"error": "ระบบไม่พร้อม กรุณาตรวจประวัติก่อนทำซ้ำ"}, 500)

    do_POST = do_GET

    def route(self):
        url = urllib.parse.urlsplit(self.path)
        path = url.path
        args = dict(urllib.parse.parse_qsl(url.query, max_num_fields=40))
        post = self.command == "POST"
        mode, admin, shop = self.server.cfg
        if not post and not path.startswith("/api/"):
            file = (ROOT / "public" / (path.lstrip("/") or "index.html")).resolve()
            if not file.is_relative_to(ROOT / "public") or not file.is_file():
                return self.reply({}, 404)
            return self.reply(
                file.read_bytes(),
                mime=mimetypes.guess_type(file.name)[0] or "application/octet-stream",
            )
        size = int(self.headers.get("Content-Length", "0"))
        need(
            0
            <= size
            <= (
                4000000
                if path == "/api/upload"
                else 1000000
                if path == "/line/webhook"
                else 16000
            )
        )
        client = self.client_address[0]
        if os.getenv("TRUST_PROXY") == "1":
            import ipaddress

            client = str(ipaddress.ip_address(self.headers.get("X-Real-IP", client)))
        with lock:
            minute = int(time.time() / 60)
            key = (minute, client, path == "/line/webhook")
            for k in list(limit):
                if k[0] != minute:
                    del limit[k]
            limit[key] += 1
            if limit[key] > 150:
                return self.reply({"error": "กรุณารอหนึ่งนาที"}, 429)
        raw = self.rfile.read(size) if post else b""
        if path == "/line/webhook":
            if not post or not signed(
                raw,
                self.headers.get("X-Line-Signature", ""),
                os.getenv("LINE_CHANNEL_SECRET", ""),
            ):
                return self.reply({}, 403)
            data = json.loads(raw)
            need(
                data["destination"] == os.environ.get("LINE_BOT_ID")
                and isinstance(data["events"], list)
            )
            # ตอบเฉพาะคีย์เวิร์ดส่วนตัว ไม่บันทึกข้อความแชต
            with contextlib.closing(connect(self.server.path)) as db, db:
                for e in data["events"]:
                    src = e.get("source", {})
                    text = e.get("message", {}).get("text", "").strip()
                    if (
                        e.get("mode") == "standby"
                        or src.get("type") != "user"
                        or text
                        not in (
                            "เรียกรับพัสดุ",
                            "ขอรถเข้ารับ",
                            "ติดตามพัสดุ",
                            "ประวัติของฉัน",
                            "ติดต่อร้าน",
                            "สอบถามกล่องและกันกระแทก",
                            "เวลาเปิดร้าน",
                            "เช็กค่าส่ง",
                        )
                    ):
                        continue
                    if not db.execute(
                        "insert or ignore into received values(?)",
                        (e["webhookEventId"],),
                    ).rowcount:
                        continue
                    url = "https://liff.line.me/" + os.environ["LIFF_ID"]
                    cfg = db.execute("select * from settings").fetchone()
                    answer = {
                        "ติดต่อร้าน": os.getenv("SHOP_PHONE"),
                        "เวลาเปิดร้าน": f"เปิดปกติ {cfg['opens']}–{cfg['closes']} น.",
                        "สอบถามกล่องและกันกระแทก": "แจ้งขนาด จำนวน และประเภทสินค้าที่จะแพ็กให้ร้านตรวจสอบได้เลยครับ",
                    }.get(
                        text,
                        url
                        + (
                            "?view=history"
                            if text in ("ติดตามพัสดุ", "ประวัติของฉัน")
                            else ""
                        ),
                    )
                    import uuid

                    db.execute(
                        "insert into outbox(recipient,body,retry) values(?,?,?)",
                        (
                            src["userId"],
                            json.dumps({"type": "text", "text": answer}),
                            str(uuid.uuid4()),
                        ),
                    )
            return self.reply({})
        if path == "/api/config":
            return self.reply(
                {
                    "mode": mode,
                    "oa": os.getenv("LINE_OA_ID", "@699pewdz"),
                    "liff": os.getenv("LIFF_ID") if mode != "mock" else "",
                    "shop": shop,
                    "phone": os.getenv("SHOP_PHONE", ""),
                    "qr": bool(os.getenv("PROMPTPAY_ID")) or mode != "live",
                }
            )
        staff = path.startswith("/api/staff/")
        bearer = self.headers.get("Authorization", "")
        if not bearer.startswith("Bearer "):
            raise PermissionError
        token = bearer[7:]
        if staff:
            if not hmac.compare_digest(token.encode(), admin.encode()):
                raise PermissionError
            uid = None
        elif mode == "mock":
            if not re.fullmatch("demo-[a-z0-9-]{1,50}", token):
                raise PermissionError
            uid, name = token, "ลูกค้าทดลอง"
        else:
            uid, name = identity(token, os.environ["LINE_LOGIN_CHANNEL_ID"])
        d = json.loads(raw) if post and path != "/api/upload" else {}
        need(isinstance(d, dict))
        ref = args.get("ref", "")
        with contextlib.closing(connect(self.server.path)) as db:
            with db:
                if uid:
                    db.execute(
                        "insert or ignore into customers(uid,display) values(?,?)",
                        (uid, name),
                    )
                    db.commit()
                if path == "/api/forget" and post:
                    db.execute("delete from addresses where uid=?", (uid,))
                    out = {"ok": True}
                elif path == "/api/home":
                    cfg = db.execute("select * from settings").fetchone()
                    out = {
                        "uid": uid,
                        "name": name,
                        "slots": slots(cfg, now()),
                        "settings": dict(cfg),
                        "addresses": {
                            r["side"]: json.loads(r["data"])
                            for r in db.execute(
                                "select * from addresses where uid=?", (uid,)
                            )
                        },
                        "orders": orders(db, uid),
                    }
                elif path == "/api/quote" and post:
                    p = validate(d)
                    if mode != "mock":
                        need(d.get("consent") is True, "ต้องยินยอมก่อนเช็กราคา")
                    out = quote(db, p, uid, mode, shop)
                    for item in out.values():
                        item.pop("commission")
                elif path == "/api/order" and post:
                    out = booking(db, uid, d, mode, shop)
                elif path == "/api/qr":
                    row = db.execute(
                        "select total from pickup_orders join payments using(ref) where ref=? and uid=? and status!='cancelled' and state in ('pending','failed')",
                        (ref, uid),
                    ).fetchone()
                    need(row)
                    out = {"payload": qr(row[0], mode)}
                elif path == "/api/upload" and post:
                    out = change(db, uid, ref, {"action": "upload"}, mode, raw)
                    db.commit()
                    if mode == "live" and os.getenv("SLIP_VERIFY_URL"):
                        try:
                            result = verify_slip(
                                raw,
                                db.execute(
                                    "select total from pickup_orders where ref=?",
                                    (ref,),
                                ).fetchone()[0],
                                ref,
                            )
                            db.execute(
                                "insert into status_logs(ref,at,actor,event) values(?,?,?,?)",
                                (
                                    ref,
                                    now().isoformat(),
                                    "verify",
                                    "ผลตรวจเบื้องต้น " + str(result),
                                ),
                            )
                        except (OSError, ValueError, TypeError, KeyError):
                            print("ตัวตรวจสลิปไม่พร้อม ให้พนักงานตรวจเอง")
                elif path == "/api/cancel" and post:
                    out = change(db, uid, ref, {"action": "cancel"}, mode)
                elif path == "/api/staff/label":
                    import base64

                    row = db.execute(
                        "select purchase purchase_id,tracking tracking_code from shipments where ref=? and source='sandbox' and tracking is not null",
                        (ref,),
                    ).fetchone()
                    need(row and mode == "sandbox")
                    return self.reply(
                        base64.b64decode(
                            shippop.label(dict(row))["pdf"], validate=True
                        ),
                        mime="application/pdf",
                    )
                elif path == "/api/staff/slip":
                    row = db.execute(
                        "select slip,mime from payments where ref=?", (ref,)
                    ).fetchone()
                    need(row and row[0])
                    return self.reply(row[0], mime=row[1])
                elif path == "/api/staff/log":
                    out = [
                        dict(r)
                        for r in db.execute(
                            "select at,event from status_logs where ref=? order by id",
                            (ref,),
                        )
                    ]
                elif path == "/api/staff/list":
                    today = now().date().isoformat()
                    out = {
                        "today": today,
                        "orders": orders(
                            db, None, args.get("day", today), args.get("status", "")
                        ),
                        "settings": dict(
                            db.execute("select * from settings").fetchone()
                        ),
                        "rates": [dict(r) for r in db.execute("select * from rates")],
                        "queue": db.execute("select count(*) from outbox").fetchone()[
                            0
                        ],
                    }
                elif path == "/api/staff/change" and post:
                    out = change(db, None, ref, d, mode)
                elif path == "/api/staff/config" and post:
                    out = configure(db, d)
                else:
                    return self.reply({}, 404)
            self.reply(out)


def start():
    os.umask(0o077)
    cfg = load()
    mode = cfg[0]
    path = ROOT / (mode + ".sqlite")
    with contextlib.closing(connect(path)) as db:
        init(db, mode)
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", int(os.getenv("PORT", "3000"))), Handler
    )
    server.path = path
    server.cfg = cfg
    if mode == "mock" and not os.getenv("STAFF_TOKEN"):
        print("รหัสพนักงานทดลองเฉพาะรอบนี้", cfg[1], flush=True)
    threading.Thread(target=worker, args=(path, mode), daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    start()
