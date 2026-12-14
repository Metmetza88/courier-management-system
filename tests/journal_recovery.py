"""Incomplete IndexedDB schemas, preservation and iPhone-sized print fallback."""
import os
import shutil
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright, expect

from mobile_demo import local_demo
from journal_mobile import add


def exercise(browser, device, url):
    errors = []

    def seeded(variant):
        page = browser.new_context(**device).new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        # Open an inert resource at the same origin before running the application.
        page.goto(urljoin(url, "icon.svg"))
        page.evaluate("""variant => new Promise((resolve,reject)=>{
          const req=indexedDB.open('express-counter-journal',1)
          req.onupgradeneeded=()=>{
            const db=req.result
            db.createObjectStore('unrelated').put('keep-me',1)
            if(variant==='empty'||variant==='blocked')return
            const entries=db.createObjectStore('entries',{keyPath:variant==='unknown'?'other':'ref'})
            if(variant==='healthy')entries.createIndex('day','day')
            const created=new Date().toISOString()
            const day=new Date(Date.parse(created)+7*3600000).toISOString().slice(0,10)
            entries.add({ref:'OLD-123',other:'key',amount:6500,fee:0,discount:0,cost:4500,
                         system_bp:1500,kind:'FLE',created,day,voided:null})
          }
          req.onerror=()=>reject(req.error)
          req.onsuccess=()=>{
            if(variant==='blocked')window.keepOpen=req.result
            else req.result.close()
            resolve()
          }
        })""",variant)
        return page

    def inspect(page):
        return page.evaluate("""()=>new Promise((resolve,reject)=>{
          const req=indexedDB.open('express-counter-journal')
          req.onerror=()=>reject(req.error)
          req.onsuccess=()=>{
            const db=req.result
            const tx=db.transaction(['unrelated','entries'])
            const marker=tx.objectStore('unrelated').get(1)
            const rows=tx.objectStore('entries').getAll()
            tx.oncomplete=()=>{db.close();resolve([db.version,marker.result,rows.result.map(r=>r.ref)])}
          }
        })""")

    for variant in ("empty","healthy","noIndex","unknown"):
        page=seeded(variant)
        page.goto(url)
        if variant=="unknown":
            expect(page.locator("#retry")).to_be_visible()
            assert inspect(page)==[1,"keep-me",["OLD-123"]]
            page.context.close()
            continue
        expect(page.locator("#desk")).to_be_visible()
        if variant=="empty":
            add(page,"NEW-001")
            version,items=2,["NEW-001"]
        else:
            expect(page.locator("#profit")).to_contain_text("17.00")
            version,items=(1 if variant=="healthy" else 2),["OLD-123"]
        page.reload()
        expect(page.locator(".billEntry")).to_have_count(1)
        assert inspect(page)==[version,"keep-me",items]
        page.context.close()

    blocker=seeded("blocked")
    page=blocker.context.new_page()
    page.goto(url)
    expect(page.locator("#retry")).to_be_visible()
    expect(page.locator("#status")).to_contain_text("แท็บ")
    blocker.close()
    page.locator("#retry").click()
    expect(page.locator("#desk")).to_be_visible()
    page.close()

    page=browser.new_page(**device)
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script("""Object.defineProperty(window,'indexedDB',{
        get(){throw new DOMException('device policy','SecurityError')}
    })""")
    page.goto(url+"#print")
    expect(page.locator("#printPreview")).to_contain_text("68.00")
    page.locator("#printPreview .quiet").tap()
    expect(page.locator("#retry")).to_be_visible()
    expect(page.locator("#status")).not_to_contain_text("SecurityError")
    page.locator("#paperOnly").tap()
    page.locator("[name=ref]").fill("TEST-001")
    page.locator("[name=amount]").fill("30")
    page.locator("#entry button.primary").tap()
    expect(page.locator("#printPreview")).to_contain_text("ไม่ได้บันทึก")
    expect(page.locator("#printPreview")).to_contain_text("30.00")
    expect(page.locator("#commit")).not_to_be_visible()
    assert not errors, errors
    page.close()
    print("PASS",browser.browser_type.name,"IndexedDB repair, preservation, blocked tab, retry and print-only")


if __name__=="__main__":
    with sync_playwright() as api, local_demo() as base:
        for engine, path in [(api.chromium, None if os.getenv("CI") else shutil.which("chromium")),
                             (api.webkit, os.getenv("PLAYWRIGHT_WEBKIT_PATH"))]:
            browser=engine.launch(executable_path=path)
            exercise(browser,api.devices["iPhone 14"],base+"journal.html")
            browser.close()
