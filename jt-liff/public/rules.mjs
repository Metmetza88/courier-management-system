// J&T Home, Satuek. Only handle one-to-one events after the server verifies the channel and signature.
export const rules = [
  {
    key:'drop', keywords:['สอบถาม Drop-off','สอบถาม Drop off','สอบถาม Dropoff','Drop off','ดรอปออฟ','Drop-off J&T'],
    text:'📦 จะนำพัสดุมา Drop-off ใช่ไหมครับ? แจ้งชื่อแอปและขนส่งที่ระบุในแอปได้เลยครับ\nร้านจะเช็กให้ว่าฝากที่สาขานี้ได้ไหม ยังไม่ต้องส่งรูปใบปะหน้าหรือบาร์โค้ดครับ'
  },
  {
    key:'pickup', keywords:['ขอรถเข้ารับ','ขอรถ','รถเข้ารับ','ขอเรียกรถเข้ารับ','นัดรับพัสดุ'],
    text:'🚚 ขอเช็กรอบรถให้ครับ แจ้งย่านหรือหมู่บ้าน จำนวนกล่อง และวันเวลาที่สะดวก\nตัวอย่าง “ขอรถ ตลาดสตึก | 3 | พรุ่งนี้ช่วงบ่าย”\nรอร้านยืนยันพื้นที่ ค่าบริการ และรอบรถก่อนนะครับ'
  },
  {
    key:'hours', keywords:['เวลาเปิดร้าน','เวลาเปิดปิด','เวลาเปิด-ปิด','เวลาเปิด–ปิด','ปิดกี่โมง','ร้านเปิดกี่โมง','เวลาทำการ','เวลาเปิด','เวลาปิดร้าน'],
    text:'🕣 ร้านเปิดปกติ 08.30–17.30 น. ครับ\nถ้าต้องการให้พัสดุออกวันนี้ แจ้งชื่อขนส่งและเวลาที่จะแวะมาได้เลยครับ ร้านจะช่วยเช็กรอบรถให้'
  },
  {
    key:'express', keywords:['เช็กค่าส่ง','เช็คค่าส่ง','ค่าส่ง','เช็กค่าส่งและโปร','เช็คค่าส่งและโปร','ส่งด่วน'],
    text:'ขอรหัสไปรษณีย์ปลายทาง น้ำหนักโดยประมาณ และขนาดกล่อง กว้าง × ยาว × สูง (ซม.) ครับ\nร้านจะประเมินค่าส่งให้ก่อน ยอดจริงยืนยันหลังชั่งและวัดที่ร้านครับ'
  },
  {
    key:'pack', keywords:['สอบถามกล่องและกันกระแทก','กล่องและกันกระแทก','สอบถามกล่อง','อุปกรณ์แพ็ค'],
    text:'ส่งของอะไรครับ? แจ้งขนาดของ กว้าง × ยาว × สูง (ซม.) จำนวนชิ้น และบอกว่าแตกง่ายไหม ร้านจะแนะนำกล่องกับวัสดุกันกระแทก พร้อมเช็กราคาให้ครับ'
  },
  {
    key:'branch', keywords:['ขอพิกัดร้าน','ที่ตั้งร้าน','ร้านอยู่ไหน','พิกัดร้าน','ขอแผนที่'],
    text:'📍 J&T Home สาขาซอยโรงพยาบาลสตึก\nเข้าซอยแล้วมองหาป้ายแดง ร้านอยู่เยื้องคลินิกรักษาสัตว์ครับ\nhttps://share.google/O9QsAsgM8asZfOO8v'
  }
];
const norm = s => s.normalize('NFKC').trim().toLowerCase()
  .replace(/[‐‑‒–—−]/gu,'-').replace(/\s*-\s*/gu,'-').replace(/\s+/gu,' ');
const byWord = new Map(), byKey = new Map();
for (const rule of rules) {
  byKey.set(rule.key, rule);
  for (const w of rule.keywords) {
    const old = byWord.get(norm(w));
    if (old && old!==rule) throw new Error('Conflicting J&T keyword '+w);
    byWord.set(norm(w),rule);
  }
}
export function jtReply(id,event) {
  if (id!=='jt' || !event || event.mode==='standby' ||
      (event.source && event.source.type!=='user')) return;
  let rule;
  if (event.type==='message' && event.message?.type==='text' && typeof event.message.text==='string') {
    rule = byWord.get(norm(event.message.text));
  } else if (event.type==='postback' && typeof event.postback?.data==='string') {
    const p = new URLSearchParams(event.postback.data);
    if (p.size===2 && p.get('oa')==='jt' && p.has('do')) rule=byKey.get(p.get('do'));
  }
  if (rule) return {type:'text',text:rule.text};
}
