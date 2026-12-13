# SMART PARCEL PRO • SHIPPOP B-3703

## Python Sandbox ต่อจาก PR #1

- ใช้ branch codex/shippop-sandbox-b3703 ที่มีอยู่ และตรวจ PHP เดิมกับ schema 9 ตาราง แยกการทดลองจากยอดขายและข้อมูลพัสดุเดิม
- [GitHub Actions](https://github.com/Metmetza88/courier-management-system/actions/runs/49170963155) ตรวจสมาชิกและราคา 10400 ไป 10500 น้ำหนัก 1 กก. ผ่านจาก Secrets ของรีโป พบ EMST, SPX, DHL, KRYX, FLE ผลจำกัดเฉพาะเส้นทาง ไม่พบ J&T ในคำตอบนี้
- เพิ่ม Python bridge สำหรับราคา จอง ยืนยัน ตรวจเลข ติดตาม และ PDF 4×6 นิ้ว พร้อมแถบ Sandbox ไม่เปิดชำระเงินจริง ใช้คีย์และอีเมลจาก Secrets เท่านั้น ไม่ส่งรายงานราคาหรือข้อมูลบัญชีไปยัง log
- ผ่าน unit test 29 รายการกับ pypdf 7.3.1 รวมกรณีราคาเปลี่ยน บัญชีไม่ตรง การกันคำขอที่ไม่อนุญาต และขนาดฉลาก การจองและยืนยันในชุดนี้ใช้ fixture
- ถัดไปเชื่อม PHP กับข้อมูลสาขา เก็บยอดด้วยจำนวนเต็มสตางค์ ตรวจสิทธิ์และทดสอบในฐานแยก

## ต่อจากหน้า Smart Parcel Pro ใน PR #3

- ใช้หน้า Admin/smart_parcel.php และตาราง shippop_orders จาก ea90cde ที่ต่อกับ Python ของ PR #2 โดยตรง ไม่เพิ่มหน้าหรือตารางซ้ำ ผลตรวจเฉพาะ JNTP และ JNTD [ยังไม่มีเรต](https://github.com/Metmetza88/courier-management-system/actions/runs/49171241018)
- เตรียมทดสอบหนึ่งกล่องกับ Sandbox ผ่าน MySQL ชั่วคราวใน GitHub Actions จำกัดเฉพาะ push จาก ea90cde ครั้งแรก ไม่จ่ายเงิน ไม่เรียกรถ ไม่พิมพ์ข้อมูลบัญชี ราคา เลขขนส่งหรือ PDF ลง log รอผลคู่ค้า

## ตรวจ EMS Sandbox และแก้การอ่าน PDF

- [Actions 49172055267](https://github.com/Metmetza88/courier-management-system/actions/runs/49172055267) ผ่าน member, ราคา EMST, booking, สถานะยืนยัน, tracking, เลขขนส่ง และยอด MySQL ชั่วคราว ล้มเหลวที่แปลงฉลาก ไม่ได้จ่ายเงินหรือเรียกรถ
- จำลองข้อผิดพลาดได้กับ PDF จากตัวอย่าง Postman ข้อ 6.1 พบ pypdf 7 ไม่ให้แก้หน้าเอกสารของ Reader โดยตรง แก้ให้แนบกับ Writer ก่อน ทดสอบเอกสารตัวอย่างและหน้าเอกสารที่มีภาพวาดหมุนแล้วผ่าน 288×432 จุดพร้อมคำเตือน Sandbox
- ปิดการเขียนของ workflow เปลี่ยนเป็นค้นเฉพาะรายการทดสอบเดิมจากรายงานเพื่ออ่านฉลาก ห้ามจอง EMS ซ้ำ

## ตรวจซ้ำหลังแก้ฉลาก

- [อ่านรายงาน EMS แบบไม่เขียน](https://github.com/Metmetza88/courier-management-system/actions/runs/49172300501) ผ่านตรวจสมาชิก แต่ report-shipment ตอบปฏิเสธ จึงไม่สามารถระบุฉลากเดิมได้ ไม่จอง EMS ซ้ำ
- ทดสอบ Flash เฉพาะ FLE หนึ่งกล่องบนเส้นทางเดียวกันผ่าน workflow แบบครั้งเดียวจาก e26a4f8 ตรวจข้อความ Sandbox เพิ่มบน PDF รอผลจริงก่อนสรุป

## ยืนยัน Flash และเพิ่มปุ่มตรวจบัญชีในหน้าเดิม

- [Flash 49172415757](https://github.com/Metmetza88/courier-management-system/actions/runs/49172415757) ผ่านครบ รวม PDF จากคู่ค้า 4×6 นิ้วพร้อมคำเตือน และยอดกำไรใน MySQL ชั่วคราว ปิดและนำตัวรันแบบเขียนครั้งเดียวออกแล้ว ไม่เปิดจองจาก workflow ปกติ
- เพิ่มปุ่มตรวจสมาชิกและกรอกเส้นทางตัวอย่างใน Admin/smart_parcel.php ของ PR #3 ใช้ Python socket และสิทธิ์สาขาเดิม ไม่สร้าง Dashboard ซ้ำ
- ชุดทดสอบ PHP + Unix socket + Python + MariaDB ผ่านใน Chromium ที่ 390 และ 1280 พิกเซลด้วย transport จำลอง เพิ่มใน CI พร้อมทดสอบสิทธิ์ตรวจสมาชิก
- ค้างการยืนยันสิทธิ์ J&T และฉลาก EMS หลังแก้ตัวแปลง ยังไม่ได้ลงระบบบน staging ของร้านหรือใช้ฐานจริง ดู TEST-REPORT.md
