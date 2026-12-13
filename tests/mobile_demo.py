"""Exercise the existing browser-only parcel interface. No credentials or vendor requests."""
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect


@contextmanager
def local_demo():
    directory = Path(__file__).resolve().parents[1] / "parcel" / "public"
    handler = partial(SimpleHTTPRequestHandler, directory=str(directory))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield "http://127.0.0.1:%d/" % server.server_port
        finally:
            server.shutdown()
            thread.join()


def exercise(browser, url, width):
    page = browser.new_page(viewport={"width": width, "height": 830}, has_touch=True)
    errors, requests = [], []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("request", lambda r: requests.append((r.method, urlsplit(r.url).path)))
    page.goto(url)
    page.evaluate("document.fonts.ready")
    assert page.locator(".brand:visible").count() == 1
    assert page.locator(".brand:visible img").evaluate("el => el.naturalWidth > 0")
    expect(page.locator(".badge")).to_have_text("DEMO")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator('[data-act=weight][data-id="2000"]').tap()
    page.locator("[name=cod]").fill("100")
    page.locator("#parcel button.secondary").tap()
    expect(page.locator("button.rate")).to_have_count(4)
    page.locator("button.rate").filter(has_text="ไปรษณีย์ไทย").tap()
    expect(page.locator(".selected")).to_contain_text("51.00")
    page.locator("#bill [name=sale]").fill("60")
    page.locator("#bill [name=discount]").fill("99")
    expect(page.locator("#bill button")).to_be_disabled()
    page.locator("#bill [name=discount]").fill("2")
    expect(page.locator("#totals")).to_contain_text("12.00")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#bill button").tap()
    expect(page.locator("dialog")).to_contain_text("ไม่มีเลขพัสดุ")
    page.locator("dialog .primary").tap()
    expect(page.locator("#content")).to_contain_text("63.00")
    expect(page.locator("#content")).to_contain_text("100.00")
    page.locator("nav [data-id=wallet]").tap()
    expect(page.locator(".big")).to_contain_text("4,949.00")
    page.locator("nav [data-id=bill]").tap()
    expect(page.locator(".services button")).to_have_count(6)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for service in ("phone", "wifi", "airtime", "tv", "power", "water"):
        page.locator(f".services [data-id={service}]").tap()
        expect(page.locator("#utility [name=sample]")).to_have_value("A")
    page.locator("#utility [name=amount]").fill("5000")
    expect(page.locator("#utility button")).to_be_disabled()
    page.locator("#utility [name=amount]").fill("126.25")
    page.locator("#utility [name=fee]").fill("11.50")
    expect(page.locator("#utilityTotal")).to_contain_text("137.75")
    page.locator("#utility button").tap()
    expect(page.locator("dialog")).to_contain_text("DEMO-WATER-A")
    page.get_by_text("กลับไปแก้ไข").tap()
    expect(page.locator(".billEntry")).to_have_count(0)
    page.locator("#utility button").tap()
    page.locator("dialog [data-act=confirmBill]").tap()
    expect(page.locator("dialog")).to_contain_text("ใช้เป็นหลักฐานชำระเงินไม่ได้")
    expect(page.locator(".billEntry")).to_have_count(1)
    page.locator("dialog .primary").tap()
    expect(page.locator(".big")).to_contain_text("21.50")
    expect(page.locator("#content")).to_contain_text("74.50")
    page.locator("nav [data-id=bill]").tap()
    expect(page.locator("#utility select")).to_have_value("B")
    page.locator("#utility select").select_option("A")
    expect(page.locator("#utility button")).to_be_disabled()
    expect(page.locator("#utilityTotal")).to_contain_text("บันทึกบิลนี้แล้ว")
    page.locator(".billEntry").tap()
    expect(page.locator("dialog")).to_contain_text("137.75")
    page.locator("dialog [data-act=close]").tap()
    page.locator("nav [data-id=wallet]").tap()
    expect(page.locator(".big")).to_contain_text("4,820.75")
    page.locator("nav [data-id=box]").tap()
    expect(page.locator("#content")).to_contain_text("ไปรษณีย์ไทย")
    page.locator("nav [data-id=shop]").tap()
    page.locator("input[name=markup]").fill("20")
    page.locator("form button.primary").tap()
    page.locator("nav [data-id=pos]").tap()
    page.locator(".address.to").tap()
    page.locator("dialog [name=state]").fill("สตึก")
    page.locator("dialog [name=postcode]").fill("31150")
    page.locator("dialog button.primary").tap()
    expect(page.locator(".address.to")).to_contain_text("31150")
    page.locator("#parcel button.secondary").tap()
    expect(page.locator("#bill [name=sale]")).to_have_value("49.00")
    page.locator("[name=weight]").fill("3000")
    expect(page.locator("#bill")).to_have_count(0)
    page.reload()
    page.locator("nav [data-id=box]").tap()
    expect(page.locator("#content")).to_contain_text("ยังไม่มีรายการทดลอง")
    page.locator("nav [data-id=bill]").tap()
    expect(page.locator(".billEntry")).to_have_count(0)
    assert all(method == "GET" and "/api/" not in path for method, path in requests)
    assert not errors, errors
    page.close()
    print("PASS demo",width)


if __name__ == "__main__":
    with sync_playwright() as api, local_demo() as url:
        browser = api.chromium.launch(executable_path=None if os.getenv("CI") else shutil.which("chromium"))
        for width in [320,390,768,1440]:
            exercise(browser, url, width)
        browser.close()
