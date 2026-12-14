import {calculator,partnerPanel,parseRate} from './partners.js'
import {showDay,showSlip} from './print.js'
import {carrierLabel} from './carrier-label.js'
import {satang} from './model.js'
import {StorageIssue,kinds,parcels,waybill,systemFee,sumFees,dayAt,today,amounts,rollup,csv,branchStore,deviceStore,backup,readBackup} from './journal-store.js'

const mode=document.documentElement.dataset.mode
if(!['device','branch'].includes(mode))throw Error('โหมดไม่ถูกต้อง')
const local=mode==='device'
let booked=local&&location.hash==='#parcel'
if(!local){
  // Recheck the authenticated session on back/forward restoration.
  addEventListener('pageshow',event=>{if(event.persisted)location.reload()})
}
const root=document.querySelector('#journal')
const get=id=>document.getElementById(id)
const money=n=>'฿'+(n/100).toLocaleString('th-TH',{minimumFractionDigits:2,maximumFractionDigits:2})
const time=instant=>new Date(instant).toLocaleTimeString('th-TH',{hour:'2-digit',minute:'2-digit',timeZone:'Asia/Bangkok'})
const logo=new URL('./chaylueklab-express.png',import.meta.url).href
const moneyField=(id,title,value='0.00')=>`<label><span id="${id}-label">${title}</span><input name="${id}" inputmode="decimal" required placeholder="0.00" value="${value}" maxlength="10"></label>`
root.innerHTML=`
<header><div class="brand"><img src="${logo}" alt="Chaylueklab Express"></div>
<a id="home" href="${local?'./index.html':'./smart_parcel.php'}">${local?'ไปหน้าเดโม':'กลับหน้า Sandbox'}</a></header>
<section>
  <div class="heading"><h1>สมุดรายวัน</h1><span class="badge">${local?'เฉพาะเครื่องนี้':'ฐานสาขา · STAGING'}</span></div>
  <p class="notice">ใช้จดยอดที่ทำผ่านช่องทางอื่นแล้วเท่านั้น ไม่มีการชำระเงินหรือจองขนส่ง
  ${local?' ใช้เครื่องส่วนตัวเท่านั้น สำรองไฟล์ก่อนเปลี่ยนลิงก์ เปลี่ยนเครื่อง หรือล้างข้อมูล':''}</p>
  ${local?`<a id="bookedLink" class="secondary" href="#parcel">เปิดใบปะหน้าและจดพัสดุที่จองแล้ว</a>
  <article id="labelPanel" class="card" hidden></article>`:''}
  <div role="status" id="status">กำลังเปิดสมุด…</div>
  <div id="recovery" hidden>
    <p>ลองปิดแท็บสมุดร้านอื่นแล้วกดเปิดอีกครั้ง ถ้าใช้ iPhone ให้แตะรูปเข็มทิศเพื่อเปิดใน Safari</p>
    <p>อย่าล้างข้อมูลเว็บไซต์ ข้อมูลอยู่แยกตามเบราว์เซอร์และลิงก์</p>
    <button type="button" class="secondary" id="retry">ลองเปิดสมุดอีกครั้ง</button>
    <button type="button" class="quiet" id="paperOnly">พิมพ์ยอดโดยไม่บันทึก</button>
  </div>
    <div class="printHelp"><button class="quiet" id="samplePrint">ลองพิมพ์ตัวอย่าง</button><span>พิมพ์ของร้านได้โดยแตะรายการที่บันทึกแล้ว</span></div>
  <div id="desk" hidden>
    <div class="bar">
      ${local?'':'<label>สาขา<select id="office"></select></label>'}
      <label>วันที่ตามเวลาไทย<input type="date" id="day" required></label>
      <button class="quiet" id="reload">โหลดใหม่</button>
      ${local?'<button class="quiet" id="backup">สำรอง / นำเข้า</button>':''}
    </div>
    <div class="overview">
      <div><small>กำไรหลังค่าระบบ</small><b id="profit"></b></div>
      <div><small>รายได้ร้าน</small><b id="revenue"></b></div>
      <div><small>รับแทนผู้ให้บริการ</small><b id="principal"></b></div>
    </div>
    <div class="work">
      <form id="entry" class="card" autocomplete="off">
        <h2>จดรายการวันนี้</h2>
        <div id="groups"><button type="button" data-group="bill" aria-pressed="true">บิลและเติมเงิน</button>
          <button type="button" data-group="parcel" aria-pressed="false">พัสดุ</button></div>
        <label><span id="serviceTitle">บริการ</span><select name="kind" id="kind" required></select></label>
        <div id="internalRef">
          <label>รหัสรายการภายในร้าน<input required name="ref" autocapitalize="characters" maxlength="32" placeholder="เช่น B-001" spellcheck="false"></label>
          <p>ขึ้นต้นด้วย A–Z ห้ามใช้รหัสซ้ำ ไม่ต้องใส่เบอร์โทรหรือเลขบัญชี</p>
        </div>
        ${local?`<div id="waybill" hidden>
          <label>เลขพัสดุจากใบปะหน้า<input id="tracking" autocapitalize="characters" autocorrect="off" placeholder="กรอกหรือใช้เครื่องสแกนบาร์โค้ด" spellcheck="false"></label>
          <p>ตรวจเลขให้ตรงกับใบก่อนจด บันทึกเลขและยอดในเครื่องส่วนตัวเท่านั้น</p>
        </div>`:''}
        <div class="grid">
         ${moneyField('amount','ยอดบิล (บาท)','')}${moneyField('fee','ค่าบริการร้าน')}
         ${moneyField('cost','ต้นทุนบริการ')}${moneyField('discount','ส่วนลด')}
        </div>
        <div hidden id="shareFields">
          <label>ค่าระบบจากกำไรพัสดุ (%)<input id="shareRate" inputmode="decimal" value="0.00" maxlength="6" ${local?'':'readonly'}></label>
          <p>คิดเฉพาะกำไรที่เป็นบวก · ${local?'ตั้งตามข้อตกลงของร้าน':'ใช้อัตราล่าสุดของสาขา'}</p>
          <div class="line"><span>ค่าระบบ</span><b id="shareFee">—</b></div>
        </div>
        <div class="line"><span>ยอดรับรวม</span><b id="received">—</b></div>
        ${local?`<div id="cash" hidden>
          <label>เงินสดที่ลูกค้าให้ (ถ้ามี)<input id="tender" inputmode="decimal" placeholder="กรอกเพื่อคำนวณเงินทอน" maxlength="10"></label>
          <div class="line" aria-live="polite"><span id="changeTitle">เงินทอน</span><b id="change">—</b></div>
        </div>`:''}
        <div class="line"><span>กำไรรายการนี้</span><b id="net">—</b></div>
        <p id="problem" class="loss" role="alert"></p>
        <button class="primary" type="submit">ตรวจยอดก่อนจด</button>
      </form>
      <div class="stack">
        <article class="card">
          <h2>สรุปประจำวัน <small id="count"></small></h2>
          <div id="summaryRows"></div>
          <button type="button" class="secondary" id="dailyPrint">พิมพ์สรุปประจำวัน · A4</button>
          <button type="button" class="quiet" id="export">ดาวน์โหลด CSV</button>
        </article>
        <details class="card" id="partner" hidden></details>
        <article class="card">
          <h2>รายการในสมุด</h2>
          <label>ค้นหาด้วยรหัสหรือบริการ<input id="search" type="search" placeholder="ค้นหารายการ"></label>
          <div id="records"></div>
          <button id="more" class="quiet" hidden>ดูเพิ่ม</button>
        </article>
      </div>
    </div>
  </div>
</section>
<dialog id="review"><h2 id="reviewTitle"></h2><div id="reviewRows"></div>
<p class="note">บันทึกภายในร้านเท่านั้น ใช้เป็นหลักฐานการชำระเงินไม่ได้</p>
<button type="button" class="secondary" id="slip">พิมพ์สรุปรายการ</button>
<button type="button" class="primary" id="commit"></button>
<button type="button" class="quiet" data-close>กลับ</button></dialog>
<dialog id="transfer"><h2>สำรองสมุดทั้งเล่ม</h2>
<p>ไฟล์ .express เข้ารหัสด้วยรหัสผ่านที่คุณกำหนด หากลืมจะกู้ไฟล์ไม่ได้ การนำเข้าจะเพิ่มเฉพาะรายการใหม่และไม่เขียนทับของเดิม</p>
<label>รหัสผ่านไฟล์ อย่างน้อย 10 ตัวอักษร<input id="pass" type="password" autocomplete="new-password" minlength="10"></label>
<button type="button" class="primary" id="save">ดาวน์โหลดไฟล์สำรอง</button>
<label>นำเข้าจากอุปกรณ์อื่น<input type="file" id="file" accept=".express,application/octet-stream"></label>
<button type="button" id="restore" class="primary">นำเข้าด้วยรหัสผ่านนี้</button>
<p class="loss" role="alert" id="fileError"></p><button class="quiet" data-close>ปิด</button></dialog>`

