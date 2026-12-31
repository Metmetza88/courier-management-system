"""กติกาคิวและราคา จำนวนเงินในฐานข้อมูลเป็นสตางค์"""

import binascii
import datetime as dt
import json
import math
import re
import sqlite3
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT.parent))
import shippop
from check_sandbox import sample

GEO = json.loads((ROOT / "public/geo.json").read_text())
TH = dt.timezone(dt.timedelta(hours=7))


def now():
    return dt.datetime.now(TH).replace(microsecond=0)


def need(ok, msg="ข้อมูลไม่ถูกต้อง"):
    if not ok:
        raise ValueError(msg)


def connect(path):
    db = sqlite3.connect(path, timeout=8)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def init(db, mode):
    db.executescript((ROOT / "schema.sql").read_text())
    if mode == "mock":
        db.execute("INSERT OR IGNORE INTO coupons VALUES('TEST',500,'2099-12-31')")
    db.commit()


def haversine(lat, lng, a, b):
    x, y = map(math.radians, (lat, a))
    h = (
        math.sin((y - x) / 2) ** 2
        + math.cos(x) * math.cos(y) * math.sin(math.radians(b - lng) / 2) ** 2
    )
    return 12742 * math.asin(math.sqrt(min(1, h)))


def fee(km, n, cfg):
    return (
        0
        if n >= cfg["minimum"] and km <= cfg["radius"]
        else math.ceil(km) * cfg["per_km"]
    )


def crc(s):
    return f"{binascii.crc_hqx(s.encode('ascii'), 65535):04X}"


def promptpay(identifier, satang):
    need(type(satang) is int and 0 < satang <= 9999999999, "ยอด QR ไม่ถูกต้อง")
    if re.fullmatch(r"0[0-9]{9}", identifier):
        account = "01130066" + identifier[1:]
    elif re.fullmatch("[0-9]{13}", identifier):
        account = "0213" + identifier
    else:
        raise ValueError("ยังไม่ได้ตั้งค่าพร้อมเพย์")
    amount = f"{satang // 100}.{satang % 100:02d}"
    proxy = "0016A000000677010111" + account
    s = f"00020101021229{len(proxy):02}{proxy}530376454{len(amount):02}{amount}5802TH6304"
    return s + crc(s)


def slots(cfg, clock):
    result = []
    for i in range(31):
        day = (clock.date() + dt.timedelta(days=i)).isoformat()
        if day in cfg["holidays"].split(","):
            continue
        for start, end in [("09:00", "12:00"), ("13:00", "17:00")]:
            start = max(start, cfg["opens"])
            end = min(end, cfg["closes"])
            if start >= end:
                continue
            if i == 0 and not cfg["opens"] <= clock.strftime("%H:%M") < start:
                continue
            result.append(day + " " + start + "–" + end)
        if len(result) >= 14:
            break
    return result


def field(data, key, length=100, required=True):
    s = data.get(key, "")
    need(
        isinstance(s, str)
        and len(s) <= length
        and not re.search(r"[\x00-\x1f\x7f<>]", s)
    )
    need(not required or s.strip(), "กรอกข้อมูลไม่ครบ")
    return s.strip()


def number(value, lo, hi, scale=1):
    need(
        type(value) in (str, float, int)
        and re.fullmatch(r"-?[0-9]{1,10}(?:\.[0-9]{1,15})?", str(value)),
        "ตัวเลขไม่ถูกต้อง",
    )
    n = Decimal(str(value))
    need(Decimal(str(lo)) <= n <= hi, "ตัวเลขอยู่นอกช่วง")
    if not scale:
        return float(n)
    need(n * scale == int(n * scale), "ทศนิยมเกินกำหนด")
    return int(n * scale)


def validate(d):
    need(type(d) == dict)
    p = {
        k: field(
            d,
            k,
            300 if k in ("address", "destination", "note") else 80,
            k not in ("note", "coupon"),
        )
        for k in [
            "sender",
            "phone",
            "address",
            "receiver",
            "mobile",
            "destination",
            "province",
            "district",
            "sub",
            "zip",
            "note",
            "kind",
            "delivery",
            "coupon",
        ]
    }
    for k in ["phone", "mobile"]:
        need(re.fullmatch("0[0-9]{9}", p[k]), "เบอร์โทรต้องเป็นเลข 10 หลัก")
    need(
        p["zip"] in GEO.get(p["province"], {}).get(p["district"], {}).get(p["sub"], []),
        "ตรวจสอบพื้นที่ผู้รับ",
    )
    need(p["delivery"] in ("home", "shop"))
    need(
        p["kind"]
        in [
            "เสื้อผ้า",
            "เอกสาร",
            "ของใช้",
            "อาหารแห้ง",
            "แบตเตอรี่",
            "วัตถุไวไฟ",
            "อาวุธ",
            "ของมีชีวิต",
        ]
    )
    for k in ("width", "length", "height"):
        p[k] = number(d.get(k), 1, 300)
    p.update(
        count=number(d.get("count"), 1, 100),
        grams=number(d.get("weight"), 0.001, 100, 1000),
        value=number(d.get("value"), 0, 1000000, 100),
        cod=number(d.get("cod"), 0, 100000),
        lat=number(d.get("lat"), 5, 21, None),
        lng=number(d.get("lng"), 97, 106, None),
    )
    return p


