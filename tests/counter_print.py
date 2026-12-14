"""Real Chromium PDF layout checks. No physical printer or carrier call."""
from io import BytesIO
import os
import shutil
from playwright.sync_api import sync_playwright, expect
from pypdf import PdfReader

from journal_mobile import add
from mobile_demo import local_demo


def paper(page, width_mm, height_mm):
    expect(page.locator("#printPreview .primary")).to_be_enabled()
    data = page.pdf(prefer_css_page_size=True, display_header_footer=False)
    reader = PdfReader(BytesIO(data))
    assert len(reader.pages) == 1
    box = reader.pages[0].mediabox
    for pt, mm in [(box.width, width_mm), (box.height, height_mm)]:
        assert abs(float(pt) * 25.4 / 72 - mm) < 1
    return reader.pages[0].extract_text()


def check_print(browser, url):
    page = browser.new_page(viewport={"width":390,"height":844}, has_touch=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url+"#print")
    expect(page.locator("#printPreview")).to_be_visible()
    for key, w, h in [("roll58",58,130), ("roll80",80,125), ("a4",210,297)]:
        page.locator("#printPreview select").select_option(key)
        text = paper(page,w,h)
        assert "DEMO" in text and "68.00" in text and "ต้นทุน" not in text and "กำไร" not in text
    page.locator("#printPreview .quiet").tap()
    expect(page.locator("#count")).to_contain_text("0 รายการ")
    add(page, "SHOP-001", True)
    page.locator("#quickPrint").tap()
    text = paper(page,80,125)
    assert "SHOP-001" in text and "70.25" in text and "40.00" not in text and "30.25" not in text
    page.locator("#printPreview .quiet").tap()
    page.locator(".billEntry").tap()
    page.locator("#slip").tap()
    assert "SHOP-001" in paper(page,80,125)
    page.locator("#printPreview .quiet").tap()
    page.locator("#review [data-close]").tap()
    page.locator("#dailyPrint").tap()
    text = paper(page,210,297)
    assert "30.25" in text and "40.00" in text and "Flash Express" in text
    page.locator("#printPreview .quiet").tap()
    page.locator("#partner summary").tap()
    expect(page.locator("#partner b")).to_contain_text("490.00")
    page.locator("#shareRate").fill("15")
    page.locator("[name=ref]").fill("SHOP-002")
    page.locator("[name=amount]").fill("65")
    page.locator("[name=cost]").fill("45")
    expect(page.locator("#net")).to_contain_text("17.00")
    page.locator("#entry button.primary").tap()
    page.locator("#commit").tap()
    expect(page.locator("#profit")).to_contain_text("47.25")
    page.locator("#quickPrint").tap()
    text=paper(page,80,125)
    assert "65.00" in text and "17.00" not in text and "3.00" not in text
    page.locator("#printPreview .quiet").tap()
    page.locator("#dailyPrint").tap()
    text=paper(page,210,297)
    assert "47.25" in text and "3.00" in text
    assert not errors, errors
    page.close()
    print("PASS sample, saved slip, reprint, cost privacy, 58/80 mm and A4 reports")


if __name__=="__main__":
    with sync_playwright() as api, local_demo() as base:
        browser=api.chromium.launch(executable_path=None if os.getenv("CI") else shutil.which("chromium"))
        check_print(browser,base+"journal.html")
        browser.close()
