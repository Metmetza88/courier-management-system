"""Use blank PDF bytes and fixture text only. No provider call, booking or printer."""
from io import BytesIO
import os
from pathlib import Path
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect
from pypdf import PdfWriter

from mobile_demo import local_demo


def blank():
    writer = PdfWriter()
    writer.add_blank_page(288, 432)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def select(page, data, name='original.pdf'):
    page.locator('#labelFile').set_input_files({'name':name, 'mimeType':'application/pdf','buffer':data})


def exercise(browser, profile, url):
    page = browser.new_page(**profile)
    page.set_default_timeout(8000)
    errors, traffic = [], []
    page.on('pageerror', lambda e:errors.append(str(e)))
    page.on('request', lambda r:traffic.append((r.method, r.url)))
    page.goto(url+'#parcel')
    expect(page.locator('#desk')).to_be_visible()
    expect(page.locator('#bookedLink')).to_be_hidden()
    expect(page.locator('#samplePrint')).to_be_hidden()
    expect(page.locator('#pickLabel')).to_be_visible()
    expect(page.locator('#kind')).to_have_value('')
    page.locator('#labelPanel summary').tap()
    expect(page.locator('#activationText')).to_contain_text('Production')
    page.locator('#copyRequest').tap()
    expect(page.locator('#copyStatus')).to_contain_text('Market ID')
    page.locator('#labelPanel summary').tap()
    for invalid in (b'<html>not a label</html>',b'%PDF-1.4\nSANDBOX - TEST ONLY - DO NOT SHIP\n%%EOF',
                    b'%PDF-1.4\n/JavaScript\n%%EOF', b'%PDF-1.4\ntruncated'):
        select(page, invalid)
        expect(page.locator('#labelError')).not_to_be_empty()
        expect(page.locator('#openLabel')).to_be_hidden()
    data = blank()
    select(page,data,'sandbox-shippop.pdf')
    expect(page.locator('#labelError')).to_contain_text('ทดสอบ')
    select(page, data, 'document-'+'x'*80+'.pdf')
    expect(page.locator('#openLabel')).to_be_visible()
    for width in (320,390,768,1280,390):
        page.set_viewport_size({'width':width,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),width
    origin = page.locator('#openLabel').get_attribute('href')
    assert origin.startswith('blob:')
    assert page.locator('#openLabel').get_attribute('rel')=='noopener noreferrer'
    if browser.browser_type.name=='chromium' and page.evaluate('navigator.pdfViewerEnabled'):
        with page.context.expect_page() as result:
            page.locator('#openLabel').tap()
        view=result.value
        view.wait_for_load_state('load')
        assert view.url==origin and view.evaluate('window.opener===null')
        view.close()
    with page.expect_download() as download:
        page.locator('#saveLabel').click()
    assert Path(download.value.path()).read_bytes()==data
    page.locator('#clearLabel').tap()
    expect(page.locator('#openLabel')).not_to_have_attribute('href',origin)
    assert page.evaluate('url=>fetch(url).then(()=>false,()=>true)',origin)
    select(page,data)
    expect(page.locator('#openLabel')).to_be_visible()
    page.locator('#kind').select_option('FLE')
    page.locator('#tracking').fill('TEST000000')
    page.locator('[name=amount]').fill('75.25')
    page.locator('#entry .primary').tap()
    expect(page.locator('#problem')).to_contain_text('เลขทดสอบ')
    page.locator('#tracking').fill('ab 123456789 cd')
    page.locator('#tracking').press('Enter')
    expect(page.locator('[name=amount]')).to_be_focused()
    page.locator('[name=cost]').fill('50')
    page.locator('#tender').fill('70')
    expect(page.locator('#changeTitle')).to_have_text('ขาดอีก')
    expect(page.locator('#change')).to_contain_text('5.25')
    page.locator('#entry .primary').tap()
    expect(page.locator('#problem')).to_contain_text('ไม่ครบ')
    page.locator('#tender').fill('100')
    expect(page.locator('#change')).to_contain_text('24.75')
    page.locator('#entry .primary').tap()
    expect(page.locator('#review')).to_contain_text('AB123456789CD')
    page.locator('#commit').tap()
    expect(page.locator('#profit')).to_contain_text('25.25')
    expect(page.locator('#labelActions')).to_be_hidden()
    expect(page.locator('#tracking')).to_have_value('')
    expect(page.locator('#tender')).to_have_value('')
    page.locator('#quickPrint').tap()
    expect(page.locator('#printPreview')).to_contain_text('AB123456789CD')
    expect(page.locator('#printPreview')).not_to_contain_text('25.25')
    expect(page.locator('#printPreview')).to_contain_text('หรือใบปะหน้าขนส่ง')
    page.locator('#printPreview .quiet').tap()
    page.reload()
    expect(page.locator('.billEntry')).to_contain_text('89CD')
    expect(page.locator('.billEntry')).not_to_contain_text('AB123456789CD')
    page.locator('#kind').select_option('FLE')
    page.locator('#tracking').fill('AB123456789CD')
    page.locator('[name=amount]').fill('80')
    page.locator('#entry .primary').tap()
    page.locator('#commit').tap()
    expect(page.locator('#status')).to_contain_text('ถูกบันทึกแล้ว')
    expect(page.locator('#profit')).to_contain_text('25.25')
    page.locator('#home').tap()
    expect(page.locator('#pickLabel')).to_be_hidden()
    expect(page.locator('#tracking')).to_be_hidden()
    expect(page.locator('[name=ref]')).to_be_visible()
    page.locator('#bookedLink').tap()
    expect(page.locator('#tracking')).to_have_value('')
    saved=page.evaluate("""async()=>{const store=await (await import('./journal-store.js')).deviceStore()
        const all=await store.get();store.close();return all}""")
    assert len(saved)==1
    assert set(saved[0])=={'ref','kind','tracking','amount','cost','fee','discount','system_bp','day','created','voided'}
    assert saved[0]['tracking']=='AB123456789CD'
    assert all(method=='GET' and '123456789' not in path and 'original.pdf' not in path
               and (urlsplit(path).netloc==urlsplit(url).netloc or path.startswith('blob:'))
               for method,path in traffic)
    page.close()
    page=browser.new_page(**profile)
    page.add_init_script("""Object.defineProperty(window,'indexedDB',{get(){throw Error('blocked')}})""")
    page.goto(url+'#parcel')
    expect(page.locator('#retry')).to_be_visible()
    expect(page.locator('#desk')).to_be_hidden()
    select(page,data)
    expect(page.locator('#openLabel')).to_be_visible()
    page.close()
    assert not errors, errors
    print('PASS',browser.browser_type.name,'original PDF bytes, local tracking, change, duplicate, recovery')


if __name__=='__main__':
    with sync_playwright() as api, local_demo() as base:
        for engine, path in [(api.chromium, None if os.getenv('CI') else shutil.which('chromium')),
                             (api.webkit, os.getenv('PLAYWRIGHT_WEBKIT_PATH'))]:
            browser=engine.launch(executable_path=path)
            exercise(browser,api.devices['iPhone 14'],base+'journal.html')
            browser.close()
