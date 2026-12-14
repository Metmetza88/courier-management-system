import {showSlip} from './print.js'
import {services,samples,defaultFees,reviewBill,recordBill,billSummary} from './bills.js'
import {example,initialPricing,carriers,sampleRates,satang,totals} from './model.js'
const $=s=>document.querySelector(s)
const app=$('#app'), modal=$('#modal')
if (document.documentElement.dataset.mode !== "demo") throw Error("หน้านี้ใช้สำหรับสาธิตเท่านั้น")
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const money=n=>'฿'+(n/100).toLocaleString('th-TH',{minimumFractionDigits:2,maximumFractionDigits:2})
const number=n=>(n/100).toFixed(2)
const icons={
 power:'M14 2 4 14h7l-1 8 10-12h-7z',
 water:'M12 2C10 6 5 10 5 15a7 7 0 1 0 14 0c0-5-5-9-7-13z M9 15q0 3 3 3',
 phone:'M5 3h4l2 5-3 2q2 4 6 6l2-3 5 2v4q0 2-2 2C11 21 3 13 3 5q0-2 2-2z',
 wifi:'M2 8Q12 0 22 8 M5 12q7-6 14 0 M8 16q4-4 8 0 M12 20h.01',
 airtime:'M6 2h12v20H6z M11 19h2 M9 10h6 M12 7v6',
 tv:'M2 5h20v13H2z M8 22h8 M12 18v4 M10 9l5 3-5 2z',
 pos:'M3 3h18v13H3z M8 21h8 M12 16v5 M7 8h5 M7 11h9',
 box:'M3 7l9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5 M12 12v10 M7.5 4.5l9 5',
 truck:'M2 17V5h12v12H8 M14 9h4l4 5v3h-2 M14 17h2 M8 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0 M20 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
 wallet:'M21 8H5a2 2 0 0 1 0-4h13v4 M3 6v12q0 2 2 2h16V8 M21 12h-6v4h6',
 report:'M3 3v18h18 M8 16v-5 M13 16V6 M18 16V9',
 shop:'M4 10v11h16V10 M2 10l2-7h16l2 7q-2 4-5 0-2 4-5 0-3 4-5 0-3 4-5 0 M9 21v-6h6v6',
 pin:'M19 10q0 5-7 12-7-7-7-12a7 7 0 0 1 14 0 M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 edit:'M4 16L17 3l4 4L8 20l-5 1z M14 6l4 4',
 arrow:'M4 12h16 M14 6l6 6-6 6', bill:'M5 3h14v18l-4-2-3 2-3-2-4 2z M9 8h6 M9 12h5',
 refresh:'M20 5v6h-6 M20 11a8 8 0 1 0-1 6', plus:'M12 5v14 M5 12h14'
}
const icon=k=>`<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${icons[k]}"/></svg>`
const brand=`<div class="brand"><img src="./chaylueklab-express.png" alt="Chaylueklab Express"></div>`
const button=(action,title,cls='',id='')=>`<button type="button" class="${cls}" data-act="${action}" data-id="${esc(id)}">${title}</button>`
const input=(key,label,value='',type='text',extra='')=>`<label>${label}<input required name="${key}" type="${type}" value="${esc(value)}" ${extra}></label>`
const price=(key,label,n,extra='')=>input(key,label,number(n),'number',`min="0" step="0.01" max="9999999" ${extra}`)
const row=(label,value,cls='')=>`<div class="line ${cls}"><span>${label}</span><b>${value}</b></div>`
let busy=false,timer,page=location.hash==='#bills'?'bill':'pos',inputData=structuredClone(example),quote,selected,pricing
const state={branch:'สตึก',user:{username:'ร้านตัวอย่าง',role:'owner'},pricing:{...initialPricing},orders:[],bills:[],fees:Object.fromEntries(services.map(s=>[s.id,{...defaultFees}])),ledger:[],balance:500000}
const notify=message=>{
  clearTimeout(timer); const toast=$('#toast')
  toast.textContent=message; toast.hidden=false
  timer=setTimeout(()=>toast.hidden=true,4800)
}
function render(){
  const links=[['pos','รับพัสดุ'],['bill','จ่ายบิล'],['box','รายการ'],['wallet','กระเป๋า'],['report','รายงาน'],['shop','ตั้งค่า']]
  const current=links.find(l=>l[0]===page) || links[0]
  page=current[0]
  const role={owner:'เจ้าของร้าน',staff:'พนักงาน',system:'เจ้าของระบบ'}[state.user.role]
  app.innerHTML=`<aside>${brand}<div class="menu-label">เมนูหลัก</div><nav>${links.map(([k,t])=>button('nav',icon(k)+t,page===k?'active':'',k)).join('')}</nav>
  <footer>CHAYLUEKLAB EXPRESS<br>SMART PARCEL PRO</footer></aside>
  <main><header><div class="mini">${brand}</div><div class="branch">${icon('shop')} ${esc(state.branch||'บริหารแฟรนไชส์')}</div>
  <div class="profile"><span class="badge">DEMO</span><div class="avatar">${esc(state.user.username[0])}</div><div class="who">${esc(state.user.username)}<small>${role}</small></div></div></header>
  <section><div class="heading"><div><h1>${page==='pos'?'รับพัสดุหน้าร้าน':current[1]}${page==='pos'?' <span>POS</span>':''}</h1><p>ข้อมูลจำลอง • ${page==='pos'?'ไม่ส่งพัสดุจริง':'ไม่ตัดเงินจริง'} • โหลดใหม่เพื่อล้างรายการ</p></div>
  <div class="credit">${icon('wallet')} เครดิตทดลอง <b>${money(state.balance)}</b></div></div>
  <a class="journalLink" href="./journal.html${page==='pos'?'#parcel':''}" target="_blank" rel="noopener">${icon('bill')} ${page==='pos'?'พัสดุที่จองแล้ว':'เปิดสมุดร้าน'} <small>${page==='pos'?'พิมพ์ใบจากขนส่ง · จดยอด':'บันทึกแยกในเครื่องนี้'}</small> ${icon('arrow')}</a>
  <div id="content"></div></section></main>`
  $('#content').innerHTML=({pos,bill:bills,box:orders,wallet,report,shop:settings})[page]()
  if(page==='pos') summary()
  if(page==='bill') updateUtility()
}
function address(side,title) {
  const a=inputData[side]
  return `<button type="button" class="address ${side}" data-act="address" data-id="${side}"><i>${icon('pin')}</i><div><small>${title}</small><strong>${esc(a.state)}</strong><span>${esc(a.postcode)}</span></div>${icon('edit')}</button>`
}
function pos(){
  const p=inputData.parcel
  return `<div class="columns"><div class="stack">
  <article class="card route">${address('from','ผู้ส่ง') + '<div class="routePath">'+icon('truck')+'</div>' + address('to','ผู้รับ')}</article>
  <form data-form="quote" class="card" id="parcel"><h2>${icon('box')} ข้อมูลพัสดุ <small>1 กล่อง</small></h2>
  <div class="grid fields">${input('name','สิ่งของในกล่อง',p.name)}${input('weight','น้ำหนัก (กรัม)',p.weight,'number','min="1" max="100000"')}
  <div class="weights">${[500,1000,2000,5000].map(n=>button('weight',n===500?'500 ก.':(n/1000)+' กก.',n===p.weight?'picked':'',n)).join('')}</div>
  ${['width','length','height'].map((k,i)=>input(k,['กว้าง','ยาว','สูง'][i]+' (ซม.)',p[k],'number','min="1" max="300"')).join('')}</div>
  <div class="bottom">${input('cod','COD (บาท)',inputData.cod_amount,'number','min="0" max="100000"')}<button class="secondary">${icon('refresh')} ดูราคาตัวอย่าง</button></div></form>
  <article class="card" id="compare"><h2>${icon('truck')} เปรียบเทียบขนส่ง <small>${quote?quote.rates.length+' บริการ':''}</small></h2><div id="rates">${rates()}</div></article></div>
  <article class="card summary"><h2>${icon('bill')} สรุปค่าบริการ</h2><div id="summary"></div></article></div>`
}
function rates(){
  if(!quote) return '<p>กดดูราคาเพื่อเปรียบเทียบต้นทุนแต่ละขนส่ง</p>'
  if(!quote.rates.length) return '<p>ไม่พบขนส่งที่ให้บริการสำหรับรายการนี้</p>'
  return `<p class="note">ราคาและเวลาจำลองตามน้ำหนักและขนาด ไม่ใช่เรตจาก SHIPPOP</p><div class="rate head"><span>บริษัทขนส่ง</span><span>ระยะเวลา</span><span>ต้นทุนรวม</span></div>`+quote.rates.map((r,i)=>`<button class="rate ${selected===r?'chosen':''}" aria-pressed="${selected===r}" data-act="rate" data-id="${i}"><span><i class="radio"></i><em class="${r.code}">${({EMST:'EMS',FLE:'Flash',FLEDS:'Flash',SPX:'SPX',JNTP:'J&T',JNTD:'J&T'})[r.code]}</em>${esc(carriers[r.code])}${i===0 && quote.rates.length>1?'<small>ถูกสุด</small>':''}</span><span>${esc(r.eta||'—')}</span><b>${money(r.cost)}</b></button>`).join('')
}
function selectRate(rate) {
  selected=rate
  if(rate) pricing={sale:rate.cost+state.pricing.markup,fee:state.pricing.fee,discount:state.pricing.discount}
}
function summary(){
  if(!selected){$('#summary').innerHTML='<p>เลือกขนส่งเพื่อคำนวณยอดสุทธิและกำไร</p>';return}
  $('#summary').innerHTML=`<div class="selected">${row(esc(carriers[selected.code]),money(selected.cost))}<small>ต้นทุนขนส่ง ${money(selected.shipping)} + COD ${money(selected.codFee)}</small></div>
  <form data-form="book" id="bill">${price('sale','ราคาขาย (บาท)',pricing.sale)}
  <div class="grid">${price('fee','ค่าบริการ (บาท)',pricing.fee)+price('discount','ส่วนลด (บาท)',pricing.discount)}</div>
  <div id="totals"></div>
  <button class="primary">สร้างรายการทดลอง</button>
  <p class="center">ไม่สร้างเลข Tracking และไม่ตัดเงิน</p></form>`
  recalculate()
}
function calculate(){
  const f=new FormData($('#bill'))
  pricing={sale:satang(f.get('sale')),fee:satang(f.get('fee')),discount:satang(f.get('discount'))}
  const n=totals(selected.cost,pricing)
  $('#totals').innerHTML=row('กำไรต่อรายการ',money(n.profit),n.profit>=0?'gain':'loss')+row('ยอดสุทธิ',money(n.net),'total')
  return n
}
function dialog(title,body,form='',id=''){
  modal.innerHTML=`<div class="line"><h2>${esc(title)}</h2>${button('close','ปิด','quiet')}</div>${form?`<form data-form="${form}" data-id="${esc(id)}">${body}<button class="primary">บันทึก</button></form>`:body}`
  modal.showModal()
}
function edit(side){
  const a=inputData[side]
  dialog(side==='to'?'ปลายทางทดลอง':'ต้นทางทดลอง', '<p>ใช้พื้นที่ตัวอย่าง ไม่ต้องใส่ชื่อหรือเบอร์โทร</p>'+input('state','อำเภอ / เขต',a.state,'text','maxlength="40"')+input('postcode','รหัสไปรษณีย์',a.postcode,'text','inputmode="numeric" pattern="[1-9][0-9]{4}"'),'address',side)
}
function parcelInput(){
  const f=Object.fromEntries(new FormData($('#parcel')))
  inputData.cod_amount=Number(f.cod)
  delete f.cod
  for(const k of ['weight','width','length','height']) f[k]=Number(f[k])
  inputData.parcel=f
}
function invalidate(){
  quote=null;selected=null
  $('#rates').innerHTML=rates();$('#rates').previousElementSibling.querySelector('small').textContent=''
  summary()
}

