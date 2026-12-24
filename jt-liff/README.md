# J&T Home สตึก @699pewdz

Vercel ใช้ jt-liff เป็น root แยกจากระบบบัญชีหน้าร้าน รัน node --test test.mjs เพื่อทดสอบแบบจำลอง

- ใช้ปุ่ม URI เปิด https://jt-satuek-line-menu.vercel.app/ หรือเติม ?service=pickup, pack, express, drop, hours หรือ branch ทีละค่า เปิดแชตผ่าน oaMessage ให้ผู้ใช้กดส่งเอง ข้อมูลร่างอยู่ใน URL ตอนเปิด LINE
- ใน LINE Developers เลือก LINE Login ของร้าน ตั้ง LIFF endpoint เป็น https://jt-satuek-line-menu.vercel.app/ และตั้ง LIFF_ID ใน Vercel จากนั้น deploy ใหม่ ใช้ https://liff.line.me/{LIFF_ID} ในเมนู
- สำหรับแชตเดิม ให้เพิ่ม rules.mjs ในตัวตอบเดิมก่อนข้อความทั่วไป หรือใช้คีย์เวิร์ดใน OA Manager เลือกผู้ตอบเพียงระบบเดียว
- /api/webhook เป็นตัวเลือกสำหรับบัญชีที่ไม่มีระบบอื่นรับ event เท่านั้น ตอบเฉพาะคำตรงและ postback oa=jt&do=pickup เป็นต้น ข้ามรายละเอียดให้พนักงานตอบ อย่าแทนที่ webhook ที่ทำงานอื่น ตั้ง JT_LINE_SECRET, JT_LINE_TOKEN และ JT_BOT_ID (ค่า destination ของ Messaging API) ใน Vercel แล้ว deploy และ Verify ก่อนเปิดใช้ ห้ามใส่ค่าลับใน Git
- ตรวจเวลาเปิดและพิกัดจาก Kit.patch กับร้านก่อนผูกเมนูจริง ทดสอบกดและพิมพ์ใน LINE ให้ตอบเพียงหนึ่งครั้ง

### ลงทะเบียนผ่าน LINE Login Server API
ใช้ Node 22 ขึ้นไป ตั้ง JT_LOGIN_ACCESS_TOKEN แบบชั่วคราวในสภาพแวดล้อมส่วนตัวของผู้ดูแล LINE Login ของร้านเท่านั้น จากนั้นรัน `node register.mjs` แล้วลบตัวแปรออก ห้ามส่ง Token ผ่านแชต สคริปต์ตรวจ endpoint เดิมก่อนสร้างแอป ใช้ค่า LIFF_ID ที่ได้ใน Vercel และ deploy ใหม่ ตรวจสถานะ Published ของช่องก่อนให้ลูกค้าใช้

### ริชเมนู 6 ช่อง
ใช้รูป menu/satuek.png กับเทมเพลต 3 คอลัมน์ 2 แถว ตั้งปุ่มเป็นลิงก์ตาม menu/links.txt โดยเรียงซ้ายไปขวาจากแถวบน รูปนี้เปิดเว็บได้โดยตรงก่อนมี LIFF ID

สำหรับ Messaging API ตั้ง JT_LINE_TOKEN ใน environment ส่วนตัวของผู้ดูแล รัน `node menu/install.mjs` เพื่อตรวจบัญชีและ validate ก่อน ตรวจเมนูใน OA Manager ด้วย เพราะเมนูจาก Manager อาจไม่ปรากฏผ่าน API และเมนู API มีลำดับความสำคัญสูงกว่า เมื่อพร้อมใช้ `node menu/install.mjs --apply` เพื่อสร้างและแสดงเมนูเริ่มต้นแก่ลูกค้า ระบบหยุดหากมีเมนูเริ่มต้นผ่าน API อยู่แล้ว ไม่แก้ webhook หรือเมนูรายบุคคล
