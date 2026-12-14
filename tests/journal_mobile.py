"""Exercise the same manual ledger on the static preview and in private branch mode."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import os
import shutil
from mobile_demo import local_demo


def add(page, ref, parcel=False):
    page.locator("[data-group=parcel]" if parcel else "[data-group=bill]").tap()
    page.locator("#kind").select_option("FLE" if parcel else "water")
    for field,value in dict(ref=ref,amount="60" if parcel else "126.25",fee="11.50",
                             cost="40" if parcel else "2",discount="1.25").items():
        page.locator(f"[name={field}]").fill(value)
    page.locator("#entry button.primary").tap()
    expect(page.locator("#review")).to_be_visible()
    expect(page.locator("#review")).to_contain_text("30.25" if parcel else "8.25")
    page.locator("#commit").tap()
    expect(page.locator("#status")).to_contain_text(ref)


def trial(browser,url):
    first=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
    errors, traffic=[],[]
    first.on("pageerror",lambda err:errors.append(str(err)))
    first.on("request",lambda r:traffic.append(r.method))
    first.goto(url)
    expect(first.locator("#desk")).to_be_visible()
    for width in (320,390,768,1280,390):
        first.set_viewport_size({"width":width,"height":844})
        assert first.evaluate("document.documentElement.scrollWidth <= innerWidth")
    add(first,"B-001")
    first.reload()
    expect(first.locator("#profit")).to_contain_text("8.25")
    expect(first.locator("#principal")).to_contain_text("126.25")
    add(first,"P-002",True)
    expect(first.locator("#profit")).to_contain_text("38.50")
    expect(first.locator("#revenue")).to_contain_text("80.50")
    first.locator("#search").fill("P-002")
    expect(first.locator(".billEntry")).to_have_count(1)
    first.locator("#search").fill("")
    with first.expect_download() as dl:
        first.locator("#export").tap()
    payload=Path(dl.value.path()).read_text(encoding="utf-8-sig")
    assert "B-001,ค่าน้ำ,126.25,11.50,2.00,1.25,126.25,136.50,10.25,8.25" in payload
    first.locator("#backup").tap()
    password="example-password-for-test"
    first.locator("#pass").fill(password)
    with first.expect_download() as dl:
        first.locator("#save").tap()
    blob=Path(dl.value.path()).read_bytes()
    assert b"B-001" not in blob and blob.startswith(b"EXPR1")
    second=browser.new_page(viewport={"width":360,"height":800},has_touch=True)
    second.on("pageerror",lambda err:errors.append(str(err)))
    second.on("dialog",lambda dialog:dialog.accept())
    second.goto(url)
    expect(second.locator("#count")).to_contain_text("0 รายการ")

    def upload(pwd):
        if not second.locator("#transfer").is_visible():
            second.locator("#backup").tap()
        second.locator("#pass").fill(pwd)
        second.locator("#file").set_input_files({"name":"backup.express","mimeType":"application/octet-stream","buffer":blob})
        second.locator("#restore").tap()
    upload(password+"-wrong")
    expect(second.locator("#fileError")).to_contain_text("ไม่มีการนำเข้า")
    upload(password)
    expect(second.locator("#status")).to_contain_text("นำเข้าแล้ว 2")
    upload(password)
    expect(second.locator("#status")).to_contain_text("นำเข้าแล้ว 0")
    expect(second.locator("#profit")).to_contain_text("38.50")
    second.locator(".billEntry").filter(has_text="B-001").tap()
    second.locator("#commit").tap()
    expect(second.locator("#profit")).to_contain_text("30.25")
    upload(password)
    expect(second.locator("#fileError")).to_contain_text("ยกเลิกการนำเข้าทั้งไฟล์")
    assert not errors,errors
    assert all(m=="GET" for m in traffic),traffic
    first.evaluate("navigator.serviceWorker.ready.then(r=>!!r.active)")
    first.context.set_offline(True)
    first.reload()
    expect(first.locator("#profit")).to_contain_text("38.50")
    add(first,"OFFLINE-003")
    first.context.set_offline(False)
    first.reload()
    expect(first.locator("#profit")).to_contain_text("46.75")
    first.close()
    second.close()
    print("PASS device journal, daily profit, CSV, encrypted transfer, duplicate and conflict handling")


if __name__=="__main__":
    with sync_playwright() as api, local_demo() as base:
        browser=api.chromium.launch(executable_path=None if os.getenv("CI") else shutil.which("chromium"))
        trial(browser,base+"journal.html")
        browser.close()
