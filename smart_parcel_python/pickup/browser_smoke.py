import contextlib
import http.server
import os
import secrets
import tempfile
import threading

from playwright.sync_api import sync_playwright

from core import ROOT, connect, init
from server import Handler

os.chdir(ROOT)
with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
    secret = secrets.token_urlsafe(32)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.path = temp + "/browser.sqlite"
    server.cfg = ("mock", secret, (15.3, 103.29))
    with contextlib.closing(connect(server.path)) as db:
        init(db, "mock")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = "http://127.0.0.1:" + str(server.server_port)
    errors = []
    b = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    p = b.new_page(viewport={"width": 375, "height": 812})
    p.set_default_timeout(3800)
    p.on("pageerror", lambda e: errors.append(e))
    p.on(
        "response",
        lambda r: (
            print(r.status, r.url) if r.status >= 400 and "localhost" in r.url else None
        ),
    )
    p.route("https://tile.openstreetmap.org/**", lambda r: r.abort())
    p.goto(origin)
    try:
        p.locator("#map").click(position={"x": 145, "y": 130})
        for k, v in {
            "sender": "ทดสอบ",
            "phone": "0800000000",
            "address": "ที่อยู่ทดสอบ",
            "receiver": "ตัวอย่าง",
            "mobile": "0800000001",
            "destination": "ทดสอบ",
            "weight": "1.2",
            "width": "11",
            "length": "10",
            "height": "10",
            "value": "99",
        }.items():
            p.locator(f"[name={k}]").fill(v)
        for k, v in {
            "province": "บุรีรัมย์",
            "district": "สตึก",
            "sub": "สตึก",
            "kind": "เสื้อผ้า",
        }.items():
            p.locator(f"[name={k}]").select_option(v)
        p.locator("[name=when]").select_option(index=1)
        p.reload()
        p.wait_for_selector("#map.leaflet-container")
        assert p.locator("[name=sender]").input_value() == "ทดสอบ"
        p.locator("#consent").check()
        p.locator("#rates").click()
        p.locator("#choices button").first.click()
        p.locator("#qr").click()
        p.locator("#submit").click()
        p.locator("#past button").first.click()
        p.wait_for_selector("#past img")
        assert p.locator("#past img").first.evaluate("img=>img.naturalWidth>0")
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        p.locator("input[type=file]").set_input_files("richmenu.png")
        p.get_by_text("ส่งสลิป", exact=True).click()
        p.get_by_text("รอตรวจสลิป", exact=True).first.wait_for()
        p.goto(origin + "/staff.html")
        p.fill("#password", secret)
        p.get_by_text("เข้าใช้งาน").click()
        p.locator("details summary").nth(1).click()
        p.click("#monthly")
        p.wait_for_selector("#reports a")
        import sqlite3

        day = (
            sqlite3.connect(server.path)
            .execute("select day from pickup_orders order by created desc")
            .fetchone()[0]
        )
        p.fill("#day", day)
        p.click("#reload")
        p.on("dialog", lambda d: d.accept())
        p.get_by_text("ดูสลิป", exact=True).first.click()
        p.wait_for_selector("#list img")
        for k in ["ยืนยันสลิป", "รับออเดอร์", "ไปรับ", "รับแล้ว", "ส่งเข้าขนส่ง"]:
            p.locator("#list").get_by_role("button", name=k, exact=True).first.click()
        p.wait_for_selector('#list :text("TESTEX")')
        p.evaluate("window.print=()=>{}")
        p.get_by_text("ใบรับงาน A6").click()
        assert p.locator("#paper svg rect").count() > 0
        assert p.pdf(prefer_css_page_size=True).startswith(b"%PDF")
        p.get_by_text("ใบเสร็จ PDF").click()
        assert "ใบเสร็จ" in p.locator("#paper").inner_text()
        assert not errors, errors
        print("ผ่าน • ร่าง QR สลิป หลังบ้าน บาร์โค้ด ใบเสร็จ")
        server.shutdown()
        server.server_close()
    except:
        print(p.locator("body").inner_text()[-480:])
        raise