function recalculate(){
  try {
    calculate()
    $('#bill button').disabled=false
  } catch {
    $('#totals').innerHTML='<p class="loss">ตรวจสอบจำนวนเงินและส่วนลดอีกครั้ง</p>'
    $('#bill button').disabled=true
  }
}
function jump(selector){
  requestAnimationFrame(()=>$(selector)?.scrollIntoView({block:'start',behavior:'instant'}))
}
function empty(message){
  return `<article class="card empty">${icon('box')}<h2>${message}</h2><p>เริ่มจากพัสดุตัวอย่างที่เตรียมไว้ให้ได้เลย</p>${button('nav','รับพัสดุทดลอง','primary','pos')}</article>`
}
function orders(){
  if(!state.orders.length)return empty('ยังไม่มีรายการทดลอง')
  return `<div class="stack">${state.orders.map((o,i)=>`<article class="card">
    <h2>${icon('truck')} ${esc(carriers[o.code])}<small>ทดลอง</small></h2>
    <p>${esc(o.from)} · ${esc(o.to)} · ${o.weight.toLocaleString('th-TH')} กรัม</p>
    ${row('ยอดสุทธิ',money(o.net))}${row('กำไร',money(o.profit),o.profit<0?'loss':'gain')}
    ${button('receipt','ดูสรุปรายการ','quiet',i)}
    </article>`).join('')}</div>`
}
function receipt(i){
  const o=state.orders[i]
  dialog('สรุปรายการทดลอง',`<div class="selected"><b>${esc(carriers[o.code])}</b><p>${esc(o.from)} · ${esc(o.to)} · ${o.weight} กรัม</p></div>
  ${row('ราคาขาย',money(o.sale))}${row('ค่าบริการ',money(o.fee))}${row('ส่วนลด',money(o.discount))}${row('ยอดสุทธิ',money(o.net),'total')}${row('ต้นทุน',money(o.cost))}${row('กำไร',money(o.profit),o.profit<0?'loss':'gain')}${row('COD แยกจากยอดสุทธิ',money(o.cod))}
  <p class="note">ไม่ใช่ใบรับฝาก ไม่มีเลขพัสดุ และไม่มีการชำระเงินจริง</p>${button('printSlip','พิมพ์สรุปรายการทดลอง','quiet')}${button('nav','ดูรายงาน','primary','report')}${button('nav','รับพัสดุถัดไป','quiet','pos')}`)
  modal.querySelector('[data-act=printSlip]').onclick=()=>showSlip({
    name:carriers[o.code],branch:state.branch,mode:'DEMO · ตัวอย่างเท่านั้น',parcel:true,
    weight:o.weight,amount:o.sale,fee:o.fee,discount:o.discount,total:o.net
  })
}
let service=services[0], pendingBill=null
function bills(){
  const fees=state.fees[service.id]
  const next=samples.find(s=>!state.bills.some(b=>b.ref==='DEMO-'+service.id.toUpperCase()+'-'+s))
  return `<div class="columns"><div class="stack">
    <article class="card">
      <h2>${icon('bill')} เลือกบริการ <small>ทดลองเท่านั้น</small></h2>
      <div class="services">${services.map(s=>`<button type="button" data-act="service" data-id="${s.id}" aria-pressed="${service===s}">${icon(s.id)}${s.name}</button>`).join('')}</div>
    </article>
    <form id="utility" class="card">
      <h2>${icon(service.id)} ${service.name} <small>บิลจำลอง</small></h2>
      <p class="note">ใช้ข้อมูลตัวอย่างเท่านั้น ไม่มีการส่งเงินหรือชำระบิลจริง</p>
      <label>เลือกบิลตัวอย่าง<select name="sample">${samples.map(s=>`<option value="${s}" ${next===s?'selected':''}>${'DEMO-'+service.id.toUpperCase()+'-'+s}</option>`).join('')}</select></label>
      ${price('amount','ยอดบิล (บาท)',service.amount)}
      <div class="grid">${price('fee','ค่าบริการร้าน (บาท)',fees.fee)}${price('cost','ต้นทุนบริการ (บาท)',fees.cost)}</div>
      <div id="utilityTotal" aria-live="polite"></div>
      <button class="primary">ตรวจสอบยอดทดลอง</button>
    </form>
  </div>
  <article class="card">
    <h2>${icon('bill')} ประวัติจ่ายบิล <small>${state.bills.length} รายการ</small></h2>
    ${state.bills.map((b,i)=>`<button type="button" class="billEntry" data-act="billDetail" data-id="${i}"><span>${b.name}<small>${b.ref}</small></span><b>${money(b.total)}</b></button>`).join('') || '<p>ยังไม่มีบิลทดลอง</p>'}
    ${row('เครดิตทดลองคงเหลือ',money(state.balance))}
    ${button('nav','ดูรายงาน','quiet','report')}
  </article></div>`
}
function billDraft(){
  return {service:service.id,...Object.fromEntries(new FormData($('#utility')))}
}
function updateUtility(){
  const output=$('#utilityTotal'), submit=$('#utility button.primary')
  try {
    const b=reviewBill(state,billDraft())
    output.innerHTML=row('กำไรจากค่าบริการ',money(b.profit),b.profit<0?'loss':'gain')+
      row('ยอดรับจากลูกค้า',money(b.total),'total')
    submit.disabled=false
  }catch(err){
    output.innerHTML=`<p class="loss">${esc(err.message)}</p>`
    submit.disabled=true
  }
}
function billDialog(item,review=false){
  dialog(review?'ตรวจสอบก่อนบันทึก':'สรุปบิลทดลอง',`
    <div class="selected">${row(item.name,item.ref)}</div>
    ${row('ยอดบิล',money(item.principal))}${row('ค่าบริการร้าน',money(item.fee))}
    ${row('ยอดรับจากลูกค้า',money(item.total),'total')}
    ${row('หักเครดิตทดลอง',money(item.debit))}${row('ต้นทุนบริการ',money(item.cost))}
    ${row('กำไรจากค่าบริการ',money(item.profit),item.profit<0?'loss':'gain')}
    <p class="note">DEMO · ไม่มีการจ่ายเงินจริง ใช้เป็นหลักฐานชำระเงินไม่ได้</p>
    ${review?'':button('printSlip','พิมพ์สรุปรายการทดลอง','quiet')}
  ${review?button('confirmBill','ยืนยันบันทึกทดลอง','primary')+button('close','กลับไปแก้ไข','quiet'):button('nav','ดูรายงาน','primary','report')}`)
  if(!review)modal.querySelector('[data-act=printSlip]').onclick=()=>showSlip({
    name:item.name,branch:state.branch,mode:'DEMO · ตัวอย่างเท่านั้น',
    amount:item.principal,fee:item.fee,discount:0,total:item.total
  })
}
function wallet(){
  return `<div class="stack"><article class="card"><h2>${icon('wallet')} เครดิตทดลองคงเหลือ</h2><div class="big">${money(state.balance)}</div><p>หักต้นทุนพัสดุ หรือยอดบิลรวมต้นทุนบริการ ไม่มีการโอนเงินจริง</p>
  ${button('topup','เพิ่มเครดิตทดลอง 1,000 บาท','secondary')}</article>
  <article class="card"><h2>ประวัติเครดิตทดลอง</h2>${state.ledger.map(o=>row(o.label,money(o.amount),o.amount>0?'gain':'')).join('')}${row('เครดิตตั้งต้น',money(500000))}</article></div>`
}
function report(){
  const b=billSummary(state.bills)
  const sum=k=>state.orders.reduce((total,o)=>total+o[k],0)
  return `<div class="stack"><article class="card"><h2>${icon('report')} กำไรทดลอง · ${esc(state.branch)}</h2>
  <div class="big ${sum('profit')+b.profit<0?'loss':'gain'}">${money(sum('profit')+b.profit)}</div>
  ${row('กำไรจากพัสดุ',money(sum('profit')))}${row('กำไรจากจ่ายบิล',money(b.profit))}
  ${row('รายได้ร้านรวม',money(sum('net')+b.fee),'total')}
  </article>
  <article class="card"><h2>${icon('bill')} จ่ายบิล <small>${state.bills.length} รายการ</small></h2>
  ${row('ยอดบิลที่รับแทน',money(b.principal))}${row('ค่าบริการร้าน',money(b.fee))}${row('ต้นทุนบริการ',money(b.cost))}
  ${row('ยอดรับจากลูกค้า',money(b.total))}
  <p class="note">เฉพาะค่าบริการเป็นรายได้ร้าน กำไรหักต้นทุนบริการแล้ว</p>
  ${button('nav','ดูประวัติจ่ายบิล','quiet','bill')}</article>
  <article class="card"><h2>${icon('box')} พัสดุ</h2>
  ${row('จำนวนพัสดุ',state.orders.length+' กล่อง')}${row('ยอดขายก่อนส่วนลด',money(sum('sale')))}${row('ค่าบริการ',money(sum('fee')))}${row('ส่วนลด',money(sum('discount')))}${row('รายได้สุทธิ',money(sum('net')),'total')}${row('ต้นทุนรวม',money(sum('cost')))}
  </article><article class="card"><h2>${icon('wallet')} เก็บเงินปลายทาง</h2>${row('ยอด COD ทดลอง',money(sum('cod')))}<p>แยกเงินปลายทางออกจากรายได้ร้านและกำไร</p></article>${!state.orders.length?(!state.bills.length?empty('ยังไม่มีรายได้ทดลอง'):''):button('nav','ดูรายการพัสดุ','quiet','box')}</div>`
}
function settings(){
  const p=state.pricing
  return `<div class="stack"><form class="card" data-form="settings"><h2>${icon('shop')} ตั้งค่าสาขาตัวอย่าง</h2>
  ${input('branch','ชื่อสาขา',state.branch,'text','maxlength="35"')}${price('markup','บวกเพิ่มจากต้นทุน (บาท)',p.markup)}
  <div class="grid">${price('fee','ค่าบริการ (บาท)',p.fee)}${price('discount','ส่วนลด (บาท)',p.discount)}</div>
  <button class="primary">บันทึกค่าทดลอง</button></form>
  <article class="card"><h2>Chaylueklab Express</h2><p>ราคาและเวลาขนส่งเป็นข้อมูลตัวอย่าง ไม่ยืนยันสิทธิ์ของแต่ละค่าย ไม่เชื่อมต่อ SHIPPOP ข้อมูลจะหายเมื่อโหลดหน้าใหม่</p>
  ${button('reset','ล้างข้อมูลทดลอง','quiet')}</article></div>`
}
function navigate(next){
  if(modal.open) modal.close()
  page=next
  render()
  window.scrollTo(0,0)
}
document.addEventListener('input',e=>{
  if(e.target.form?.id==='utility') updateUtility()
  if(e.target.form?.id==='bill') recalculate()
  if(e.target.form?.id==='parcel'){
    parcelInput()
    document.querySelectorAll('.weights button').forEach(b=>b.classList.toggle('picked',Number(b.dataset.id)===inputData.parcel.weight))
    invalidate()
  }
})
document.addEventListener('click',e=>{
  const b=e.target.closest('button[data-act]')
  if(!b)return
  const {act,id}=b.dataset
  if(act==='close') {pendingBill=null;modal.close()}
  if(act==='service'){
    service=services.find(s=>s.id===id)
    render()
  }
  if(act==='billDetail') billDialog(state.bills[Number(id)])
  if(act==='confirmBill' && pendingBill && modal.open){
    const draft=pendingBill
    pendingBill=null
    modal.close()
    try{
      const item=recordBill(state,draft)
      state.fees[draft.service]={fee:item.fee,cost:item.cost}
      render()
      billDialog(item)
    }catch(err){updateUtility();notify(err.message)}
  }
  if(act==='nav') {
    if (page==='pos' && $('#parcel')) parcelInput()
    navigate(id)
  }
  if(act==='address') edit(id)
  if(act==='weight') {
    const target=$('#parcel [name=weight]')
    target.value=id
    target.dispatchEvent(new Event('input',{bubbles:true}))
  }
  if(act==='rate' && quote){
    if(selected!==quote.rates[id]) selectRate(quote.rates[id])
    $('#rates').innerHTML=rates()
    summary()
    if(innerWidth<930) jump('.summary')
  }
  if(act==='receipt') receipt(Number(id))
  if(act==='topup'){
    state.balance+=100000
    state.ledger.unshift({label:'เพิ่มเครดิตทดลอง',amount:100000})
    render()
    notify('เพิ่มเครดิตทดลองแล้ว')
  }
  if(act==='reset' && confirm('ล้างเฉพาะรายการทดลองบนหน้านี้หรือไม่?')) location.reload()
})
document.addEventListener('submit',e=>{
  e.preventDefault()
  if(busy) return
  const f=e.target,values=Object.fromEntries(new FormData(f))
  busy=true
  try{
    if(f.id==='utility'){
      const draft=billDraft()
      billDialog(reviewBill(state,draft),true)
      pendingBill=draft
    }else if(f.dataset.form==='address'){
      const side=f.dataset.id
      inputData[side]={...inputData[side],...values}
      quote=selected=null
      modal.close()
      render()
    }else if(f.id==='parcel'){
      parcelInput()
      quote={rates:sampleRates(inputData)}
      selectRate(quote.rates[0])
      render()
      jump('#compare')
    }else if(f.id==='bill' && selected){
      const n=calculate()
      if(state.balance<selected.cost) throw Error('เครดิตไม่พอ เพิ่มเครดิตทดลองในเมนูกระเป๋า')
      const {from,to,parcel,cod_amount}=inputData
      state.orders.unshift({...pricing,...n,cost:selected.cost,code:selected.code,weight:parcel.weight,from:from.state+' '+from.postcode,to:to.state+' '+to.postcode,cod:cod_amount*100})
      state.balance-=selected.cost
      state.ledger.unshift({label:esc(carriers[selected.code]),amount:-selected.cost})
      quote=selected=null
      inputData=structuredClone(example)
      render()
      receipt(0)
    }else if(f.dataset.form==='settings'){
      if(!values.branch.trim())throw Error('ระบุชื่อสาขาตัวอย่าง')
      const config={markup:satang(values.markup),fee:satang(values.fee),discount:satang(values.discount)}
      totals(0,{sale:config.markup,fee:config.fee,discount:config.discount})
      state.pricing=config
      state.branch=values.branch.trim()
      if(selected)selectRate(selected)
      render()
      notify('บันทึกค่าทดลองแล้ว')
    }
  } catch(err){ notify(err.message) }
  finally {busy=false}
})
render()
if('serviceWorker' in navigator && location.protocol==='https:') navigator.serviceWorker.register('./sw.js').catch(()=>{})
