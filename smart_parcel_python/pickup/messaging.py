"""เชื่อม LINE และส่งจากคิวหลังบันทึกข้อมูลสำเร็จ"""

import base64
import contextlib
import hmac
import json
import os
import time
import urllib.parse
import urllib.request
import uuid

from core import Carrier, connect, need, now, shippop


def signed(raw, sig, secret):
    return bool(secret) and hmac.compare_digest(
        base64.b64encode(hmac.digest(secret.encode(), raw, "sha256")), sig.encode()
    )


def call(url, token="", data=None, headers=None):
    h = {"Content-Type": "application/json", **(headers or {})}
    if token:
        h["Authorization"] = "Bearer " + token
    req = urllib.request.Request(
        url, json.dumps(data).encode() if data is not None else None, h
    )
    with urllib.request.build_opener(shippop.NoRedirect).open(req, timeout=6) as res:
        return json.loads(res.read(100000) or "{}")


def identity(token, channel):
    try:
        info = call(
            "https://api.line.me/oauth2/v2.1/verify?"
            + urllib.parse.urlencode({"access_token": token})
        )
        need(
            info["client_id"] == channel
            and info["expires_in"] > 0
            and "profile" in info["scope"].split()
        )
        profile = call("https://api.line.me/v2/profile", token)
        return profile["userId"], profile["displayName"][:100]
    except (OSError, ValueError, KeyError, TypeError):
        raise PermissionError from None


def audit(db, ref, actor, event):
    db.execute(
        "insert into status_logs(ref,at,actor,event) values(?,?,?,?)",
        (ref, now().isoformat(), actor, event),
    )
    o = db.execute("select * from pickup_orders where ref=?", (ref,)).fetchone()

    def enqueue(to, message):
        if to:
            db.execute(
                "insert into outbox(recipient,body,retry) values(?,?,?)",
                (to, json.dumps(message), str(uuid.uuid4())),
            )

    text = f"{ref} • {event}"
    msg = {"type": "text", "text": text}
    if event == "สร้างรายการ" or event == "แก้ไขรายการ":
        p = json.loads(o["price"])
        lines = [
            event,
            ref,
            o["store"] + " • " + o["carrier"],
            o["day"] + " " + o["slot"],
            f"ค่าส่ง {p['shipping'] / 100:.2f} บาท",
            f"ค่ารับ {p['pickup'] / 100:.2f} บาท",
            f"ส่วนลด {p['discount'] / 100:.2f} บาท",
            f"รวม {o['total'] / 100:.2f} บาท",
        ]
        msg = {
            "type": "flex",
            "altText": text,
            "contents": {
                "type": "bubble",
                "body": {
                    "type": "box",
                    "layout": "vertical",
                    "contents": [
                        {"type": "text", "wrap": True, "text": s} for s in lines
                    ],
                },
            },
        }
    partner = db.execute(
        "select notify from partner_stores where name=?", (o["store"],)
    ).fetchone()
    enqueue(o["uid"], msg)
    for to in {os.getenv("LINE_SHOP_ID"), partner[0] if partner else None}:
        enqueue(to, msg)


def verify_slip(content, amount, ref):
    # สัญญา API ตัวกลางส่วนตัว ส่งตรวจเท่านั้น ต้องให้พนักงานตรวจยอดและผู้รับอีกครั้ง
    url = os.getenv("SLIP_VERIFY_URL")
    if url:
        need(url.startswith("https://"))
        result = call(
            url,
            os.environ["SLIP_VERIFY_TOKEN"],
            {
                "image": base64.b64encode(content).decode(),
                "satang": amount,
                "reference": ref,
            },
        )
        return result.get("valid") is True


def flush(db):
    for row in db.execute(
        "select * from outbox where next<=? and tries<10 order by id limit 20",
        (int(time.time()),),
    ).fetchall():
        try:
            call(
                "https://api.line.me/v2/bot/message/push",
                os.environ["LINE_CHANNEL_ACCESS_TOKEN"],
                {"to": row["recipient"], "messages": [json.loads(row["body"])]},
                {"X-Line-Retry-Key": row["retry"]},
            )
            ok = True
        except urllib.error.HTTPError as e:
            ok = e.code == 409 and "x-line-accepted-request-id" in e.headers
        except (OSError, ValueError, KeyError, TypeError):
            ok = False
        with db:
            if ok:
                db.execute("delete from outbox where id=?", (row["id"],))
            else:
                db.execute(
                    "update outbox set tries=tries+1,next=? where id=?",
                    (int(time.time()) + min(3600, 10 * 2 ** row["tries"]), row["id"]),
                )


def poll(db):
    for row in db.execute(
        "select * from shipments where source in ('mock','sandbox') and tracking is not null"
    ).fetchall():
        try:
            state = Carrier(row["source"]).track(
                {"tracking_code": row["tracking"], "courier_code": row["code"]}
            )
            with db:
                if db.execute(
                    "update shipments set progress=? where ref=? and progress<>?",
                    (state, row["ref"], state),
                ).rowcount:
                    audit(db, row["ref"], "system", "ขนส่ง • " + state)
        except (shippop.SandboxError, OSError, ValueError):
            print("อัปเดตการติดตามไม่ได้ จะลองรอบถัดไป")


def worker(path, mode):
    tick = 0
    with contextlib.closing(connect(path)) as db:
        while True:
            try:
                if mode != "mock":
                    flush(db)
                if not tick:
                    poll(db)
            except Exception:  # noqa: BLE001 - ป้องกัน worker หยุดและไม่พิมพ์ข้อมูลลูกค้า
                print("คิวแจ้งเตือนขัดข้อง จะลองใหม่")
            tick = (tick + 1) % 300
            time.sleep(3)
