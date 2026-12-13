# SHIPPOP · แผนที่คำขอ

[Postman Tzz8qwkE](https://documenter.getpostman.com/view/10021496/Tzz8qwkE) · 13 ธ.ค. 2569 · 76 รายการ รวมตัวอย่าง เอกสารชนิดข้อมูลและ webhook จึงมีบางเส้นทางซ้ำ
BASE_URL ใช้เฉพาะ https://mkpservice.shippop.dev ในโปรแกรมนี้ ตารางนี้เป็นการตรวจสัญญา API จากเอกสาร ผลเรียกจริงดู README แยกต่างหาก

| # | รายการ | วิธี | Path ในเอกสาร | Body | ตัวอย่างผล | ขอบเขต |
|---|---|---|---|---|---:|---|
| 1 | 1.1 Information (single result) | GET | https://api.shippop.dev/v1/couriers/api/courier/information/:language/:courier_code | raw | 0 | อยู่นอกขั้นตอน POS |
| 2 | 1.2 Information (all results) | GET | https://api.shippop.dev/v1/couriers/api/courier/information/:language | — | 0 | CI |
| 3 | 1.3 Logo (single result) | GET | https://api.shippop.dev/v1/couriers/api/courier/image/:courier_code | — | 0 | อยู่นอกขั้นตอน POS |
| 4 | 2.1.1 Check Price - ตรวจสอบราคาค่าขนส่งทั่วไป | POST | {{BASE_URL}}/pricelist/ | raw | 2 | POS |
| 5 | 2.1.2 Check Price - ตรวจสอบราคาค่าขนส่งออนดีมาน (On Demand) | POST | {{BASE_URL}}/pricelist/ | raw | 1 | อยู่นอกขั้นตอน POS |
| 6 | 2.2.1 Public Check Price - ตรวจสอบราคาค่าขนส่งทั่วไป | POST | {{BASE_URL}}/public/pricelist/ | raw | 0 | อยู่นอกขั้นตอน POS |
| 7 | 3.1 BOOKING ORDER - สร้างรายการจัดส่ง | POST | {{BASE_URL}}/booking/ | raw | 10 | POS |
| 8 | 3.2 FULLFILLMENT - เชื่อมต่อ Fullfillment | POST | {{BASE_URL}}/booking/ | raw | 1 | อยู่นอกขั้นตอน POS |
| 9 | 3.3 CONFIRM ORDER - ยืนยันใบสั่งซื้อ | POST | {{BASE_URL}}/confirm/ | formdata | 1 | POS |
| 10 | 3.4 UPDATE ORDER - อัพเดทน้ำหนัก | POST | {{BASE_URL}}/update/ | formdata | 0 | อยู่นอกขั้นตอน POS |
| 11 | 3.5 CANCEL ORDER - ยกเลิกรายการ | POST | {{BASE_URL}}/cancel/ | raw | 1 | อยู่นอกขั้นตอน POS |
| 12 | 4.1 DROPOFF QUERY - สอบถามข้อมูลรายการ Dropoff | POST | {{BASE_URL}}/dropoff/query/ | raw | 1 | อยู่นอกขั้นตอน POS |
| 13 | 4.2 DROPOFF IMAGE - อัปโหลดรูปภาพหลักฐาน Dropoff | POST | {{BASE_URL}}/dropoff/upload-image/ | raw | 1 | อยู่นอกขั้นตอน POS |
| 14 | 4.3 DROPOFF PICKUP - สร้างรายการเข้ารับ Dropoff | POST | {{BASE_URL}}/dropoff/pickup/ | raw | 1 | อยู่นอกขั้นตอน POS |
| 15 | 5.1 TRACKING ORDER - ตรวจสอบสถานะรายการ | POST | {{BASE_URL}}/tracking/ | raw | 1 | POS |
| 16 | 5.2 TRACKING PURCHASE - เช็คสถานะใบสั่งซื้อ | POST | {{BASE_URL}}/tracking_purchase/ | formdata | 1 | CI |
| 17 | 6.1 LABEL PURCHASE - ใบปะหน้าโดย purchase | POST | {{BASE_URL}}/label/ | raw | 3 | POS |
| 18 | 6.2 LABEL TRACKING CODE - ใบปะหน้าโดย tracking code | POST | {{BASE_URL}}/label_tracking_code/ | raw | 3 | อยู่นอกขั้นตอน POS |
| 19 | 7.1 Webhook - สถานะหลักของขนส่ง | POST | {{WEBHOOK_URL}} | urlencoded | 16 | รับเหตุการณ์ภายนอก |
| 20 | 7.2 Webhook - tracking_detail รายละเอียดสถานะของขนส่ง | POST | {{WEBHOOK_URL}} | urlencoded | 8 | รับเหตุการณ์ภายนอก |
| 21 | 8.1 Call to Pickup - เรียกขนส่งเข้ารับ | POST | {{BASE_URL}}/calltopickup/ | raw | 2 | POS |
| 22 | 8.2 Call to Pickup Flash Express - เรียกขนส่ง Flash Express เข้ารับ | POST | {{BASE_URL}}/calltopickup/flash/ | raw | 1 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 23 | 8.3 Get Pickup List - แสดงรายการที่ขนส่งเข้ารับ | POST | {{BASE_URL}}/pickup/ | raw | 1 | CI |
| 24 | 8.4 Update Pickup - แก้ไขรายการเข้ารับ | POST | {{BASE_URL}}/pickup/update/ | raw | 0 | อยู่นอกขั้นตอน POS |
| 25 | 8.5 Cancel Pickup - ยกเลิกการเรียกขนส่งเข้ารับ | POST | {{BASE_URL}}/pickup/cancel/ | raw | 0 | อยู่นอกขั้นตอน POS |
| 26 | 8.6 Webhook Notify Pickup Flash | POST | {{WEBHOOK_NOTIFY_PICKUP_URL}} | raw | 0 | รับเหตุการณ์ภายนอก |
| 27 | Register - ลงทะเบียนอีเมล | POST | {{BASE_URL}}/register/ | urlencoded | 0 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 28 | CreateMemberIdentity - เพิ่มข้อมูลยืนยันตัวตน | POST | {{BASE_URL}}/identity/create/ | formdata | 0 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 29 | FetchMemberIdentity - ขอข้อมูลยืนยันตัวตน | POST | {{BASE_URL}}/identity/fetch/ | formdata | 0 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 30 | CreateBilling -  เพิ่มข้อมูลออกใบแจ้งหนี้ | POST | {{BASE_URL}}/billing/create/ | formdata | 0 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 31 | UpdateBilling - แก้ไขข้อมูลใบแจ้งหนี้ | POST | {{BASE_URL}}/billing/update/ | formdata | 0 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 32 | CreateBankAccount - เพิ่มข้อมูลบัญชีธนาคาร | POST | {{BASE_URL}}/bank/create/ | formdata | 0 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 33 | CreateBankAccount - เพิ่มข้อมูลบัญชีธนาคาร Copy | POST | {{BASE_URL}}/bank/create/ | formdata | 0 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 34 | FetchBankAccount - ข้อมูลบัญชีธนาคาร | POST | {{BASE_URL}}/bank/fetch/ | formdata | 0 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 35 | FetchMember - ขอข้อมูลสมาชิก | POST | {{BASE_URL}}/member/ | raw | 1 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 36 | 9.2.1 Generate Verify UI Link - สร้าง URL ยืนยันตัวตน | POST | {{MEMBER_SERVICE_BASE_URL}}/api/verify/gen-verify-link | raw | 0 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 37 | 9.2.2 Confirmation Info - ขอข้อมูลยืนยันลูกค้า | POST | {{MEMBER_SERVICE_BASE_URL}}/api/verify/platform-get-info | raw | 0 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 38 | 10.1 Rebate Register - ลงทะเบียน Account ขนส่ง | POST | {{BASE_URL}}/rebate/set_credential/ | raw | 0 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 39 | 10.2 Rebate Booking - สร้างรายการ | POST | {{BASE_URL}}/rebate/booking/ | raw | 0 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 40 | 11.1 Open Account - เปิดบัญชี SHIPPOP PRO | POST | {{BASE_URL}}/open_account/ | formdata | 2 | ข้อมูลบัญชี/ต้องขอสิทธิ์ |
| 41 | REPORT Delivered - รายงานการจัดส่ง | POST | {{BASE_URL}}/report-delivered/ | raw | 1 | อยู่นอกขั้นตอน POS |
| 42 | REPORT Shipment - รายงานรายละเอียดพัสดุ | POST | {{BASE_URL}}/report-shipment/ | raw | 1 | อยู่นอกขั้นตอน POS |
| 43 | REPORT COD - รายการเก็บเงินปลายทาง | POST | {{BASE_URL}}/report-cod/ | raw | 1 | POS |
| 44 | REPORT COD Summary - รายงานสรุปยอด COD รายวัน | POST | {{BASE_URL}}/report-cod/summary/ | raw | 1 | CI |
| 45 | REPORT COD Transfer - รายงานโอนเงินค่าเก็บเงินปลายทาง | POST | {{BASE_URL}}/report-cod/transfer/date/ | raw | 1 | CI |
| 46 | REPORT BILLING ORDERS - รายงานรายการที่เรียกเก็บบิล | POST | {{BASE_URL}}/report-billing-orders/ | raw | 1 | อยู่นอกขั้นตอน POS |
| 47 | Get Problem List - แสดงรายการขนส่งที่เกิดปัญหา | POST | {{BASE_URL}}/fetch-order-problem/ | raw | 1 | อยู่นอกขั้นตอน POS |
| 48 | Feedback - ตอบกลับรายการขนส่งที่เกิดปัญหา | POST | {{BASE_URL}}/update-order-problem/feedback/ | raw | 0 | อยู่นอกขั้นตอน POS |
| 49 | Create box | POST | {{BASE_URL}}/box-setting/create/ | raw | 0 | อยู่นอกขั้นตอน POS |
| 50 | Update box | POST | {{BASE_URL}}/box-setting/update/ | raw | 0 | อยู่นอกขั้นตอน POS |
| 51 | List (effective catalog) | POST | {{BASE_URL}}/box-setting/ | raw | 0 | อยู่นอกขั้นตอน POS |
| 52 | Delete box | POST | {{BASE_URL}}/box-setting/delete/ | raw | 0 | อยู่นอกขั้นตอน POS |
| 53 | Disable box (status=0) | POST | {{BASE_URL}}/box-setting/update/ | raw | 0 | อยู่นอกขั้นตอน POS |
| 54 | Clear all (Reset) | POST | {{BASE_URL}}/box-setting/reset/ | raw | 0 | อยู่นอกขั้นตอน POS |
| 55 | Seed Default | POST | {{BASE_URL}}/box-setting/seed/ | raw | 0 | อยู่นอกขั้นตอน POS |
| 56 | GET THAILAND POST OFFICE | POST | https://mkpservice.shippop.dev/postoffice/ | formdata | 0 | อยู่นอกขั้นตอน POS |
| 57 | Kerry SHOP ตรวจสอบ Promotion 19 บาท | POST | https://mkpservice.shippop.dev/check-code-available/krys/ | raw | 2 | อยู่นอกขั้นตอน POS |
| 58 | New Request | POST | [Production] /api/dropoff/popshop/nearby | raw | 0 | อยู่นอกขั้นตอน POS |
| 59 | shipment | GET | ชนิดข้อมูล | — | 0 | ต่างประเทศ |
| 60 | origin_address | GET | ชนิดข้อมูล | — | 0 | ต่างประเทศ |
| 61 | destination_address | GET | ชนิดข้อมูล | — | 0 | ต่างประเทศ |
| 62 | goods | GET | ชนิดข้อมูล | — | 0 | ต่างประเทศ |
| 63 | Get all countries | GET | {{INTER_API_URL}}/api/public/country | — | 1 | ต่างประเทศ |
| 64 | Get Price of all couriers | GET | {{INTER_API_URL}}/api/public/courier/price/:weight/:country_code | — | 1 | ต่างประเทศ |
| 65 | Get Price of all couriers | POST | {{INTER_API_URL}}/api/public/courier/price | raw | 1 | ต่างประเทศ |
| 66 | Get all coverages of courier | GET | {{INTER_API_URL}}/api/platform/coverage/courier/:courier_ref | — | 1 | ต่างประเทศ |
| 67 | Get all trackings of shipment | GET | {{INTER_API_URL}}/api/public/tracking/detail/:tracking_number | — | 1 | ต่างประเทศ |
| 68 | Get JWT Token | POST | {{INTER_API_URL}}/authen/getJWTToken | urlencoded | 1 | ต่างประเทศ |
| 69 | Create shipments | POST | {{INTER_API_URL}}/api/platform/shipment/many | raw | 1 | ต่างประเทศ |
| 70 | Calculate price summary | POST | {{INTER_API_URL}}/api/platform/order/calculate | raw | 1 | ต่างประเทศ |
| 71 | Update shipment | PUT | {{INTER_API_URL}}/api/platform/shipment/:tracking_code | raw | 1 | ต่างประเทศ |
| 72 | Create Order | POST | {{INTER_API_URL}}/api/platform/order | raw | 2 | ต่างประเทศ |
| 73 | Get Label | POST | {{INTER_API_URL}}/api/platform/order/labels | raw | 0 | ต่างประเทศ |
| 74 | Delete shipments | DELETE | {{INTER_API_URL}}/api/platform/shipment | raw | 1 | ต่างประเทศ |
| 75 | Webhook | POST | {{WEBHOOK_URL}} | formdata | 7 | รับเหตุการณ์ภายนอก |
| 76 | Set Webhook Url | POST | {{INTER_API_URL}}/api/platform/webhook | raw | 0 | ต่างประเทศ |
