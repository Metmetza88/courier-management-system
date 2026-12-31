import datetime as dt
import hashlib
import json
import os
import re
import secrets

from core import (
    Carrier,
    field,
    need,
    now,
    number,
    promptpay,
    quote,
    slots,
    validate,
)
from messaging import audit

STEPS = {
    "new": ("accepted", "รับออเดอร์"),
    "accepted": ("going", "ไปรับ"),
    "going": ("collected", "รับแล้ว"),
    "collected": ("sent", "ส่งเข้าขนส่ง"),
}
JOIN = """select o.*,p.method,p.state,p.paid_at,p.slip is not null has_slip,s.source,s.code,s.tracking,s.progress
 from pickup_orders o join payments p using(ref) join shipments s using(ref) """


def orders(db, uid, date="", status=""):
    if uid:
        rows = db.execute(JOIN + "where uid=? order by created desc limit 100", (uid,))
    else:
        need(re.fullmatch("[0-9]{4}-[0-9]{2}(-[0-9]{2})?", date))
        rows = db.execute(
            JOIN + "where day like ? and (?='' or status=?) order by day,slot,created",
            (date + "%", status, status),
        )
    result = []
    for row in rows:
        item = dict(row)
        for k in ["idem", "digest"]:
            item.pop(k)
        for k in ["detail", "price"]:
            item[k] = json.loads(row[k])
        if uid:
            for k in ["commission", "uid"]:
                item.pop(k)
            item["price"].pop("commission", None)
        result.append(item)
    return result


def booking(db, uid, d, mode, shop):
    need(d.get("consent") is True, "กรุณายินยอมก่อนส่ง")
    key = field(d, "key")
    need(re.fullmatch("[a-zA-Z0-9-]{16,80}", key))
    digest = hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()

    def existing():
        row = db.execute(
            "select digest,ref from pickup_orders where uid=? and idem=?", (uid, key)
        ).fetchone()
        if row:
            need(row[0] == digest, "รหัสรายการถูกใช้แล้ว")
            return {"ref": row[1]}

    if duplicate := existing():
        return duplicate
    p = validate(d)
    carrier = field(d, "carrier")
    method = field(d, "method")
    need(method in ("cash", "qr"))
    price = quote(db, p, uid, mode, shop).get(carrier)
    need(price and not price["blocked"], "ขนส่งไม่รับสินค้านี้")
    need(price["total"] == d.get("total"), "ราคาเปลี่ยน กรุณาตรวจสอบใหม่")
    if method == "qr":
        qr(price["total"], mode)
    db.execute("begin immediate")
    if duplicate := existing():
        return duplicate
    cfg = db.execute("select * from settings").fetchone()
    when = field(d, "when")
    need(when in slots(cfg, now()), "กรุณาเลือกช่วงเวลาใหม่")
    day, slot = when.split()
    store = price["store"]
    old = d.get("edit") or ""
    if old:
        record = db.execute(JOIN + "where ref=? and uid=?", (old, uid)).fetchone()
        need(
            record
            and record["status"] in ("new", "accepted")
            and record["state"] == "cash_on_pickup",
            "แก้ไขได้เฉพาะเงินสดก่อนออกไปรับ",
        )
        db.execute("update pickup_orders set status='cancelled' where ref=?", (old,))
        audit(db, old, uid, "ยกเลิกเพื่อแก้ไข")
    used = db.execute(
        "select count(*) from pickup_orders where store=? and day=? and slot=? and status<>'cancelled'",
        (store, day, slot),
    ).fetchone()[0]
    need(used < cfg["capacity"], "คิวเต็ม เลือกช่วงเวลาใหม่")
    ref = "EX" + secrets.token_hex(6).upper()
    db.execute(
        "insert into pickup_orders values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            ref,
            uid,
            key,
            digest,
            now().isoformat(),
            day,
            slot,
            store,
            carrier,
            "new",
            json.dumps(p),
            json.dumps(price),
            price["total"],
            price["commission"],
        ),
    )
    db.execute(
        "insert into payments(ref,method,state) values(?,?,?)",
        (ref, method, "pending" if method == "qr" else "cash_on_pickup"),
    )
    source = "mock" if mode == "mock" else price["source"]
    db.execute(
        "insert into shipments(ref,source,code,progress) values(?,?,?,'')",
        (ref, source, price["code"]),
    )
    if d.get("save") is True:
        for side, keys in [
            ("from", "sender phone address lat lng"),
            ("to", "receiver mobile destination province district sub zip"),
        ]:
            db.execute(
                "insert or replace into addresses values(?,?,?)",
                (uid, side, json.dumps({k: p[k] for k in keys.split()})),
            )
    audit(db, ref, uid, "แก้ไขรายการ" if old else "สร้างรายการ")
    return {"ref": ref}


def qr(total, mode):
    return promptpay(
        "0000000000" if mode != "live" else os.environ.get("PROMPTPAY_ID", ""), total
    )


