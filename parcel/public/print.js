// Deliberately separate the printable fields from the staff screen and its margins.
const baht=n=>(n/100).toLocaleString('th-TH',{minimumFractionDigits:2,maximumFractionDigits:2})
const dateTime=instant=>new Date(instant).toLocaleString('th-TH',{
  timeZone:'Asia/Bangkok',dateStyle:'short',timeStyle:'short'
})
function element(tag,text='',style=''){
  const node=document.createElement(tag)
  node.textContent=text
  if(style)node.className=style
  return node
}
function line(title,value,style=''){
  const row=element('div','','paperLine '+style)
  row.append(element('span',title),element('b',value))
  return row
}
function sheet(title,branch,mode){
  const doc=element('article','','paper')
  const logo=element('img')
  logo.src=new URL('./chaylueklab-express.png',import.meta.url).href
  logo.alt='Chaylueklab Express'
  doc.append(logo,element('b',title,'paperTitle'),element('div',branch,'paperBranch'))
  if(mode)doc.append(element('b',mode,'paperWarning'))
  return doc
}

function preview(doc,daily=false){
  const dialog=element('dialog')
  dialog.id='printPreview'
  const printCopy=element('div')
  printCopy.id='printCopy'
  const controls=element('div','','paperControls')
  const dismiss=element('button','ปิด','quiet')
  dismiss.type='button'
  dismiss.onclick=()=>dialog.close()
  controls.append(element('b',daily?'สรุปประจำวัน · A4':'พิมพ์สรุปรายการ'),dismiss)
  const stage=element('div','','paperStage')
  const submit=element('button','พิมพ์ / บันทึก PDF','primary')
  submit.disabled=true
  submit.type='button'
  const media=element('select')
  media.setAttribute('aria-label','ขนาดกระดาษ')
  media.add(new Option('80 มม. · เครื่องพิมพ์ใบเสร็จ','roll80'))
  media.add(new Option('58 มม. · เครื่องพิมพ์ใบเสร็จ','roll58'))
  media.add(new Option('A4 · เครื่องพิมพ์ทั่วไป','a4'))
  function update(){
    printCopy.className=doc.className='paper '+(daily?'daily':media.value)
    printCopy.replaceChildren(...Array.from(doc.children,child=>child.cloneNode(true)))
  }
  media.onchange=update
  update()
  stage.append(doc)
  dialog.append(controls)
  if(!daily)dialog.append(media)
  dialog.append(stage,element('p','เลือกเครื่องพิมพ์และขนาดกระดาษให้ตรงกัน หรือบันทึกเป็น PDF ในเมนูพิมพ์'),submit)
  document.body.append(dialog,printCopy)
  dialog.addEventListener('close',()=>{printCopy.remove();dialog.remove()},{once:true})
  submit.onclick=()=>{
    if(typeof window.print==='function')window.print()
    else alert('กรุณาเปิดลิงก์ใน Safari หรือ Chrome เพื่อพิมพ์')
  }
  dialog.showModal()
  Promise.all([document.fonts.ready,doc.querySelector('img').decode().catch(()=>{})]).then(()=>{submit.disabled=false})
}

// Manual tracking is an operator transcription, never a generated barcode.
export function showSlip({name,branch,mode,ref,tracking,created,amount,fee,discount,total,parcel,weight}){
  const doc=sheet('สรุปรายการหน้าร้าน',branch,mode)
  if(created)doc.append(line('วันที่',dateTime(created)))
  if(tracking)doc.append(line('เลขพัสดุที่ร้านกรอก',tracking))
  else if(ref)doc.append(line('รหัสร้าน',ref))
  doc.append(element('b',name,'paperService'))
  if(weight)doc.append(line('น้ำหนัก',weight+' กรัม'))
  doc.append(line(parcel?'ค่าส่ง':'ยอดบิล',baht(amount)),line('ค่าบริการ',baht(fee)),
    line('ส่วนลด',baht(discount)),line('รวม (บาท)',baht(total),'paperTotal'),
    element('div','ใช้ตรวจยอดเท่านั้น','paperNote'),
    element('div','ไม่ใช่หลักฐานชำระเงิน'+(parcel?' หรือใบปะหน้าขนส่ง':''),'paperNote'))
  preview(doc)
}

export function showDay({branch,mode,day,summary,groups,voided,systemFee=0}){
  const doc=sheet('สรุปประจำวันสำหรับร้าน',branch,mode)
  doc.append(line('วันที่ตามเวลาไทย',day),line('จำนวนรายการ',String(summary.count)),
    line('ยกเลิก ไม่รวมในยอด',String(voided)),line('ยอดรับรวม',baht(summary.total)),
    line('รับแทนผู้ให้บริการ',baht(summary.principal)),line('รายได้ร้าน',baht(summary.revenue)),
    line('ต้นทุน',baht(summary.cost)),line('ค่าระบบ',baht(systemFee)),
    line('กำไรหลังค่าระบบ (บาท)',baht(summary.profit-systemFee),'paperTotal'),
    element('b','รายละเอียดแยกบริการ · บาท','paperService'))
  const table=element('table')
  function cells(values,tag){
    const tr=element('tr')
    tr.append(...values.map(v=>element(tag,String(v))))
    table.append(tr)
  }
  cells(['บริการ','จำนวน','รายได้','ต้นทุน','ค่าระบบ','กำไรสุทธิ'],'th')
  for(const {name,totals,share=0} of groups){
    if(totals.count)cells([name,totals.count,baht(totals.revenue),baht(totals.cost),baht(share),baht(totals.profit-share)],'td')
  }
  doc.append(table,element('div','เอกสารภายในร้าน · ยอดจากสมุดรายวัน ไม่ใช่หลักฐานการชำระเงิน','paperNote'))
  preview(doc,true)
}
