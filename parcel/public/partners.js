import {satang} from './model.js'
import {share} from './journal-store.js'

const labels={activate:'บันทึกเปิดแพ็กเกจ',rate:'เปลี่ยนอัตราค่าระบบ',collection:'บันทึกรับค่าระบบ',payout:'บันทึกจ่ายค่าแนะนำ'}
const packages={software:'ระบบอย่างเดียว',franchise:'ชุดแฟรนไชส์'}
const percent=bp=>(bp/100).toFixed(2)+'%'
const cash=n=>'฿'+(n/100).toLocaleString('th-TH',{minimumFractionDigits:2,maximumFractionDigits:2})
const field=(name,title,value='')=>`<label>${title}<input name="${name}" required inputmode="decimal" value="${value}" placeholder="0.00"></label>`
export function parseRate(input){
  const bp=satang(input)
  share(0,bp)
  return bp
}

export function calculator(panel){
  panel.innerHTML=`<summary>ลองคำนวณค่าแนะนำแฟรนไชส์</summary>
    <p>ตัวอย่างจากแพ็กเกจ ปรับยอดได้ ไม่มีการโอนเงินหรือบันทึกรายได้</p>
    <label>แพ็กเกจตัวอย่าง<select><option value="4900">ระบบอย่างเดียว</option><option value="14900">ชุดแฟรนไชส์</option></select></label>
    <div class="grid">${field('packageFee','ค่าแพ็กเกจ (บาท)','4900')}${field('rewardRate','ค่าแนะนำ (%)','10')}</div>
    <div class="line"><span>ค่าแนะนำโดยประมาณ</span><b></b></div>`
  const get=name=>panel.querySelector('[name='+name+']')
  const output=panel.querySelector('b')
  panel.oninput=e=>{
    if(e?.target.tagName==='SELECT')get('packageFee').value=e.target.value
    try{output.textContent=cash(share(satang(get('packageFee').value),parseRate(get('rewardRate').value)))}
    catch{output.textContent='ตรวจยอดและอัตรา'}
  }
  panel.oninput()
}

// Only the authenticated staging controller can return an admin account and a branch list.
export function partnerPanel(panel,info,branches,branch,commit,row){
  panel.innerHTML='<summary>บัญชีพาร์ทเนอร์ · ยอดสะสม</summary><div></div>'
  const body=panel.querySelector('div')
  const active=!!info.package
  row(body,'แพ็กเกจ',active?packages[info.package.package_name]:'ยังไม่เปิด')
  row(body,'อัตราค่าระบบ',percent(info.system_bp))
  row(body,'ค่าระบบสะสม',cash(info.accrued))
  row(body,info.due<0?'เครดิตร้าน':'ค่าระบบค้างชำระ',cash(Math.abs(info.due)))
  row(body,'ค่าแนะนำสะสม',cash(info.earned))
  row(body,'ค่าแนะนำรอรับ',cash(info.payable))
  if(!info.admin)return

  const form=document.createElement('form')
  body.append(form)
  form.innerHTML=`<p>สำนักงานใหญ่เท่านั้น บันทึกตามเอกสารภายนอก ไม่มีการรับหรือโอนเงินจริง</p>
    <label>การดำเนินการ<select name="eventType"></select></label>
    <div class="inputs"></div>
    <label>รหัสอ้างอิงภายในร้าน<input name="reference" required maxlength="32" placeholder="เช่น HQ-001"></label>
    <label class="verified"><input type="checkbox" required>ตรวจเอกสารและสาขาแล้ว</label>
    <button class="primary">ตรวจสอบและบันทึก</button><p role="alert" class="loss"></p>`
  const fields=form.elements,select=fields.eventType
  for(const kind of active?['rate','collection','payout']:['activate'])select.add(new Option(labels[kind],kind))
  function layout(){
    fields.reference.value=''
    form.querySelector('[type=checkbox]').checked=false
    const kind=select.value
    form.querySelector('.inputs').innerHTML=(kind==='activate'?
      '<label>แพ็กเกจ<select name="plan"><option value="software">ระบบอย่างเดียว</option><option value="franchise">ชุดแฟรนไชส์</option></select></label>':'')+
      (kind!=='rate'?field('paid',kind==='activate'?'ยอดค่าแพ็กเกจตามเอกสาร (บาท)':'ยอดที่ดำเนินการแล้ว (บาท)'):'')+
      (['rate','activate'].includes(kind)?field('system','ค่าระบบต่อพัสดุ (%)',(info.system_bp/100).toFixed(2)):'')+
      (kind==='activate'?'<label>สาขาผู้แนะนำ<select name="referrer"><option value="">ไม่มีผู้แนะนำ</option></select></label>'+field('reward','ค่าแนะนำ (%)','0'):'')
    if(kind==='activate'){
      for(const b of branches)if(b.branch_id!==branch)fields.referrer.add(new Option(b.branch_name,b.branch_id))
      fields.reward.disabled=true
      fields.referrer.onchange=()=>{
        fields.reward.disabled=!fields.referrer.value
        fields.reward.value='0'
      }
    }
  }
  select.onchange=layout
  layout()
  form.onsubmit=e=>{
    e.preventDefault()
    const event={type:select.value,ref:fields.reference.value.trim().toUpperCase()}
    try{
      if(!/^[A-Z][A-Z0-9_-]{2,31}$/.test(event.ref))throw Error('รหัสต้องขึ้นต้นด้วย A–Z รวม 3–32 ตัว')
      const details=[labels[event.type],branches.find(b=>b.branch_id===branch).branch_name,event.ref]
      if(fields.paid){
        event.amount=satang(fields.paid.value)
        if(!event.amount)throw Error('ระบุยอดมากกว่า 0 บาท')
        details.push(cash(event.amount))
      }
      if(fields.system){
        event.system_bp=parseRate(fields.system.value)
        details.push('ค่าระบบ '+percent(event.system_bp))
      }
      if(event.type==='activate'){
        event.package=fields.plan.value
        event.referrer_id=Number(fields.referrer.value)||null
        event.referral_bp=parseRate(fields.reward.value)
        details.push(packages[event.package],fields.referrer.selectedOptions[0].text,
          'ค่าแนะนำ '+cash(share(event.amount,event.referral_bp)))
      }
      if(confirm(details.join(' · ')+'\nยืนยันบันทึกตามเอกสาร โดยไม่มีการโอนเงิน?'))commit(event)
    }catch(error){form.querySelector('[role=alert]').textContent=error.message}
  }
  if(info.history.length){
    const title=document.createElement('h2')
    title.textContent='ประวัติล่าสุด 30 รายการ'
    body.append(title)
    for(const event of info.history){
      row(body,labels[event.event_type]+' · '+event.ref,
        event.event_type==='rate'?percent(event.system_bp):cash(event.amount))
      if(event.event_type==='activate'&&event.referrer_id)
        row(body,'ค่าแนะนำสาขา '+event.referrer_id,cash(event.referral_fee))
    }
  }
}
