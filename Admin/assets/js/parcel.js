'use strict'
const el = id => document.getElementById(id)
const baht = n => n == null ? '–' : Number(n).toLocaleString('th-TH', {minimumFractionDigits:2,maximumFractionDigits:2})
const node = (tag,text) => {
  const item=document.createElement(tag)
  item.textContent=text
  return item
}
const phases = {
  booking:'กำลังจอง', booking_unknown:'ยังไม่ทราบผลจอง ห้ามจองซ้ำ ให้ตรวจสอบกับ SHIPPOP',
  rejected:'จองไม่สำเร็จ', booked:'รอยืนยัน', prepaid:'ต้องชำระล่วงหน้า ระบบนี้ไม่รับชำระ',
  confirming:'กำลังยืนยัน', confirm_unknown:'รอตรวจผลยืนยัน ห้ามยืนยันซ้ำ',
  confirmed:'ยืนยันแล้ว', cancelled:'ยกเลิกแล้ว', courier_rejected:'ขนส่งปฏิเสธรายการ'
}
const errors = {
  forbidden:'สิทธิ์ไม่ถูกต้อง โปรดเข้าสู่ระบบใหม่', invalid_input:'กรุณาตรวจข้อมูล ที่อยู่ โทรศัพท์ และจำนวนเงิน',
  backend_offline:'ยังเชื่อมต่อ Python Backend ไม่ได้', missing_secrets:'ยังตั้งค่า Secrets ไม่ครบ',
  invalid_sandbox_url:'ตรวจที่อยู่ SHIPPOP ให้ตรงกับ Sandbox ก่อนเชื่อมต่อ',
  reads_disabled:'ยังไม่เปิดตรวจราคา', writes_disabled:'ยังไม่เปิดการจองและยืนยัน',
  invalid_response:'ข้อมูลตอบกลับไม่ครบ โปรดตรวจสอบสถานะก่อนทำรายการใหม่',
  rejected:'SHIPPOP ปฏิเสธคำขอ', courier_rejected:phases.courier_rejected,
  invalid_key:'SHIPPOP ไม่ยอมรับคีย์ Sandbox', duplicate:'ใบเสนอราคานี้ถูกใช้แล้ว',
  price_changed:'ต้นทุนเปลี่ยน กรุณาเช็กราคาใหม่', tracking_mismatch:'เลขขนส่งไม่ตรงกับใบสั่งซื้อ',
  expired:'ใบเสนอราคาหมดอายุหรือข้อมูลเปลี่ยน กรุณาเช็กราคาใหม่',
  transport:'เชื่อมต่อขัดข้อง กรุณาตรวจสอบสถานะก่อนทำรายการใหม่',
  confirm_unknown:phases.confirm_unknown, invalid_state:'สถานะหรือราคาเปลี่ยน โปรดตรวจรายการอีกครั้ง'
}
let current, busy=false, writes=false
function notice(text) {
  el('message').hidden=!text
  el('message').textContent=text
}
async function request(action,body={}) {
  const response=await fetch('../server/parcel.php',{
    method:'POST',headers:{'Content-Type':'application/json','X-Parcel-Token':document.querySelector('meta[name=parcel-token]').content},
    body:JSON.stringify({...body,action})
  })
  if (action==='label' && response.ok && response.headers.get('content-type')?.startsWith('application/pdf')) {
    const url=URL.createObjectURL(await response.blob())
    const link=node('a','')
    link.download='shippop-4x6.pdf'
    link.href=url
    link.click()
    setTimeout(()=>URL.revokeObjectURL(url),60000)
    return
  }
  const result=await response.json()
  if (!result.ok) throw new Error(result.error)
  return result.data
}
async function run(task) {
  if (busy) return
  busy=true
  document.querySelector('main').inert=true
  notice('กำลังตรวจสอบ…')
  try {
    notice(await task() || '')
  } catch (e) {
    notice(errors[e.message] || (/^http_\d+/.test(e.message) ? 'SHIPPOP ตอบ HTTP '+e.message.split('_')[1] : 'เกิดข้อผิดพลาด โปรดตรวจรายการก่อนทำซ้ำ'))
  } finally {
    document.querySelector('main').inert=false
    busy=false
  }
}
function showOrder(o) {
  const card=node('article','')
  const text=(tag,value)=>card.append(node(tag,value))
  text('h3',o.branch_name+' · '+o.courier_code+' · '+phases[o.phase])
  text('small',o.created_at+' · อ้างอิง '+o.ref)
  if(o.purchase_id) text('p','ใบสั่งซื้อ '+o.purchase_id+' · SHIPPOP '+o.tracking_code+' · เลขขนส่ง '+(o.courier_tracking_code || 'ยังไม่ได้รับ'))
  text('p','ราคาเสนอ '+baht(o.quoted_cost)+' · ต้นทุนจอง '+baht(o.cost)+' · ค่าบริการ '+baht(o.service_fee)+' · รายได้ '+baht(o.revenue)+' · กำไร '+baht(o.profit))
  if(o.order_status) text('p','สถานะขนส่ง '+o.order_status+' · อัปเดต '+o.updated_at)
  function action(label,action) {
    const btn=node('button',label)
    btn.onclick=()=>run(async()=>{
      if(action==='confirm' && !window.confirm('ยืนยัน '+o.tracking_code+' ต้นทุน '+baht(o.cost)+' บาท ใน Sandbox หรือไม่?')) return
      const params={branch_id:o.branch_id,ref:o.ref}
      if(action==='confirm') params.accepted_cost=o.cost
      if(action==='label') return request(action,params)
      let result
      try { result=await request(action,params) } finally { await dashboard() }
      return result.phase ? phases[result.phase] : 'สถานะขนส่ง '+result.order_status
    })
    card.append(btn)
  }
  if(writes && o.phase==='booked') action('ยืนยัน '+baht(o.cost)+' บาท','confirm')
  if(['confirm_unknown','confirming'].includes(o.phase)) action('ตรวจผลใบสั่งซื้อ','reconcile')
  if(o.tracking_code) action('ติดตาม','track')
  if(o.phase==='confirmed') action('ใบปะหน้า 4×6 นิ้ว','label')
  el('history').append(card)
}
async function dashboard() {
  const data=await request('dashboard')
  writes=data.writes && data.reads
  el('availability').textContent=!data.reads ? 'ยังไม่เปิดเชื่อมต่อ Sandbox ในเครื่องนี้' :
    writes ? 'ตั้งค่าให้จองและยืนยันใน Sandbox ได้ · ตรวจบัญชีก่อนเริ่ม' : 'โหมดตรวจราคา · ปิดการจองและยืนยัน'
  const selected=el('branch').value
  el('summary').replaceChildren()
  el('branch').replaceChildren()
  for(const b of data.branches) {
    const tr=node('tr','')
    for(const value of [b.branch_name,b.shipments,baht(b.cost),baht(b.fees),baht(b.revenue),baht(b.profit)]) tr.append(node('td',value))
    el('summary').append(tr)
    el('branch').add(new Option(b.branch_name,b.branch_id,false,String(b.branch_id)===selected))
  }
  if(selected!==el('branch').value) invalidate()
  el('check').disabled=!data.reads || !data.branches.length
  el('verify').disabled=el('check').disabled
  el('book').disabled=!writes
  el('history').replaceChildren()
  data.orders.forEach(showOrder)
  if(!data.orders.length) el('history').append(node('p','ยังไม่มีรายการ Sandbox'))
}
function invalidate() {
  current=null
  el('booking').hidden=true
}
function totals(){
  const form=el('booking')
  const cents=name=>Math.round(Number(form.elements[name].value)*100)
  const net=cents('sale')+cents('service_fee')-cents('discount')
  const rate=current?.services.find(r=>r.courier_code===form.elements.courier_code?.value)
  el('total').textContent=rate ? 'รายได้ '+baht(net/100)+' · กำไรโดยประมาณ '+baht((net-Math.round(Number(rate.cost_thb)*100))/100)+' บาท' : ''
}
el('verify').onclick=()=>run(async()=>{
  const result=await request('member',{branch_id:Number(el('branch').value)})
  return result.verified===true ? 'SHIPPOP ยืนยันบัญชี Sandbox แล้ว' : 'ยังยืนยันบัญชีไม่ได้'
})
el('sample').onclick=()=>{
  const form=el('quote')
  if ([...form.querySelectorAll('input')].some(field=>field.value)
      && !window.confirm('แทนที่เส้นทางและขนาดด้วยข้อมูลตัวอย่างหรือไม่?')) return
  invalidate()
  const areas={
    from:{district:'ถนนพญาไท',state:'ราชเทวี',province:'กรุงเทพมหานคร',postcode:'10400'},
    to:{district:'สีลม',state:'บางรัก',province:'กรุงเทพมหานคร',postcode:'10500'},
    parcel:{weight:1000,width:15,length:20,height:10}
  }
  for(const [side,values] of Object.entries(areas))
    for(const [key,value] of Object.entries(values)) form.elements[side+'.'+key].value=value
  notice('ใส่ข้อมูลตัวอย่างแล้ว กดตรวจราคาเพื่อขอเรตจาก Sandbox')
}
el('quote').oninput=invalidate
el('quote').onsubmit=event=>{
  event.preventDefault()
  run(async()=>{
    invalidate()
    const shipment={from:{},to:{},parcel:{}}
    for(const [key,value] of new FormData(el('quote'))) {
      const [group,field]=key.split('.')
      shipment[group][field]=group==='parcel' ? Number(value) : value
    }
    const payload={branch_id:Number(el('branch').value),shipment}
    const data=await request('quote',payload)
    current={...data,payload}
    el('services').replaceChildren()
    let selected=false
    for(const r of data.services) {
      const item=node('label','')
      const radio=document.createElement('input')
      radio.type='radio'
      radio.name='courier_code'
      radio.value=r.courier_code
      radio.disabled=!r.available || !r.supported
      if(!selected && !radio.disabled) {
        selected=radio.checked=true
        el('booking').elements.sale.value=r.cost_thb
      }
      const price=r.available ? baht(r.cost_thb)+' บาท '+r.eta : 'ไม่พร้อมให้บริการในเส้นทางนี้'
      item.append(radio,node('span',r.courier_name+' ('+r.courier_code+') · '+price+(r.supported ? '' : ' · ดูราคาเท่านั้น')))
      el('services').append(item)
    }
    el('booking').hidden=false
    el('charges').hidden=!selected
    totals()
    return selected ? '' : 'ไม่พบขนส่งที่จองได้สำหรับกล่องนี้'
  })
}
el('booking').oninput=totals
el('booking').onsubmit=event=>{
  event.preventDefault()
  run(async()=>{
    if(!current || !writes) return
    const fields=Object.fromEntries(new FormData(el('booking')))
    const requestBody={...current.payload,...fields,ref:current.ref}
    if(!window.confirm('จองร่าง Sandbox กับ '+fields.courier_code+' หรือไม่?')) return
    invalidate()
    let result
    try { result=await request('book',requestBody) } finally { await dashboard() }
    el('history').scrollIntoView({block:'center'})
    return phases[result.phase]
  })
}
el('refresh').onclick=()=>run(dashboard)
run(dashboard)
