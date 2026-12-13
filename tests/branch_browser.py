"""Run on the disposable stack from run_stack.sh. Synthetic provider only."""
import os
import shutil
from playwright.sync_api import sync_playwright, expect
from pypdf import PdfReader

url = "http://127.0.0.1:55237"
endpoint = url + "/server/parcel.php"


def login(browser, email, width=1280):
    page = browser.new_page(viewport={"width":width,"height":900})
    reply = page.request.post(url+"/server/api.php?function_code=login",
                              form={"email":email,"password":"test-login"})
    expected = "customer" if email.startswith("customer") else "" if email.startswith("off") else "admin"
    assert reply.text().strip() == expected, (reply.status, expected)
    if expected != "admin":
        assert page.request.post(endpoint,data={}).status == 403
        page.close()
        return
    page.goto(url+"/Admin/smart_parcel.php")
    expect(page.locator("#check")).to_be_enabled()
    return page


def post(page, action, status=200, **kwargs):
    reply = page.request.post(endpoint, data={"action":action, **kwargs},
            headers={"X-Parcel-Token":page.locator("meta[name=parcel-token]").get_attribute("content")})
    assert reply.status == status, (action, reply.status, reply.text()[:120])
    return reply.json().get("data")


def click(page, label):
    page.get_by_role("button", name=label, exact=True).click()
    expect(page.locator("main[inert]")).to_have_count(0)


with sync_playwright() as engine:
    browser = engine.chromium.launch(executable_path=None if os.getenv("CI") else shutil.which("chromium"))
    login(browser,"off@test.invalid")
    login(browser,"customer@test.invalid")
    north = login(browser,"north@test.invalid")
    south = login(browser,"south@test.invalid",390)
    admin = login(browser,"admin")
    assert north.request.post(endpoint, data={}).status == 403
    assert len(post(admin,"dashboard")["branches"]) == 2
    assert len(post(north,"dashboard")["branches"]) == 1
    post(south,"member",403,branch_id=101)
    click(north,"ตรวจสอบบัญชี Sandbox")
    expect(north.locator("#message")).to_contain_text("ยืนยันบัญชี")
    click(north,"ใช้ตัวอย่าง 10400 → 10500 · 1 กก.")
    click(north,"ตรวจราคา SHIPPOP")
    expect(north.locator("#services")).to_contain_text("40.50")
    north.locator("[name=sale]").fill("36")
    north.locator("[name=service_fee]").fill("5")
    north.locator("[name=discount]").fill("2")
    expect(north.locator("#total")).to_contain_text("1.50")
    north.on("dialog",lambda dialog:dialog.accept())
    click(north,"จองใน Sandbox")
    state = post(north,"dashboard")
    assert int(state["branches"][0]["shipments"]) == 0
    row = state["orders"][0]
    assert row["phase"] == "booked" and row["courier_tracking_code"] is None
    key = row["ref"]
    shipment={"from":{"district":"ถนนพญาไท","state":"ราชเทวี","province":"กรุงเทพมหานคร","postcode":"10400"},
              "to":{"district":"สีลม","state":"บางรัก","province":"กรุงเทพมหานคร","postcode":"10500"},
              "parcel":{"weight":1000,"width":15,"height":10,"length":20}}
    post(north,"book",422,ref=key,branch_id=101,courier_code="FLE",sale="36",service_fee="5",discount="2",shipment=shipment)
    post(north,"label",422,ref=key,branch_id=101)
    for action in ["confirm","track","label","reconcile"]:
        post(south,action,403,ref=key,branch_id=202)
    click(north,"ยืนยัน 40.50 บาท")
    post(north,"confirm",422,ref=key,branch_id=101)
    click(north,"ติดตาม")
    expect(north.locator("#history")).to_contain_text("shipping")
    with north.expect_download() as download:
        click(north,"ใบปะหน้า 4×6 นิ้ว")
    paper = PdfReader(download.value.path()).pages[0]
    assert (paper.mediabox.width,paper.mediabox.height) == (288,432)
    assert "SANDBOX" in paper.extract_text()
    north.reload()
    expect(north.locator("#history")).to_contain_text("TEST_ONLY")
    click(admin,"โหลดใหม่")
    summary = post(admin,"dashboard")["branches"]
    assert [float(summary[0][k]) for k in ("shipments","cost","fees","revenue","profit")] == [1,40.50,5,39,-1.5]
    assert int(summary[1]["shipments"]) == 0
    assert post(south,"dashboard")["orders"] == []
    click(south,"ใช้ตัวอย่าง 10400 → 10500 · 1 กก.")
    south.locator('[name="parcel.weight"]').fill("999")
    south.on("dialog",lambda dialog:dialog.accept())
    click(south,"ตรวจราคา SHIPPOP")
    south.locator("[name=sale]").fill("60")
    click(south,"จองใน Sandbox")
    expect(south.locator("#history")).to_contain_text("ห้ามจองซ้ำ")
    assert int(post(south,"dashboard")["branches"][0]["shipments"]) == 0
    for page in [north,south,admin]:
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    browser.close()
    print("PASS PHP session, CSRF, MariaDB branches, simulated booking, duplicate guard, net loss, PDF, tracking, timeout, 390/1280")