let store, rows=[], pending, locked=false, count=20, printOnly=false
const entry=get('entry'), modal=get('review'), transfer=get('transfer')
const resetLabel=local?carrierLabel(get('labelPanel')):null
const brief=item=>item.tracking?'•••• '+item.tracking.slice(-4):item.ref
const branch=()=>local?null:Number(get('office').value)
const branchName=()=> local?'สมุดเครื่องนี้':get('office').selectedOptions[0].text
function status(message,error=false){
  get('status').textContent=message
  get('status').className=error?'loss':'gain'
}
async function run(action){
  if(locked)return
  locked=true
  get('desk').inert=true
  try{await action()}catch(e){
    if(local && (e instanceof StorageIssue || get('desk').hidden)){
      get('recovery').hidden=false
      get('desk').hidden=true
      status(e instanceof StorageIssue?e.message:'เปิดสมุดไม่สำเร็จ กรุณาลองอีกครั้ง',true)
    }else status(e.message||'ทำรายการไม่ได้ โปรดตรวจสอบข้อมูล',true)
    get('status').scrollIntoView({block:'center'})
  }finally{locked=false;get('desk').inert=false}
}
function row(parent,title,value){
  const line=document.createElement('div')
  line.className='line'
  const label=document.createElement('span'),detail=document.createElement('b')
  label.textContent=title
  detail.textContent=value
  line.append(label,detail)
  parent.append(line)
}
function display(){
  const summary=rollup(rows)
  for(const key of ['profit','revenue','principal'])get(key).textContent=money(summary[key])
  get('count').textContent=summary.count+' รายการ'
  const fees=sumFees(rows)
  get('profit').textContent=money(summary.profit-fees)
  const stats=get('summaryRows')
  stats.replaceChildren()
  row(stats,'ยอดรับรวม',money(summary.total))
  row(stats,'ต้นทุนร้าน',money(summary.cost))
  const freight=rollup(rows.filter(r=>parcels.includes(r.kind)))
  row(stats,'กำไรขั้นต้น',money(summary.profit))
  row(stats,'ค่าระบบ',money(fees))
  row(stats,'กำไรพัสดุหลังค่าระบบ',money(freight.profit-fees))
  row(stats,'กำไรจากบิลและเติมเงิน',money(summary.profit-freight.profit))
  get('export').disabled=get('dailyPrint').disabled=!rows.length
  renderRows()
}
function renderRows(){
  const parent=get('records'), query=get('search').value.trim().toUpperCase()
  parent.replaceChildren()
  const filtered=rows.filter(item=>(item.ref+' '+kinds.get(item.kind)).toUpperCase().includes(query))
  if(!filtered.length)parent.textContent=query?'ไม่พบรายการที่ค้นหา':'ยังไม่มีรายการในวันนี้'
  for(const item of filtered.slice(0,count)){
    const button=document.createElement('button')
    button.className='billEntry'
    const text=document.createElement('span'),detail=document.createElement('small'),price=document.createElement('b')
    text.textContent=kinds.get(item.kind)
    detail.textContent=time(item.created)+' · '+brief(item)
    price.textContent=item.voided?'ยกเลิกแล้ว':money(amounts(item).total)
    text.append(detail)
    button.append(text,price)
    button.onclick=()=>review(item,false)
    parent.append(button)
  }
  get('more').hidden=filtered.length<=count
}
async function refresh(note=''){
  status('')
  rows=[]
  display()
  count=20
  get('search').value=''
  const day=get('day').value
  get('day').max=today()
  if(!day)throw Error('โปรดเลือกวันที่')
  const panel=get('partner')
  if(store.partner){
    panel.hidden=true
    const selected=branch()
    const info=await store.partner(selected)
    get('shareRate').value=(info.system_bp/100).toFixed(2)
    preview()
    partnerPanel(panel,info,store.branches,selected,event=>run(async()=>{
      if(selected!==branch())throw Error('โปรดเลือกสาขาใหม่')
      await store.event(event,selected)
      await refresh('บันทึกแล้ว · '+event.ref)
    }),row)
    panel.hidden=false
  }
  const result=await store.get(day,branch())
  for(const item of result)amounts(item)
  rows=result.sort((a,b)=>Date.parse(b.created)-Date.parse(a.created)||b.ref.localeCompare(a.ref))
  display()
  status(note)
}
function group(parcel){
  get('kind').replaceChildren()
  if(booked)get('kind').add(new Option('เลือกขนส่งตามใบปะหน้า',''))
  for(const [id,name] of kinds)if(parcels.includes(id)===parcel)get('kind').add(new Option(name,id))
  get('shareFields').hidden=!parcel
  get('amount-label').textContent=parcel?'ราคาขายค่าส่ง':'ยอดบิล (บาท)'
  get('cost-label').textContent=parcel?'ต้นทุนขนส่ง':'ต้นทุนบริการ'
  for(const button of get('groups').children)button.setAttribute('aria-pressed',String((button.dataset.group==='parcel')===parcel))
  for(const name of ['amount','cost','fee','discount'])entry.elements[name].value=name==='amount'?'':'0.00'
  preview()
}
function draft(estimate=false){
  const item=Object.fromEntries(new FormData(entry))
  if(estimate)item.ref='PREVIEW'
  else if(booked)Object.assign(item,waybill(item.kind,get('tracking').value))
  else item.ref=item.ref.trim().toUpperCase()
  for(const key of ['amount','cost','fee','discount'])item[key]=satang(item[key])
  item.system_bp=parcels.includes(item.kind)?parseRate(get('shareRate').value):0
  return item
}
function preview(){
  if(booked){
    get('changeTitle').textContent='เงินทอน'
    get('change').textContent='—'
  }
  try{
    const item=draft(true)
    const calc=amounts(item)
    get('received').textContent=money(calc.total)
    const fee=systemFee(item)
    get('shareFee').textContent=money(fee)
    get('net').textContent=money(calc.profit-fee)
    get('net').className=calc.profit<0?'loss':'gain'
    if(booked&&get('tender').value){
      try{
        const diff=satang(get('tender').value)-calc.total
        get('changeTitle').textContent=diff<0?'ขาดอีก':'เงินทอน'
        get('change').textContent=money(Math.abs(diff))
        get('change').className=diff<0?'loss':'gain'
      }catch{get('change').textContent='ตรวจยอดเงินสด'}
    }
  }catch{get('shareFee').textContent=get('received').textContent=get('net').textContent='—'}
  get('problem').textContent=''
}
function review(item,adding){
  const calc=amounts(item), container=get('reviewRows')
  const canVoid=!item.voided&&(local||item.can_void===1)
  container.replaceChildren()
  get('reviewTitle').textContent=adding?'ตรวจยอดก่อนจด':'รายละเอียดในสมุด'
  if(item.tracking)row(container,'เลขพัสดุที่ร้านกรอก',item.tracking)
  else row(container,branchName(),item.ref)
  row(container,kinds.get(item.kind),money(item.amount))
  row(container,'ค่าบริการ',money(item.fee))
  row(container,'ส่วนลด',money(item.discount))
  row(container,'ต้นทุน',money(item.cost))
  row(container,'ยอดรับรวม',money(calc.total))
  if(parcels.includes(item.kind))row(container,'ค่าระบบ '+((item.system_bp??0)/100).toFixed(2)+'%',money(systemFee(item)))
  row(container,'กำไร',money(calc.profit-systemFee(item)))
  if(item.voided)row(container,'ยกเลิกแล้ว',dayAt(item.voided))
  pending={item,adding,branchId:branch()}
  get('slip').hidden=adding||!!item.voided
  get('commit').hidden=!adding&&!canVoid
  get('commit').textContent=adding?(item.tracking?'เลขตรงกับใบแล้ว · จดลงสมุด':'ยืนยันจดลงสมุด'):'ยกเลิกรายการในสมุด'
  modal.showModal()
}
const source=()=>local?'จดในเครื่อง':'STAGING · ทดลองเท่านั้น'
get('samplePrint').onclick=()=>showSlip({
  mode:'DEMO · ตัวอย่างเท่านั้น',branch:'สาขาตัวอย่าง',name:'ค่าจัดส่งพัสดุ',parcel:true,
  weight:1000,amount:6500,fee:500,discount:200,total:6800
})
function printEntry(item,mode=source()){
  if(!item || item.voided)return
  showSlip({...item,mode,branch:branchName(),name:kinds.get(item.kind),
    total:amounts(item).total,parcel:parcels.includes(item.kind)})
}
get('slip').onclick=()=>{if(pending&&!pending.adding)printEntry(pending.item)}
get('dailyPrint').onclick=()=>showDay({
  branch:branchName(),mode:source(),day:get('day').value,summary:rollup(rows),
  voided:rows.filter(r=>r.voided).length,
  systemFee:sumFees(rows),
  groups:Array.from(kinds,([kind,name])=>{
    const items=rows.filter(r=>r.kind===kind)
    return {name,totals:rollup(items),share:sumFees(items)}
  })
})
entry.onsubmit=e=>{
  e.preventDefault()
  try{
    const item=draft()
    if(booked&&get('tender').value&&satang(get('tender').value)<amounts(item).total)
      throw Error('เงินสดไม่ครบยอด โปรดตรวจสอบก่อนจด')
    if(printOnly)printEntry(item,'ตรวจยอด · ไม่ได้บันทึก')
    else review(item,true)
  }catch(error){get('problem').textContent=error.message}
}
entry.oninput=preview
get('groups').onclick=e=>{if(e.target.dataset.group)group(e.target.dataset.group==='parcel')}
get('commit').onclick=()=>{
  if(printOnly||!pending||!modal.open)return
  const {item,adding,branchId}=pending
  if(!adding&&!confirm('ยกเลิก '+brief(item)+' ในสมุดเท่านั้น โดยไม่คืนเงินหรือยกเลิกกับผู้ให้บริการ?'))return
  pending=null
  modal.close()
  run(async()=>{
    if(branchId!==branch())throw Error('สาขาเปลี่ยน โปรดตรวจสอบอีกครั้ง')
    if(adding){
      await store.add(item,branchId)
      if(booked){
        resetLabel()
        get('tracking').value=get('tender').value=get('kind').value=''
      }
      get('day').value=today()
      entry.elements.ref.value=''
      entry.elements.amount.value=''
      entry.elements.discount.value='0.00'
      entry.elements.cost.value='0.00'
      entry.elements.fee.value='0.00'
      preview()
    }else await store.void(item.ref,branchId)
    await refresh((adding?'จดลงสมุดแล้ว · ':'ยกเลิกในสมุดแล้ว · ')+brief(item))
    if(adding){
      const saved=rows.find(r=>r.ref===item.ref)
      if(saved&&!saved.voided){
        const quick=document.createElement('button')
        quick.id='quickPrint'
        quick.textContent=saved.tracking?'พิมพ์ใบตรวจยอดให้ลูกค้า':'พิมพ์สรุปรายการ'
        quick.className='secondary'
        quick.onclick=()=>printEntry(saved)
        get('status').append(quick)
      }
    }
    get('status').scrollIntoView({block:'center'})
  })
}
function download(blob,name){
  const link=document.createElement('a')
  link.href=URL.createObjectURL(blob)
  link.download=name
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),60000)
}
get('export').onclick=()=>{
  if(rows.some(row=>row.tracking)&&!confirm('ไฟล์ CSV มีเลขพัสดุเต็มและไม่ได้เข้ารหัส เก็บในเครื่องส่วนตัวเท่านั้น ต้องการดาวน์โหลดหรือไม่?'))return
  download(new Blob([csv(rows)],{type:'text/csv;charset=utf-8'}),'express-'+(branch()??'device')+'-'+get('day').value+'.csv')
}
get('reload').onclick=get('day').onchange=()=>run(()=>refresh())
if(!local)get('office').onchange=()=>run(async()=>{
  entry.reset()
  group(false)
  await refresh()
})
get('search').oninput=()=>{count=20;renderRows()}
get('more').onclick=()=>{count+=20;renderRows()}
for(const btn of root.querySelectorAll('[data-close]'))btn.onclick=()=>btn.closest('dialog').close()
if(local){
  get('partner').hidden=false
  calculator(get('partner'))
  get('backup').onclick=()=>transfer.showModal()
  transfer.onclose=()=>{get('pass').value=get('file').value=get('fileError').textContent=''}
  async function transferData(restore){
    get('restore').disabled=get('save').disabled=true
    try{
      const password=get('pass').value
      if(password.length<10)throw Error('ใช้รหัสผ่านอย่างน้อย 10 ตัวอักษร')
      if(restore){
        const items=await readBackup(get('file').files[0],password)
        if(!confirm('ตรวจพบ '+items.length+' รายการ นำเข้าสมุดเครื่องนี้โดยไม่ทับข้อมูลเดิม?'))return
        const added=await store.restore(items)
        transfer.close()
        await run(()=>refresh('นำเข้าแล้ว '+added+' รายการ'))
      }else{
        const blob=await backup(await store.get(),password)
        download(blob,'express-'+today()+'.express')
        transfer.close()
      }
    }catch(e){get('fileError').textContent=e.message}
    finally{get('restore').disabled=get('save').disabled=false}
  }
  get('save').onclick=()=>transferData(false)
  get('restore').onclick=()=>transferData(true)
  if('serviceWorker' in navigator && isSecureContext)navigator.serviceWorker.register('./sw.js').catch(()=>{})
}
get('day').value=get('day').max=today()
function setDesk(){
  if(local){
    root.classList.toggle('booked',booked)
    get('home').textContent=booked?'สมุดรายวัน':'ไปหน้าเดโม'
    get('home').href=booked?'#book':'./index.html'
    root.querySelector('h1').textContent=booked?'พัสดุที่จองแล้ว':'สมุดรายวัน'
    get('bookedLink').hidden=get('groups').hidden=get('internalRef').hidden=entry.elements.ref.disabled=booked
    get('waybill').hidden=get('cash').hidden=get('labelPanel').hidden=!booked
    get('tracking').required=booked
    get('tracking').value=get('tender').value=''
    get('serviceTitle').textContent=booked?'ขนส่ง':'บริการ'
    get('search').placeholder=booked?'ค้นหาเลขพัสดุหรือบริการ':'ค้นหารายการ'
    resetLabel()
  }
  group(booked)
  paperMode(printOnly)
}
setDesk()
function paperMode(active){
  printOnly=active
  get('desk').classList.toggle('paperOnly',active)
  get('paperOnly').hidden=active
  const heading=entry.querySelector('h2')
  heading.textContent=active?'สรุปยอด · ไม่บันทึกลงสมุด':booked?'จดเลขพัสดุและยอดขาย':'จดรายการวันนี้'
  if(booked){
    const step=document.createElement('span')
    step.className='stepNumber'
    step.textContent='2'
    heading.prepend(step)
  }
  entry.querySelector('button.primary').textContent=active?'ดูตัวอย่างก่อนพิมพ์':'ตรวจยอดก่อนจด'
}

async function start(){
  get('recovery').hidden=true
  get('desk').hidden=true
  status('กำลังเปิดสมุด…')
  paperMode(false)
  store?.close?.()
  store=local?await deviceStore():await branchStore(document.querySelector('meta[name=parcel-token]').content)
  if(!local)for(const b of store.branches)get('office').add(new Option(b.branch_name,b.branch_id))
  await refresh()
  get('desk').hidden=false
}
if(local){
  get('tracking').onkeydown=event=>{
    if(event.key==='Enter'){
      event.preventDefault()
      entry.elements.amount.focus()
    }
  }
  addEventListener('hashchange',()=>{
    const next=location.hash==='#parcel'
    if(booked===next)return
    modal.close()
    pending=null
    booked=next
    setDesk()
    window.scrollTo(0,0)
  })
  get('retry').onclick=()=>run(start)
  get('paperOnly').onclick=()=>{
    paperMode(true)
    get('desk').hidden=false
    entry.scrollIntoView({block:'start'})
  }
  // The sample has no journal data. It remains available even if storage is blocked.
  if(location.hash==='#print')get('samplePrint').click()
}
run(start)
