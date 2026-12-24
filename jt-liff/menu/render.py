from playwright.sync_api import sync_playwright
from pathlib import Path
from json import dumps
base=Path(__file__).parent
items=[
('pickup','ขอรถเข้ารับ','นัดวันและเวลา','M2 17V6h12v11H8 M14 10h4l4 5v2h-2 M14 17h2 M2 17h2 M6 15a2 2 0 1 0 .01 0 M18 15a2 2 0 1 0 .01 0 M5 10h5'),
('express','เช็กค่าส่ง','ประเมินจากขนาดและน้ำหนัก','M5 4Q5 2 7 2H17Q19 2 19 4V20Q19 22 17 22H7Q5 22 5 20Z M9 7h6 M9 12h.1 M12 12h.1 M15 12h.1 M9 16h.1 M12 16h.1 M15 16h.1'),
('pack','กล่องและกันกระแทก','สอบถามขนาดและราคา','M12 2L22 7V17L12 22L2 17V7Z M2 7L12 12L22 7 M12 12V22 M7 4.5L17 9.5V14'),
('drop','ฝาก Drop-off','เช็กก่อนนำพัสดุมาฝาก','M3 13v7h18v-7 M12 2v13 M6 9l6 6 6-6'),
('hours','เวลาเปิดร้าน','สอบถามรอบตัดส่ง','M12 2a10 10 0 1 0 .01 0 M12 7v5l4 2'),
('branch','พิกัดร้าน','เปิดแผนที่สาขาสตึก','M12 22S4 14 4 10a8 8 0 1 1 16 0q0 5-8 12 M12 7a3 3 0 1 0 .01 0')]
html="""<style>body{margin:0;display:grid;grid-template-columns:repeat(3,1fr);background:#f6efec;font-family:'Noto Sans Thai'}article{margin:15px;height:813px;background:white;border-radius:58px;color:#311d24;display:flex;align-items:center;justify-content:center;flex-direction:column;position:relative}svg{width:188px;padding:54px;background:#fff1ed;color:#c51430;border-radius:105px}b{font-size:72px;margin:54px 0 8px}small{font-size:43px;opacity:.8}article:first-child{background:linear-gradient(140deg,#ed2537,#a70224);color:white}i{position:absolute;top:45px;right:55px;font:56px Arial}</style>"""
menu=dict(size=dict(width=2500,height=1686),selected=True,name='Satuek Home 6',chatBarText='เมนูส่งพัสดุ',areas=[])
for i,(key,label,detail,path) in enumerate(items):
 html+=f'<article><svg viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="{path}"/></svg><b>{label}</b><small>{detail}</small></article>'
 x=[0,833,1667,2500]
 j=i%3
 menu['areas'].append(dict(bounds=dict(x=x[j],y=i//3*843,width=x[j+1]-x[j],height=843),action=dict(type='uri',label=label,uri='https://jt-satuek-line-menu.vercel.app/?service='+key)))
(base/'menu.json').write_text(dumps(menu,ensure_ascii=False,indent=2))
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 page=b.new_page(viewport={'width':2500,'height':1686})
 page.set_content(html)
 page.evaluate('document.fonts.ready')
 page.screenshot(path=str(base/'satuek.png'))