CODES = {"J&T": ("JNT", "JNTP", "JNTD"), "Flash": ("FLE", "FLEDS"), "EMS": ("EMST",)}


def parcel(p):
    # ส่งเฉพาะผู้ติดต่อทดสอบไป sandbox
    data = sample()
    data["from"].update(province="บุรีรัมย์", state="สตึก", district="สตึก", postcode="31150")
    data["to"].update(
        province=p["province"],
        state=p["district"],
        district=p["sub"],
        postcode=p["zip"],
    )
    data["parcel"].update(
        weight=p["grams"], **{k: p[k] for k in ["width", "length", "height"]}
    )
    data["cod_amount"] = p["cod"]
    return data


class Carrier:
    def __init__(self, source, api=shippop):
        self.source = source
        self.api = api

    def get_rate(self, p, row, offers):
        for offer in offers:
            if offer["courier_code"] in CODES[row["carrier"]]:
                return (
                    int(Decimal(offer["cost_thb"]) * 100),
                    offer["courier_code"],
                    offer.get("eta") or row["eta"],
                    "sandbox",
                )
        kg = math.ceil(
            max(p["grams"] / 1000, p["width"] * p["height"] * p["length"] / 5000)
        )
        return (
            row["base"] + (kg - 1) * row["extra"],
            row["carrier"],
            row["eta"],
            "table",
        )

    def create_shipment(self, p, code, ref, tracking=""):
        if self.source == "sandbox":
            return self.api.book(parcel(p), code, ref)
        if self.source == "mock":
            tracking = "TEST" + ref
        need(re.fullmatch("[A-Z0-9]{8,32}", tracking), "กรอกเลขจากขนส่ง")
        return {"tracking_code": tracking}

    def track(self, order):
        if self.source == "sandbox":
            return self.api.track(order)["order_status"]
        return "อยู่ระหว่างขนส่ง (ทดสอบ)" if self.source == "mock" else order["progress"]

    def cancel(self, order):
        need(not order.get("tracking_code"), "ติดต่อขนส่งเพื่อยกเลิกใบจองก่อน")
        return True


def quote(db, p, uid, mode, shop):
    cfg = db.execute("select * from settings").fetchone()
    stores = [
        {"name": "HQ", "lat": shop[0], "lng": shop[1], "commission": 0},
        *map(dict, db.execute("select * from partner_stores")),
    ]

    def distance(s):
        return haversine(p["lat"], p["lng"], s["lat"], s["lng"])

    store = min(stores, key=distance)
    if p["delivery"] == "shop" or distance(store) > cfg["radius"]:
        store = stores[0]
    km = distance(store)
    pickup = 0 if p["delivery"] == "shop" else fee(km, p["count"], cfg)
    discount = db.execute(
        "select discount from customers where uid=?", (uid,)
    ).fetchone()[0]
    if p["coupon"]:
        row = db.execute(
            "select discount from coupons where code=? and expires>=?",
            (p["coupon"], now().date().isoformat()),
        ).fetchone()
        need(row, "รหัสส่วนลดไม่ถูกต้องหรือหมดอายุ")
        discount += row[0]
    offers = shippop.quote(parcel(p)) if mode == "sandbox" else []
    prices = {}
    for row in db.execute("select * from rates"):
        unit, code, eta, source = Carrier(mode).get_rate(p, row, offers)
        shipping = unit * p["count"]
        off = min(discount, max(0, shipping - 100))
        prices[row["carrier"]] = {
            "shipping": shipping,
            "pickup": pickup,
            "total": shipping + pickup - off,
            "discount": off,
            "source": source,
            "code": code,
            "eta": eta,
            "blocked": p["kind"] in row["blocked"].split(","),
            "distance": round(km, 4),
            "outside": km > cfg["radius"],
            "store": store["name"],
            "commission": shipping * store["commission"] // 100,
            "free": p["delivery"] == "home" and pickup == 0,
        }
    return prices