def change(db, uid, ref, d, mode, blob=None):
    db.execute("begin immediate")
    o = db.execute(JOIN + "where ref=?", (ref,)).fetchone()
    need(
        o and (not uid or o["uid"] == uid) and o["status"] != "cancelled",
        "ไม่พบรายการที่แก้ไขได้",
    )
    state = o["state"]
    status = o["status"]
    action = d["action"]
    if action == "cancel" and uid:
        need(
            status in ("new", "accepted")
            and state in ("cash_on_pickup", "pending", "failed"),
            "ติดต่อร้านเรื่องการคืนเงินหรือยกเลิก",
        )
        Carrier(o["source"]).cancel({"tracking_code": o["tracking"]})
        db.execute("update pickup_orders set status='cancelled' where ref=?", (ref,))
        event = "ยกเลิกแล้ว"
    elif action == "upload" and uid:
        need(state in ("pending", "failed") and blob, "ยังอัปโหลดไม่ได้")
        mime = (
            "image/png"
            if blob.startswith(b"\x89PNG\r\n\x1a\n")
            and blob.endswith(b"IEND\xaeB\x60\x82")
            else "image/jpeg"
        )
        need(
            mime == "image/png"
            or (blob.startswith(b"\xff\xd8\xff") and blob.endswith(b"\xff\xd9")),
            "ใช้ไฟล์ PNG หรือ JPEG",
        )
        db.execute(
            "update payments set slip=?,mime=?,state='slip_uploaded',slip_hash=? where ref=?",
            (blob, mime, hashlib.sha256(blob).hexdigest(), ref),
        )
        event = "รอตรวจสลิป"
    elif not uid and action in ["paid", "failed"]:
        need(
            state == "slip_uploaded" or (action == "paid" and state == "cash_on_pickup")
        )
        db.execute(
            "update payments set state=?,paid_at=? where ref=?",
            (action, now().isoformat() if action == "paid" else None, ref),
        )
        event = "ชำระเงินแล้ว" if action == "paid" else "สลิปไม่ผ่าน กรุณาส่งใหม่"
    elif not uid and action == "advance":
        need(status in STEPS and status == d.get("expected"), "สถานะเปลี่ยนแล้ว")
        nxt, event = STEPS[status]
        if nxt == "sent":
            need(state == "paid", "กรุณายืนยันการรับเงินก่อน")
            source = o["source"]
            if source == "sandbox":
                need(os.getenv("SHIPPOP_ENABLE_WRITES") == "1", "ยังไม่เปิดการจอง Sandbox")
                need(not o["progress"], "ตรวจสอบผลการจองใน Sandbox ก่อน")
                need(json.loads(o["detail"])["count"] == 1, "Sandbox รองรับหนึ่งชิ้นต่อใบจอง")
                db.execute(
                    "update shipments set progress='ตรวจสอบการจอง Sandbox' where ref=?",
                    (ref,),
                )
                audit(db, ref, "staff", "เริ่มจอง Sandbox")
                db.commit()
            adapter = Carrier(source)
            result = adapter.create_shipment(
                json.loads(o["detail"]), o["code"], ref, field(d, "tracking", 32, False)
            )
            if source == "sandbox":
                need(not result["prepaid"], "ชำระและตรวจสอบใน Sandbox")
                adapter.api.confirm(result | {"courier_code": o["code"]})
            db.execute(
                "update shipments set tracking=?,purchase=?,progress='ส่งเข้าขนส่ง' where ref=?",
                (result["tracking_code"], result.get("purchase_id"), ref),
            )
            event += " " + result["tracking_code"]
        db.execute("update pickup_orders set status=? where ref=?", (nxt, ref))
    elif not uid and action == "progress":
        need(status == "sent" and o["source"] == "table")
        event = field(d, "progress", 80)
        db.execute("update shipments set progress=? where ref=?", (event, ref))
    else:
        raise ValueError("ไม่อนุญาต")
    audit(db, ref, uid or "staff", event)
    return {"ok": True}


def configure(db, d):
    action = d["action"]
    if action == "settings":
        a, b = field(d, "opens"), field(d, "closes")
        need(
            all(re.fullmatch("(?:[01][0-9]|2[0-3]):[0-5][0-9]", x) for x in (a, b))
            and a < b
        )
        holidays = field(d, "holidays", 1000, False)
        if holidays:
            for x in holidays.split(","):
                dt.date.fromisoformat(x)
        db.execute(
            "update settings set radius=?,minimum=?,per_km=?,capacity=?,opens=?,closes=?,holidays=?",
            (
                number(d["radius"], 0, 100, None),
                number(d["minimum"], 1, 100),
                number(d["per_km"], 1, 500000),
                number(d["capacity"], 1, 500),
                a,
                b,
                holidays,
            ),
        )
    elif action == "rate":
        db.execute(
            "update rates set base=?,extra=? where carrier=?",
            (
                number(d["base"], 100, 1000000),
                number(d["extra"], 0, 100000),
                field(d, "carrier"),
            ),
        )
    elif action == "member":
        need(
            db.execute(
                "update customers set discount=? where uid=?",
                (number(d["discount"], 0, 500000), field(d, "uid")),
            ).rowcount
        )
    elif action == "coupon":
        db.execute(
            "insert or replace into coupons values(?,?,?)",
            (
                field(d, "coupon"),
                number(d["discount"], 0, 500000),
                dt.date.fromisoformat(d["expires"]).isoformat(),
            ),
        )
    elif action == "partner":
        name = field(d, "name")
        need(name != "HQ")
        db.execute(
            "insert or replace into partner_stores values(?,?,?,?,?)",
            (
                name,
                number(d["lat"], 5, 21, None),
                number(d["lng"], 97, 106, None),
                number(d["commission"], 0, 100),
                field(d, "notify", 80, False),
            ),
        )
    else:
        raise ValueError("ตั้งค่าไม่ถูกต้อง")
    return {"ok": True}
