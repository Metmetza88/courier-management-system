"""Only for the loopback test fixture. Never send to an external service."""
from datetime import datetime, timedelta, timezone
import os
import secrets
import shutil
from playwright.sync_api import sync_playwright, expect

url = "http://127.0.0.1:55237"
ref = "J-" + secrets.token_hex(5).upper()
today = datetime.now(timezone(timedelta(hours=7))).date().isoformat()


def session(browser, account):
    page = browser.new_page(viewport={"width":390, "height":840}, has_touch=True)
    r = page.request.post(url+"/server/api.php?function_code=login",
        form={"email":account if account=="admin" else account+"@test.invalid", "password":"test-login"})
    assert r.text().strip()=="admin"
    page.goto(url+"/Admin/journal.php")
    return page


def send(page, action, branch=101, status=200, **extra):
    response=page.request.post(url+"/server/parcel.php",
        headers={"X-Parcel-Token":page.locator("meta[name=parcel-token]").get_attribute("content")},
        data={"action":"journal_"+action,"branch_id":branch,**extra})
    assert response.status==status, (action,response.status,status)
    return response.json()


def records(page, branch=101):
    return {r["ref"]:r for r in send(page,"day",branch,day=today)["data"]["items"]}


def api_checks(browser):
    north,second,south,peer,owner=[session(browser,n) for n in ["north","north","south","team","admin"]]
    assert north.request.post(url+"/server/parcel.php",data={"action":"journal_branches"}).status==403
    assert len(send(north,"branches")["data"]["branches"])==1
    assert len(send(owner,"branches")["data"]["branches"])==2
    item=dict(kind="power",ref=ref,amount=81250,fee=1200,cost=150,discount=100)
    send(south,"add",status=403,item=item)
    send(south,"day",status=403,day=today)
    send(north,"add",status=422,item=dict(item,amount=False))
    send(north,"add",item=item)
    assert send(second,"add",status=422,item=item)["error"]=="duplicate"
    assert records(second)[ref]["amount"]==81250 and records(second)[ref]["can_void"]
    assert not records(peer)[ref]["can_void"]
    assert ref not in records(south,202)
    send(peer,"void",status=403,ref=ref)
    send(south,"void",status=403,ref=ref)
    send(south,"add",202,item=item)
    send(owner,"void",ref=ref)
    send(north,"void",status=403,ref=ref)
    assert records(second)[ref]["voided"] and not records(south,202)[ref]["voided"]
    print("PASS journal API, CSRF, duplicate and branch/staff isolation across 5 sessions")
    return north, second


if __name__=="__main__":
    with sync_playwright() as api:
        browser=api.chromium.launch(executable_path=None if os.getenv("CI") else shutil.which("chromium"))
        first,second=api_checks(browser)
        from journal_mobile import add
        ref2=ref+"-VIEW"
        add(first,ref2)
        second.reload()
        expect(second.locator("#records")).to_contain_text(ref2)
        assert records(second)[ref2]["amount"]==12625
        print("PASS manual bill saved via PHP and reloaded in a second session")
        browser.close()
