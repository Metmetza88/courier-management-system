"""Run once on the disposable stack, after journal_browser.py."""
import os
import shutil
from playwright.sync_api import sync_playwright, expect
from journal_browser import session, send, records


def event(page, branch=101, status=200, **details):
    return send(page, "event", branch, status, event=details)


def check(browser):
    hq = session(browser, "admin")
    staff = session(browser, "north")
    south = session(browser, "south")
    start = dict(type="activate",ref="OPEN-A",amount=490000,package="software",
                 system_bp=1500,referral_bp=0,referrer_id=None)
    event(staff,status=403,**start)
    send(staff,"partner",202,403)
    event(hq,status=422,**dict(start,referrer_id=101))
    event(hq,status=422,**dict(start,referrer_id=202))
    panel = hq.locator("#partner")
    panel.locator("summary").click()
    panel.locator("[name=paid]").fill("4900")
    panel.locator("[name=system]").fill("15")
    panel.locator("[name=reference]").fill("OPEN-A")
    panel.locator("[type=checkbox]").check()
    hq.on("dialog",lambda dialog:dialog.accept())
    panel.locator("form button").click()
    expect(hq.locator("#status")).to_contain_text("OPEN-A")
    event(hq,status=422,**dict(start,ref="OPEN-B"))
    event(hq,202,**dict(start,ref="OPEN-C",referrer_id=101,referral_bp=1000))
    def account():
        return send(staff,"partner")["data"]
    assert account()["payable"]==49000 and "history" not in account()
    assert send(south,"partner",202)["data"]["payable"]==0
    event(hq,type="payout",ref="PAID-A",amount=20000)
    assert event(hq,status=422,type="payout",ref="PAID-A",amount=20000)["error"]=="duplicate"
    event(hq,status=422,type="payout",ref="OVER-A",amount=29001)
    assert account()["payable"]==29000
    item=dict(ref="SHIP-FEE-A",kind="FLE",amount=6500,cost=4500,fee=0,discount=0)
    assert send(staff,"add",item=item,accepted_bp=0,status=422)["error"]=="rate_changed"
    assert item["ref"] not in records(staff)
    send(staff,"add",item=item,accepted_bp=1500)
    assert account()["due"]==300
    event(hq,type="rate",ref="RATE-A",system_bp=2500)
    assert records(staff)[item["ref"]]["system_bp"]==1500
    event(hq,type="collection",ref="COLLECT-A",amount=200)
    event(hq,type="collection",ref="COLLECT-B",amount=101,status=422)
    assert account()["due"]==100
    send(staff,"void",ref=item["ref"])
    assert account()["due"]==-200
    send(staff,"add",item=dict(item,ref="SHIP-FEE-B"),accepted_bp=2500)
    assert account()["due"]==300
    send(staff,"add",item=dict(item,ref="SHIP-LOSS",cost=7000),accepted_bp=2500)
    assert account()["due"]==300
    staff.reload()
    staff.locator("#partner summary").click()
    expect(staff.locator("#partner form")).to_have_count(0)
    expect(staff.locator("#partner")).to_contain_text("290.00")
    print("PASS partner activation, branch privacy, fees, referrals, rate changes, credits and partial entries")


if __name__=="__main__":
    with sync_playwright() as api:
        browser=api.chromium.launch(executable_path=None if os.getenv("CI") else shutil.which("chromium"))
        check(browser)
        browser.close()
